// The smallest program that loads, runs and unloads the same images as the host,
// in the same order: a swap tries the new image, lets it go, and loads it again
// once the old one is gone. dyld keeps a little for every load, not every path.
// What its memory does over a thousand swaps is the system loader's doing, not
// Sprout's: soak.py holds the Carrot host to the growth beyond this on macOS.
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#ifdef __APPLE__
#include <mach-o/dyld.h>
#endif

static int mapped(const char *path) {
#ifdef __APPLE__
    for (uint32_t i = 0; i < _dyld_image_count(); i++) {
        const char *name = _dyld_get_image_name(i);
        if (name && strcmp(name, path) == 0) return 1;
    }
#else
    (void)path;
#endif
    return 0;
}

static void *load(const char *path) {
    void *image = dlopen(path, RTLD_NOW | RTLD_LOCAL);
    if (!image) return NULL;
    const char *names[] = {"sprout_abi_version", "sprout_field_count", "sprout_name_byte",
                           "sprout_read", "sprout_write", "sprout_tick"};
    for (int i = 0; i < 6; i++)
        if (!dlsym(image, names[i])) return NULL;
    return image;
}

int main(int argc, char **argv) {
    static char line[4096];
    void *active = argc == 2 ? load(argv[1]) : NULL;
    if (!active) {
        fprintf(stderr, "load failed: %s\n", argc == 2 ? dlerror() : "usage: control LIBRARY");
        return 1;
    }
    puts("READY");
    fflush(stdout);
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\n")] = 0;
        if (!strcmp(line, "!quit")) break;
        if (!strncmp(line, "!dyld ", 6)) {
            puts(mapped(line + 6) ? "MAPPED" : "UNMAPPED");
        } else if (!strcmp(line, "!tick")) {
            int32_t (*tick)(void) = (int32_t (*)(void))dlsym(active, "sprout_tick");
            printf("TICK %d\n", tick());
        } else {
            void *probe = load(line);
            void *next = probe && !dlclose(probe) && !dlclose(active) ? load(line) : NULL;
            if (!next) {
                fprintf(stderr, "swap failed: %s\n", dlerror());
                return 2;
            }
            active = next;
            puts("SWAPPED");
        }
        fflush(stdout);
    }
    puts("BYE");
    return 0;
}
