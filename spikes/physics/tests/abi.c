#include "sprout_jolt.h"
#include <math.h>
#include <stdio.h>
#define CHECK(expr) do { if (!(expr)) { fprintf(stderr, "line %d: %s\n", __LINE__, #expr); return 1; } } while (0)

static int rejected(uint32_t count, uint32_t ticks, float y) {
    sprout_drop_sample out = {81.0f, 82.0f, 83};
    return sprout_jolt_drop(count, ticks, y, &out) == SPROUT_DROP_ARGUMENT &&
           out.lowest_y == 81.0f && out.highest_y == 82.0f && out.sleeping == 83;
}

int main(void) {
    sprout_drop_sample out;
    CHECK(sprout_jolt_drop(8, 30, 4.0f, NULL) == SPROUT_DROP_ARGUMENT);
    CHECK(rejected(0, 0, 1));
    CHECK(rejected(65, 0, 1));
    CHECK(rejected(UINT32_MAX, 0, 1));
    CHECK(rejected(1, UINT32_MAX, 1));
    CHECK(rejected(1, 0, NAN));
    CHECK(rejected(1, 0, INFINITY));
    CHECK(rejected(1, 0, -INFINITY));
    CHECK(rejected(1, 0, 0.99f));
    CHECK(rejected(1, 0, 32.01f));
    CHECK(sprout_jolt_drop(1, 0, 1.0f, &out) == SPROUT_DROP_OK);
    CHECK(out.lowest_y == 1 && out.highest_y == 1 && out.sleeping == 0);
    CHECK(sprout_jolt_drop(64, 600, 32.0f, &out) == SPROUT_DROP_OK);
    CHECK(out.lowest_y > 0.44f && out.highest_y < 0.56f && out.sleeping == 64);
    return 0;
}
