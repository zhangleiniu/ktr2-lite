#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <poll.h>
#include <signal.h>
#include <dirent.h>
#include <dlfcn.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <time.h>
#include <linux/input.h>

static uint64_t now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000ULL + (uint64_t)(ts.tv_nsec / 1000000L);
}

/*
 * ktr2-inputd — Q10 Landscape Touchscreen Daemon.
 * The gamepad and its function buttons go straight to SDL, see docs/CONTROLS.md.
 *
 * Reads synaptics_dsx (/dev/input/event*) passively (leaving ktr2-boostd intact),
 *    applies Gamescope's exact --force-orientation right (rotate-270) transform:
 *      lx = raw_y / max_y * (screen_w - 1)
 *      ly = (max_x - raw_x) / max_x * (screen_h - 1)
 *    and injects tap/drag events into Gamescope's Xwayland DISPLAY=:0 via XTest.
 */

static volatile sig_atomic_t g_running = 1;
static void on_sig(int s) { (void)s; g_running = 0; }

/* Dynamic X11 / XTest symbols */
typedef void *Display;
typedef unsigned long Window;
typedef unsigned long Atom;

static Display (*p_XOpenDisplay)(const char *);
static int (*p_XCloseDisplay)(Display);
static int (*p_XDefaultScreen)(Display);
static Window (*p_XDefaultRootWindow)(Display);
static int (*p_XDisplayWidth)(Display, int);
static int (*p_XDisplayHeight)(Display, int);
static int (*p_XGetGeometry)(Display, Window, Window *, int *, int *,
                             unsigned int *, unsigned int *, unsigned int *, unsigned int *);
static Atom (*p_XInternAtom)(Display, const char *, int);
static int (*p_XGetWindowProperty)(Display, Window, Atom, long, long, int, Atom,
                                   Atom *, int *, unsigned long *, unsigned long *,
                                   unsigned char **);
static int (*p_XFree)(void *);
static int (*p_XFlush)(Display);
static int (*p_XPending)(Display);
static int (*p_XConnectionNumber)(Display);

static int (*p_XTestFakeMotionEvent)(Display, int, int, int, unsigned long);
static int (*p_XTestFakeButtonEvent)(Display, unsigned int, int, unsigned long);

static int load_x11_libs(void) {
    void *lx11 = dlopen("libX11.so.6", RTLD_LAZY);
    if (!lx11) { fprintf(stderr, "ktr2-inputd: dlopen libX11 failed: %s\n", dlerror()); return -1; }
    void *lxtst = dlopen("/opt/ktr2/gamescope-runtime/lib/aarch64-linux-gnu/libXtst.so.6", RTLD_LAZY);
    if (!lxtst) lxtst = dlopen("libXtst.so.6", RTLD_LAZY);
    if (!lxtst) { fprintf(stderr, "ktr2-inputd: dlopen libXtst failed: %s\n", dlerror()); return -1; }

    p_XOpenDisplay = dlsym(lx11, "XOpenDisplay");
    p_XCloseDisplay = dlsym(lx11, "XCloseDisplay");
    p_XDefaultScreen = dlsym(lx11, "XDefaultScreen");
    p_XDefaultRootWindow = dlsym(lx11, "XDefaultRootWindow");
    p_XDisplayWidth = dlsym(lx11, "XDisplayWidth");
    p_XDisplayHeight = dlsym(lx11, "XDisplayHeight");
    p_XGetGeometry = dlsym(lx11, "XGetGeometry");
    p_XInternAtom = dlsym(lx11, "XInternAtom");
    p_XGetWindowProperty = dlsym(lx11, "XGetWindowProperty");
    p_XFree = dlsym(lx11, "XFree");
    p_XFlush = dlsym(lx11, "XFlush");
    p_XPending = dlsym(lx11, "XPending");
    p_XConnectionNumber = dlsym(lx11, "XConnectionNumber");

    p_XTestFakeMotionEvent = dlsym(lxtst, "XTestFakeMotionEvent");
    p_XTestFakeButtonEvent = dlsym(lxtst, "XTestFakeButtonEvent");

    if (!p_XOpenDisplay || !p_XTestFakeMotionEvent || !p_XTestFakeButtonEvent) {
        fprintf(stderr, "ktr2-inputd: missing X11/XTest symbols\n");
        return -1;
    }
    return 0;
}

