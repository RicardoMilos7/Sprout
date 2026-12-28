// Native unrestricted Jolt 3D world. Included once by world2d.cpp to share
// the process-wide Jolt registration, allocator telemetry and job adapter.
namespace sprout_jolt_detail {
struct Geometry3D {
    static void set(sp3_contact &e, JPH::RVec3 p, JPH::Vec3 n) {
        e.point = {float(p.GetX()), float(p.GetY()), float(p.GetZ())};
        e.normal = {n.GetX(), n.GetY(), n.GetZ()};
    }
    static auto order(const sp3_contact &e) {
        return std::make_tuple(float_key(e.point.x),float_key(e.point.y),float_key(e.point.z),
            float_key(e.normal.x),float_key(e.normal.y),float_key(e.normal.z));
    }
};
using Contacts3D = ContactQueue<sp3_contact, Geometry3D>;

bool valid_vec(sp3_vec v, float limit) {
    return bounded(v.x, limit) && bounded(v.y, limit) && bounded(v.z, limit);
}
bool valid_quat(sp3_quat q) {
    if (!bounded(q.x, 1.001f) || !bounded(q.y, 1.001f) || !bounded(q.z, 1.001f) || !bounded(q.w, 1.001f)) return false;
    return std::abs(q.x*q.x + q.y*q.y + q.z*q.z + q.w*q.w - 1) <= 0.001f;
}
JPH::Vec3 vector3(sp3_vec p) { return JPH::Vec3(p.x, p.y, p.z); }
JPH::RVec3 position3(sp3_vec p) { return JPH::RVec3(p.x, p.y, p.z); }
JPH::Quat rotation3(sp3_quat q) { return JPH::Quat(q.x, q.y, q.z, q.w).Normalized(); }
template<class Vec> sp3_vec plain3(const Vec &v) { return {float(v.GetX()), float(v.GetY()), float(v.GetZ())}; }
sp3_quat plain_quat(JPH::Quat q) { return {q.GetX(),q.GetY(),q.GetZ(),q.GetW()}; }
sp2_config common_config(const sp3_config &c) { return {c.bodies,c.joints,c.events,c.gravity.x,c.gravity.y}; }

bool valid_body3(const sp3_body_desc &d) {
    if (!valid_vec(d.position,100000) || !valid_quat(d.rotation)
        || !valid_vec(d.linear_velocity,10000) || !valid_vec(d.angular_velocity,10000)
        || !valid_vec(d.half_extents,1000) || d.shape > SP3_CAPSULE || d.motion > SP2_KINEMATIC
        || !between(d.half_extents.x,0.001f,1000) || !between(d.friction,0,1)
        || !between(d.restitution,0,1) || !between(d.gravity_scale,-100,100)
        || !bit(d.sensor) || !bit(d.ccd) || !bit(d.allow_sleep) || !bit(d.lock_rotation)
        || !between(d.mass,0,100000) || (d.motion == SP2_DYNAMIC && d.mass < 0.001f)
        || (d.ccd && d.motion != SP2_DYNAMIC)) return false;
    if (d.shape == SP3_BOX) return between(d.half_extents.y,0.001f,1000) && between(d.half_extents.z,0.001f,1000);
    if (d.shape == SP3_CAPSULE) return between(d.half_extents.y,0,1000);
    return true;
}
} // namespace sprout_jolt_detail

// These are POD C records shared with the Carrot binding. Enforce the layout
// before linking so the stable buffer stride is not guessed from a Rust ABI.
static_assert(sizeof(sp3_vec) == 12 && sizeof(sp3_quat) == 16);
static_assert(sizeof(sp3_config) == 24 && sizeof(sp3_body_desc) == 104);
static_assert(sizeof(sp3_body_state) == 60 && sizeof(sp3_contact) == 72);
static_assert(sizeof(sp3_joint_desc) == 80 && sizeof(sp3_hit) == 48);
namespace sprout_jolt_detail {
struct CharacterSlot {
    JPH::Ref<JPH::CharacterVirtual> character;
    uint32_t generation = 0;
    float step_up = 0, stick_down = 0;
    JPH::Vec3 effective_velocity = JPH::Vec3::sZero();
};
}
struct sp3_world final : NativeWorld<Contacts3D> {
    // Virtual characters are not body IDs and have their own bounded handle
    // slots. This simple collision checker is explicitly coordinator-only.
    std::vector<CharacterSlot> characters;
    JPH::CharacterVsCharacterCollisionSimple character_collisions;
    uint32_t next_character_id = 1;
    explicit sp3_world(const sp3_config &c) : sp3_world(c,default_limits(c.bodies)) {}
    sp3_world(const sp3_config &c,const sp2_limits &limits) : NativeWorld<Contacts3D>(common_config(c),limits,c.gravity.z),
        characters(std::min(c.bodies,256U)) { character_collisions.mCharacters.reserve(characters.size()); }
    ~sp3_world() {
        for (auto &slot : characters) if (slot.character) {
            character_collisions.Remove(slot.character);
            slot.character = nullptr;
        }
    }
    CharacterSlot *character(const sp2_handle &h) {
        if (h.world != registration.id || h.slot >= characters.size()) return nullptr;
        auto &slot=characters[h.slot];
        return slot.character && slot.generation==h.generation ? &slot : nullptr;
    }
};

