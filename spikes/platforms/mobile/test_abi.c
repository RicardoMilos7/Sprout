/* Compile against a native libsprout_mobile.a and run. This exercises the
   actual Carrot ABI, not a second implementation of its functions. */
#include "sprout_mobile.h"
#include <assert.h>
#include <stdlib.h>
#include <string.h>

static unsigned from_le16(const unsigned char *p) {
    return p[0] | ((unsigned)p[1] << 8);
}

int main(void) {
    assert(sprout_mobile_abi() == 1);
    const size_t n = sprout_mobile_click(NULL, 0);
    assert(n == 1964);
    unsigned char *wave = malloc(n + 2);
    assert(wave != NULL);
    memset(wave, 0x5a, n + 2);
    assert(sprout_mobile_click(wave + 1, n - 1) == n);
    for (size_t i = 0; i < n + 2; ++i) assert(wave[i] == 0x5a);
    assert(sprout_mobile_click(wave + 1, n) == n);
    assert(wave[0] == 0x5a && wave[n + 1] == 0x5a);
    unsigned char *w = wave + 1;
    assert(!memcmp(w, "RIFF", 4) && !memcmp(w + 8, "WAVE", 4) && !memcmp(w + 36, "data", 4));
    assert(from_le16(w + 20) == 1 && from_le16(w + 22) == 1 && from_le16(w + 24) == 16000);
    assert(from_le16(w + 34) == 16);
    int peak = 0;
    for (size_t i = 44; i < n; i += 2) {
        int sample = (int)from_le16(w + i);
        if (sample >= 32768) sample -= 65536;
        if (sample < 0) sample = -sample;
        if (sample > peak) peak = sample;
    }
    assert(peak > 1000 && peak <= 8192);
    free(wave);
    uintptr_t out = 123;
    assert(sprout_mobile_open(2, 0, 256, 256, &out) == -1 && !out);
    assert(sprout_mobile_open(2, 0, 256, 256, NULL) == -1);
    assert(sprout_mobile_draw(0, 1) == -1);
    sprout_mobile_close(0);
    return 0;
}
