#include "world2d.h"
#include <Jolt/Jolt.h>
#include <Jolt/RegisterTypes.h>
#include <Jolt/Core/Factory.h>
#include <Jolt/Core/JobSystemSingleThreaded.h>
#include <Jolt/Core/TempAllocator.h>
#include <Jolt/Physics/Body/BodyCreationSettings.h>
#include <Jolt/Physics/Body/BodyLock.h>
#include <Jolt/Physics/Collision/BroadPhase/BroadPhaseLayerInterfaceTable.h>
#include <Jolt/Physics/Collision/BroadPhase/ObjectVsBroadPhaseLayerFilterTable.h>
#include <Jolt/Physics/Collision/CastResult.h>
#include <Jolt/Physics/Collision/CollisionCollectorImpl.h>
#include <Jolt/Physics/Collision/ContactListener.h>
#include <Jolt/Physics/Collision/ObjectLayerPairFilterTable.h>
#include <Jolt/Physics/Collision/RayCast.h>
#include <Jolt/Physics/Collision/Shape/BoxShape.h>
#include <Jolt/Physics/Collision/Shape/SphereShape.h>
#include <Jolt/Physics/Collision/ShapeCast.h>
#include <Jolt/Physics/Constraints/DistanceConstraint.h>
#include <Jolt/Physics/Constraints/HingeConstraint.h>
#include <Jolt/Physics/PhysicsSystem.h>
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <limits>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <tuple>
#include <vector>

namespace {
constexpr JPH::ObjectLayer fixed_layer = 0, moving_layer = 1;
constexpr float tick_seconds = 1.0f / 60.0f;
constexpr float pi = 3.14159265358979323846f;
constexpr uint32_t max_bodies = 8192, max_events = 131072, max_joints = 8192;
static_assert(sizeof(sp2_handle) == 16 && offsetof(sp2_handle, generation) == 12);
static_assert(sizeof(sp2_contact) == 64 && offsetof(sp2_contact, tick) == 32);
static_assert(sizeof(sp2_body_state) == 40);

bool bounded(float v, float limit) { return std::isfinite(v) && std::abs(v) <= limit; }
bool between(float v, float lo, float hi) { return std::isfinite(v) && v >= lo && v <= hi; }
bool bit(uint32_t v) { return v <= 1; }
bool same(sp2_handle a, sp2_handle b) {
    return a.world == b.world && a.slot == b.slot && a.generation == b.generation;
}
auto handle_key(sp2_handle a) { return std::make_tuple(a.slot, a.generation); }

std::mutex registry_mutex;
uint64_t next_world = 1;
uint32_t registry_users = 0;

class Registration {
public:
    uint64_t id;
    Registration() {
        std::lock_guard<std::mutex> lock(registry_mutex);
        if (next_world == std::numeric_limits<uint64_t>::max()) throw std::runtime_error("world identity exhausted");
        if (registry_users == 0) {
            if (JPH::Factory::sInstance != nullptr) throw std::runtime_error("foreign Jolt registry");
            JPH::RegisterDefaultAllocator();
            JPH::Factory::sInstance = new JPH::Factory();
            JPH::RegisterTypes();
        }
        ++registry_users;
        id = next_world++;
    }
    Registration(const Registration&) = delete;
    Registration& operator=(const Registration&) = delete;
    ~Registration() {
        std::lock_guard<std::mutex> lock(registry_mutex);
        if (--registry_users == 0) {
            JPH::UnregisterTypes();
            delete JPH::Factory::sInstance;
            JPH::Factory::sInstance = nullptr;
        }
    }
};

sp2_handle body_handle(uint64_t world, const JPH::Body &body) {
    const auto value = body.GetUserData();
    return {world, uint32_t(value), uint32_t(value >> 32)};
}
size_t next_power(size_t n) {
    size_t result = 1;
    while (result < n) result <<= 1;
    return result;
}

struct ContactEntry {
    bool used = false;
    JPH::SubShapeIDPair key;
    sp2_contact event{};
};

// All contact memory is bounded and allocated during world creation. Jolt
// may deliver callbacks from several workers; nothing crosses into Carrot.
// Remember handles in the table: OnContactRemoved forbids accessing bodies,
// which may have been destroyed and had their BodyID recycled already.
class Contacts final : public JPH::ContactListener {
    uint64_t owner;
    uint64_t current_tick = 0;
    std::mutex mutex;
    std::vector<ContactEntry> cache;
    size_t mask;
    size_t max_size;
    bool overflow = false;
    std::vector<sp2_contact> events;