int32_t sp3_create(const sp3_config *config, sp3_world **out) {
    if (!config || !out || !valid_config(common_config(*config)) || !valid_vec(config->gravity,1000)) return SP2_ARGUMENT;
    try { *out = new sp3_world(*config); return SP2_OK; }
    catch (...) { return SP2_NATIVE; }
}
int32_t sp3_create_tuned(const sp3_config *config,const sp2_limits *limits,sp3_world **out) {
    if (!config || !limits || !out || !valid_config(common_config(*config)) || !valid_vec(config->gravity,1000) || !valid_limits(*limits)) return SP2_ARGUMENT;
    try { *out=new sp3_world(*config,*limits);return SP2_OK; }
    catch (...) { return SP2_NATIVE; }
}
int32_t sp3_resource_stats(sp3_world *world,sp2_resources *out) {
    if (!world || !out || world->parallel_workers) return SP2_ARGUMENT;
    *out=world->resources();return SP2_OK;
}
void sp3_destroy(sp3_world *world) { delete world; }

namespace sprout_jolt_detail {
JPH::Body *make_body3d(JPH::BodyInterface &api,const sp3_body_desc &d) {
    JPH::Ref<JPH::ConvexShape> shape;
    if (d.shape == SP3_BOX) {
        const float convex = std::min({0.025f,d.half_extents.x*0.1f,d.half_extents.y*0.1f,d.half_extents.z*0.1f});
        shape = new JPH::BoxShape(vector3(d.half_extents), convex);
    } else if (d.shape == SP3_CAPSULE && d.half_extents.y > 0) {
        shape = new JPH::CapsuleShape(d.half_extents.y,d.half_extents.x);
    } else {
        shape = new JPH::SphereShape(d.half_extents.x);
    }
    const auto motion = d.motion == SP2_STATIC ? JPH::EMotionType::Static
                      : d.motion == SP2_KINEMATIC ? JPH::EMotionType::Kinematic : JPH::EMotionType::Dynamic;
    JPH::BodyCreationSettings settings(shape,position3(d.position),rotation3(d.rotation),motion,
        motion == JPH::EMotionType::Static ? fixed_layer : moving_layer);
    settings.mAllowedDOFs = d.lock_rotation
        ? (JPH::EAllowedDOFs::TranslationX | JPH::EAllowedDOFs::TranslationY | JPH::EAllowedDOFs::TranslationZ)
        : JPH::EAllowedDOFs::All;
    settings.mLinearVelocity = vector3(d.linear_velocity);
    settings.mAngularVelocity = d.lock_rotation ? JPH::Vec3::sZero() : vector3(d.angular_velocity);
    settings.mIsSensor = d.sensor != 0;
    settings.mCollideKinematicVsNonDynamic = motion == JPH::EMotionType::Kinematic;
    settings.mMotionQuality = d.ccd ? JPH::EMotionQuality::LinearCast : JPH::EMotionQuality::Discrete;
    settings.mAllowSleeping = d.allow_sleep != 0;
    settings.mFriction = d.friction; settings.mRestitution = d.restitution;
    settings.mGravityFactor = d.gravity_scale;
    if (motion == JPH::EMotionType::Dynamic) {
        settings.mOverrideMassProperties = JPH::EOverrideMassProperties::CalculateInertia;
        settings.mMassPropertiesOverride.mMass = d.mass;
    }
    return api.CreateBody(settings);
}
void primitive_slot3d(BodySlot &slot,const sp3_body_desc &d) {
    slot.shape=d.shape;slot.motion=d.motion;slot.sensor=d.sensor;slot.mesh_triangles=0;
}
} // namespace sprout_jolt_detail

