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
/* Single-sided indexed static mesh, CCW triangle winding. Native Jolt
   copies validated buffers into a bounded accelerated MeshShape. */
typedef struct sp3_mesh_desc {
    sp3_vec position;
    sp3_quat rotation;
    float friction,restitution;
    uint32_t sensor;
} sp3_mesh_desc;
typedef struct sp3_triangle { uint32_t a,b,c; } sp3_triangle;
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
typedef struct sp3_debug_triangle { sp2_handle body;sp3_vec a,b,c; } sp3_debug_triangle;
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
int32_t sp3_create_tuned(const sp3_config *config, const sp2_limits *limits, sp3_world **out);
void sp3_destroy(sp3_world *world);
int32_t sp3_spawn(sp3_world *world, const sp3_body_desc *desc, sp2_handle *out);
int32_t sp3_spawn_batch(sp3_world *world,const sp3_body_desc *descs,uint32_t count,sp2_handle *out);
int32_t sp3_spawn_hull(sp3_world *world,const sp3_body_desc *desc,const sp3_vec *points,uint32_t count,sp2_handle *out);
int32_t sp3_spawn_mesh(sp3_world *world, const sp3_mesh_desc *desc,
                       const sp3_vec *vertices,uint32_t vertex_count,
                       const sp3_triangle *triangles,uint32_t triangle_count,sp2_handle *out);
int32_t sp3_remove(sp3_world *world, const sp2_handle *body);
int32_t sp3_states(sp3_world *world, const sp2_handle *bodies, sp3_body_state *out, uint32_t count);
int32_t sp3_velocity(sp3_world *world, const sp2_handle *body, const sp3_vec *linear, const sp3_vec *angular);
int32_t sp3_impulse(sp3_world *world, const sp2_handle *body, const sp3_vec *impulse, const sp3_vec *world_point);
int32_t sp3_teleport(sp3_world *world, const sp2_handle *body, const sp3_vec *position, const sp3_quat *rotation, uint32_t reset_velocity);
int32_t sp3_awake(sp3_world *world, const sp2_handle *body, uint32_t awake);
/* Authored 32-bit groups and masks. Mutual acceptance affects native solver
   contacts and casts; all changes precede the next simulation step. */
int32_t sp3_touching(sp3_world *w,const sp2_handle *a,const sp2_handle *b,float tolerance,uint32_t *out);
int32_t sp3_set_filter(sp3_world *world,const sp2_handle *body,uint32_t layers,uint32_t mask);
int32_t sp3_set_trigger(sp3_world *world,const sp2_handle *body,uint32_t trigger);
int32_t sp3_set_gravity(sp3_world *world,const sp3_vec *gravity);
int32_t sp3_step_seconds(sp3_world *world,float seconds,sp2_step_report *out);
int32_t sp3_cast_filtered(sp3_world *world,const sp3_vec *origin,const sp3_vec *delta,float radius,uint32_t include_sensors,
                         uint32_t layers,uint32_t mask,const sp2_handle *exclude,sp3_hit *out,uint32_t *found);
int32_t sp3_cast_convex(sp3_world *world,const sp3_vec *origin,const sp3_vec *delta,uint32_t kind,
                       const sp3_vec *size,const sp3_quat *rotation,uint32_t include_sensors,uint32_t layers,uint32_t mask,
                       const sp2_handle *exclude,sp3_hit *out,uint32_t *found);
int32_t sp3_step(sp3_world *world, uint32_t ticks, sp2_step_report *out);
int32_t sp3_parallel_begin(sp3_world *world, uint32_t ticks, uint32_t workers, uint32_t trace_workers);
int32_t sp3_parallel_worker(sp3_world *world, uint32_t role);
int32_t sp3_parallel_end(sp3_world *world, sp2_step_report *out, uint32_t *worker_jobs);
int32_t sp3_allocation_stats(sp3_world *world, sp2_alloc_stats *out);
int32_t sp3_resource_stats(sp3_world *world, sp2_resources *out);
int32_t sp3_contacts(sp3_world *world, uint32_t offset, sp3_contact *out, uint32_t capacity, uint32_t *written);
int32_t sp3_joint_create(sp3_world *world, const sp3_joint_desc *desc, sp2_handle *out);
int32_t sp3_joint_remove(sp3_world *world, const sp2_handle *joint);
/* radius=0 is a ray, positive radius casts a sphere. Optional excluded body
   must be a live handle. No hit writes found=0 without modifying hit. */