    size_t index(const JPH::SubShapeIDPair &key) const { return size_t(key.GetHash()) & mask; }
    size_t locate(const JPH::SubShapeIDPair &key) const {
        size_t i = index(key);
        for (size_t probes = 0; probes < cache.size(); ++probes, i = (i + 1) & mask) {
            if (!cache[i].used || cache[i].key == key) return i;
        }
        return cache.size();
    }
    void erase(size_t hole) {
        size_t i = (hole + 1) & mask;
        while (cache[i].used) {
            const size_t home = index(cache[i].key);
            if (((i - home) & mask) >= ((i - hole) & mask)) {
                cache[hole] = cache[i];
                hole = i;
            }
            i = (i + 1) & mask;
        }
        cache[hole].used = false;
    }
    void emit(const sp2_contact &event) {
        if (events.size() == max_size) overflow = true;
        else events.push_back(event);
    }
    void contact(const JPH::Body &a, const JPH::Body &b,
                 const JPH::ContactManifold &manifold, uint32_t phase) {
        std::lock_guard<std::mutex> lock(mutex);
        auto h1 = body_handle(owner, a), h2 = body_handle(owner, b);
        auto normal = manifold.mWorldSpaceNormal;
        JPH::RVec3 point = manifold.mBaseOffset;
        if (!manifold.mRelativeContactPointsOn1.empty())
            point = manifold.GetWorldSpaceContactPointOn1(0);
        if (handle_key(h2) < handle_key(h1)) { std::swap(h1, h2); normal = -normal; }
        sp2_contact e{h1, h2, current_tick, float(point.GetX()), float(point.GetY()),
                      normal.GetX(), normal.GetY(), phase, uint32_t(a.IsSensor() || b.IsSensor())};
        const JPH::SubShapeIDPair key(a.GetID(), manifold.mSubShapeID1, b.GetID(), manifold.mSubShapeID2);
        const size_t i = locate(key);
        if (i == cache.size()) { overflow = true; return; }
        cache[i].used = true;
        cache[i].key = key;
        cache[i].event = e;
        emit(e);
    }
public:
    Contacts(uint64_t world, uint32_t event_cap, uint32_t contact_cap)
        : owner(world), cache(next_power(size_t(contact_cap) * 2)), mask(cache.size() - 1), max_size(event_cap) {
        events.reserve(event_cap);
    }
    void begin_batch() { overflow = false; events.clear(); }
    void set_tick(uint64_t tick) { current_tick = tick; }
    void finish_batch() {
        // Canonical event order, even if callbacks later run on engine jobs.
        std::sort(events.begin(), events.end(), [](const sp2_contact &a, const sp2_contact &b) {
            return std::make_tuple(a.tick, handle_key(a.a), handle_key(a.b), a.phase)
                 < std::make_tuple(b.tick, handle_key(b.a), handle_key(b.b), b.phase);
        });
    }
    uint32_t size() const { return uint32_t(events.size()); }
    bool lost() const { return overflow; }
    const sp2_contact *data() const { return events.data(); }