int32_t sp3_spawn(sp3_world *world, const sp3_body_desc *desc, sp2_handle *out) {
    if (!world || !desc || !out || !valid_body3(*desc)) return SP2_ARGUMENT;
    const auto &d = *desc;
    try {
        auto &api=world->system.GetBodyInterface();
        auto *body=make_body3d(api,d);
        if (!body) return SP2_LIMIT;
        const auto id = body->GetID();
        const auto i = id.GetIndex();
        if (i >= world->bodies.size()) { api.DestroyBody(id); return SP2_NATIVE; }
        auto &slot = world->bodies[i];
        if (slot.alive || slot.retired || slot.generation == UINT32_MAX) { api.DestroyBody(id); return SP2_LIMIT; }
        ++slot.generation;
        slot.id = id; slot.alive = true; slot.shape = d.shape; slot.motion = d.motion; slot.sensor = d.sensor;
        body->SetUserData((uint64_t(slot.generation) << 32) | i);
        api.AddBody(id, d.motion == SP2_STATIC ? JPH::EActivation::DontActivate : JPH::EActivation::Activate);
        *out = {world->registration.id,i,slot.generation};
        return SP2_OK;
    } catch (...) { return SP2_NATIVE; }
}

int32_t sp3_spawn_batch(sp3_world *world,const sp3_body_desc *descs,uint32_t count,sp2_handle *out) {
    return spawn_primitive_batch(world,descs,count,out,valid_body3,make_body3d,primitive_slot3d);
}
static_assert(sizeof(sp3_mesh_desc)==40 && sizeof(sp3_triangle)==12);
int32_t sp3_spawn_mesh(sp3_world *world,const sp3_mesh_desc *desc,
    const sp3_vec *vertices,uint32_t vertex_count,const sp3_triangle *triangles,uint32_t triangle_count,sp2_handle *out) {
    constexpr uint32_t max_mesh_items=262144,max_world_triangles=1048576;
    if (!world || !desc || !vertices || !triangles || !out || world->parallel_workers
        || vertex_count<3 || vertex_count>max_mesh_items || triangle_count==0 || triangle_count>max_mesh_items
        || !valid_vec(desc->position,100000) || !valid_quat(desc->rotation) || !between(desc->friction,0,1)
        || !between(desc->restitution,0,1) || !bit(desc->sensor)) return SP2_ARGUMENT;
    if (triangle_count > max_world_triangles-world->mesh_triangles) return SP2_LIMIT;
    // Validate before allocating or modifying the world. The caller supplies
    // immutable arrays and the native shape owns its own copies thereafter.
    for (uint32_t i=0;i<vertex_count;++i) if (!valid_vec(vertices[i],100000)) return SP2_ARGUMENT;
    for (uint32_t i=0;i<triangle_count;++i) {
        const auto &t=triangles[i];
        if (t.a>=vertex_count || t.b>=vertex_count || t.c>=vertex_count || t.a==t.b || t.a==t.c || t.b==t.c) return SP2_ARGUMENT;
        const auto a=vector3(vertices[t.a]), b=vector3(vertices[t.b]), c=vector3(vertices[t.c]);
        if ((b-a).Cross(c-a).LengthSq()<1e-12f) return SP2_ARGUMENT;
    }
    try {
        JPH::VertexList verts;JPH::IndexedTriangleList faces;
        verts.reserve(vertex_count);faces.reserve(triangle_count);
        for (uint32_t i=0;i<vertex_count;++i) verts.emplace_back(vertices[i].x,vertices[i].y,vertices[i].z);
        for (uint32_t i=0;i<triangle_count;++i) faces.emplace_back(triangles[i].a,triangles[i].b,triangles[i].c,0);
        const JPH::MeshShapeSettings mesh(std::move(verts),std::move(faces));
        auto shape=mesh.Create();
        if (shape.HasError()) return SP2_ARGUMENT;
        JPH::BodyCreationSettings settings(shape.Get(),position3(desc->position),rotation3(desc->rotation),JPH::EMotionType::Static,fixed_layer);
        settings.mFriction=desc->friction;settings.mRestitution=desc->restitution;settings.mIsSensor=desc->sensor!=0;
        auto &api=world->system.GetBodyInterface();
        auto *body=api.CreateBody(settings);if (!body) return SP2_LIMIT;
        const auto id=body->GetID();const auto i=id.GetIndex();
        if (i>=world->bodies.size()) { api.DestroyBody(id);return SP2_NATIVE; }
        auto &slot=world->bodies[i];
        if (slot.alive || slot.retired || slot.generation==UINT32_MAX) { api.DestroyBody(id);return SP2_LIMIT; }
        ++slot.generation;slot.id=id;slot.alive=true;slot.motion=SP2_STATIC;slot.shape=3;slot.sensor=desc->sensor;
        slot.mesh_triangles=triangle_count;world->mesh_triangles+=triangle_count;
        body->SetUserData((uint64_t(slot.generation)<<32)|i);
        api.AddBody(id,JPH::EActivation::DontActivate);
        *out={world->registration.id,i,slot.generation};return SP2_OK;
    } catch (...) { return SP2_NATIVE; }
}
int32_t sp3_remove(sp3_world *world, const sp2_handle *body) { return native_remove(world,body); }
int32_t sp3_states(sp3_world *world, const sp2_handle *bodies, sp3_body_state *out, uint32_t count) {
    if (!world || (!bodies && count) || (!out && count) || count > world->bodies.size()) return SP2_ARGUMENT;
    for (uint32_t i=0;i<count;++i) if (!world->get(bodies[i])) return SP2_STALE;
    const auto &api = world->system.GetBodyInterface();
    for (uint32_t i=0;i<count;++i) {
        const auto &slot = *world->get(bodies[i]);
        JPH::RVec3 p; JPH::Quat q; JPH::Vec3 v,w;
        api.GetPositionAndRotation(slot.id,p,q);
        api.GetLinearAndAngularVelocity(slot.id,v,w);
        out[i] = {plain3(p),plain3(v),plain3(w),plain_quat(q),uint32_t(api.IsActive(slot.id)),slot.sensor};
    }
    return SP2_OK;
}
int32_t sp3_velocity(sp3_world *world,const sp2_handle *body,const sp3_vec *linear,const sp3_vec *angular) {
    if (!world || !body || !linear || !angular || !valid_vec(*linear,10000) || !valid_vec(*angular,10000)) return SP2_ARGUMENT;
    auto *slot = world->get(*body);
    if (!slot) return SP2_STALE;
    if (slot->motion == SP2_STATIC) return SP2_ARGUMENT;
    world->system.GetBodyInterface().SetLinearAndAngularVelocity(slot->id,vector3(*linear),vector3(*angular));
    return SP2_OK;
}
int32_t sp3_impulse(sp3_world *world,const sp2_handle *body,const sp3_vec *impulse,const sp3_vec *world_point) {
    if (!world || !body || !impulse || !valid_vec(*impulse,1000000) || (world_point && !valid_vec(*world_point,100000))) return SP2_ARGUMENT;
    auto *slot = world->get(*body);
    if (!slot) return SP2_STALE;
    if (slot->motion != SP2_DYNAMIC) return SP2_ARGUMENT;
    auto &api = world->system.GetBodyInterface();
    if (world_point) api.AddImpulse(slot->id,vector3(*impulse),position3(*world_point));
    else api.AddImpulse(slot->id,vector3(*impulse));
    return SP2_OK;
}
int32_t sp3_teleport(sp3_world *world,const sp2_handle *body,const sp3_vec *p,const sp3_quat *q,uint32_t reset_velocity) {
    if (!world || !body || !p || !q || !valid_vec(*p,100000) || !valid_quat(*q) || !bit(reset_velocity)) return SP2_ARGUMENT;
    auto *slot = world->get(*body);
    if (!slot) return SP2_STALE;
    auto &api = world->system.GetBodyInterface();
    api.SetPositionAndRotation(slot->id,position3(*p),rotation3(*q),slot->motion == SP2_STATIC ? JPH::EActivation::DontActivate : JPH::EActivation::Activate);
    if (reset_velocity && slot->motion != SP2_STATIC) api.SetLinearAndAngularVelocity(slot->id,JPH::Vec3::sZero(),JPH::Vec3::sZero());
    return SP2_OK;
}
int32_t sp3_awake(sp3_world *world,const sp2_handle *body,uint32_t awake) { return native_awake(world,body,awake); }
int32_t sp3_set_filter(sp3_world *world,const sp2_handle *body,uint32_t layers,uint32_t mask) {
    return change_collision(world,body,layers,mask,-1);
}
int32_t sp3_set_trigger(sp3_world *world,const sp2_handle *body,uint32_t trigger) {
    return bit(trigger) ? change_collision(world,body,0,0,int(trigger)) : SP2_ARGUMENT;
}
int32_t sp3_set_gravity(sp3_world *world,const sp3_vec *gravity) {
    return gravity && valid_vec(*gravity,1000) ? change_gravity(world,vector3(*gravity)) : SP2_ARGUMENT;
}
int32_t sp3_step_seconds(sp3_world *world,float seconds,sp2_step_report *out) {
    if (!out || !valid_ticks(world,1) || world->parallel_workers || !between(seconds,0.000001f,1.0f)) return SP2_ARGUMENT;
    *out=update_world(world,1,world->jobs,seconds);return SP2_OK;
}
int32_t sp3_step(sp3_world *world,uint32_t ticks,sp2_step_report *out) {
    if (!out || !valid_ticks(world,ticks) || world->parallel_workers) return SP2_ARGUMENT;
    *out = update_world(world,ticks,world->jobs);
    return SP2_OK;
}
int32_t sp3_parallel_begin(sp3_world *world,uint32_t ticks,uint32_t workers,uint32_t trace) { return parallel_begin(world,ticks,workers,trace); }
int32_t sp3_parallel_worker(sp3_world *world,uint32_t role) { return parallel_worker(world,role); }
int32_t sp3_parallel_end(sp3_world *world,sp2_step_report *out,uint32_t *jobs) { return parallel_end(world,out,jobs); }
int32_t sp3_allocation_stats(sp3_world *world,sp2_alloc_stats *out) {
    if (!world || !out) return SP2_ARGUMENT;
    *out = {alloc_requests.load(std::memory_order_relaxed),alloc_bytes.load(std::memory_order_relaxed)};
    return SP2_OK;
}
int32_t sp3_contacts(sp3_world *world,uint32_t offset,sp3_contact *out,uint32_t capacity,uint32_t *written) {
    if (!world || !written || (!out && capacity) || offset > world->contacts.size()) return SP2_ARGUMENT;
    const auto n = std::min(capacity,world->contacts.size()-offset);
    if (n) std::copy_n(world->contacts.data()+offset,n,out);
    *written=n;
    return SP2_OK;
}
int32_t sp3_joint_create(sp3_world *world,const sp3_joint_desc *desc,sp2_handle *out) {
    if (!world || !desc || !out) return SP2_ARGUMENT;
    const auto &d = *desc;
    if (same(d.a,d.b) || d.kind > SP3_HINGE || !valid_vec(d.anchor_a,100000) || !valid_vec(d.anchor_b,100000)
        || !valid_vec(d.axis,1.001f) || !std::isfinite(d.min_limit) || !std::isfinite(d.max_limit) || d.min_limit > d.max_limit) return SP2_ARGUMENT;
    if (d.kind == SP3_DISTANCE && (!between(d.min_limit,0,100000) || !between(d.max_limit,0,100000))) return SP2_ARGUMENT;
    if (d.kind == SP3_HINGE && (!between(d.min_limit,-pi,0) || !between(d.max_limit,0,pi)
        || !vector3(d.axis).IsNormalized(0.001f) || (vector3(d.anchor_a)-vector3(d.anchor_b)).LengthSq() > 1e-8f)) return SP2_ARGUMENT;
    auto *a = world->get(d.a), *b = world->get(d.b);
    if (!a || !b) return SP2_STALE;
    if (a->motion != SP2_DYNAMIC && b->motion != SP2_DYNAMIC) return SP2_ARGUMENT;
    size_t index = 0;
    while (index < world->joints.size() && (world->joints[index].constraint || world->joints[index].generation == UINT32_MAX)) ++index;
    if (index == world->joints.size()) return SP2_LIMIT;
    try {
        auto &api = world->system.GetBodyInterface();
        JPH::Ref<JPH::Constraint> constraint;
        if (d.kind == SP3_DISTANCE) {
            JPH::DistanceConstraintSettings settings;
            settings.mPoint1=position3(d.anchor_a); settings.mPoint2=position3(d.anchor_b);
            settings.mMinDistance=d.min_limit; settings.mMaxDistance=d.max_limit;
            constraint=api.CreateConstraint(&settings,a->id,b->id);
        } else if (d.kind == SP3_FIXED) {
            JPH::FixedConstraintSettings settings;
            settings.mAutoDetectPoint=true;
            constraint=api.CreateConstraint(&settings,a->id,b->id);
        } else {
            JPH::HingeConstraintSettings settings;
            settings.mPoint1=settings.mPoint2=position3(d.anchor_a);
            const auto axis=vector3(d.axis).Normalized();
            settings.mHingeAxis1=settings.mHingeAxis2=axis;
            settings.mNormalAxis1=settings.mNormalAxis2=axis.GetNormalizedPerpendicular();
            settings.mLimitsMin=d.min_limit; settings.mLimitsMax=d.max_limit;
            constraint=api.CreateConstraint(&settings,a->id,b->id);
        }
        if (!constraint) return SP2_NATIVE;
        world->system.AddConstraint(constraint);
        auto &slot=world->joints[index]; slot.constraint=constraint; slot.a=d.a; slot.b=d.b; ++slot.generation;
        if (a->motion != SP2_STATIC) api.ActivateBody(a->id);
        if (b->motion != SP2_STATIC) api.ActivateBody(b->id);
        *out={world->registration.id,uint32_t(index),slot.generation};
        return SP2_OK;
    } catch (...) { return SP2_NATIVE; }
}
int32_t sp3_joint_remove(sp3_world *world,const sp2_handle *joint) { return native_joint_remove(world,joint); }