int32_t sp3_cast(sp3_world *world, const sp3_vec *origin, const sp3_vec *delta,
                 float radius, uint32_t include_sensors, const sp2_handle *exclude, sp3_hit *out, uint32_t *found);
/* Debug collider tessellation for selected live bodies and a coarse
   world-space query AABB. Null/zero output counts required triangles; too
   little storage reports the required count and does not partially write. */
int32_t sp3_debug_triangles(sp3_world *world,const sp2_handle *bodies,uint32_t count,
    const sp3_vec *minimum,const sp3_vec *maximum,sp3_debug_triangle *out,uint32_t capacity,uint32_t *needed);
/* Virtual Jolt capsule character, feet-position origin and +Y up, distinct
   from rigid body identities. Call move once per fixed tick before step.
   Horizontal desired velocity controls X/Z; nonnegative jump speed is used
   only from walkable ground. The report flags Jolt contact-limit overflow. */
typedef struct sp3_character_desc {
    sp3_vec feet;
    float radius, half_cylinder, max_slope_radians, step_up, stick_down;
    float mass, max_strength;
} sp3_character_desc;
typedef struct sp3_character_state {
    sp2_handle ground_body; /* zero world means no current live rigid body */
    sp3_vec feet, velocity, effective_velocity, ground_normal;
    uint32_t ground_state, overflow;
} sp3_character_state;
enum sp3_ground_state { SP3_ON_GROUND=0, SP3_STEEP=1, SP3_UNSUPPORTED=2, SP3_IN_AIR=3 };
/* 2D and 3D controllers share copied C vector/shape layouts; the 2D bridge
   rejects off-plane inputs. Body and controller handles remain world checked. */
int32_t sp2_character_create(sp2_world *w,const sp3_character_desc *desc,sp2_handle *out);
int32_t sp2_character_remove(sp2_world *w,const sp2_handle *id);
int32_t sp2_character_state_read(sp2_world *w,const sp2_handle *id,sp3_character_state *out);
int32_t sp2_character_teleport(sp2_world *w,const sp2_handle *id,const sp3_vec *feet);
int32_t sp2_character_set_velocity(sp2_world *w,const sp2_handle *id,const sp3_vec *velocity);
int32_t sp2_character_set_filter(sp2_world *w,const sp2_handle *id,uint32_t layers,uint32_t mask);
int32_t sp2_character_move(sp2_world *w,const sp2_handle *id,const sp3_vec *wish,float jump,sp3_character_state *out);
int32_t sp2_character_move_seconds(sp2_world *w,const sp2_handle *id,const sp3_vec *wish,float jump,float dt,sp3_character_state *out);
int32_t sp3_character_create(sp3_world *w,const sp3_character_desc *desc,sp2_handle *out);
int32_t sp3_character_remove(sp3_world *w,const sp2_handle *id);
int32_t sp3_character_state_read(sp3_world *w,const sp2_handle *id,sp3_character_state *out);
int32_t sp3_character_teleport(sp3_world *w,const sp2_handle *id,const sp3_vec *feet);
int32_t sp3_character_set_velocity(sp3_world *w,const sp2_handle *id,const sp3_vec *velocity);
int32_t sp3_character_set_filter(sp3_world *w,const sp2_handle *id,uint32_t layers,uint32_t mask);
int32_t sp3_character_move(sp3_world *w,const sp2_handle *id,const sp3_vec *wish,float jump,sp3_character_state *out);
int32_t sp3_character_move_seconds(sp3_world *w,const sp2_handle *id,const sp3_vec *wish,float jump,float dt,sp3_character_state *out);
#ifdef __cplusplus
}
#endif
#endif