    void OnContactAdded(const JPH::Body &a, const JPH::Body &b, const JPH::ContactManifold &manifold,
                        JPH::ContactSettings &) override { contact(a, b, manifold, SP2_BEGIN); }
    void OnContactPersisted(const JPH::Body &a, const JPH::Body &b, const JPH::ContactManifold &manifold,
                            JPH::ContactSettings &) override { contact(a, b, manifold, SP2_STAY); }
    void OnContactRemoved(const JPH::SubShapeIDPair &key) override {
        std::lock_guard<std::mutex> lock(mutex);
        const size_t i = locate(key);
        if (i == cache.size() || !cache[i].used) { overflow = true; return; }
        auto event = cache[i].event;
        event.tick = current_tick;
        event.phase = SP2_END;
        event.x = event.y = event.nx = event.ny = 0.0f;
        emit(event);
        erase(i);
    }
};

struct BodySlot {
    JPH::BodyID id;
    uint32_t generation = 0;
    bool alive = false;
    uint32_t motion = SP2_STATIC, shape = SP2_BOX, sensor = 0;
    float half_x = 0, half_y = 0;
};
struct JointSlot {
    JPH::Ref<JPH::Constraint> constraint;
    sp2_handle a{}, b{};
    uint32_t generation = 0;
};
} // namespace

struct sp2_world {
    // Registration precedes all Jolt allocations and outlives every object.
    Registration registration;
    JPH::ObjectLayerPairFilterTable pairs{2};
    JPH::BroadPhaseLayerInterfaceTable layers{2, 2};
    std::unique_ptr<JPH::ObjectVsBroadPhaseLayerFilterTable> broad;
    Contacts contacts;
    JPH::TempAllocatorImplWithMallocFallback scratch;
    JPH::JobSystemSingleThreaded jobs{JPH::cMaxPhysicsJobs};
    JPH::PhysicsSystem system;
    std::vector<BodySlot> bodies;
    std::vector<JointSlot> joints;
    uint64_t tick = 0;

    static uint32_t contact_limit(uint32_t count) { return std::max(1024U, count * 24U); }
    explicit sp2_world(const sp2_config &c)
        : contacts(registration.id, c.events, contact_limit(c.bodies)),
          scratch(1024U * 1024U + c.bodies * 8192U),
          bodies(c.bodies), joints(c.joints) {
        pairs.EnableCollision(fixed_layer, moving_layer);
        pairs.EnableCollision(moving_layer, moving_layer);
        layers.MapObjectToBroadPhaseLayer(fixed_layer, JPH::BroadPhaseLayer(0));
        layers.MapObjectToBroadPhaseLayer(moving_layer, JPH::BroadPhaseLayer(1));
        broad = std::make_unique<JPH::ObjectVsBroadPhaseLayerFilterTable>(layers, 2, pairs, 2);
        system.Init(c.bodies, 0, std::max(1024U, c.bodies * 32U), contact_limit(c.bodies), layers, *broad, pairs);
        system.SetGravity(JPH::Vec3(c.gravity_x, c.gravity_y, 0));
        system.SetContactListener(&contacts);
    }
    ~sp2_world() {
        system.SetContactListener(nullptr);
        for (auto &joint : joints) {
            if (joint.constraint) {
                system.RemoveConstraint(joint.constraint);
                joint.constraint = nullptr;
            }
        }
        auto &api = system.GetBodyInterface();
        for (auto &body : bodies) {
            if (body.alive) {
                api.RemoveBody(body.id);
                api.DestroyBody(body.id);
            }
        }
    }
    BodySlot *get(const sp2_handle &h) {
        if (h.world != registration.id || h.slot >= bodies.size()) return nullptr;
        auto &b = bodies[h.slot];
        return b.alive && b.generation == h.generation ? &b : nullptr;
    }
    JointSlot *get_joint(const sp2_handle &h) {
        if (h.world != registration.id || h.slot >= joints.size()) return nullptr;
        auto &j = joints[h.slot];
        return j.constraint && j.generation == h.generation ? &j : nullptr;
    }
    sp2_handle handle(const JPH::BodyID &id) const {
        const auto i = id.GetIndex();
        if (i >= bodies.size()) return {};
        const auto &b = bodies[i];
        if (!b.alive || b.id != id) return {};
        return {registration.id, i, b.generation};
    }
};

