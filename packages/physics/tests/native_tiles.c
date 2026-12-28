#include "world2d.h"
#include "world3d.h"
#include <math.h>
#include <stdio.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "line %d: %s\n", __LINE__, #x); return 1; } } while (0)

static sp2_body_desc body(float x, float y, float hx, float hy, uint32_t shape, uint32_t motion) {
    sp2_body_desc d = {0};
    d.x = x; d.y = y; d.half_x = hx; d.half_y = hy; d.motion = motion; d.shape = shape;
    d.density = 1; d.friction = 0.3f; d.gravity_scale = 1; d.allow_sleep = 1;
    return d;
}
static int step(sp2_world *w, unsigned n) {
    sp2_step_report r;
    while (n--) if (sp2_step(w, 1, &r) != SP2_OK || r.overflow || r.update_errors) return 0;
    return 1;
}
static float height(sp2_world *w, sp2_handle *h) {
    sp2_body_state s = {0};
    return sp2_states(w, h, &s, 1) == SP2_OK ? s.y : NAN;
}

/* A solid floor of two tiles with its top at 0, a slope, and a one-way shelf at 2. */
static const float points[] = {
    -8, -1, 0, -1, 0, 0, -8, 0,
    0, -1, 8, -1, 8, 0, 0, 0,
    8, -1, 12, -1, 12, 3,
    -4, 1.5f, 4, 1.5f, 4, 2, -4, 2,
};
static const sp2_tile tiles[] = {{0, 4, 0}, {4, 4, 0}, {8, 3, 0}, {11, 4, 1}};

static int walkers(void) {
    sp2_world *w = NULL;
    const sp2_config cfg = {16, 0, 256, 0, -10};
    CHECK(sp2_create(&cfg, &w) == SP2_OK);
    const sp2_body_desc ground = body(0, 0, 0, 0, SP2_TILES, SP2_STATIC);
    sp2_handle map, who;
    CHECK(sp2_spawn_tiles(w, &ground, tiles, 4, points, 15, &map) == SP2_OK);
    sp3_character_desc d = {0};
    d.feet.x = -3; d.feet.y = 0.05f; d.radius = 0.3f; d.half_cylinder = 0.3f; d.max_slope_radians = 0.8f;
    d.step_up = 0.3f; d.stick_down = 0.3f; d.mass = 70; d.max_strength = 100;
    CHECK(sp2_character_create(w, &d, &who) == SP2_OK);
    sp3_character_state s;
    const sp3_vec still = {0, 0, 0}, right = {4, 0, 0};
    for (int i = 0; i < 20; ++i) CHECK(sp2_character_move(w, &who, &still, 0, &s) == SP2_OK);
    CHECK(s.ground_state == SP3_ON_GROUND && fabsf(s.feet.y) < 0.05f);
    /* Over the seam between two tiles without losing speed or height. */
    for (int i = 0; i < 90; ++i) {
        CHECK(sp2_character_move(w, &who, &right, 0, &s) == SP2_OK);
        CHECK(fabsf(s.feet.y) < 0.05f && s.effective_velocity.x > 3.8f);
    }
    /* Up through the shelf from below, and it carries on the way down. */
    const sp3_vec left = {-2, 0, 0};
    float most = 0;
    CHECK(sp2_character_move(w, &who, &left, 7.5f, &s) == SP2_OK);
    for (int i = 0; i < 100; ++i) {
        CHECK(sp2_character_move(w, &who, i < 40 ? &left : &still, 0, &s) == SP2_OK);
        most = fmaxf(most, s.feet.y);
        CHECK(fabsf(s.effective_velocity.x) < 2.1f);
    }
    CHECK(most > 2.5f && s.ground_state == SP3_ON_GROUND && fabsf(s.feet.y - 2) < 0.05f);
    /* A jump whose top is inside the shelf falls back to the floor. */
    const sp3_vec below = {2, 0, 0};
    CHECK(sp2_character_teleport(w, &who, &below) == SP2_OK);
    for (int i = 0; i < 5; ++i) CHECK(sp2_character_move(w, &who, &still, 0, &s) == SP2_OK);
    CHECK(sp2_character_move(w, &who, &still, 6.0f, &s) == SP2_OK);
    most = 0;
    for (int i = 0; i < 100; ++i) {
        CHECK(sp2_character_move(w, &who, &still, 0, &s) == SP2_OK);
        most = fmaxf(most, s.feet.y);
    }
    CHECK(most > 1.5f && most < 1.95f && fabsf(s.feet.y) < 0.05f);
    /* Up the slope at the end of the floor. */
    for (int i = 0; i < 150; ++i) CHECK(sp2_character_move(w, &who, &right, 0, &s) == SP2_OK);
    CHECK(s.feet.x > 10 && s.feet.y > 1);
    sp2_destroy(w);
    return 0;
}

