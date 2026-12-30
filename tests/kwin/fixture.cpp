#include <main.h>
#include <wayland_backend.h>
#include <KWayland/Client/pointer.h>
// Test-only KWin extension for a disposable GNOME compositor without DRM.
#include <plugin.h>
#include <QTimer>
#include <KWayland/Client/surface.h>
#include <sys/mman.h>
#include <unistd.h>
#include <wayland-client.h>
#include <cstring>

class Fixture : public KWin::Plugin {
    wl_registry *registry = nullptr;
public:
    Fixture() {
        QTimer::singleShot(1500, this, [this] {
            auto backend = qobject_cast<KWin::Wayland::WaylandBackend *>(KWin::kwinApp()->outputBackend());
            if (!backend || !backend->seat() || !backend->seat()->pointerDevice()) return;
            auto device = backend->seat()->pointerDevice();
            auto ptr = device->m_pointer.get();
            disconnect(ptr, &KWayland::Client::Pointer::entered, device, nullptr);
            disconnect(ptr, &KWayland::Client::Pointer::motion, device, nullptr);
            const auto list = KWayland::Client::Surface::all();
            if (list.isEmpty())
                return;
            wl_surface *surface = *list.first();
            registry = wl_display_get_registry(wl_proxy_get_display(reinterpret_cast<wl_proxy *>(surface)));
            static constexpr wl_registry_listener listener{
                [](void *data, wl_registry *reg, uint32_t id, const char *name, uint32_t) {
                    if (strcmp(name, "wl_shm"))
                        return;
                    auto shm = static_cast<wl_shm *>(wl_registry_bind(reg, id, &wl_shm_interface, 1));
                    int fd = memfd_create("lab", MFD_CLOEXEC);
                    if (fd < 0 || ftruncate(fd, 1280*720*4))
                        abort();
                    auto pool = wl_shm_create_pool(shm, fd, 1280*720*4);
                    auto buffer = wl_shm_pool_create_buffer(pool, 0, 1280, 720, 1280*4, WL_SHM_FORMAT_XRGB8888);
                    auto root = static_cast<wl_surface *>(data);
                    wl_surface_attach(root, buffer, 0, 0);
                    wl_surface_damage(root, 0, 0, 1280, 720);
                    wl_surface_commit(root);
                    wl_buffer_destroy(buffer);
                    wl_shm_pool_destroy(pool);
                    wl_shm_destroy(shm);
                    close(fd);
                }, [](void *, wl_registry *, uint32_t) {}};
            wl_registry_add_listener(registry, &listener, surface);
        });
    }
    ~Fixture() override { if (registry) wl_registry_destroy(registry); }
};
class FixtureFactory final : public KWin::PluginFactory
{
    Q_OBJECT
    Q_PLUGIN_METADATA(IID PluginFactory_iid FILE "fixture.json")
    Q_INTERFACES(KWin::PluginFactory)
public:
    std::unique_ptr<KWin::Plugin> create() const override {
        if (qEnvironmentVariable("DD_TEST_HOME").isEmpty())
            return {};
        return std::make_unique<Fixture>();
    }
};
#include "fixture.moc"
