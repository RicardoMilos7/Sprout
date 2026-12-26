#include "world2d.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d: %s\n", __LINE__, #x); return 1; } } while (0)
_Static_assert(sizeof(sp2_handle) == 16, "body identity ABI");
_Static_assert(sizeof(sp2_body_state) == 40, "body state ABI");
_Static_assert(sizeof(sp2_contact) == 64, "contact ABI");

static sp2_body_desc box(float x, float y, float hx, float hy, uint32_t motion) {
    sp2_body_desc d = {0};
    d.x = x; d.y = y; d.half_x = hx; d.half_y = hy;
    d.motion = motion; d.shape = SP2_BOX; d.density = 1; d.friction = 0.3f;
    d.gravity_scale = 1; d.allow_sleep = 1;
    return d;
}

int main(void) {
    sp2_world *a = NULL, *b = NULL;
    sp2_config cfg = {16, 8, 256, 0, -9.81f};
    CHECK(sp2_create(NULL, &a) == SP2_ARGUMENT && a == NULL);
    CHECK(sp2_create(&cfg, &a) == SP2_OK && a != NULL);
    CHECK(sp2_create(&cfg, &b) == SP2_OK && b != NULL);
    sp2_handle floor, drop, foreign, replacement;
    const sp2_body_desc ground = box(0, -0.5f, 4, 0.5f, SP2_STATIC);
    sp2_body_desc falling = box(0, 3, 0.5f, 0.5f, SP2_DYNAMIC);
    CHECK(sp2_spawn(a, &ground, &floor) == SP2_OK);
    CHECK(sp2_spawn(a, &falling, &drop) == SP2_OK);
    CHECK(sp2_spawn(b, &falling, &foreign) == SP2_OK);
    CHECK(sp2_remove(a, &foreign) == SP2_STALE);
    falling.x = NAN;
    sp2_handle untouched = drop;
    CHECK(sp2_spawn(a, &falling, &untouched) == SP2_ARGUMENT);
    CHECK(memcmp(&drop, &untouched, sizeof(drop)) == 0);

    sp2_step_report report = {0};
    CHECK(sp2_step(a, 0, &report) == SP2_ARGUMENT && report.tick == 0);
    int hit = 0;
    for (unsigned i = 0; i < 20; ++i) {
        CHECK(sp2_step(a, 16, &report) == SP2_OK);
        CHECK(!report.overflow && !report.update_errors);
        sp2_contact contacts[256];
        uint32_t n = 0;
        CHECK(sp2_contacts(a, 0, contacts, 256, &n) == SP2_OK && n == report.contacts);
        for (unsigned j = 0; j < n; ++j) {
            if (contacts[j].phase == SP2_BEGIN && !contacts[j].sensor) hit = 1;
        }
    }
    CHECK(hit);
    sp2_body_state state = {0};
    CHECK(sp2_states(a, &drop, &state, 1) == SP2_OK);
    CHECK(state.y > 0.44f && state.y < 0.56f && fabsf(state.z) < 0.0001f && fabsf(state.vz) < 0.0001f);
    CHECK(!state.active);
    sp2_body_state unchanged[2];
    memset(unchanged, 0x7d, sizeof(unchanged));
    unsigned char before[sizeof(unchanged)];
    memcpy(before, unchanged, sizeof(before));
    sp2_handle batch[] = {floor, foreign};
    CHECK(sp2_states(a, batch, unchanged, 2) == SP2_STALE);
    CHECK(memcmp(before, unchanged, sizeof(before)) == 0);

    CHECK(sp2_remove(a, &drop) == SP2_OK);
    CHECK(sp2_remove(a, &drop) == SP2_STALE);
    falling.x = 0;
    CHECK(sp2_spawn(a, &falling, &replacement) == SP2_OK);
    CHECK(sp2_states(a, &drop, &state, 1) == SP2_STALE);
    CHECK(sp2_states(a, &replacement, &state, 1) == SP2_OK);
    sp2_destroy(a);
    // Global Jolt types remain valid until the last world is destroyed.
    CHECK(sp2_step(b, 1, &report) == SP2_OK);
    sp2_destroy(b);
    return 0;
}
