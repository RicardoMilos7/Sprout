// For macOS, inserted into the reload soak and its control with
// DYLD_INSERT_LIBRARIES. Every library that Carrot builds registers one atexit
// hook when it is loaded, to write out what it printed. The C library runs that
// hook when the image is unloaded but never uses its slot again, and the blocks
// of slots, one for 32 loads, stay between the blocks that a game frees. The
// games of the soak print nothing, so here their hooks are left out: what still
// grows is Sprout's.
#include <dlfcn.h>
#include <stdlib.h>
#include <string.h>

static int hook(void (*call)(void)) {
    Dl_info from;
    if (dladdr((const void *)call, &from) && from.dli_fname && strstr(from.dli_fname, "/images/")) return 0;
    return atexit(call);
}

__attribute__((used, section("__DATA,__interpose"))) static const struct {
    const void *with;
    const void *what;
} swapped = {(const void *)hook, (const void *)atexit};
