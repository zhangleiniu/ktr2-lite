/*
 * libktr2_es_idle.so: ES-DE draws 60 frames per second even when nothing moves. Preloaded into it by
 * ktr2-lite-client, this halves the rate when no button was pressed for 8 seconds. Videos and scrolling
 * texts stay smooth enough. It removes itself from LD_PRELOAD, so games do not get it.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#define IDLE_AFTER_MS 8000
#ifndef IDLE_FRAME_MS
#define IDLE_FRAME_MS 33
#endif
#define STICK_NOISE 8000

static int enabled;
static int64_t last_input;

static int64_t now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000LL + t.tv_nsec / 1000000;
}

__attribute__((constructor)) static void start(void) {
    char exe[256];
    ssize_t n = readlink("/proc/self/exe", exe, sizeof(exe) - 1);
    exe[n > 0 ? n : 0] = '\0';
    const char *name = strrchr(exe, '/');
    enabled = name && strcmp(name, "/es-de") == 0;
    last_input = now_ms();

    /* ktr2-lite-client puts this library last in the list. */
    const char *list = getenv("LD_PRELOAD");
    const char *own = list ? strstr(list, "/usr/lib/aarch64-linux-gnu/libktr2_es_idle.so") : NULL;
    if (!enabled || !own)
        return;
    char *rest = strndup(list, own > list ? (size_t)(own - list - 1) : 0);
    if (rest)
        setenv("LD_PRELOAD", rest, 1);
    free(rest);
}

/* SDL_Event: the type at 0; for stick movements a signed 16-bit value at 16. */
static int is_input(const void *event) {
    uint32_t type;
    int16_t value;
    memcpy(&type, event, sizeof(type));
    memcpy(&value, (const char *)event + 16, sizeof(value));
    if (type == 0x600 || type == 0x650) /* SDL_JOYAXISMOTION, SDL_CONTROLLERAXISMOTION */
        return value > STICK_NOISE || value < -STICK_NOISE;
    return type >= 0x300 && type < 0x800; /* keys, mouse, joystick, controller, touch */
}

int SDL_PollEvent(void *event) {
    static int (*real)(void *);
    if (!real)
        real = (int (*)(void *))dlsym(RTLD_NEXT, "SDL_PollEvent");
    int found = real(event);
    if (enabled && found && event && is_input(event))
        last_input = now_ms();
    return found;
}

void SDL_GL_SwapWindow(void *window) {
    static void (*real)(void *);
    if (!real)
        real = (void (*)(void *))dlsym(RTLD_NEXT, "SDL_GL_SwapWindow");
    real(window);
    if (!enabled)
        return;
    /* By the clock: with three buffers a swap does not wait for the screen after a pause. */
    static int64_t last_frame;
    int64_t wait = last_frame + IDLE_FRAME_MS - now_ms();
    if (wait > 0 && now_ms() - last_input > IDLE_AFTER_MS)
        nanosleep(&(struct timespec){.tv_nsec = wait * 1000000}, NULL);
    last_frame = now_ms();
}