namespace {
bool valid_config(const sp2_config &c) {
    return c.bodies >= 1 && c.bodies <= max_bodies && c.joints <= max_joints
        && c.events >= 1 && c.events <= max_events
        && bounded(c.gravity_x, 1000) && bounded(c.gravity_y, 1000);
}
bool valid_body(const sp2_body_desc &d) {
    return bounded(d.x, 100000) && bounded(d.y, 100000) && bounded(d.angle, 100000)
        && between(d.half_x, 0.001f, 1000) && between(d.half_y, 0.001f, 1000)
        && between(d.density, 0.01f, 100000) && between(d.friction, 0, 1)
        && between(d.restitution, 0, 1) && between(d.gravity_scale, -100, 100)
        && d.shape <= SP2_CIRCLE && d.motion <= SP2_KINEMATIC
        && bit(d.sensor) && bit(d.ccd) && bit(d.allow_sleep) && bit(d.lock_rotation)
        && (!d.ccd || d.motion == SP2_DYNAMIC);
}
} // namespace

int32_t sp2_create(const sp2_config *config, sp2_world **out) {
    if (!config || !out || !valid_config(*config)) return SP2_ARGUMENT;
    try {
        auto world = std::make_unique<sp2_world>(*config);
        *out = world.release();
        return SP2_OK;
    } catch (...) { return SP2_NATIVE; }
}

void sp2_destroy(sp2_world *world) { delete world; }

int32_t sp2_spawn(sp2_world *world, const sp2_body_desc *desc, sp2_handle *out) {
    if (!world || !desc || !out || !valid_body(*desc)) return SP2_ARGUMENT;
    const auto &d = *desc;
    try {
        JPH::Ref<JPH::ConvexShape> shape;
        if (d.shape == SP2_BOX) {
            const float convex = std::min({0.025f, d.half_x * 0.1f, d.half_y * 0.1f});
            shape = new JPH::BoxShape(JPH::Vec3(d.half_x, d.half_y, 0.5f), convex);
        } else {
            // With both centers plane-locked, a sphere's XY section is a circle.
            shape = new JPH::SphereShape(d.half_x);
        }
        shape->SetDensity(d.density);
        const auto motion = d.motion == SP2_STATIC ? JPH::EMotionType::Static
                          : d.motion == SP2_KINEMATIC ? JPH::EMotionType::Kinematic
                          : JPH::EMotionType::Dynamic;
        JPH::BodyCreationSettings settings(shape, JPH::RVec3(d.x, d.y, 0),
            JPH::Quat::sRotation(JPH::Vec3::sAxisZ(), d.angle), motion,
            motion == JPH::EMotionType::Static ? fixed_layer : moving_layer);
        settings.mAllowedDOFs = d.lock_rotation
            ? (JPH::EAllowedDOFs::TranslationX | JPH::EAllowedDOFs::TranslationY)
            : JPH::EAllowedDOFs::Plane2D;
        settings.mIsSensor = d.sensor != 0;
        settings.mCollideKinematicVsNonDynamic = motion == JPH::EMotionType::Kinematic;
        settings.mMotionQuality = d.ccd ? JPH::EMotionQuality::LinearCast : JPH::EMotionQuality::Discrete;
        settings.mAllowSleeping = d.allow_sleep != 0;
        settings.mFriction = d.friction;
        settings.mRestitution = d.restitution;
        settings.mGravityFactor = d.gravity_scale;
        auto &api = world->system.GetBodyInterface();
        auto *body = api.CreateBody(settings);
        if (!body) return SP2_LIMIT;
        const auto id = body->GetID();
        const auto slot_index = id.GetIndex();
        if (slot_index >= world->bodies.size()) {
            api.DestroyBody(id);
            return SP2_NATIVE;
        }
        auto &slot = world->bodies[slot_index];
        if (slot.alive || slot.generation == std::numeric_limits<uint32_t>::max()) {
            api.DestroyBody(id);
            return SP2_LIMIT;
        }
        ++slot.generation;
        slot.id = id;
        slot.alive = true;
        slot.shape = d.shape;
        slot.motion = d.motion;
        slot.sensor = d.sensor;
        slot.half_x = d.half_x;
        slot.half_y = d.half_y;
        body->SetUserData((uint64_t(slot.generation) << 32) | slot_index);
        api.AddBody(id, d.motion == SP2_STATIC ? JPH::EActivation::DontActivate : JPH::EActivation::Activate);
        *out = {world->registration.id, slot_index, slot.generation};
        return SP2_OK;
    } catch (...) { return SP2_NATIVE; }
}