namespace sprout_jolt_detail {
using Query3DFilter=QueryBodyFilter;
}
int32_t sp3_cast(sp3_world *world,const sp3_vec *origin,const sp3_vec *delta,float radius,uint32_t include_sensors,
                const sp2_handle *exclude,sp3_hit *out,uint32_t *found) {
    return sp3_cast_filtered(world,origin,delta,radius,include_sensors,UINT32_MAX,UINT32_MAX,exclude,out,found);
}
int32_t sp3_cast_filtered(sp3_world *world,const sp3_vec *origin,const sp3_vec *delta,float radius,uint32_t include_sensors,
                          uint32_t layers,uint32_t mask,const sp2_handle *exclude,sp3_hit *out,uint32_t *found) {
    if (!world || !origin || !delta || !out || !found || !valid_vec(*origin,100000) || !valid_vec(*delta,100000)
        || vector3(*delta).LengthSq() < 1e-12f || !between(radius,0,1000) || (radius > 0 && radius < .001f) || !bit(include_sensors)) return SP2_ARGUMENT;
    JPH::BodyID omitted;
    if (exclude) {
        const auto *slot=world->get(*exclude);
        if (!slot) return SP2_STALE;
        omitted=slot->id;
    }
    if (world->parallel_workers) return SP2_ARGUMENT;
    const Query3DFilter filter(include_sensors != 0,omitted,layers,mask);
    const auto &query=world->system.GetNarrowPhaseQuery();
    const auto start=position3(*origin); const auto direction=vector3(*delta);
    sp3_hit hit{};
    if (radius == 0) {
        const JPH::RRayCast ray(start,direction);
        JPH::RayCastResult result;
        if (!query.CastRay(ray,result,{},{},filter)) { *found=0; return SP2_OK; }
        hit.body=world->handle(result.mBodyID); if (!hit.body.world) return SP2_NATIVE;
        const auto point=ray.GetPointOnRay(result.mFraction);
        JPH::BodyLockRead lock(world->system.GetBodyLockInterface(),result.mBodyID);
        if (!lock.Succeeded()) return SP2_NATIVE;
        const auto &body=lock.GetBody();
        hit.fraction=result.mFraction; hit.point=plain3(point);
        hit.normal=plain3(body.GetWorldSpaceSurfaceNormal(result.mSubShapeID2,point)); hit.sensor=uint32_t(body.IsSensor());
    } else {
        const JPH::SphereShape shape(radius);
        const JPH::RShapeCast cast(&shape,JPH::Vec3::sReplicate(1),JPH::RMat44::sTranslation(start),direction);
        JPH::ShapeCastSettings settings;
        JPH::ClosestHitCollisionCollector<JPH::CastShapeCollector> collector;
        query.CastShape(cast,settings,JPH::RVec3::sZero(),collector,{},{},filter);
        if (!collector.HadHit()) { *found=0; return SP2_OK; }
        const auto &result=collector.mHit;
        hit.body=world->handle(result.mBodyID2); if (!hit.body.world) return SP2_NATIVE;
        hit.fraction=result.mFraction; hit.point=plain3(result.mContactPointOn2);
        hit.normal=plain3(-result.mPenetrationAxis.NormalizedOr(JPH::Vec3::sZero())); hit.sensor=world->bodies[hit.body.slot].sensor;
    }
    if (!between(hit.fraction,0,1) || !valid_vec(hit.point,1000000) || !valid_vec(hit.normal,1.001f)) return SP2_NATIVE;
    *out=hit; *found=1;
    return SP2_OK;
}