static int open_evdev_by_name(const char *want, int *max_x, int *max_y) {
    for (int i = 0; i < 32; i++) {
        char path[64];
        snprintf(path, sizeof(path), "/dev/input/event%d", i);
        int fd = open(path, O_RDONLY | O_NONBLOCK);
        if (fd < 0) continue;
        char name[128] = {0};
        if (ioctl(fd, EVIOCGNAME(sizeof(name) - 1), name) >= 0 && strcmp(name, want) == 0) {
            if (max_x && max_y) {
                struct input_absinfo ax, ay;
                if (ioctl(fd, EVIOCGABS(ABS_MT_POSITION_X), &ax) == 0 && ax.maximum > 0) *max_x = ax.maximum;
                if (ioctl(fd, EVIOCGABS(ABS_MT_POSITION_Y), &ay) == 0 && ay.maximum > 0) *max_y = ay.maximum;
            }
            fprintf(stderr, "ktr2-inputd: opened %s (%s)\n", path, name);
            return fd;
        }
        close(fd);
    }
    return -1;
}

static uint32_t get_gamescope_focused_app(Display dpy) {
    if (!dpy || !p_XDefaultRootWindow || !p_XInternAtom || !p_XGetWindowProperty || !p_XFree)
        return 769;
    Atom atom = p_XInternAtom(dpy, "GAMESCOPE_FOCUSED_APP", 1);
    if (!atom) return 769;
    Window root = p_XDefaultRootWindow(dpy);
    Atom actual_type = 0;
    int actual_fmt = 0;
    unsigned long nitems = 0, bytes_after = 0;
    unsigned char *prop = NULL;
    uint32_t appid = 769;
    if (p_XGetWindowProperty(dpy, root, atom, 0, 1, 0, 0,
                             &actual_type, &actual_fmt, &nitems, &bytes_after, &prop) == 0 && prop) {
        if (actual_fmt == 32 && nitems >= 1) {
            unsigned long val = 0;
            memcpy(&val, prop, sizeof(unsigned long));
            appid = (uint32_t)val;
        }
        p_XFree(prop);
    }
    return appid;
}

static void emit_wheel_tick(Display dpy, unsigned int button) {
    if (!dpy) return;
    p_XTestFakeButtonEvent(dpy, button, 1, 0);
    p_XTestFakeButtonEvent(dpy, button, 0, 0);
}

enum touch_gesture_state {
    TOUCH_IDLE = 0,
    TOUCH_PENDING = 1,
    TOUCH_SCROLL_V = 2,
    TOUCH_SCROLL_H = 3,
    TOUCH_DRAG = 4
};

#define TOUCH_SLOP_PX   8
#define SCROLL_STEP_Y   14
#define SCROLL_STEP_X   18
#define SLIDER_HOLD_MS  200
#define FLING_TICK_MS   16
#define FLING_MIN_VEL   140.0
#define FLING_STOP_VEL  45.0
#define FLING_MAX_VEL   2200.0
#define FLING_DECAY     0.87
#define FLING_STALE_MS  85