int32_t sp2_remove(sp2_world *world, const sp2_handle *body) {
    if (!world || !body) return SP2_ARGUMENT;
    auto *slot = world->get(*body);
    if (!slot) return SP2_STALE;
    for (auto &joint : world->joints) {
        if (joint.constraint && (same(joint.a, *body) || same(joint.b, *body))) {
            world->system.RemoveConstraint(joint.constraint);
            joint.constraint = nullptr;
        }
    }
    auto &api = world->system.GetBodyInterface();
    api.RemoveBody(slot->id);
    api.DestroyBody(slot->id);
    slot->alive = false;
    return SP2_OK;
}

int32_t sp2_states(sp2_world *world, const sp2_handle *bodies, sp2_body_state *out, uint32_t count) {
    if (!world || (!bodies && count) || (!out && count) || count > world->bodies.size()) return SP2_ARGUMENT;
    // Validate the entire batch before touching output.
    for (uint32_t i = 0; i < count; ++i) if (!world->get(bodies[i])) return SP2_STALE;
    auto &api = world->system.GetBodyInterface();
    for (uint32_t i = 0; i < count; ++i) {
        const auto &slot = *world->get(bodies[i]);
        JPH::RVec3 p;
        JPH::Quat q;
        JPH::Vec3 v, w;
        api.GetPositionAndRotation(slot.id, p, q);
        api.GetLinearAndAngularVelocity(slot.id, v, w);
        out[i] = {float(p.GetX()), float(p.GetY()), q.GetRotationAngle(JPH::Vec3::sAxisZ()),
                  v.GetX(), v.GetY(), w.GetZ(), float(p.GetZ()), v.GetZ(),
                  uint32_t(api.IsActive(slot.id)), slot.sensor};
    }
    return SP2_OK;
}

int32_t sp2_velocity(sp2_world *world, const sp2_handle *body, float vx, float vy, float spin) {
    if (!world || !body || !bounded(vx, 10000) || !bounded(vy, 10000) || !bounded(spin, 10000)) return SP2_ARGUMENT;
    auto *slot = world->get(*body);
    if (!slot) return SP2_STALE;
    if (slot->motion == SP2_STATIC) return SP2_ARGUMENT;
    auto &api = world->system.GetBodyInterface();
    api.SetLinearVelocity(slot->id, JPH::Vec3(vx, vy, 0));
    api.SetAngularVelocity(slot->id, JPH::Vec3(0, 0, spin));
    return SP2_OK;
}

int32_t sp2_impulse(sp2_world *world, const sp2_handle *body, float x, float y) {
    if (!world || !body || !bounded(x, 1000000) || !bounded(y, 1000000)) return SP2_ARGUMENT;
    auto *slot = world->get(*body);
    if (!slot) return SP2_STALE;
    if (slot->motion != SP2_DYNAMIC) return SP2_ARGUMENT;
    world->system.GetBodyInterface().AddImpulse(slot->id, JPH::Vec3(x, y, 0));
    return SP2_OK;
}

int32_t sp2_awake(sp2_world *world, const sp2_handle *body, uint32_t awake) {
    if (!world || !body || !bit(awake)) return SP2_ARGUMENT;
    auto *slot = world->get(*body);
    if (!slot) return SP2_STALE;
    if (slot->motion == SP2_STATIC) return SP2_ARGUMENT;
    auto &api = world->system.GetBodyInterface();
    if (awake) api.ActivateBody(slot->id);
    else api.DeactivateBody(slot->id);
    return SP2_OK;
}