static_assert(sizeof(sp3_character_desc)==40 && sizeof(sp3_character_state)==72);
namespace sprout_jolt_detail {
bool valid_character(const sp3_character_desc &d) {
    return valid_vec(d.feet,100000) && between(d.radius,.05f,10) && between(d.half_cylinder,0,20)
        && between(d.max_slope_radians,0,pi*.499f) && between(d.step_up,0,5) && between(d.stick_down,0,5)
        && between(d.mass,.001f,100000) && between(d.max_strength,0,1000000);
}
void refresh_character(sp3_world *world, JPH::CharacterVirtual &character) {
    const Query3DFilter filter(false,JPH::BodyID());
    character.RefreshContacts(world->system.GetDefaultBroadPhaseLayerFilter(moving_layer),
        world->system.GetDefaultLayerFilter(moving_layer),filter,{},world->scratch);
    world->scratch.retain_peak();
}
sp3_character_state read_character(sp3_world *world, const CharacterSlot &slot) {
    const auto &character=*slot.character;
    sp3_character_state out{};
    // GetGroundBodyID may be stale after remove; the native handle resolver
    // validates the current world/body sequence and never revives a retired ID.
    out.ground_body=world->handle(character.GetGroundBodyID());
    out.feet=plain3(character.GetPosition());
    out.velocity=plain3(character.GetLinearVelocity());
    out.effective_velocity=plain3(slot.effective_velocity);
    out.ground_normal=plain3(character.GetGroundNormal());
    switch (character.GetGroundState()) {
        case JPH::CharacterVirtual::EGroundState::OnGround: out.ground_state=SP3_ON_GROUND; break;
        case JPH::CharacterVirtual::EGroundState::OnSteepGround: out.ground_state=SP3_STEEP; break;
        case JPH::CharacterVirtual::EGroundState::NotSupported: out.ground_state=SP3_UNSUPPORTED; break;
        case JPH::CharacterVirtual::EGroundState::InAir: out.ground_state=SP3_IN_AIR; break;
    }
    out.overflow=uint32_t(character.GetMaxHitsExceeded());
    return out;
}
}
int32_t sp3_character_create(sp3_world *world,const sp3_character_desc *desc,sp2_handle *out) {
    if (!world || !desc || !out || world->parallel_workers || !valid_character(*desc)) return SP2_ARGUMENT;
    size_t i=0;
    while (i<world->characters.size() && (world->characters[i].character || world->characters[i].generation==UINT32_MAX)) ++i;
    if (i==world->characters.size() || world->next_character_id==JPH::CharacterID::cInvalidCharacterID) return SP2_LIMIT;
    const auto &d=*desc;
    try {
        JPH::CharacterVirtualSettings settings;
        // Identity is deterministic within one world and never recycled.
        settings.mID=JPH::CharacterID(world->next_character_id);
        if (d.half_cylinder>0) settings.mShape=new JPH::CapsuleShape(d.half_cylinder,d.radius);
        else settings.mShape=new JPH::SphereShape(d.radius);
        settings.mShapeOffset=JPH::Vec3(0,d.radius+d.half_cylinder,0);
        settings.mSupportingVolume=JPH::Plane(JPH::Vec3::sAxisY(),-d.radius);
        settings.mMaxSlopeAngle=d.max_slope_radians;
        settings.mMass=d.mass;settings.mMaxStrength=d.max_strength;
        // The pad must remain small relative to the smallest supported
        // character so the collision skin never consumes its radius.
        settings.mCharacterPadding=std::min(.02f,d.radius*.1f);
        JPH::Ref<JPH::CharacterVirtual> character=new JPH::CharacterVirtual(&settings,position3(d.feet),JPH::Quat::sIdentity(),&world->system);
        character->SetCharacterVsCharacterCollision(&world->character_collisions);
        refresh_character(world,*character);
        world->character_collisions.Add(character);
        auto &slot=world->characters[i];
        slot.character=character;slot.step_up=d.step_up;slot.stick_down=d.stick_down;slot.effective_velocity=JPH::Vec3::sZero();
        ++slot.generation;++world->next_character_id;
        *out={world->registration.id,uint32_t(i),slot.generation};
        return SP2_OK;
    } catch (...) { return SP2_NATIVE; }
}
int32_t sp3_character_remove(sp3_world *world,const sp2_handle *handle) {
    if (!world || !handle || world->parallel_workers) return SP2_ARGUMENT;
    auto *slot=world->character(*handle);if (!slot) return SP2_STALE;
    world->character_collisions.Remove(slot->character);slot->character=nullptr;
    return SP2_OK;
}
int32_t sp3_character_state_read(sp3_world *world,const sp2_handle *handle,sp3_character_state *out) {
    if (!world || !handle || !out || world->parallel_workers) return SP2_ARGUMENT;
    auto *slot=world->character(*handle);if (!slot) return SP2_STALE;
    *out=read_character(world,*slot);
    return SP2_OK;
}
int32_t sp3_character_move(sp3_world *world,const sp2_handle *handle,const sp3_vec *desired,float jump,sp3_character_state *out) {
    if (!world || !handle || !desired || !out || world->parallel_workers || !valid_vec(*desired,1000)
        || desired->y!=0 || !between(jump,0,1000)) return SP2_ARGUMENT;
    auto *slot=world->character(*handle);if (!slot) return SP2_STALE;
    auto &character=*slot->character;
    // The coordinator refreshes contact support before using a possible old
    // ground body. A platform removed this tick cannot grant a stale jump.
    refresh_character(world,character);
    // Do not move or jump on a support query Jolt itself marked truncated.
    if (character.GetMaxHitsExceeded()) {
        slot->effective_velocity=JPH::Vec3::sZero();
        *out=read_character(world,*slot);return SP2_OK;
    }
    character.UpdateGroundVelocity();
    const auto old=character.GetPosition();
    const auto ground=character.GetGroundVelocity();
    const float vy=character.GetLinearVelocity().GetY();
    const auto gravity=world->system.GetGravity();
    auto velocity=JPH::Vec3(0,vy,0);
    const bool grounded=character.GetGroundState()==JPH::CharacterVirtual::EGroundState::OnGround && vy-ground.GetY()<.1f;
    if (grounded) velocity=ground+JPH::Vec3(0,jump,0);
    velocity+=gravity*tick_seconds+vector3(*desired);
    character.SetLinearVelocity(velocity);
    JPH::CharacterVirtual::ExtendedUpdateSettings update;
    update.mStickToFloorStepDown=JPH::Vec3(0,-slot->stick_down,0);
    update.mWalkStairsStepUp=JPH::Vec3(0,slot->step_up,0);
    const Query3DFilter filter(false,JPH::BodyID());
    character.ExtendedUpdate(tick_seconds,gravity,update,world->system.GetDefaultBroadPhaseLayerFilter(moving_layer),
        world->system.GetDefaultLayerFilter(moving_layer),filter,{},world->scratch);
    world->scratch.retain_peak();
    slot->effective_velocity=JPH::Vec3(character.GetPosition()-old)/tick_seconds;
    *out=read_character(world,*slot);
    return SP2_OK;
}
int32_t sp3_character_teleport(sp3_world *world,const sp2_handle *handle,const sp3_vec *feet) {
    if (!world || !handle || !feet || world->parallel_workers || !valid_vec(*feet,100000)) return SP2_ARGUMENT;
    auto *slot=world->character(*handle);if (!slot) return SP2_STALE;
    slot->character->SetPosition(position3(*feet));slot->character->SetLinearVelocity(JPH::Vec3::sZero());
    slot->effective_velocity=JPH::Vec3::sZero();refresh_character(world,*slot->character);
    return SP2_OK;
}

