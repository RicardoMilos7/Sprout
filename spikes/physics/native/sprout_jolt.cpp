#include "sprout_jolt.h"
#include <Jolt/Jolt.h>
#include <Jolt/RegisterTypes.h>
#include <Jolt/Core/Factory.h>
#include <Jolt/Core/JobSystemSingleThreaded.h>
#include <Jolt/Core/TempAllocator.h>
#include <Jolt/Physics/Body/BodyCreationSettings.h>
#include <Jolt/Physics/Collision/BroadPhase/BroadPhaseLayerInterfaceTable.h>
#include <Jolt/Physics/Collision/BroadPhase/ObjectVsBroadPhaseLayerFilterTable.h>
#include <Jolt/Physics/Collision/ObjectLayerPairFilterTable.h>
#include <Jolt/Physics/Collision/Shape/BoxShape.h>
#include <Jolt/Physics/PhysicsSystem.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <mutex>

#ifndef __cpp_exceptions
extern "C" void sprout_web_statics();
extern "C" void sprout_web_run(void (*run)(void *), void *argument);
#endif

namespace {
constexpr uint32_t max_boxes = 64;
constexpr JPH::ObjectLayer fixed = 0, moving = 1;
static_assert(sizeof(sprout_drop_sample) == 12 && offsetof(sprout_drop_sample, sleeping) == 8);

// An isolated spike owns Jolt's registry, including during teardown. Serializing
// calls also makes concurrent callers safe without ever invoking Carrot from Jolt.
std::mutex registry_mutex;
class Registration {
    JPH::Factory factory;
public:
    Registration() {
        JPH::Factory::sInstance = &factory;
    }
    ~Registration() {
        JPH::UnregisterTypes();
        JPH::Factory::sInstance = nullptr;
    }
};

// The floor occupies slot 0. Remove/destroy every successfully added body,
// including on a failed creation or a partial physics update.
struct Bodies {
    JPH::BodyInterface &api;
    std::array<JPH::BodyID, max_boxes + 1> ids{};
    uint32_t used = 0;
    bool add(const JPH::BodyCreationSettings &settings, JPH::EActivation activation) {
        const auto id = api.CreateAndAddBody(settings, activation);
        if (id.IsInvalid()) return false;
        ids[used++] = id;
        return true;
    }
    ~Bodies() {
        while (used > 0) {
            const auto id = ids[--used];
            api.RemoveBody(id);
            api.DestroyBody(id);
        }
    }
};

int32_t simulate(uint32_t count, uint32_t ticks, float initial_y, sprout_drop_sample &out) {
    std::lock_guard<std::mutex> lock(registry_mutex);
    if (JPH::Factory::sInstance != nullptr) return SPROUT_DROP_ENGINE;
    JPH::RegisterDefaultAllocator();
    Registration registration;
    JPH::RegisterTypes();
    JPH::ObjectLayerPairFilterTable pairs(2);
    pairs.EnableCollision(fixed, moving);
    pairs.EnableCollision(moving, moving);
    JPH::BroadPhaseLayerInterfaceTable layers(2, 2);
    layers.MapObjectToBroadPhaseLayer(fixed, JPH::BroadPhaseLayer(0));
    layers.MapObjectToBroadPhaseLayer(moving, JPH::BroadPhaseLayer(1));
    JPH::ObjectVsBroadPhaseLayerFilterTable broad(layers, 2, pairs, 2);
    JPH::TempAllocatorMalloc scratch;
    JPH::JobSystemSingleThreaded jobs(JPH::cMaxPhysicsJobs);
    JPH::PhysicsSystem world;
    world.Init(max_boxes + 1, 0, 2048, 1024, layers, broad, pairs);
    world.SetGravity(JPH::Vec3(0, -9.81f, 0));
    Bodies bodies{world.GetBodyInterface()};

    // Each grid cell spans two metres; even the outermost boxes start above
    // the floor, without touching neighbours. Box centers settle at ~0.5 m.
    JPH::RefConst<JPH::Shape> floor = new JPH::BoxShape(JPH::Vec3(10, 0.5f, 10));
    JPH::RefConst<JPH::Shape> box = new JPH::BoxShape(JPH::Vec3::sReplicate(0.5f));
    if (!bodies.add({floor, JPH::RVec3(0, -0.5f, 0), JPH::Quat::sIdentity(),
                     JPH::EMotionType::Static, fixed}, JPH::EActivation::DontActivate))
        return SPROUT_DROP_ENGINE;
    for (uint32_t i = 0; i < count; ++i) {
        const JPH::RVec3 p(float(i % 8) * 2 - 7, initial_y + float(i) * 0.125f,
                           float(i / 8) * 2 - 7);
        if (!bodies.add({box, p, JPH::Quat::sIdentity(), JPH::EMotionType::Dynamic, moving},
                        JPH::EActivation::Activate))
            return SPROUT_DROP_ENGINE;
    }
    for (uint32_t i = 0; i < ticks; ++i) {
        if (world.Update(1.0f / 60.0f, 1, &scratch, &jobs) != JPH::EPhysicsUpdateError::None)
            return SPROUT_DROP_ENGINE;
    }
    sprout_drop_sample sample{};
    for (uint32_t i = 1; i < bodies.used; ++i) {
        const auto id = bodies.ids[i];
        const float y = float(bodies.api.GetCenterOfMassPosition(id).GetY());
        if (!std::isfinite(y)) return SPROUT_DROP_ENGINE;
        sample.lowest_y = i == 1 ? y : std::min(sample.lowest_y, y);
        sample.highest_y = i == 1 ? y : std::max(sample.highest_y, y);
        if (!bodies.api.IsActive(id)) ++sample.sleeping;
    }
    out = sample;
    return SPROUT_DROP_OK;
}
} // namespace

int32_t sprout_jolt_drop(uint32_t count, uint32_t ticks, float initial_y, sprout_drop_sample *out) {
    if (!out || count == 0 || count > max_boxes || ticks > 600 ||
        !std::isfinite(initial_y) || initial_y < 1.0f || initial_y > 32.0f)
        return SPROUT_DROP_ARGUMENT;
#ifdef __cpp_exceptions
    // Never propagate an exception across the C ABI.
    try { return simulate(count, ticks, initial_y, *out); }
    catch (...) { return SPROUT_DROP_ENGINE; }
#else // The browser build has none, and nothing there runs before main (web/build.py).
    sprout_web_statics();
    struct Call { uint32_t count, ticks; float initial_y; sprout_drop_sample *out; int32_t status; };
    Call call{count, ticks, initial_y, out, SPROUT_DROP_ENGINE};
    sprout_web_run([](void *argument) {
        Call &it = *static_cast<Call *>(argument);
        it.status = simulate(it.count, it.ticks, it.initial_y, *it.out);
    }, &call);
    return call.status;
#endif
}