int32_t sp2_step(sp2_world *world, uint32_t ticks, sp2_step_report *out) {
    if (!world || !out || ticks == 0 || ticks > 16 || world->tick > UINT64_MAX - ticks) return SP2_ARGUMENT;
    world->contacts.begin_batch();
    sp2_step_report report{};
    for (uint32_t n = 0; n < ticks; ++n) {
        world->contacts.set_tick(++world->tick);
        const auto error = world->system.Update(tick_seconds, 1, &world->scratch, &world->jobs);
        ++report.ticks;
        report.update_errors |= uint32_t(error);
        if (error != JPH::EPhysicsUpdateError::None) break;
    }
    world->contacts.finish_batch();
    report.tick = world->tick;
    report.overflow = uint32_t(world->contacts.lost());
    report.contacts = world->contacts.size();
    *out = report;
    return SP2_OK;
}

int32_t sp2_contacts(sp2_world *world, uint32_t offset, sp2_contact *out,
                     uint32_t capacity, uint32_t *written) {
    if (!world || !written || (!out && capacity) || offset > world->contacts.size()) return SP2_ARGUMENT;
    const auto n = std::min(capacity, world->contacts.size() - offset);
    if (n) std::copy_n(world->contacts.data() + offset, n, out);
    *written = n;
    return SP2_OK;
}

int32_t sp2_joint_create(sp2_world *world, const sp2_joint_desc *desc, sp2_handle *out) {
    if (!world || !desc || !out) return SP2_ARGUMENT;
    const auto &d = *desc;
    if (same(d.a, d.b) || d.kind > SP2_HINGE
        || !bounded(d.anchor_ax, 100000) || !bounded(d.anchor_ay, 100000)
        || !bounded(d.anchor_bx, 100000) || !bounded(d.anchor_by, 100000)
        || !std::isfinite(d.min_limit) || !std::isfinite(d.max_limit)
        || d.min_limit > d.max_limit) return SP2_ARGUMENT;
    if (d.kind == SP2_DISTANCE) {
        if (!between(d.min_limit, 0, 100000) || !between(d.max_limit, 0, 100000))
            return SP2_ARGUMENT;
    } else {
        if (!between(d.min_limit, -pi, 0) || !between(d.max_limit, 0, pi)
            || std::abs(d.anchor_ax - d.anchor_bx) > 0.0001f
            || std::abs(d.anchor_ay - d.anchor_by) > 0.0001f) return SP2_ARGUMENT;
    }
    auto *a = world->get(d.a), *b = world->get(d.b);
    if (!a || !b) return SP2_STALE;
    if (a->motion != SP2_DYNAMIC && b->motion != SP2_DYNAMIC) return SP2_ARGUMENT;
    size_t index = 0;
    while (index < world->joints.size() && (world->joints[index].constraint ||
            world->joints[index].generation == std::numeric_limits<uint32_t>::max())) ++index;
    if (index == world->joints.size()) return SP2_LIMIT;

    try {
        JPH::Ref<JPH::Constraint> constraint;
        auto &api = world->system.GetBodyInterface();
        if (d.kind == SP2_DISTANCE) {
            JPH::DistanceConstraintSettings settings;
            settings.mPoint1 = JPH::RVec3(d.anchor_ax, d.anchor_ay, 0);
            settings.mPoint2 = JPH::RVec3(d.anchor_bx, d.anchor_by, 0);
            settings.mMinDistance = d.min_limit;
            settings.mMaxDistance = d.max_limit;
            constraint = api.CreateConstraint(&settings, a->id, b->id);
        } else {
            JPH::HingeConstraintSettings settings;
            settings.mPoint1 = settings.mPoint2 = JPH::RVec3(d.anchor_ax, d.anchor_ay, 0);
            settings.mHingeAxis1 = settings.mHingeAxis2 = JPH::Vec3::sAxisZ();
            settings.mNormalAxis1 = settings.mNormalAxis2 = JPH::Vec3::sAxisX();
            settings.mLimitsMin = d.min_limit;
            settings.mLimitsMax = d.max_limit;
            constraint = api.CreateConstraint(&settings, a->id, b->id);
        }
        if (!constraint) return SP2_NATIVE;
        world->system.AddConstraint(constraint);
        auto &slot = world->joints[index];
        slot.constraint = constraint;
        slot.a = d.a;
        slot.b = d.b;
        ++slot.generation;
        if (a->motion != SP2_STATIC) api.ActivateBody(a->id);
        if (b->motion != SP2_STATIC) api.ActivateBody(b->id);
        *out = {world->registration.id, uint32_t(index), slot.generation};
        return SP2_OK;
    } catch (...) { return SP2_NATIVE; }
}

