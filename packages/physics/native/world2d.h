#ifndef SPROUT_WORLD2D_H
#define SPROUT_WORLD2D_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

typedef struct sp2_world sp2_world;
typedef struct sp2_handle {
    uint64_t world;
    uint32_t slot, generation;
} sp2_handle;

enum sp2_status { SP2_OK = 0, SP2_ARGUMENT = 1, SP2_STALE = 2,
    SP2_LIMIT = 3, SP2_NATIVE = 4 };
enum sp2_shape { SP2_BOX = 0, SP2_CIRCLE = 1, SP2_CAPSULE = 2, SP2_TILES = 3 };
enum sp2_motion { SP2_STATIC = 0, SP2_DYNAMIC = 1, SP2_KINEMATIC = 2 };
enum sp2_contact_phase { SP2_BEGIN = 0, SP2_STAY = 1, SP2_END = 2 };
enum sp2_joint_kind { SP2_DISTANCE = 0, SP2_HINGE = 1 };

typedef struct sp2_config {
    uint32_t bodies, joints, events;
    float gravity_x, gravity_y;
} sp2_config;

/* Explicit solver budgets, shared by both dimensions. scratch_initial_bytes
   is an initial reserve (the adaptive arena may grow), not a hard cap. */
typedef struct sp2_limits {
    uint32_t max_body_pairs, max_contact_constraints, scratch_initial_bytes;
} sp2_limits;
typedef struct sp2_resources {
    uint32_t max_body_pairs, max_contact_constraints;
    uint64_t scratch_reserved_bytes, contact_buffer_bytes;
} sp2_resources;
typedef struct sp2_body_desc {
    float x, y, angle, half_x, half_y, density, friction, restitution;
    float gravity_scale;
    uint32_t shape, motion, sensor, ccd, allow_sleep, lock_rotation;
} sp2_body_desc;
typedef struct sp2_body_state {
    float x, y, angle, vx, vy, spin;
    /* Diagnostic off-plane position/velocity prove the Jolt constraint. */
    float z, vz;
    uint32_t active, sensor;
} sp2_body_state;
typedef struct sp2_contact {
    sp2_handle a, b;
    uint64_t tick;
    float x, y, nx, ny;
    uint32_t phase, sensor;
} sp2_contact;
typedef struct sp2_step_report {
    uint32_t ticks, contacts, overflow, update_errors;
    uint64_t tick;
} sp2_step_report;

/* Process-wide successful Jolt allocation/reallocation call counters.
   Sample only with one active world to attribute deltas to a frame. */
typedef struct sp2_alloc_stats {
    uint64_t requests, bytes;
} sp2_alloc_stats;

typedef struct sp2_joint_desc {
    sp2_handle a, b;
    float anchor_ax, anchor_ay, anchor_bx, anchor_by, min_limit, max_limit;
    uint32_t kind;
} sp2_joint_desc;

typedef struct sp2_hit {
    sp2_handle body;
    float fraction, x, y, nx, ny;
    uint32_t sensor;
} sp2_hit;

typedef struct sp2_line {
    sp2_handle body;
    float x1, y1, x2, y2;
} sp2_line;

/* World pointer and output records are owned by caller; no pointer is retained.
   Operations on one world must be serialized. A world is uniquely destroyed.
   Each output pointer must be aligned, writable and non-overlapping with input.
   The safe Carrot API enforces these obligations and never exposes the pointer. */
int32_t sp2_create(const sp2_config *config, sp2_world **out);
int32_t sp2_create_tuned(const sp2_config *config, const sp2_limits *limits, sp2_world **out);
void sp2_destroy(sp2_world *world);
int32_t sp2_spawn(sp2_world *world, const sp2_body_desc *desc, sp2_handle *out);
/* Primitive batch: validate every descriptor and slot capacity before add;
   output handles remain untouched on invalid/capacity rejection, and keep
   original input order even though Jolt reorders its broadphase IDs. */
int32_t sp2_spawn_batch(sp2_world *world,const sp2_body_desc *descs,uint32_t count,sp2_handle *out);
/* One convex part of a tile map: `count` corners (3..32, either winding) from
   the x,y pairs in `points`, starting at pair `first`, relative to the body.
   A one-way tile only holds up what comes from above, along the body's +Y. */