static_assert(sizeof(sp3_debug_triangle)==56);
namespace sprout_jolt_detail {
// No new shape or world allocation. Actual Jolt collision shapes emit their
// tessellated geometry through a fixed native stack context/scratch array.
// This diagnostic is deliberately separate from the hot contact/update path.
int32_t traverse_debug_triangles(sp3_world *world,const sp2_handle *bodies,uint32_t count,
    const JPH::AABox &bounds,sp3_debug_triangle *out,uint32_t capacity,uint32_t &needed) {
    constexpr int batch=JPH::Shape::cGetTrianglesMinTrianglesRequested;
    JPH::Shape::GetTrianglesContext context;
    std::array<JPH::Float3,batch*3> points;
    uint32_t total=0;
    for (uint32_t i=0;i<count;++i) {
        const auto *slot=world->get(bodies[i]);
        if (!slot) return SP2_STALE;
        JPH::BodyLockRead lock(world->system.GetBodyLockInterface(),slot->id);
        if (!lock.Succeeded()) return SP2_NATIVE;
        const auto &body=lock.GetBody();
        const auto *shape=body.GetShape();
        if (!body.GetWorldSpaceBounds().Overlaps(bounds)) continue;
        shape->GetTrianglesStart(context,bounds,JPH::Vec3(body.GetCenterOfMassPosition()),body.GetRotation(),JPH::Vec3::sReplicate(1));
        for (;;) {
            const int n=shape->GetTrianglesNext(context,batch,points.data());
            if (n<0 || n>batch) return SP2_NATIVE;
            if (!n) break;
            if (total>UINT32_MAX-uint32_t(n)) return SP2_LIMIT;
            if (out) {
                if (total+uint32_t(n)>capacity) return SP2_NATIVE; // immutable preflight invariant
                for (int j=0;j<n;++j) {
                    const auto a=points[j*3],b=points[j*3+1],c=points[j*3+2];
                    out[total+uint32_t(j)]={bodies[i],{a.x,a.y,a.z},{b.x,b.y,b.z},{c.x,c.y,c.z}};
                }
            }
            total+=uint32_t(n);
        }
    }
    needed=total;return SP2_OK;
}
}
int32_t sp3_debug_triangles(sp3_world *world,const sp2_handle *bodies,uint32_t count,
    const sp3_vec *minimum,const sp3_vec *maximum,sp3_debug_triangle *out,uint32_t capacity,uint32_t *needed) {
    if (!world || (!bodies && count) || !minimum || !maximum || (!out && capacity) || !needed || world->parallel_workers
        || count>world->bodies.size() || !valid_vec(*minimum,1000000) || !valid_vec(*maximum,1000000)
        || minimum->x>maximum->x || minimum->y>maximum->y || minimum->z>maximum->z) return SP2_ARGUMENT;
    // Validate the entire requested identity list before either traversal.
    for (uint32_t i=0;i<count;++i) if (!world->get(bodies[i])) return SP2_STALE;
    const JPH::AABox bounds(vector3(*minimum),vector3(*maximum));
    uint32_t length=0;
    const auto rc=traverse_debug_triangles(world,bodies,count,bounds,nullptr,0,length);
    if (rc!=SP2_OK) return rc;
    *needed=length;
    if (!out && capacity==0) return SP2_OK;
    if (capacity<length) return SP2_LIMIT;
    uint32_t actual=0;
    const auto filled=traverse_debug_triangles(world,bodies,count,bounds,out,capacity,actual);
    return filled==SP2_OK && actual==length ? SP2_OK : SP2_NATIVE;
}