int32_t sp2_joint_remove(sp2_world *world, const sp2_handle *joint) {
    if (!world || !joint) return SP2_ARGUMENT;
    auto *slot = world->get_joint(*joint);
    if (!slot) return SP2_STALE;
    world->system.RemoveConstraint(slot->constraint);
    slot->constraint = nullptr;
    return SP2_OK;
}

namespace {
class SensorFilter final : public JPH::BodyFilter {
    bool include;
public:
    explicit SensorFilter(bool sensors) : include(sensors) {}
    bool ShouldCollideLocked(const JPH::Body &body) const override { return include || !body.IsSensor(); }
};
} // namespace

int32_t sp2_cast(sp2_world *world, float x, float y, float dx, float dy,
                 float radius, uint32_t include_sensors, sp2_hit *out, uint32_t *found) {
    if (!world || !out || !found || !bounded(x, 100000) || !bounded(y, 100000)
        || !bounded(dx, 100000) || !bounded(dy, 100000) || (dx == 0 && dy == 0)
        || !between(radius, 0, 1000) || (radius > 0 && radius < 0.001f)
        || !bit(include_sensors)) return SP2_ARGUMENT;
    const auto &query = world->system.GetNarrowPhaseQuery();
    const SensorFilter filter(include_sensors != 0);
    const JPH::RVec3 origin(x, y, 0);
    const JPH::Vec3 direction(dx, dy, 0);
    sp2_hit hit{};
    if (radius == 0) {
        const JPH::RRayCast ray(origin, direction);
        JPH::RayCastResult result;
        if (!query.CastRay(ray, result, {}, {}, filter)) { *found = 0; return SP2_OK; }
        hit.body = world->handle(result.mBodyID);
        if (!hit.body.world) return SP2_NATIVE;
        const JPH::RVec3 point = ray.GetPointOnRay(result.mFraction);
        JPH::BodyLockRead lock(world->system.GetBodyLockInterface(), result.mBodyID);
        if (!lock.Succeeded()) return SP2_NATIVE;
        const auto &body = lock.GetBody();
        const auto normal = body.GetWorldSpaceSurfaceNormal(result.mSubShapeID2, point);
        hit.fraction = result.mFraction;
        hit.x = float(point.GetX()); hit.y = float(point.GetY());
        hit.nx = normal.GetX(); hit.ny = normal.GetY();
        hit.sensor = uint32_t(body.IsSensor());
    } else {
        // The stack shape owns its own temporary geometry and never escapes.
        const JPH::SphereShape shape(radius);
        const JPH::RShapeCast cast(&shape, JPH::Vec3::sReplicate(1),
            JPH::RMat44::sTranslation(origin), direction);
        JPH::ShapeCastSettings settings;
        JPH::ClosestHitCollisionCollector<JPH::CastShapeCollector> collector;
        query.CastShape(cast, settings, JPH::RVec3::sZero(), collector, {}, {}, filter);
        if (!collector.HadHit()) { *found = 0; return SP2_OK; }
        const auto &result = collector.mHit;
        hit.body = world->handle(result.mBodyID2);
        if (!hit.body.world) return SP2_NATIVE;
        const auto normal = -result.mPenetrationAxis.NormalizedOr(JPH::Vec3::sZero());
        hit.fraction = result.mFraction;
        hit.x = result.mContactPointOn2.GetX(); hit.y = result.mContactPointOn2.GetY();
        hit.nx = normal.GetX(); hit.ny = normal.GetY();
        hit.sensor = world->bodies[hit.body.slot].sensor;
    }
    if (!between(hit.fraction, 0, 1) || !std::isfinite(hit.x) || !std::isfinite(hit.y)
        || !std::isfinite(hit.nx) || !std::isfinite(hit.ny)) return SP2_NATIVE;
    *out = hit;
    *found = 1;
    return SP2_OK;
}