int main(void) {
    signal(SIGINT, on_sig);
    signal(SIGTERM, on_sig);
    signal(SIGPIPE, SIG_IGN);
    setlinebuf(stderr);

    if (load_x11_libs() != 0) return 1;

    int max_x = 1079, max_y = 1619;
    int fd_touch = -1;
    for (int retry = 0; retry < 30 && g_running; retry++) {
        if (fd_touch < 0) fd_touch = open_evdev_by_name("synaptics_dsx", &max_x, &max_y);
        if (fd_touch >= 0) break;
        sleep(1);
    }
    fprintf(stderr, "ktr2-inputd: touch_fd=%d (%dx%d)\n", fd_touch, max_x, max_y);

    /* Drop privileges to UID/GID 1000 (ktr2) after opening evdev fds so
     * XOpenDisplay(":0") passes Gamescope Xwayland's SI:localuser:ktr2 check.
     */
    if (getuid() == 0) {
        if (setgid(1000) != 0 || setuid(1000) != 0) {
            fprintf(stderr, "ktr2-inputd: drop to uid/gid 1000 failed: %s\n", strerror(errno));
        }
    }

    Display dpy = NULL;
    int scr_w = 1080, scr_h = 720;
    uint32_t cached_appid = 769;
    uint64_t last_x11_meta_ms = 0;

    /* Touch slot 0 state */
    int cur_slot = 0;
    int raw_x = 0, raw_y = 0;
    bool have_pos = false;
    bool touch_active = false;
    bool pos_dirty = false;
    enum touch_gesture_state tstate = TOUCH_IDLE;
    int start_x = 0, start_y = 0;
    int prev_x = 0, prev_y = 0;
    int acc_x = 0, acc_y = 0;
    uint64_t down_ms = 0;
    uint64_t last_move_ms = 0;
    double vel_x = 0.0, vel_y = 0.0;
    /* Kinetic fling state (0=none, 1=vertical, 2=horizontal) */
    int fling_axis = 0;
    double fling_vel = 0.0;
    double fling_acc = 0.0;
    uint64_t fling_last_ms = 0;
    int tap_logs = 0;
    int scroll_logs = 0;

    while (g_running) {
        if (!dpy) {
            dpy = p_XOpenDisplay(":0");
            if (dpy) {
                int scr = p_XDefaultScreen(dpy);
                scr_w = p_XDisplayWidth(dpy, scr);
                scr_h = p_XDisplayHeight(dpy, scr);
                if (scr_w <= 0) scr_w = 1080;
                if (scr_h <= 0) scr_h = 720;
                cached_appid = get_gamescope_focused_app(dpy);
                last_x11_meta_ms = now_ms();
                fprintf(stderr, "ktr2-inputd: connected DISPLAY=:0 (%dx%d)\n", scr_w, scr_h);
            }
        }

        struct pollfd pfds[2];
        int nfds = 0;
        int idx_touch = -1, idx_x11 = -1;
        if (fd_touch >= 0) { idx_touch = nfds; pfds[nfds].fd = fd_touch; pfds[nfds].events = POLLIN; nfds++; }
        if (dpy)           { idx_x11 = nfds;   pfds[nfds].fd = p_XConnectionNumber(dpy); pfds[nfds].events = POLLERR | POLLHUP; nfds++; }

        int poll_ms = !dpy ? 1000 : (fling_axis ? FLING_TICK_MS : 500);
        int pr = poll(pfds, nfds, poll_ms);
        int poll_err = (pr < 0) ? errno : 0;
        if (pr < 0) {
            if (poll_err == EINTR) continue;
            break;
        }

        /* Periodically refresh cached X11 geometry & focused app while idle so
         * finger-down never stalls on synchronous X11 round-trips. */
        if (dpy && tstate == TOUCH_IDLE && !fling_axis) {
            uint64_t tnow = now_ms();
            if (tnow - last_x11_meta_ms >= 500) {
                if (p_XGetGeometry && p_XDefaultRootWindow) {
                    Window rret = 0;
                    int gx = 0, gy = 0;
                    unsigned int gw = 0, gh = 0, gb = 0, gd = 0;
                    if (p_XGetGeometry(dpy, p_XDefaultRootWindow(dpy),
                                       &rret, &gx, &gy, &gw, &gh, &gb, &gd) &&
                        gw > 0 && gh > 0) {
                        scr_w = (int)gw;
                        scr_h = (int)gh;
                    }
                }
                cached_appid = get_gamescope_focused_app(dpy);
                last_x11_meta_ms = tnow;
            }
        }

        /* Reset any stuck touch state if system entered sleep while a finger was down */
        if ((tstate != TOUCH_IDLE || fling_axis) && access("/run/ktr2/sleeping", F_OK) == 0) {
            if (dpy && tstate == TOUCH_DRAG) {
                p_XTestFakeButtonEvent(dpy, 1, 0, 0);
                p_XFlush(dpy);
            }
            tstate = TOUCH_IDLE;
            touch_active = false;
            pos_dirty = false;
            acc_x = acc_y = 0;
            fling_axis = 0;
            fling_vel = 0.0;
            fling_acc = 0.0;
        }

        /* Detect Xwayland restart */
        if (idx_x11 >= 0 && (pfds[idx_x11].revents & (POLLERR | POLLHUP))) {
            fprintf(stderr, "ktr2-inputd: DISPLAY=:0 disconnected, will reconnect\n");
            p_XCloseDisplay(dpy);
            dpy = NULL;
            tstate = TOUCH_IDLE;
            touch_active = false;
            fling_axis = 0;
            continue;
        }

        /* Advance kinetic fling coasting when active and finger is up */
        if (dpy && fling_axis && tstate == TOUCH_IDLE) {
            uint64_t tnow = now_ms();
            uint64_t dt_ms = (tnow > fling_last_ms) ? (tnow - fling_last_ms) : 0;
            if (dt_ms >= FLING_TICK_MS) {
                if (dt_ms > 50) dt_ms = 50;
                fling_last_ms = tnow;
                double step = (fling_axis == 1) ? (double)SCROLL_STEP_Y : (double)SCROLL_STEP_X;
                fling_acc += fling_vel * ((double)dt_ms / 1000.0);
                bool emitted = false;
                int guard = 0;
                while (fling_acc <= -step && guard < 4) {
                    emit_wheel_tick(dpy, (fling_axis == 1) ? 5 : 7);
                    fling_acc += step;
                    emitted = true;
                    guard++;
                }
                while (fling_acc >= step && guard < 4) {
                    emit_wheel_tick(dpy, (fling_axis == 1) ? 4 : 6);
                    fling_acc -= step;
                    emitted = true;
                    guard++;
                }
                if (emitted) p_XFlush(dpy);
                double ticks = (double)dt_ms / (double)FLING_TICK_MS;
                double decay = FLING_DECAY;
                while (ticks > 1.5) {
                    decay *= FLING_DECAY;
                    ticks -= 1.0;
                }
                fling_vel *= decay;
                if (fling_vel > -FLING_STOP_VEL && fling_vel < FLING_STOP_VEL) {
                    fling_axis = 0;
                    fling_vel = 0.0;
                    fling_acc = 0.0;
                }
            }
        }

        /* Handle Touchscreen (synaptics_dsx) */
        if (idx_touch >= 0 && (pfds[idx_touch].revents & POLLIN)) {
            struct input_event evs[64];
            ssize_t n = read(fd_touch, evs, sizeof(evs));
            int count = (n > 0) ? (int)(n / sizeof(struct input_event)) : 0;
            for (int i = 0; i < count; i++) {
                struct input_event *e = &evs[i];
                if (e->type == EV_ABS) {
                    if (e->code == ABS_MT_SLOT) {
                        cur_slot = e->value;
                    } else if (cur_slot == 0) {
                        if (e->code == ABS_MT_TRACKING_ID) {
                            touch_active = (e->value >= 0);
                        } else if (e->code == ABS_MT_POSITION_X || e->code == ABS_X) {
                            raw_x = e->value;
                            have_pos = true;
                            pos_dirty = true;
                        } else if (e->code == ABS_MT_POSITION_Y || e->code == ABS_Y) {
                            raw_y = e->value;
                            have_pos = true;
                            pos_dirty = true;
                        }
                    }
                } else if (e->type == EV_KEY && e->code == BTN_TOUCH) {
                    touch_active = (e->value != 0);
                } else if (e->type == EV_SYN && e->code == SYN_DROPPED) {
                    if (dpy && tstate == TOUCH_DRAG) {
                        p_XTestFakeButtonEvent(dpy, 1, 0, 0);
                        p_XFlush(dpy);
                    }
                    tstate = TOUCH_IDLE;
                    touch_active = false;
                    pos_dirty = false;
                    acc_x = acc_y = 0;
                    fling_axis = 0;
                } else if (e->type == EV_SYN && e->code == SYN_REPORT) {
                    if (!dpy) {
                        pos_dirty = false;
                        continue;
                    }
                    if (touch_active && have_pos) {
                        /* Any new touch immediately stops ongoing kinetic fling */
                        fling_axis = 0;
                        fling_vel = 0.0;
                        fling_acc = 0.0;

                        /* Gamescope --force-orientation right (rotate-270):
                         *   lx = raw_y / max_y * (scr_w - 1)
                         *   ly = (max_x - raw_x) / max_x * (scr_h - 1)
                         */
                        int lx = (int)((double)raw_y * (double)(scr_w - 1) / (double)max_y + 0.5);
                        int ly = (int)((double)(max_x - raw_x) * (double)(scr_h - 1) / (double)max_x + 0.5);
                        if (lx < 0) lx = 0;
                        if (lx >= scr_w) lx = scr_w - 1;
                        if (ly < 0) ly = 0;
                        if (ly >= scr_h) ly = scr_h - 1;

                        if (tstate == TOUCH_IDLE) {
                            start_x = prev_x = lx;
                            start_y = prev_y = ly;
                            acc_x = acc_y = 0;
                            vel_x = vel_y = 0.0;
                            down_ms = last_move_ms = now_ms();
                            uint32_t appid = cached_appid;
                            if (appid != 0 && appid != 769) {
                                /* Running game: immediate low-latency mouse press/drag */
                                p_XTestFakeMotionEvent(dpy, -1, lx, ly, 0);
                                p_XTestFakeButtonEvent(dpy, 1, 1, 0);
                                p_XFlush(dpy);
                                tstate = TOUCH_DRAG;
                            } else {
                                /* Steam GamepadUI: hover at touch point, decide tap vs scroll */
                                p_XTestFakeMotionEvent(dpy, -1, lx, ly, 0);
                                p_XFlush(dpy);
                                tstate = TOUCH_PENDING;
                            }
                            pos_dirty = false;
                        } else if (pos_dirty) {
                            uint64_t tnow = now_ms();
                            uint64_t dt_ms = (tnow > last_move_ms) ? (tnow - last_move_ms) : 1;
                            if (dt_ms < 4) dt_ms = 4;
                            if (dt_ms <= 120) {
                                double inst_vx = (double)(lx - prev_x) * 1000.0 / (double)dt_ms;
                                double inst_vy = (double)(ly - prev_y) * 1000.0 / (double)dt_ms;
                                vel_x = vel_x * 0.45 + inst_vx * 0.55;
                                vel_y = vel_y * 0.45 + inst_vy * 0.55;
                            } else {
                                vel_x = vel_y = 0.0;
                            }
                            last_move_ms = tnow;

                            if (tstate == TOUCH_PENDING) {
                                int dx = lx - start_x;
                                int dy = ly - start_y;
                                int adx = dx < 0 ? -dx : dx;
                                int ady = dy < 0 ? -dy : dy;
                                if (ady >= TOUCH_SLOP_PX && ady >= adx) {
                                    tstate = TOUCH_SCROLL_V;
                                    acc_y = dy;
                                    prev_x = lx;
                                    prev_y = ly;
                                    if (scroll_logs < 5) {
                                        fprintf(stderr, "ktr2-inputd: vscroll start=(%d,%d) dy=%d\n", start_x, start_y, dy);
                                        scroll_logs++;
                                    }
                                    /* Anchor cursor inside original scrollable pane */
                                    p_XTestFakeMotionEvent(dpy, -1, start_x, start_y, 0);
                                    bool emitted = false;
                                    while (acc_y <= -SCROLL_STEP_Y) {
                                        emit_wheel_tick(dpy, 5); /* swipe up -> scroll down */
                                        acc_y += SCROLL_STEP_Y;
                                        emitted = true;
                                    }
                                    while (acc_y >= SCROLL_STEP_Y) {
                                        emit_wheel_tick(dpy, 4); /* swipe down -> scroll up */
                                        acc_y -= SCROLL_STEP_Y;
                                        emitted = true;
                                    }
                                    if (emitted) p_XFlush(dpy);
                                } else if (adx >= TOUCH_SLOP_PX && adx > ady) {
                                    if ((tnow - down_ms) >= SLIDER_HOLD_MS) {
                                        /* Hold + horizontal drag -> slider / direct drag */
                                        p_XTestFakeMotionEvent(dpy, -1, start_x, start_y, 0);
                                        p_XTestFakeButtonEvent(dpy, 1, 1, 0);
                                        p_XTestFakeMotionEvent(dpy, -1, lx, ly, 0);
                                        p_XFlush(dpy);
                                        tstate = TOUCH_DRAG;
                                    } else {
                                        tstate = TOUCH_SCROLL_H;
                                        acc_x = dx;
                                        prev_x = lx;
                                        prev_y = ly;
                                        p_XTestFakeMotionEvent(dpy, -1, start_x, start_y, 0);
                                        bool emitted = false;
                                        while (acc_x <= -SCROLL_STEP_X) {
                                            emit_wheel_tick(dpy, 7); /* swipe left -> scroll right */
                                            acc_x += SCROLL_STEP_X;
                                            emitted = true;
                                        }
                                        while (acc_x >= SCROLL_STEP_X) {
                                            emit_wheel_tick(dpy, 6); /* swipe right -> scroll left */
                                            acc_x -= SCROLL_STEP_X;
                                            emitted = true;
                                        }
                                        if (emitted) p_XFlush(dpy);
                                    }
                                }
                            } else if (tstate == TOUCH_SCROLL_V) {
                                acc_y += (ly - prev_y);
                                prev_x = lx;
                                prev_y = ly;
                                bool emitted = false;
                                while (acc_y <= -SCROLL_STEP_Y) {
                                    emit_wheel_tick(dpy, 5);
                                    acc_y += SCROLL_STEP_Y;
                                    emitted = true;
                                }
                                while (acc_y >= SCROLL_STEP_Y) {
                                    emit_wheel_tick(dpy, 4);
                                    acc_y -= SCROLL_STEP_Y;
                                    emitted = true;
                                }
                                if (emitted) p_XFlush(dpy);
                            } else if (tstate == TOUCH_SCROLL_H) {
                                acc_x += (lx - prev_x);
                                prev_x = lx;
                                prev_y = ly;
                                bool emitted = false;
                                while (acc_x <= -SCROLL_STEP_X) {
                                    emit_wheel_tick(dpy, 7);
                                    acc_x += SCROLL_STEP_X;
                                    emitted = true;
                                }
                                while (acc_x >= SCROLL_STEP_X) {
                                    emit_wheel_tick(dpy, 6);
                                    acc_x -= SCROLL_STEP_X;
                                    emitted = true;
                                }
                                if (emitted) p_XFlush(dpy);
                            } else if (tstate == TOUCH_DRAG) {
                                p_XTestFakeMotionEvent(dpy, -1, lx, ly, 0);
                                p_XFlush(dpy);
                            }
                            pos_dirty = false;
                        }
                    } else if (!touch_active && tstate != TOUCH_IDLE) {
                        uint64_t tnow = now_ms();
                        if (tstate == TOUCH_PENDING) {
                            /* Clean tap in Steam UI */
                            if (tap_logs < 5) {
                                fprintf(stderr, "ktr2-inputd: tap raw=(%d,%d) -> display=(%d,%d)\n", raw_x, raw_y, start_x, start_y);
                                tap_logs++;
                            }
                            p_XTestFakeMotionEvent(dpy, -1, start_x, start_y, 0);
                            p_XTestFakeButtonEvent(dpy, 1, 1, 0);
                            p_XFlush(dpy);
                            usleep(25000);
                            p_XTestFakeButtonEvent(dpy, 1, 0, 0);
                            p_XFlush(dpy);
                        } else if (tstate == TOUCH_DRAG) {
                            p_XTestFakeButtonEvent(dpy, 1, 0, 0);
                            p_XFlush(dpy);
                        } else if (tstate == TOUCH_SCROLL_V && (tnow - last_move_ms) <= FLING_STALE_MS) {
                            double v = vel_y;
                            if (v > FLING_MAX_VEL) v = FLING_MAX_VEL;
                            if (v < -FLING_MAX_VEL) v = -FLING_MAX_VEL;
                            if (v >= FLING_MIN_VEL || v <= -FLING_MIN_VEL) {
                                fling_axis = 1;
                                fling_vel = v;
                                fling_acc = (double)acc_y;
                                fling_last_ms = tnow;
                            }
                        } else if (tstate == TOUCH_SCROLL_H && (tnow - last_move_ms) <= FLING_STALE_MS) {
                            double v = vel_x;
                            if (v > FLING_MAX_VEL) v = FLING_MAX_VEL;
                            if (v < -FLING_MAX_VEL) v = -FLING_MAX_VEL;
                            if (v >= FLING_MIN_VEL || v <= -FLING_MIN_VEL) {
                                fling_axis = 2;
                                fling_vel = v;
                                fling_acc = (double)acc_x;
                                fling_last_ms = tnow;
                            }
                        }
                        tstate = TOUCH_IDLE;
                        pos_dirty = false;
                        acc_x = acc_y = 0;
                        vel_x = vel_y = 0.0;
                    }
                }
            }
        }

    }

    if (dpy) p_XCloseDisplay(dpy);
    if (fd_touch >= 0) close(fd_touch);
    return 0;
}
