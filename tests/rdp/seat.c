#include <libei.h>
#include <poll.h>
#include <stdlib.h>
#include <stdio.h>
int main(int argc, char **argv) {
    if (argc != 3) return 2;
    struct ei *ei = atoi(argv[2]) ? ei_new_sender(NULL) : ei_new_receiver(NULL);
    if (!ei || ei_setup_backend_fd(ei, atoi(argv[1]))) return 3;
    struct pollfd fds[] = {{ei_get_fd(ei), POLLIN, 0}, {0, POLLIN, 0}};
    int devices = 0;
    while (poll(fds, 2, 10000) > 0 && !fds[1].revents) {
        ei_dispatch(ei);
        struct ei_event *ev;
        while ((ev = ei_get_event(ei))) {
            switch(ei_event_get_type(ev)) {
            case EI_EVENT_SEAT_ADDED:
                ei_seat_bind_capabilities(ei_event_get_seat(ev), EI_DEVICE_CAP_POINTER,
                    EI_DEVICE_CAP_BUTTON, EI_DEVICE_CAP_SCROLL, EI_DEVICE_CAP_KEYBOARD, NULL);
                break;
            case EI_EVENT_DEVICE_RESUMED:
                if (++devices == 2) {puts("READY"); fflush(stdout);}
                break;
            default: break;
            }
            ei_event_unref(ev);
        }
    }
    ei_unref(ei);
    return devices < 2;
}
