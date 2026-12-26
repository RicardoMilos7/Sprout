#ifndef SPROUT_WORLD3D_H
#define SPROUT_WORLD3D_H
#include "world2d.h"
#ifdef __cplusplus
extern "C" {
#endif

typedef struct sp3_world sp3_world;
typedef struct sp3_vec { float x, y, z; } sp3_vec;
typedef struct sp3_quat { float x, y, z, w; } sp3_quat;
typedef struct sp3_config {
    uint32_t bodies, joints, events;
    sp3_vec gravity;
} sp3_config;
enum sp3_shape { SP3_BOX = 0, SP3_SPHERE = 1, SP3_CAPSULE = 2 };
enum sp3_joint_kind { SP3_DISTANCE = 0, SP3_FIXED = 1, SP3_HINGE = 2 };
/* Shapes: half_extents for boxes; x=radius for spheres; x=radius and
   y=half-cylinder length for Y-axis capsules. Orientation is a unit quat. */
typedef struct sp3_body_desc {
    sp3_vec position, half_extents, linear_velocity, angular_velocity;
    sp3_quat rotation;
    float mass, friction, restitution, gravity_scale;
    uint32_t shape, motion, sensor, ccd, allow_sleep, lock_rotation;
} sp3_body_desc;
typedef struct sp3_body_state {
    sp3_vec position, linear_velocity, angular_velocity;
    sp3_quat rotation;
    uint32_t active, sensor;
} sp3_body_state;
typedef struct sp3_contact {
    sp2_handle a, b;
    uint64_t tick;
    sp3_vec point, normal;
    uint32_t phase, sensor;
} sp3_contact;
typedef struct sp3_joint_desc {
    sp2_handle a, b;
    sp3_vec anchor_a, anchor_b, axis;
    float min_limit, max_limit;
    uint32_t kind;
} sp3_joint_desc;
typedef struct sp3_hit {
    sp2_handle body;
    float fraction;
    sp3_vec point, normal;
    uint32_t sensor;
} sp3_hit;

/* The same ownership, serialization, parallel protocol and bounded output
   obligations described in world2d.h apply. All memory loans are synchronous.
   Body/joint identities are scoped to one world, even across 2D and 3D. */
int32_t sp3_create(const sp3_config *config, sp3_world **out);
void sp3_destroy(sp3_world *world);
int32_t sp3_spawn(sp3_world *world, const sp3_body_desc *desc, sp2_handle *out);
int32_t sp3_remove(sp3_world *world, const sp2_handle *body);
int32_t sp3_states(sp3_world *world, const sp2_handle *bodies, sp3_body_state *out, uint32_t count);
int32_t sp3_velocity(sp3_world *world, const sp2_handle *body, const sp3_vec *linear, const sp3_vec *angular);
int32_t sp3_impulse(sp3_world *world, const sp2_handle *body, const sp3_vec *impulse, const sp3_vec *world_point);
int32_t sp3_teleport(sp3_world *world, const sp2_handle *body, const sp3_vec *position, const sp3_quat *rotation, uint32_t reset_velocity);
int32_t sp3_awake(sp3_world *world, const sp2_handle *body, uint32_t awake);
int32_t sp3_step(sp3_world *world, uint32_t ticks, sp2_step_report *out);
int32_t sp3_parallel_begin(sp3_world *world, uint32_t ticks, uint32_t workers, uint32_t trace_workers);
int32_t sp3_parallel_worker(sp3_world *world, uint32_t role);
int32_t sp3_parallel_end(sp3_world *world, sp2_step_report *out, uint32_t *worker_jobs);
int32_t sp3_allocation_stats(sp3_world *world, sp2_alloc_stats *out);
int32_t sp3_contacts(sp3_world *world, uint32_t offset, sp3_contact *out, uint32_t capacity, uint32_t *written);
int32_t sp3_joint_create(sp3_world *world, const sp3_joint_desc *desc, sp2_handle *out);
int32_t sp3_joint_remove(sp3_world *world, const sp2_handle *joint);
/* radius=0 is a ray, positive radius casts a sphere. Optional excluded body
   must be a live handle. No hit writes found=0 without modifying hit. */
int32_t sp3_cast(sp3_world *world, const sp3_vec *origin, const sp3_vec *delta,
                 float radius, uint32_t include_sensors, const sp2_handle *exclude, sp3_hit *out, uint32_t *found);
#ifdef __cplusplus
}
#endif
#endif
