// SPDX-License-Identifier: GPL-3.0-or-later
// Loaded by the private, single-output KWin instance only.
#include <plugin.h>
#include <main.h>
#include <compositor.h>
#include <wayland_backend.h>
#include <KWayland/Client/surface.h>
#include <QSocketNotifier>
#include <QTimer>
#include <wayland-client.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <chrono>
#include <cstring>
#include <cstdio>
#include <linux/input-event-codes.h>
#include <QPointer>

using Backend = KWin::Wayland::WaylandBackend;
using Surface = KWayland::Client::Surface;

// Bind on the existing host connection asynchronously. Never dispatch a
// nested Wayland event loop, attach a buffer or commit a KWin surface here.
class InputRegions final : public QObject
{
    Backend *backend;
    wl_registry *registry = nullptr;
    wl_compositor *compositor = nullptr;
    QSet<Surface *> routed;
    QTimer timer;

    static void global(void *data, wl_registry *registry, uint32_t name,
                       const char *interface, uint32_t)
    {
        auto self = static_cast<InputRegions *>(data);
        if (!self->compositor && !strcmp(interface, wl_compositor_interface.name)) {
            self->compositor = static_cast<wl_compositor *>(
                wl_registry_bind(registry, name, &wl_compositor_interface, 1));
            self->refresh();
        }
    }

public:
    explicit InputRegions(Backend *b) : backend(b)
    {
        connect(&timer, &QTimer::timeout, this, &InputRegions::refresh);
    }

    void activate()
    {
        timer.start(250);
        refresh();
    }

    void refresh()
    {
        auto scene = KWin::Compositor::self();
        if (!scene || !scene->backend() || backend->outputs().size() != 1)
            return;
        for (auto surface : Surface::all()) {
            if (!surface->isValid() || routed.contains(surface))
                continue;
            if (!registry && backend->findOutput(surface)) {
                wl_surface *native = *surface;
                registry = wl_display_get_registry(wl_proxy_get_display(reinterpret_cast<wl_proxy *>(native)));
                static constexpr wl_registry_listener listener{
                    global, [](void *, wl_registry *, uint32_t) {}};
                wl_registry_add_listener(registry, &listener, this);
            }
            // KWin's own output layers only. Excludes the parent, cursors,
            // application windows, popups and unrelated surfaces.
            if (compositor && backend->findSubSurface(surface)) {
                auto empty = wl_compositor_create_region(compositor);
                wl_surface_set_input_region(*surface, empty);
                wl_region_destroy(empty);
                routed.insert(surface);
                connect(surface, &QObject::destroyed, this, [this, surface] { routed.remove(surface); });
            }
        }
    }

    ~InputRegions() override
    {
        for (auto surface : std::as_const(routed))
            if (surface->isValid())
                wl_surface_set_input_region(*surface, nullptr);
        if (compositor)
            wl_compositor_destroy(compositor);
        if (registry)
            wl_registry_destroy(registry);
    }
};

class Pointer final : public KWin::Plugin
{
    Backend *backend;
    InputRegions regions;
    const pid_t owner;
    int fd = -1;
    bool locked = false;
    bool requested = false;
    QMetaObject::Connection motion;
    QPointer<KWin::InputDevice> keyboard;

    void watchShortcut()
    {
        auto seat = backend->seat();
        if (!seat || !seat->keyboardDevice() || keyboard == seat->keyboardDevice())
            return;
        keyboard = seat->keyboardDevice();
        // KWin emits keyChanged after handling its own manual shortcut.
        // Only mirror that toggle, never store or forward keyboard data.
        connect(keyboard, &KWin::InputDevice::keyChanged, this,
                [this](quint32 key, KWin::KeyboardKeyState state) {
            if (key == KEY_RIGHTCTRL && state == KWin::KeyboardKeyState::Pressed)
                requested = !requested;
        });
    }