typedef struct sp2_tile { uint32_t first, count, one_way; } sp2_tile;
/* A static body (desc: SP2_TILES, SP2_STATIC; half extents are ignored) of
   1..1048576 tiles. sp2_set_tiles swaps them under the same handle and wakes
   what lies on them. Both reject the whole call before changing the world. */
int32_t sp2_spawn_tiles(sp2_world *world, const sp2_body_desc *desc, const sp2_tile *tiles, uint32_t tile_count,
                        const float *points, uint32_t point_count, sp2_handle *out);
int32_t sp2_set_tiles(sp2_world *world, const sp2_handle *body, const sp2_tile *tiles, uint32_t tile_count,
                      const float *points, uint32_t point_count);
int32_t sp2_remove(sp2_world *world, const sp2_handle *body);
int32_t sp2_states(sp2_world *world, const sp2_handle *bodies, sp2_body_state *out, uint32_t count);
int32_t sp2_velocity(sp2_world *world, const sp2_handle *body, float vx, float vy, float spin);
int32_t sp2_impulse(sp2_world *world, const sp2_handle *body, float x, float y);
int32_t sp2_teleport(sp2_world *world, const sp2_handle *body, float x, float y, float angle, uint32_t reset_velocity);
int32_t sp2_awake(sp2_world *world, const sp2_handle *body, uint32_t awake);
/* Authored 32-bit groups and masks. Mutual acceptance affects native solver
   contacts and casts; all changes precede the next simulation step. */
int32_t sp2_touching(sp2_world *w,const sp2_handle *a,const sp2_handle *b,float tolerance,uint32_t *out);
int32_t sp2_set_filter(sp2_world *world,const sp2_handle *body,uint32_t layers,uint32_t mask);
int32_t sp2_set_trigger(sp2_world *world,const sp2_handle *body,uint32_t trigger);
int32_t sp2_set_gravity(sp2_world *world,float x,float y);
int32_t sp2_step_seconds(sp2_world *world,float seconds,sp2_step_report *out);
int32_t sp2_cast_filtered(sp2_world *world,float x,float y,float dx,float dy,float radius,uint32_t include_sensors,
                         uint32_t layers,uint32_t mask,const sp2_handle *exclude,sp2_hit *out,uint32_t *found);
int32_t sp2_cast_convex(sp2_world *world,float x,float y,float dx,float dy,uint32_t kind,
                       float a,float b,float angle,uint32_t include_sensors,uint32_t layers,uint32_t mask,
                       const sp2_handle *exclude,sp2_hit *out,uint32_t *found);
int32_t sp2_step(sp2_world *world, uint32_t ticks, sp2_step_report *out);
/* Parallel protocol: exclusive owner calls begin, exactly one concurrent
   worker per role [0,workers), joins all workers, then end. No other world
   access until end. Role 0 coordinates Update; others pump dependency jobs. */
int32_t sp2_parallel_begin(sp2_world *world, uint32_t ticks, uint32_t workers, uint32_t trace_workers);
int32_t sp2_parallel_worker(sp2_world *world, uint32_t role);
int32_t sp2_parallel_end(sp2_world *world, sp2_step_report *out, uint32_t *worker_jobs);
int32_t sp2_allocation_stats(sp2_world *world, sp2_alloc_stats *out);
int32_t sp2_resource_stats(sp2_world *world, sp2_resources *out);
int32_t sp2_contacts(sp2_world *world, uint32_t offset, sp2_contact *out,
                     uint32_t capacity, uint32_t *written);
int32_t sp2_joint_create(sp2_world *world, const sp2_joint_desc *desc, sp2_handle *out);
int32_t sp2_joint_remove(sp2_world *world, const sp2_handle *joint);
/* radius=0 is a ray, positive radius casts a circle. No hit writes a zero
   found flag, leaving out unchanged. Sensors optionally participate. */
int32_t sp2_cast(sp2_world *world, float x, float y, float dx, float dy,
                 float radius, uint32_t include_sensors, sp2_hit *out, uint32_t *found);
/* Copies visible collider outlines, except those of tiles; if capacity insufficient reports
   needed count and does not write a partial set. */
int32_t sp2_debug_lines(sp2_world *world, sp2_line *out, uint32_t capacity, uint32_t *needed);
#ifdef __cplusplus
}
#endif
#endif