int32_t sp2_debug_lines(sp2_world *world, sp2_line *out, uint32_t capacity, uint32_t *needed) {
    if (!world || !needed || (!out && capacity)) return SP2_ARGUMENT;
    constexpr uint32_t circle_segments = 24;
    uint32_t total = 0;
    for (const auto &slot : world->bodies)
        if (slot.alive) total += slot.shape == SP2_BOX ? 4 : circle_segments;
    *needed = total;
    if (total > capacity) return SP2_LIMIT;
    auto &api = world->system.GetBodyInterface();
    uint32_t cursor = 0;
    for (uint32_t slot_index = 0; slot_index < world->bodies.size(); ++slot_index) {
        const auto &slot = world->bodies[slot_index];
        if (!slot.alive) continue;
        JPH::RVec3 p;
        JPH::Quat q;
        api.GetPositionAndRotation(slot.id, p, q);
        const sp2_handle h{world->registration.id, slot_index, slot.generation};
        const auto line = [&](JPH::Vec3 a, JPH::Vec3 b) {
            const auto v1 = p + q * a, v2 = p + q * b;
            out[cursor++] = {h, float(v1.GetX()), float(v1.GetY()), float(v2.GetX()), float(v2.GetY())};
        };
        if (slot.shape == SP2_BOX) {
            const JPH::Vec3 corners[] = {
                {-slot.half_x, -slot.half_y, 0}, {slot.half_x, -slot.half_y, 0},
                {slot.half_x, slot.half_y, 0}, {-slot.half_x, slot.half_y, 0}
            };
            for (unsigned i = 0; i < 4; ++i) line(corners[i], corners[(i + 1) % 4]);
        } else {
            const auto point = [&](unsigned i) {
                const float angle = 2 * pi * float(i % circle_segments) / float(circle_segments);
                return JPH::Vec3(slot.half_x * std::cos(angle), slot.half_x * std::sin(angle), 0);
            };
            for (unsigned i = 0; i < circle_segments; ++i) line(point(i), point(i + 1));
        }
    }
    return SP2_OK;
}

int32_t sp2_teleport(sp2_world *world, const sp2_handle *body, float x, float y, float angle,
                     uint32_t reset_velocity) {
    if (!world || !body || !bounded(x, 100000) || !bounded(y, 100000)
        || !bounded(angle, 100000) || !bit(reset_velocity)) return SP2_ARGUMENT;
    auto *slot = world->get(*body);
    if (!slot) return SP2_STALE;
    auto &api = world->system.GetBodyInterface();
    api.SetPositionAndRotation(slot->id, JPH::RVec3(x, y, 0),
        JPH::Quat::sRotation(JPH::Vec3::sAxisZ(), angle),
        slot->motion == SP2_STATIC ? JPH::EActivation::DontActivate : JPH::EActivation::Activate);
    if (reset_velocity && slot->motion != SP2_STATIC) {
        api.SetLinearVelocity(slot->id, JPH::Vec3::sZero());
        api.SetAngularVelocity(slot->id, JPH::Vec3::sZero());
    }
    return SP2_OK;
}