    const char *setCapture(bool capture)
    {
        auto seat = backend->seat();
        if (!seat || !seat->pointerDevice() || backend->outputs().size() != 1 ||
            !backend->supportsPointerLock())
            return "error";
        watchShortcut();
        if (capture)
            regions.activate();
        if (capture && locked)
            return "locked";
        if (!capture && !locked && !requested)
            return "free";
        // The one-shot object disappears on involuntary unlock. KWin 6.8.4
        // retains its request bit. Clear it before another explicit request.
        if (capture && requested)
            backend->togglePointerLock();
        requested = capture;
        backend->togglePointerLock();
        return capture ? "pending" : "free";
    }

    void acceptRequest()
    {
        int peer = accept4(fd, nullptr, nullptr, SOCK_NONBLOCK | SOCK_CLOEXEC);
        if (peer < 0)
            return;
        ucred cred{};
        socklen_t len = sizeof(cred);
        if (getsockopt(peer, SOL_SOCKET, SO_PEERCRED, &cred, &len) ||
            cred.uid != getuid() || cred.pid != owner) {
            close(peer);
            return;
        }
        // A connect may arrive before the packet. Never block the compositor.
        auto reader = new QSocketNotifier(peer, QSocketNotifier::Read, this);
        connect(reader, &QObject::destroyed, [peer] { close(peer); });
        QTimer::singleShot(100, reader, &QObject::deleteLater);
        connect(reader, &QSocketNotifier::activated, this, [this, peer, reader] {
            reader->setEnabled(false);
            reader->deleteLater();
            unsigned char packet[9];
            if (recv(peer, packet, sizeof(packet), MSG_TRUNC) != sizeof(packet) || packet[0] > 1)
                return;
            int64_t issued;
            memcpy(&issued, packet + 1, sizeof(issued));
            using namespace std::chrono;
            auto now = duration_cast<milliseconds>(steady_clock::now().time_since_epoch()).count();
            if (issued > now || issued < now - 100)
                return;
            const char *reply = setCapture(packet[0]);
            send(peer, reply, strlen(reply), MSG_NOSIGNAL);
        });
    }

public:
    Pointer(Backend *b, pid_t pid) : backend(b), regions(b), owner(pid)
    {
        watchShortcut();
        connect(b, &Backend::pointerLockChanged, this, [this](bool active) {
            locked = active;
            disconnect(motion);
            if (active) {
                watchShortcut();
                requested = true;
                if (auto device = backend->seat()->relativePointerDevice()) {
                    motion = connect(device, &KWin::InputDevice::pointerMotion, this, [this] {
                        disconnect(motion);
                        fputs("DD_POINTER_RELATIVE\n", stderr);
                    });
                }
            }
            fputs(active ? "DD_POINTER_LOCKED\n" : "DD_POINTER_FREE\n", stderr);
        });
        sockaddr_un address{};
        address.sun_family = AF_UNIX;
        int n = snprintf(address.sun_path + 1, sizeof(address.sun_path) - 1, "dd-pointer-v1-%d", getpid());
        fd = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC | SOCK_NONBLOCK, 0);
        if (fd < 0 || bind(fd, reinterpret_cast<sockaddr *>(&address),
                           offsetof(sockaddr_un, sun_path) + 1 + n) || listen(fd, 4))
            return;
        auto notifier = new QSocketNotifier(fd, QSocketNotifier::Read, this);
        connect(notifier, &QSocketNotifier::activated, this, &Pointer::acceptRequest);
        fputs("DD_POINTER_READY\n", stderr);
    }

    ~Pointer() override
    {
        if (fd >= 0)
            close(fd);
    }
};

class PointerFactory final : public KWin::PluginFactory
{
    Q_OBJECT
    Q_PLUGIN_METADATA(IID PluginFactory_iid FILE "ddpointer.json")
    Q_INTERFACES(KWin::PluginFactory)
public:
    std::unique_ptr<KWin::Plugin> create() const override
    {
        const auto owner = qEnvironmentVariableIntValue("DD_POINTER_OWNER");
        auto backend = qobject_cast<Backend *>(KWin::kwinApp()->outputBackend());
        if (owner <= 1 || !backend || !backend->supportsPointerLock())
            return {};
        return std::make_unique<Pointer>(backend, owner);
    }
};

#include "ddpointer.moc"
