// Loads and unloads the same two games as the reload soak and does nothing else.
// Usage: reload_control LIBRARY_A LIBRARY_B CYCLES. Like the soak it prints the
// count after every tenth of the cycles and waits for a line. macOS keeps a
// little of every image it ever loaded: what this program grows by is the
// system's doing, and the soak holds Sprout to the growth beyond it.
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>

static void *load(const char *path) {
    void *image = dlopen(path, RTLD_NOW | RTLD_LOCAL);
    if (!image || !dlsym(image, "sprout_stage_open")) {
        fprintf(stderr, "load failed: %s\n", dlerror());
        exit(1);
    }
    return image;
}

int main(int argc, char **argv) {
    if (argc != 4) return 2;
    int cycles = atoi(argv[3]);
    void *active = load(argv[1]);
    for (int cycle = 1; cycle <= cycles; cycle++) {
        void *next = load(argv[1 + cycle % 2]);
        if (dlclose(active)) return 3;
        active = next;
        if (cycle % (cycles / 10) == 0) {
            printf("%d\n", cycle);
            fflush(stdout);
            while (getchar() != '\n' && !feof(stdin)) {}
        }
    }
    return 0;
}