int main(void) {
    sp2_world *w = NULL;
    const sp2_config cfg = {16, 0, 256, 0, -10};
    CHECK(sp2_create(&cfg, &w) == SP2_OK);
    const sp2_body_desc ground = body(0, 0, 0, 0, SP2_TILES, SP2_STATIC);
    sp2_handle map = {0}, box, ball, slider, other;
    /* Everything is refused before anything changes. */
    const sp2_tile outside[] = {{12, 4, 0}}, line[] = {{0, 2, 0}}, flag[] = {{0, 4, 2}};
    const float flat[] = {0, 0, 1, 0, 2, 0};
    const sp2_tile no_area[] = {{0, 3, 0}};
    CHECK(sp2_spawn_tiles(w, &ground, tiles, 0, points, 15, &map) == SP2_ARGUMENT);
    CHECK(sp2_spawn_tiles(w, &ground, outside, 1, points, 15, &map) == SP2_ARGUMENT);
    CHECK(sp2_spawn_tiles(w, &ground, line, 1, points, 15, &map) == SP2_ARGUMENT);
    CHECK(sp2_spawn_tiles(w, &ground, flag, 1, points, 15, &map) == SP2_ARGUMENT);
    CHECK(sp2_spawn_tiles(w, &ground, no_area, 1, flat, 3, &map) == SP2_ARGUMENT);
    const sp2_body_desc moving = body(0, 0, 0, 0, SP2_TILES, SP2_DYNAMIC);
    CHECK(sp2_spawn_tiles(w, &moving, tiles, 4, points, 15, &map) == SP2_ARGUMENT && map.world == 0);
    CHECK(sp2_spawn(w, &ground, &map) == SP2_ARGUMENT);
    CHECK(sp2_spawn_tiles(w, &ground, tiles, 4, points, 15, &map) == SP2_OK);

    sp2_body_desc d = body(-2, 4, 0.5f, 0.5f, SP2_BOX, SP2_DYNAMIC);
    CHECK(sp2_spawn(w, &d, &box) == SP2_OK);
    d = body(2, 0.5f, 0.3f, 0.3f, SP2_CIRCLE, SP2_DYNAMIC);
    CHECK(sp2_spawn(w, &d, &ball) == SP2_OK);
    CHECK(sp2_set_tiles(w, &box, tiles, 4, points, 15) == SP2_ARGUMENT);
    /* Up through the shelf, down onto it. */
    CHECK(sp2_velocity(w, &ball, 0, 9, 0) == SP2_OK);
    float most = 0;
    for (int i = 0; i < 200; ++i) { CHECK(step(w, 1)); most = fmaxf(most, height(w, &ball)); }
    CHECK(most > 4 && fabsf(height(w, &ball) - 2.3f) < 0.03f && fabsf(height(w, &box) - 2.5f) < 0.03f);
    /* A throw that ends inside the shelf comes back down. */
    sp2_body_state s;
    CHECK(sp2_teleport(w, &ball, 2, 0.31f, 0, 1) == SP2_OK && sp2_velocity(w, &ball, 0, 5.8f, 0) == SP2_OK);
    most = 0;
    for (int i = 0; i < 200; ++i) { CHECK(step(w, 1)); most = fmaxf(most, height(w, &ball)); }
    CHECK(most > 1.7f && most < 2.2f && fabsf(height(w, &ball) - 0.3f) < 0.03f);
    /* A fast fall does not go through the shelf. */
    CHECK(sp2_teleport(w, &ball, 2, 6, 0, 1) == SP2_OK && sp2_velocity(w, &ball, 0, -12, 0) == SP2_OK && step(w, 60));
    CHECK(fabsf(height(w, &ball) - 2.3f) < 0.03f);
    /* A box slides over the seam without a bump; damping takes 5% a second. */
    d = body(-6, 0.51f, 0.5f, 0.5f, SP2_BOX, SP2_DYNAMIC);
    d.friction = 0;
    CHECK(sp2_spawn(w, &d, &slider) == SP2_OK && sp2_velocity(w, &slider, 5, 0, 0) == SP2_OK);
    for (int i = 0; i < 120; ++i) {
        CHECK(step(w, 1) && sp2_states(w, &slider, &s, 1) == SP2_OK);
        CHECK(fabsf(s.y - 0.5f) < 0.03f && fabsf(s.angle) < 0.02f && s.vx > 4.5f);
    }
    /* What sleeps on tiles that go away falls, also when the whole body goes. */
    CHECK(step(w, 200) && sp2_states(w, &box, &s, 1) == SP2_OK && !s.active);
    CHECK(sp2_set_tiles(w, &map, tiles, 3, points, 15) == SP2_OK && step(w, 200));
    CHECK(fabsf(height(w, &box) - 0.5f) < 0.03f && sp2_states(w, &box, &s, 1) == SP2_OK && !s.active);
    CHECK(sp2_remove(w, &map) == SP2_OK && step(w, 30) && height(w, &box) < -0.5f);
    CHECK(sp2_set_tiles(w, &map, tiles, 3, points, 15) == SP2_STALE);
    /* One tile alone, turned a quarter, and a ray that finds it. */
    sp2_body_desc turned = body(100, 0, 0, 0, SP2_TILES, SP2_STATIC);
    turned.angle = 1.5707963f;
    CHECK(sp2_spawn_tiles(w, &turned, tiles + 1, 1, points, 15, &other) == SP2_OK);
    sp2_hit hit; uint32_t found = 0;
    CHECK(sp2_cast(w, 95, 4, 10, 0, 0, 0, &hit, &found) == SP2_OK && found);
    CHECK(hit.body.slot == other.slot && fabsf(hit.x - 100) < 0.01f && fabsf(hit.nx + 1) < 0.01f);
    uint32_t lines = 0;
    CHECK(sp2_debug_lines(w, NULL, 0, &lines) == SP2_LIMIT && lines == 4 + 4 + 24);
    sp2_destroy(w);
    return walkers();
}
