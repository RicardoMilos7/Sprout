#include "world2d.h"
#include "world3d.h"
#include <Jolt/Jolt.h>
#include <Jolt/RegisterTypes.h>
#include <Jolt/Core/Factory.h>
#include <Jolt/Core/FPException.h>
#include <Jolt/Core/FixedSizeFreeList.h>
#include <Jolt/Core/JobSystemWithBarrier.h>
#include <Jolt/Core/JobSystemSingleThreaded.h>
#include <Jolt/Core/TempAllocator.h>
#include <Jolt/Physics/Body/BodyCreationSettings.h>
#include <Jolt/Physics/Body/BodyLock.h>
#include <Jolt/Physics/Body/BodyLockMulti.h>
#include <Jolt/Physics/Collision/CollisionDispatch.h>
#include <Jolt/Physics/Character/CharacterVirtual.h>
#include <Jolt/Physics/Collision/BroadPhase/BroadPhaseLayerInterfaceTable.h>
#include <Jolt/Physics/Collision/BroadPhase/ObjectVsBroadPhaseLayerFilterTable.h>
#include <Jolt/Physics/Collision/CastResult.h>
#include <Jolt/Physics/Collision/CollisionCollectorImpl.h>
#include <Jolt/Physics/Collision/ContactListener.h>
#include <Jolt/Physics/Collision/ObjectLayerPairFilterTable.h>
#include <Jolt/Physics/Collision/RayCast.h>
#include <Jolt/Physics/Collision/Shape/BoxShape.h>
#include <Jolt/Physics/Collision/Shape/CapsuleShape.h>
#include <Jolt/Physics/Collision/Shape/SphereShape.h>
#include <Jolt/Physics/Collision/Shape/ConvexHullShape.h>
#include <Jolt/Physics/Collision/Shape/MeshShape.h>
#include <Jolt/Physics/Collision/Shape/RotatedTranslatedShape.h>
#include <Jolt/Physics/Collision/Shape/StaticCompoundShape.h>
#include <Jolt/Physics/Collision/ShapeCast.h>
#include <Jolt/Physics/Constraints/DistanceConstraint.h>
#include <Jolt/Physics/Constraints/HingeConstraint.h>
#include <Jolt/Physics/Constraints/FixedConstraint.h>
#include <Jolt/Physics/PhysicsSystem.h>
#include <algorithm>
#include <atomic>
#include <array>
#include <condition_variable>
#include <thread>
#include <cmath>
#if defined(SPROUT_JOLT_ALLOC_SITES)
#include <cstdio>
#endif
#include <cstddef>
#include <cstring>
#include <limits>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <tuple>
#include <vector>

// Named private implementation namespace prevents opaque C wrapper classes
// from acquiring TU-local base/member types; library visibility stays hidden.
namespace sprout_jolt_detail {}
using namespace sprout_jolt_detail;

namespace sprout_jolt_detail {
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

// Diagnostic Jolt allocator counters. The wrapped allocators preserve exactly
// Jolt's normal allocation/reallocation/free contracts. Atomic relaxed counters
// remain safe if Jolt later dispatches dependency jobs on multiple engine workers.
std::atomic<uint64_t> alloc_requests{0}, alloc_bytes{0};
JPH::AllocateFunction default_alloc = nullptr;
JPH::ReallocateFunction default_realloc = nullptr;
JPH::AlignedAllocateFunction default_aligned_alloc = nullptr;
#if defined(SPROUT_JOLT_ALLOC_SITES)
// Opt-in Linux development instrumentation. Fixed storage only; output never
// enters timed samples. Do not compare latency with this mutex/PC probe enabled.
struct AllocationSite { uintptr_t address=0;uint64_t calls=0,bytes=0;unsigned kind=0; };
std::array<AllocationSite,256> sites{};
std::mutex site_mutex;
uint64_t untracked_calls=0,untracked_bytes=0;
void profile_site(void *pc,size_t size,unsigned kind) {
    std::lock_guard<std::mutex> lock(site_mutex);
    const auto address=reinterpret_cast<uintptr_t>(pc);
    for (auto &site : sites) if (!site.address || (site.address==address && site.kind==kind)) {
        site.address=address;site.kind=kind;++site.calls;site.bytes+=size;return;
    }
    ++untracked_calls;untracked_bytes+=size;
}
void profile_dump() {
    std::lock_guard<std::mutex> lock(site_mutex);
    std::fprintf(stderr,"ALLOC_SITE_INTERVAL address calls bytes kind(0=allocate,1=reallocate,2=aligned)\n");
    for (auto &site : sites) if (site.address) {
        std::fprintf(stderr,"0x%llx %llu %llu %u\n",(unsigned long long)site.address,(unsigned long long)site.calls,(unsigned long long)site.bytes,site.kind);
        site={};
    }
    std::fprintf(stderr,"untracked %llu %llu\n",(unsigned long long)untracked_calls,(unsigned long long)untracked_bytes);
    untracked_calls=untracked_bytes=0;
}
#define SPROUT_ALLOC_SITE(result,size,kind) if (result) profile_site(__builtin_extract_return_addr(__builtin_return_address(0)),size,kind)
#else
#define SPROUT_ALLOC_SITE(result,size,kind) ((void)0)
#endif
void record_alloc(void *result, size_t size) {
    if (result) {
        alloc_requests.fetch_add(1, std::memory_order_relaxed);
        alloc_bytes.fetch_add(size, std::memory_order_relaxed);
    }
}
void *count_alloc(size_t size) {
    void *result = default_alloc(size);
    record_alloc(result, size);
    SPROUT_ALLOC_SITE(result,size,0);
    return result;
}
void *count_realloc(void *old, size_t previous, size_t size) {
    void *result = default_realloc(old, previous, size);
    record_alloc(result, size);
    SPROUT_ALLOC_SITE(result,size,1);
    return result;
}
void *count_aligned_alloc(size_t size, size_t alignment) {
    void *result = default_aligned_alloc(size, alignment);
    record_alloc(result, size);
    SPROUT_ALLOC_SITE(result,size,2);
    return result;
}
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
            default_alloc = JPH::Allocate;
            default_realloc = JPH::Reallocate;
            default_aligned_alloc = JPH::AlignedAllocate;
            JPH::Allocate = count_alloc;
            JPH::Reallocate = count_realloc;
            JPH::AlignedAllocate = count_aligned_alloc;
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
            JPH::RegisterDefaultAllocator();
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

} // namespace sprout_jolt_detail

#include "contact_queue.h"

namespace sprout_jolt_detail {
using Contacts = ContactQueue<sp2_contact, Geometry2D>;

// Jolt allocates its configured contact constraints as one large temporary
// block per Update. Learn the real peak during warmup; retain the enlarged
// arena rather than allocating/freeing hundreds of megabytes every frame.
// Fallback remains available for exceptionally large scenes; allocation
// telemetry exposes any subsequent requests, so a failed budget stays visible.
class ScratchArena final : public JPH::TempAllocator {
    std::unique_ptr<JPH::TempAllocatorImpl> arena;
    JPH::TempAllocatorMalloc fallback;
    size_t usage = 0, peak = 0;
    static constexpr size_t quantum = 1024U * 1024U;
    static constexpr size_t ceiling = 384U * quantum;
    static size_t aligned(size_t n) {
        return (n + JPH_RVECTOR_ALIGNMENT - 1) & ~(size_t(JPH_RVECTOR_ALIGNMENT) - 1);
    }
public:
    explicit ScratchArena(uint32_t size) : arena(std::make_unique<JPH::TempAllocatorImpl>(size)) {}
    void *Allocate(JPH::uint size) override {
        if (!size) return nullptr;
        usage += aligned(size);
        peak = std::max(peak, usage);
        return arena->CanAllocate(size) ? arena->Allocate(size) : fallback.Allocate(size);
    }
    void Free(void *address, JPH::uint size) override {
        if (!address) return;
        usage -= aligned(size);
        if (arena->OwnsMemory(address)) arena->Free(address, size);
        else fallback.Free(address, size);
    }
    size_t reserved_size() const { return arena->GetSize(); }
    void retain_peak() {
        // PhysicsSystem.Update has joined all temporary allocations at this
        // point. Do not resize a live arena or weaken the fallback bound.
        if (usage != 0 || !arena->IsEmpty()) return;
        const size_t needed = std::min(ceiling, (peak + quantum - 1) / quantum * quantum);
        if (needed > arena->GetSize()) {
            try { arena = std::make_unique<JPH::TempAllocatorImpl>(uint32_t(needed)); }
            catch (...) { /* Keep the old arena; native counters show fallback. */ }
        }
        peak = 0;
    }
};

// Adapt Jolt's dependency jobs to Sprout's persistent engine OS workers.
// One engine token coordinates Update, the others execute ready native jobs
// until the barrier is complete. No new threads and no calls into Carrot
// originate here. A fixed ring retains one Jolt reference per queued job.
thread_local bool on_engine_pump = false;

class EngineJobs final : public JPH::JobSystemWithBarrier {
    using Available = JPH::FixedSizeFreeList<Job>;
    Available available;
    std::array<Job *, JPH::cMaxPhysicsJobs> ready{};
    size_t head = 0, tail = 0, count = 0;
    mutable std::mutex mutex;
    std::condition_variable cv;
    bool stopping = true;
    std::atomic<int> concurrency{1};
    std::atomic<uint32_t> traced_worker_jobs{0};
    bool trace = false;
public:
    EngineJobs() : JobSystemWithBarrier(JPH::cMaxPhysicsBarriers) {
        available.Init(JPH::cMaxPhysicsJobs, JPH::cMaxPhysicsJobs);
    }
    bool prepare(int workers, bool trace_workers) {
        std::lock_guard<std::mutex> lock(mutex);
        if (!stopping || count) return false;
        head = tail = count = 0;
        concurrency.store(workers, std::memory_order_relaxed);
        traced_worker_jobs.store(0, std::memory_order_relaxed);
        trace = trace_workers;
        stopping = false;
        return true;
    }
    int GetMaxConcurrency() const override {
        return concurrency.load(std::memory_order_relaxed);
    }
    JobHandle CreateJob(const char *name, JPH::ColorArg color, const JobFunction &function,
                        JPH::uint32 dependencies) override {
        // Optional diagnostic (not used in timed runs). Count a job when
        // its function actually executes on a pump, not when a stale ready
        // reference for an already-finished job is merely dequeued.
        JobFunction observed;
        if (trace) {
            observed = [this, function] {
                if (on_engine_pump) traced_worker_jobs.fetch_add(1, std::memory_order_relaxed);
                function();
            };
        }
        const auto &operation = trace ? observed : function;
        JPH::uint32 index;
        do {
            index = available.ConstructObject(name, color, this, operation, dependencies);
            if (index == Available::cInvalidObjectIndex) std::this_thread::yield();
        } while (index == Available::cInvalidObjectIndex);
        Job *job = &available.Get(index);
        JobHandle handle(job);
        if (!dependencies) QueueJob(job);
        return handle;
    }
    void FreeJob(Job *job) override { available.DestructObject(job); }
    void QueueJob(Job *job) override {
        job->AddRef();
        bool queued=false;
        {
            std::lock_guard<std::mutex> lock(mutex);
            // A retained ready reference prevents slot reuse. The fallback
            // never drops work even if an unusual dependency graph saturates.
            if (count < ready.size()) {
                ready[tail]=job;tail=(tail+1)%ready.size();++count;queued=true;
            }
        }
        if (queued) cv.notify_one();
        else { job->Execute();job->Release(); }
    }
    void QueueJobs(Job **batch, JPH::uint count_jobs) override {
        // Jolt releases dependency sets in groups. Publish the entire
        // currently fitting group under one lock, notify after unlocking,
        // and preserve the ordinary bounded fallback for any remainder.
        JPH::uint i=0;
        {
            std::lock_guard<std::mutex> lock(mutex);
            while (i<count_jobs && count<ready.size()) {
                auto *job=batch[i++];job->AddRef();
                ready[tail]=job;tail=(tail+1)%ready.size();++count;
            }
        }
        if (i==1) cv.notify_one();
        else if (i>1) cv.notify_all();
        for (;i<count_jobs;++i) QueueJob(batch[i]);
    }
    void pump() {
        for (;;) {
            Job *job;
            {
                std::unique_lock<std::mutex> lock(mutex);
                cv.wait(lock, [&] { return count || stopping; });
                if (!count) return;
                job = ready[head];
                ready[head] = nullptr;
                head = (head + 1) % ready.size();
                --count;
            }
            // Jolt's barrier may already have executed this job. Execute
            // atomically recognizes completed jobs; release our queued ref.
            job->Execute();
            job->Release();
        }
    }
    void finish() {
        {
            std::lock_guard<std::mutex> lock(mutex);
            stopping = true;
        }
        cv.notify_all();
        pump(); // Coordinator drains any remaining ready references too.
    }
    uint32_t worker_jobs() const { return traced_worker_jobs.load(std::memory_order_relaxed); }
    bool drained() const {
        std::lock_guard<std::mutex> lock(mutex);
        return stopping && count == 0;
    }
};

struct BodySlot {
    JPH::BodyID id;
    uint32_t generation = 0;
    bool alive = false;
    bool retired = false;  // hold native ID until ContactRemoved is delivered
    uint32_t motion = SP2_STATIC, shape = SP2_BOX, sensor = 0;
    uint32_t mesh_triangles = 0;
    float half_x = 0, half_y = 0;
};
struct JointSlot {
    JPH::Ref<JPH::Constraint> constraint;
    sp2_handle a{}, b{};
    uint32_t generation = 0;
};
} // namespace sprout_jolt_detail

namespace sprout_jolt_detail {
sp2_limits default_limits(uint32_t bodies) {
    return {std::max(1024U,bodies*32U),std::max(1024U,bodies*24U),1024U*1024U+bodies*8192U};
}
bool valid_limits(const sp2_limits &l) {
    return l.max_body_pairs>=1024U && l.max_body_pairs<=262144U
        && l.max_contact_constraints>=1024U && l.max_contact_constraints<=196608U
        && l.scratch_initial_bytes>=1024U*1024U && l.scratch_initial_bytes<=384U*1024U*1024U;
}
}

namespace sprout_jolt_detail {
struct CharacterSlot {
    JPH::Ref<JPH::CharacterVirtual> character;
    uint32_t generation = 0;
    float step_up = 0, stick_down = 0;
    JPH::Vec3 effective_velocity = JPH::Vec3::sZero();
};
class CharacterLayers final : public JPH::CharacterContactListener {
public:
    const JPH::PhysicsSystem *system = nullptr;
    // A one-way tile carries whose feet are not under its top, straight below or
    // above them. The feet are where the character was before this move.
    bool OnContactValidate(const JPH::CharacterVirtual *who,const JPH::BodyID &id,const JPH::SubShapeID &leaf) override {
        // Characters move between two steps, when nothing else uses a body.
        const auto *body=system->GetBodyLockInterfaceNoLock().TryGetBody(id);
        if (!body || !is_one_way(*body,leaf)) return true;
        JPH::SubShapeID rest;
        const auto shape=body->GetTransformedShape().GetSubShapeTransformedShape(leaf,rest);
        const auto bounds=shape.GetWorldSpaceBounds();
        const auto feet=who->GetPosition();
        const float inset=std::min(.001f,bounds.GetExtent().GetX());
        const float x=std::clamp(float(feet.GetX()),bounds.mMin.GetX()+inset,bounds.mMax.GetX()-inset);
        const float height=bounds.mMax.GetY()-bounds.mMin.GetY()+2.0f;
        JPH::RayCastResult top;
        const JPH::RRayCast down(JPH::RVec3(x,bounds.mMax.GetY()+1.0f,0),JPH::Vec3(0,-height,0));
        if (!shape.CastRay(down,top)) return true;
        return float(feet.GetY())>=float(down.GetPointOnRay(top.mFraction).GetY())-who->GetCharacterPadding();
    }
    bool OnCharacterContactValidate(const JPH::CharacterVirtual *a,const JPH::CharacterVirtual *b,const JPH::SubShapeID &) override {
        const uint64_t x=a->GetUserData(), y=b->GetUserData();
        return (uint32_t(x>>32) & uint32_t(y)) && (uint32_t(y>>32) & uint32_t(x));
    }
};
// Default bodies keep Jolt's null group filter. If either body opts into a
// mask, Jolt asks the non-null filter before contacts (including CCD).
// Do not consume Body::userData: it is reserved for generational handles.
class MaskGroup final : public JPH::GroupFilter {
public:
    static uint32_t layers(const JPH::CollisionGroup &g) { return g.GetGroupFilter() ? g.GetGroupID() : 1U; }
    static uint32_t mask(const JPH::CollisionGroup &g) { return g.GetGroupFilter() ? g.GetSubGroupID() : UINT32_MAX; }
    static bool matches(const JPH::CollisionGroup &g,uint32_t member,uint32_t accept) {
        return (layers(g) & accept) != 0 && (mask(g) & member) != 0;
    }
    bool CanCollide(const JPH::CollisionGroup &a,const JPH::CollisionGroup &b) const override {
        return matches(a,layers(b),mask(b));
    }
};
} // namespace sprout_jolt_detail

template<class Queue>
struct NativeWorld {
    // Registration precedes all Jolt allocations and outlives every object.
    Registration registration;
    JPH::Ref<MaskGroup> filter = new MaskGroup();
    JPH::ObjectLayerPairFilterTable pairs{2};
    JPH::BroadPhaseLayerInterfaceTable layers{2, 2};
    std::unique_ptr<JPH::ObjectVsBroadPhaseLayerFilterTable> broad;
    sp2_limits limits;
    Queue contacts;
    ScratchArena scratch;
    JPH::JobSystemSingleThreaded jobs{JPH::cMaxPhysicsJobs};
    EngineJobs engine_jobs;
    uint32_t parallel_workers = 0, parallel_ticks = 0;
    std::array<std::atomic<bool>,16> entered{};
    std::atomic<uint32_t> workers_done{0};
    sp2_step_report parallel_report{};
    JPH::PhysicsSystem system;
    std::vector<BodySlot> bodies;
    std::vector<JointSlot> joints;
    std::vector<uint32_t> retired_slots;
    // Lazily allocate the bounded roster on first character. Pure rigid-body
    // worlds do not pay for 256 unused geometry/controller records.
    std::vector<CharacterSlot> characters;
    JPH::CharacterVsCharacterCollisionSimple character_collisions;
    CharacterLayers character_layers;
    uint32_t next_character_id=1;
    CharacterSlot *character(const sp2_handle &h) {
        if (h.world!=registration.id || h.slot>=characters.size()) return nullptr;
        auto &slot=characters[h.slot];
        return slot.character && slot.generation==h.generation ? &slot : nullptr;
    }

    uint64_t tick = 0;
    uint32_t mesh_triangles = 0;

    explicit NativeWorld(const sp2_config &c, float gravity_z = 0)
        : NativeWorld(c, default_limits(c.bodies), gravity_z) {}
    NativeWorld(const sp2_config &c,const sp2_limits &capacity,float gravity_z = 0)
        : limits(capacity), contacts(registration.id,c.events,capacity.max_contact_constraints),
          scratch(capacity.scratch_initial_bytes),
          bodies(c.bodies), joints(c.joints) {
        pairs.EnableCollision(fixed_layer, moving_layer);
        pairs.EnableCollision(moving_layer, moving_layer);
        layers.MapObjectToBroadPhaseLayer(fixed_layer, JPH::BroadPhaseLayer(0));
        layers.MapObjectToBroadPhaseLayer(moving_layer, JPH::BroadPhaseLayer(1));
        broad = std::make_unique<JPH::ObjectVsBroadPhaseLayerFilterTable>(layers, 2, pairs, 2);
        system.Init(c.bodies,0,limits.max_body_pairs,limits.max_contact_constraints,layers,*broad,pairs);
        system.SetGravity(JPH::Vec3(c.gravity_x, c.gravity_y, gravity_z));
        retired_slots.reserve(c.bodies);
        system.SetContactListener(&contacts);
        character_layers.system = &system;
    }
    ~NativeWorld() {
        for (auto &slot : characters) if (slot.character) {
            character_collisions.Remove(slot.character);
            slot.character = nullptr;
        }
        system.SetContactListener(nullptr);
        for (auto &joint : joints) {
            if (joint.constraint) {
                system.RemoveConstraint(joint.constraint);
                joint.constraint = nullptr;
            }
        }
        auto &api = system.GetBodyInterface();
        for (auto &body : bodies) {
            if (body.alive) api.RemoveBody(body.id);
            if (body.alive || body.retired) api.DestroyBody(body.id);
        }
    }
    sp2_resources resources() const {
        return {limits.max_body_pairs,limits.max_contact_constraints,uint64_t(scratch.reserved_size()),contacts.reserved_bytes()};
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

struct sp2_world final : NativeWorld<Contacts> {
    static constexpr bool planar = true;
    using NativeWorld<Contacts>::NativeWorld;
};

namespace sprout_jolt_detail {
bool valid_config(const sp2_config &c) {
    return c.bodies >= 1 && c.bodies <= max_bodies && c.joints <= max_joints
        && c.events >= 1 && c.events <= max_events
        && bounded(c.gravity_x, 1000) && bounded(c.gravity_y, 1000);
}
bool valid_body(const sp2_body_desc &d) {
    return bounded(d.x, 100000) && bounded(d.y, 100000) && bounded(d.angle, 100000)
        && between(d.half_x, 0.001f, 1000) && between(d.half_y, d.shape == SP2_CAPSULE ? 0.0f : 0.001f, 1000)
        && between(d.density, 0.01f, 100000) && between(d.friction, 0, 1)
        && between(d.restitution, 0, 1) && between(d.gravity_scale, -100, 100)
        && d.shape <= SP2_CAPSULE && d.motion <= SP2_KINEMATIC
        && bit(d.sensor) && bit(d.ccd) && bit(d.allow_sleep) && bit(d.lock_rotation)
        && (!d.ccd || d.motion == SP2_DYNAMIC);
}
} // namespace sprout_jolt_detail

int32_t sp2_create(const sp2_config *config, sp2_world **out) {
    if (!config || !out || !valid_config(*config)) return SP2_ARGUMENT;
    try {
        auto world = std::make_unique<sp2_world>(*config);
        *out = world.release();
        return SP2_OK;
    } catch (...) { return SP2_NATIVE; }
}

int32_t sp2_create_tuned(const sp2_config *config,const sp2_limits *limits,sp2_world **out) {
    if (!config || !limits || !out || !valid_config(*config) || !valid_limits(*limits)) return SP2_ARGUMENT;
    try { *out=new sp2_world(*config,*limits);return SP2_OK; }
    catch (...) { return SP2_NATIVE; }
}
int32_t sp2_resource_stats(sp2_world *world,sp2_resources *out) {
    if (!world || !out || world->parallel_workers) return SP2_ARGUMENT;
    *out=world->resources();return SP2_OK;
}
void sp2_destroy(sp2_world *world) { delete world; }

namespace sprout_jolt_detail {
JPH::Body *make_body2d(JPH::BodyInterface &api,const sp2_body_desc &d) {
    JPH::Ref<JPH::ConvexShape> shape;
    if (d.shape == SP2_BOX) {
        const float convex = std::min({0.025f, d.half_x * 0.1f, d.half_y * 0.1f});
        shape = new JPH::BoxShape(JPH::Vec3(d.half_x, d.half_y, 0.5f), convex);
    } else if (d.shape == SP2_CAPSULE && d.half_y > 0) {
        shape = new JPH::CapsuleShape(d.half_y, d.half_x);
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
    return api.CreateBody(settings);
}
void primitive_slot2d(BodySlot &slot,const sp2_body_desc &d) {
    slot.shape=d.shape;slot.motion=d.motion;slot.sensor=d.sensor;slot.mesh_triangles=0;
    slot.half_x=d.half_x;slot.half_y=d.half_y;
}

// Sleeping bodies do not notice that what they lie on went away.
template<class World>
void wake_around(World *world,JPH::AABox bounds) {
    bounds.ExpandBy(JPH::Vec3::sReplicate(0.1f));
    world->system.GetBodyInterface().ActivateBodiesInAABox(bounds, {}, {});
}
// Jolt can add a group of already-created bodies to its broadphase much
// more efficiently than N independent additions. The logical handle table
// is committed only after all recoverable admission checks and native bulk
// finalization succeed; original descriptor ordering is never reshuffled.
template<class World,class Desc,class Validate,class Make,class Metadata>
int32_t spawn_primitive_batch(World *world,const Desc *descs,uint32_t count,sp2_handle *out,
    Validate validate,Make make,Metadata metadata) {
    if (!world || world->parallel_workers || (!descs && count) || (!out && count)) return SP2_ARGUMENT;
    if (!count) return SP2_OK;
    if (count>world->bodies.size()) return SP2_LIMIT;
    for (uint32_t i=0;i<count;++i) if (!validate(descs[i])) return SP2_ARGUMENT;
    const auto available=std::count_if(world->bodies.begin(),world->bodies.end(),[](const BodySlot &slot) {
        return !slot.alive && !slot.retired && slot.generation!=UINT32_MAX;
    });
    if (size_t(available)<count) return SP2_LIMIT;
    auto &api=world->system.GetBodyInterface();
    std::vector<JPH::Body *> original;
    std::vector<JPH::BodyID> broadphase_ids;
    auto rollback=[&] {
        while (!original.empty()) {
            auto *body=original.back();original.pop_back();
            const auto id=body->GetID();
            if (api.IsAdded(id)) api.RemoveBody(id);
            api.DestroyBody(id);
        }
    };
    try {
        original.reserve(count);broadphase_ids.reserve(count);
        for (uint32_t i=0;i<count;++i) {
            auto *body=make(api,descs[i]);
            if (!body) { rollback();return SP2_LIMIT; }
            original.push_back(body);
            const auto id=body->GetID();const auto slot_index=id.GetIndex();
            if (slot_index>=world->bodies.size()) { rollback();return SP2_NATIVE; }
            const auto &slot=world->bodies[slot_index];
            if (slot.alive || slot.retired || slot.generation==UINT32_MAX) { rollback();return SP2_LIMIT; }
            body->SetUserData((uint64_t(slot.generation+1U)<<32)|slot_index);
            broadphase_ids.push_back(id);
        }
        // Prepare may rearrange IDs; Finalize must receive that exact array.
        // Activation skips static bodies by Jolt's BodyManager contract.
        auto prepared=api.AddBodiesPrepare(broadphase_ids.data(),int(count));
        api.AddBodiesFinalize(broadphase_ids.data(),int(count),prepared,JPH::EActivation::Activate);
        for (uint32_t i=0;i<count;++i) {
            const auto id=original[i]->GetID();const auto slot_index=id.GetIndex();
            auto &slot=world->bodies[slot_index];
            ++slot.generation;slot.id=id;slot.alive=true;metadata(slot,descs[i]);
            out[i]={world->registration.id,slot_index,slot.generation};
        }
        return SP2_OK;
    } catch (...) {
        // Native allocation failure before publication: destroy all complete
        // created bodies. Jolt's internal fatal OOM policy is not overridable.
        rollback();return SP2_NATIVE;
    }
}
} // namespace sprout_jolt_detail

namespace sprout_jolt_detail {
// Give a created body a handle and put it into the world.
int32_t admit_body2d(sp2_world *world,JPH::BodyInterface &api,JPH::Body *body,const sp2_body_desc &d,sp2_handle *out) {
    const auto id = body->GetID();
    const auto slot_index = id.GetIndex();
    if (slot_index >= world->bodies.size()) {
        api.DestroyBody(id);
        return SP2_NATIVE;
    }
    auto &slot = world->bodies[slot_index];
    if (slot.alive || slot.retired || slot.generation == std::numeric_limits<uint32_t>::max()) {
        api.DestroyBody(id);
        return SP2_LIMIT;
    }
    ++slot.generation;
    slot.id = id;
    slot.alive = true;
    primitive_slot2d(slot,d);
    body->SetUserData((uint64_t(slot.generation) << 32) | slot_index);
    api.AddBody(id, d.motion == SP2_STATIC ? JPH::EActivation::DontActivate : JPH::EActivation::Activate);
    *out = {world->registration.id, slot_index, slot.generation};
    return SP2_OK;
}
constexpr uint32_t max_tiles=1048576, max_corners=32;
bool valid_tiles(const sp2_tile *tiles,uint32_t count,const float *points,uint32_t point_count) {
    if (!tiles || !points || !count || count>max_tiles || point_count>max_tiles*max_corners) return false;
    for (uint32_t i=0;i<count;++i) {
        const auto &t=tiles[i];
        if (t.count<3 || t.count>max_corners || !bit(t.one_way) || t.first>point_count || t.count>point_count-t.first) return false;
    }
    for (uint32_t i=0;i<point_count*2;++i) if (!bounded(points[i],100000)) return false;
    return true;
}
// Every tile is one unit thick, like the other bodies of a plane. Null when a
// tile has no area or Jolt refuses the shape.
JPH::RefConst<JPH::Shape> tile_shape(const sp2_tile *tiles,uint32_t count,const float *points) {
    JPH::StaticCompoundShapeSettings all;
    JPH::RefConst<JPH::Shape> only;
    JPH::Vec3 only_at=JPH::Vec3::sZero();
    for (uint32_t i=0;i<count;++i) {
        const auto &t=tiles[i];
        const float *xy=points+size_t(t.first)*2;
        float x0=xy[0],x1=xy[0],y0=xy[1],y1=xy[1];
        for (uint32_t k=1;k<t.count;++k) {
            x0=std::min(x0,xy[k*2]);x1=std::max(x1,xy[k*2]);y0=std::min(y0,xy[k*2+1]);y1=std::max(y1,xy[k*2+1]);
        }
        const JPH::Vec3 half((x1-x0)*0.5f,(y1-y0)*0.5f,0.5f);
        if (half.GetX()<0.0005f || half.GetY()<0.0005f) return nullptr;
        // Four corners that all lie in corners of the bounds are a rectangle.
        bool box=t.count==4;
        for (uint32_t k=0;box && k<4;++k) {
            const uint32_t n=(k+1)%4;
            box=(xy[k*2]==x0 || xy[k*2]==x1) && (xy[k*2+1]==y0 || xy[k*2+1]==y1)
                && (xy[k*2]==xy[n*2])!=(xy[k*2+1]==xy[n*2+1]);
        }
        JPH::Shape::ShapeResult made;
        JPH::Vec3 at=JPH::Vec3::sZero();
        if (box) {
            at=JPH::Vec3((x0+x1)*0.5f,(y0+y1)*0.5f,0);
            JPH::BoxShapeSettings settings(half,std::min({0.025f,half.GetX()*0.1f,half.GetY()*0.1f}));
            settings.SetEmbedded();settings.mUserData=t.one_way ? one_way_leaf : 0;made=settings.Create();
        } else {
            JPH::Array<JPH::Vec3> corners;corners.reserve(size_t(t.count)*2);
            for (uint32_t k=0;k<t.count;++k) for (const float z : {-0.5f,0.5f}) corners.push_back(JPH::Vec3(xy[k*2],xy[k*2+1],z));
            JPH::ConvexHullShapeSettings settings(corners,0.01f);
            settings.SetEmbedded();settings.mUserData=t.one_way ? one_way_leaf : 0;made=settings.Create();
        }
        if (made.HasError()) return nullptr;
        only=made.Get();only_at=at;
        if (count>1) all.AddShape(at,JPH::Quat::sIdentity(),only);
    }
    all.SetEmbedded();
    if (count>1) { const auto made=all.Create();return made.HasError() ? nullptr : made.Get(); }
    JPH::RotatedTranslatedShapeSettings moved(only_at,JPH::Quat::sIdentity(),only);moved.SetEmbedded();
    const auto made=moved.Create();return made.HasError() ? nullptr : made.Get();
}
} // namespace sprout_jolt_detail

int32_t sp2_spawn_tiles(sp2_world *world,const sp2_body_desc *desc,const sp2_tile *tiles,uint32_t tile_count,
                        const float *points,uint32_t point_count,sp2_handle *out) {
    if (!world || !desc || !out || world->parallel_workers || desc->shape!=SP2_TILES || desc->motion!=SP2_STATIC
        || !valid_tiles(tiles,tile_count,points,point_count)) return SP2_ARGUMENT;
    auto d=*desc;d.shape=SP2_BOX;d.half_x=d.half_y=1;
    if (!valid_body(d)) return SP2_ARGUMENT;
    d.shape=SP2_TILES;d.half_x=d.half_y=0;
    try {
        const auto shape=tile_shape(tiles,tile_count,points);
        if (!shape) return SP2_ARGUMENT;
        JPH::BodyCreationSettings settings(shape,JPH::RVec3(d.x,d.y,0),JPH::Quat::sRotation(JPH::Vec3::sAxisZ(),d.angle),
            JPH::EMotionType::Static,fixed_layer);
        settings.mIsSensor=d.sensor!=0;settings.mFriction=d.friction;settings.mRestitution=d.restitution;
        // What slides over the seam between two tiles does not trip on it.
        settings.mEnhancedInternalEdgeRemoval=true;
        auto &api=world->system.GetBodyInterface();
        auto *body=api.CreateBody(settings);
        return body ? admit_body2d(world,api,body,d,out) : int32_t(SP2_LIMIT);
    } catch (...) { return SP2_NATIVE; }
}
int32_t sp2_set_tiles(sp2_world *world,const sp2_handle *handle,const sp2_tile *tiles,uint32_t tile_count,
                      const float *points,uint32_t point_count) {
    if (!world || !handle || world->parallel_workers || !valid_tiles(tiles,tile_count,points,point_count)) return SP2_ARGUMENT;
    auto *slot=world->get(*handle);
    if (!slot) return SP2_STALE;
    if (slot->shape!=SP2_TILES) return SP2_ARGUMENT;
    try {
        const auto shape=tile_shape(tiles,tile_count,points);
        if (!shape) return SP2_ARGUMENT;
        auto &api=world->system.GetBodyInterface();
        auto bounds=api.GetTransformedShape(slot->id).GetWorldSpaceBounds();
        api.SetShape(slot->id,shape,false,JPH::EActivation::DontActivate);
        bounds.Encapsulate(api.GetTransformedShape(slot->id).GetWorldSpaceBounds());
        wake_around(world,bounds);
        return SP2_OK;
    } catch (...) { return SP2_NATIVE; }
}

int32_t sp2_spawn(sp2_world *world, const sp2_body_desc *desc, sp2_handle *out) {
    if (!world || !desc || !out || !valid_body(*desc)) return SP2_ARGUMENT;
    const auto &d = *desc;
    try {
        auto &api=world->system.GetBodyInterface();
        auto *body=make_body2d(api,d);
        if (!body) return SP2_LIMIT;
        return admit_body2d(world,api,body,d,out);
    } catch (...) { return SP2_NATIVE; }
}

int32_t sp2_spawn_batch(sp2_world *world,const sp2_body_desc *descs,uint32_t count,sp2_handle *out) {
    return spawn_primitive_batch(world,descs,count,out,valid_body,make_body2d,primitive_slot2d);
}

namespace sprout_jolt_detail {
template<class World>
int32_t native_remove(World *world, const sp2_handle *body) {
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
    const auto bounds = api.GetTransformedShape(slot->id).GetWorldSpaceBounds();
    api.RemoveBody(slot->id);
    if (slot->motion == SP2_STATIC) wake_around(world, bounds);
    // Jolt delivers ContactRemoved during the next Update, which can still
    // refer to the old narrow-phase BodyID. Keep that ID assigned until one
    // successful update: it cannot wrap/reuse while cached contacts persist.
    slot->alive = false;
    slot->retired = true;
    world->retired_slots.push_back(body->slot);
    return SP2_OK;
}

} // namespace sprout_jolt_detail

int32_t sp2_remove(sp2_world *world, const sp2_handle *body) { return native_remove(world, body); }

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

namespace sprout_jolt_detail {
// Release the body lock before calling broadphase/activation APIs (they lock
// bodies internally). Wake sleepers over a changed static collider as well.
template<class World>
int32_t change_collision(World *world,const sp2_handle *handle,uint32_t member,uint32_t mask,int sensor) {
    if (!world || !handle || world->parallel_workers) return SP2_ARGUMENT;
    auto *slot = world->get(*handle);
    if (!slot) return SP2_STALE;
    JPH::AABox bounds;
    {
        JPH::BodyLockWrite lock(world->system.GetBodyLockInterface(),slot->id);
        if (!lock.Succeeded()) return SP2_STALE;
        auto &body = lock.GetBody();
        if (sensor < 0) {
            const auto &old = body.GetCollisionGroup();
            if (MaskGroup::layers(old) == member && MaskGroup::mask(old) == mask) return SP2_OK;
            body.SetCollisionGroup(member == 1 && mask == UINT32_MAX ? JPH::CollisionGroup()
                : JPH::CollisionGroup(world->filter, member, mask));
        } else {
            if (body.IsSensor() == (sensor != 0)) return SP2_OK;
            body.SetIsSensor(sensor != 0);
            slot->sensor = uint32_t(sensor);
        }
        bounds = body.GetWorldSpaceBounds();
    }
    auto &api = world->system.GetBodyInterface();
    api.InvalidateContactCache(slot->id);
    api.ActivateBodiesInAABox(bounds, {}, {});
    return SP2_OK;
}
// A sleeping shape pair may have no solver manifold. Use Jolt's actual
// transformed shapes instead of promoting an AABB overlap to a contact.
template<class World>
int32_t pair_touching(World *world,const sp2_handle *a,const sp2_handle *b,float tolerance,uint32_t *out) {
    if (!world || !a || !b || !out || world->parallel_workers || !between(tolerance,0,1.0f)) return SP2_ARGUMENT;
    const auto *sa=world->get(*a), *sb=world->get(*b);
    if (!sa || !sb) return SP2_STALE;
    if (sa==sb) { *out=0; return SP2_OK; }
    const JPH::BodyID pair[]={sa->id,sb->id};
    JPH::BodyLockMultiRead lock(world->system.GetBodyLockInterface(), pair,2);
    const auto *first=lock.GetBody(0), *second=lock.GetBody(1);
    if (!first || !second) return SP2_STALE;
    if (!first->GetCollisionGroup().CanCollide(second->GetCollisionGroup())) { *out=0; return SP2_OK; }
    // Translate both shapes into a shared origin before narrowing to floats.
    const auto base=first->GetCenterOfMassPosition();
    auto t1=first->GetCenterOfMassTransform().PostTranslated(-base).ToMat44();
    auto t2=second->GetCenterOfMassTransform().PostTranslated(-base).ToMat44();
    JPH::CollideShapeSettings settings; settings.mMaxSeparationDistance=tolerance;
    JPH::AnyHitCollisionCollector<JPH::CollideShapeCollector> hits;
    JPH::CollisionDispatch::sCollideShapeVsShape(first->GetShape(),second->GetShape(),JPH::Vec3::sOne(),JPH::Vec3::sOne(),
        t1,t2,{},{},settings,hits);
    *out=uint32_t(hits.HadHit());return SP2_OK;
}
template<class World>
int32_t change_gravity(World *world, JPH::Vec3 value) {
    if (!world || world->parallel_workers) return SP2_ARGUMENT;
    if (world->system.GetGravity() == value) return SP2_OK;
    world->system.SetGravity(value);
    auto &api=world->system.GetBodyInterface();
    for (const auto &s : world->bodies) if (s.alive && s.motion == SP2_DYNAMIC) api.ActivateBody(s.id);
    return SP2_OK;
}
template<class World>
int32_t native_awake(World *world, const sp2_handle *body, uint32_t awake) {
    if (!world || !body || !bit(awake)) return SP2_ARGUMENT;
    auto *slot = world->get(*body);
    if (!slot) return SP2_STALE;
    if (slot->motion == SP2_STATIC) return SP2_ARGUMENT;
    auto &api = world->system.GetBodyInterface();
    if (awake) api.ActivateBody(slot->id);
    else api.DeactivateBody(slot->id);
    return SP2_OK;
}

} // namespace sprout_jolt_detail

int32_t sp2_awake(sp2_world *world, const sp2_handle *body, uint32_t awake) { return native_awake(world, body, awake); }

namespace sprout_jolt_detail {
template<class World>
sp2_step_report update_world(World *world, uint32_t ticks, JPH::JobSystem &scheduler, float seconds=tick_seconds) {
    world->contacts.begin_batch();
    sp2_step_report report{};
    for (uint32_t n = 0; n < ticks; ++n) {
        world->contacts.set_tick(++world->tick, seconds);
        const auto error = world->system.Update(seconds, 1, &world->scratch, &scheduler);
        world->scratch.retain_peak();
        ++report.ticks;
        report.update_errors |= uint32_t(error);
        if (error != JPH::EPhysicsUpdateError::None) break;
        auto &api = world->system.GetBodyInterface();
        for (const auto retired : world->retired_slots) {
            auto &slot = world->bodies[retired];
            api.DestroyBody(slot.id);
            world->mesh_triangles -= slot.mesh_triangles;
            slot.mesh_triangles = 0;
            slot.retired = false;
        }
        world->retired_slots.clear();
    }
    world->contacts.finish_batch();
    report.tick = world->tick;
    report.overflow = uint32_t(world->contacts.lost());
    report.contacts = world->contacts.size();
    return report;
}
template<class World>
bool valid_ticks(World *world, uint32_t ticks) {
    return world && ticks > 0 && ticks <= 16 && world->tick <= UINT64_MAX - ticks;
}
} // namespace sprout_jolt_detail

int32_t sp2_touching(sp2_world *w,const sp2_handle *a,const sp2_handle *b,float tolerance,uint32_t *out) { return pair_touching(w,a,b,tolerance,out); }
int32_t sp2_set_filter(sp2_world *world,const sp2_handle *body,uint32_t layers,uint32_t mask) {
    return change_collision(world,body,layers,mask,-1);
}
int32_t sp2_set_trigger(sp2_world *world,const sp2_handle *body,uint32_t trigger) {
    return bit(trigger) ? change_collision(world,body,0,0,int(trigger)) : SP2_ARGUMENT;
}
int32_t sp2_set_gravity(sp2_world *world,float x,float y) {
    return bounded(x,1000) && bounded(y,1000) ? change_gravity(world,JPH::Vec3(x,y,0)) : SP2_ARGUMENT;
}
int32_t sp2_step_seconds(sp2_world *world,float seconds,sp2_step_report *out) {
    if (!out || !valid_ticks(world,1) || world->parallel_workers || !between(seconds,0.000001f,1.0f)) return SP2_ARGUMENT;
    *out=update_world(world,1,world->jobs,seconds);return SP2_OK;
}
int32_t sp2_step(sp2_world *world, uint32_t ticks, sp2_step_report *out) {
    if (!out || !valid_ticks(world, ticks) || world->parallel_workers) return SP2_ARGUMENT;
    *out = update_world(world, ticks, world->jobs);
    return SP2_OK;
}

namespace sprout_jolt_detail {
template<class World>
int32_t parallel_begin(World *world, uint32_t ticks, uint32_t workers, uint32_t trace_workers) {
    if (!valid_ticks(world, ticks) || workers < 2 || workers > 16 || !bit(trace_workers) || world->parallel_workers)
        return SP2_ARGUMENT;
    if (!world->engine_jobs.prepare(int(workers), trace_workers != 0)) return SP2_NATIVE;
    world->parallel_workers = workers;
    world->parallel_ticks = ticks;
    world->workers_done.store(0, std::memory_order_relaxed);
    for (auto &role : world->entered) role.store(false, std::memory_order_relaxed);
    return SP2_OK;
}

template<class World>
int32_t parallel_worker(World *world, uint32_t role) {
    if (!world || role >= world->parallel_workers ||
        world->entered[role].exchange(true, std::memory_order_acq_rel)) return SP2_ARGUMENT;
    JPH::FPExceptionsEnable enable_exceptions;
    JPH_UNUSED(enable_exceptions);
    struct RoleScope {
        bool previous;
        explicit RoleScope(bool pump) : previous(on_engine_pump) { on_engine_pump = pump; }
        ~RoleScope() { on_engine_pump = previous; }
    } scope(role != 0);
    if (!role) {
        world->parallel_report = update_world(world, world->parallel_ticks, world->engine_jobs);
        world->engine_jobs.finish();
    } else {
        world->engine_jobs.pump();
    }
    world->workers_done.fetch_add(1, std::memory_order_release);
    return SP2_OK;
}

template<class World>
int32_t parallel_end(World *world, sp2_step_report *out, uint32_t *worker_jobs) {
    if (!world || !out || !worker_jobs || !world->parallel_workers) return SP2_ARGUMENT;
    if (world->workers_done.load(std::memory_order_acquire) != world->parallel_workers
        || !world->engine_jobs.drained()) return SP2_NATIVE;
    *out = world->parallel_report;
    *worker_jobs = world->engine_jobs.worker_jobs();
    world->parallel_workers = 0;
    world->parallel_ticks = 0;
    return SP2_OK;
}

} // namespace sprout_jolt_detail

int32_t sp2_parallel_begin(sp2_world *world, uint32_t ticks, uint32_t workers, uint32_t trace) {
    return parallel_begin(world, ticks, workers, trace);
}
int32_t sp2_parallel_worker(sp2_world *world, uint32_t role) { return parallel_worker(world, role); }
int32_t sp2_parallel_end(sp2_world *world, sp2_step_report *out, uint32_t *jobs) {
    return parallel_end(world, out, jobs);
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

namespace sprout_jolt_detail {
template<class World>
int32_t native_joint_remove(World *world, const sp2_handle *joint) {
    if (!world || !joint) return SP2_ARGUMENT;
    auto *slot = world->get_joint(*joint);
    if (!slot) return SP2_STALE;
    world->system.RemoveConstraint(slot->constraint);
    slot->constraint = nullptr;
    return SP2_OK;
}

} // namespace sprout_jolt_detail

int32_t sp2_joint_remove(sp2_world *world, const sp2_handle *joint) { return native_joint_remove(world, joint); }

namespace sprout_jolt_detail {
// Filter before nearest-hit selection, not after. A foreground trigger,
// ignored self or disallowed layer must not hide a valid body behind it.
class QueryBodyFilter final : public JPH::BodyFilter {
    bool include;
    JPH::BodyID excluded;
    uint32_t layers, mask;
public:
    QueryBodyFilter(bool sensors,JPH::BodyID omit,uint32_t member=UINT32_MAX,uint32_t accept=UINT32_MAX)
        : include(sensors), excluded(omit), layers(member), mask(accept) {}
    bool ShouldCollide(const JPH::BodyID &id) const override { return id != excluded; }
    bool ShouldCollideLocked(const JPH::Body &body) const override {
        return body.GetID()!=excluded && (include || !body.IsSensor()) && MaskGroup::matches(body.GetCollisionGroup(),layers,mask);
    }
};
} // namespace sprout_jolt_detail

int32_t sp2_cast(sp2_world *world, float x, float y, float dx, float dy,
                 float radius, uint32_t include_sensors, sp2_hit *out, uint32_t *found) {
    return sp2_cast_filtered(world,x,y,dx,dy,radius,include_sensors,UINT32_MAX,UINT32_MAX,nullptr,out,found);
}
int32_t sp2_cast_filtered(sp2_world *world,float x,float y,float dx,float dy,float radius,uint32_t include_sensors,
                          uint32_t layers,uint32_t mask,const sp2_handle *exclude,sp2_hit *out,uint32_t *found) {
    if (!world || !out || !found || !bounded(x, 100000) || !bounded(y, 100000)
        || !bounded(dx, 100000) || !bounded(dy, 100000) || (dx == 0 && dy == 0)
        || !between(radius, 0, 1000) || (radius > 0 && radius < 0.001f)
        || !bit(include_sensors)) return SP2_ARGUMENT;
    const auto &query = world->system.GetNarrowPhaseQuery();
    if (world->parallel_workers) return SP2_ARGUMENT;
    JPH::BodyID omitted;
    if (exclude) {
        const auto *slot=world->get(*exclude);if (!slot) return SP2_STALE;
        omitted=slot->id;
    }
    const QueryBodyFilter filter(include_sensors != 0,omitted,layers,mask);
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

// A convex sweep is translational with a fixed starting orientation. As with
// sphere casts, filters apply before selecting the closest contact.
int32_t sp2_cast_convex(sp2_world *world,float x,float y,float dx,float dy,uint32_t kind,
                       float a,float b,float angle,uint32_t include_sensors,uint32_t layers,uint32_t mask,
                       const sp2_handle *exclude,sp2_hit *out,uint32_t *found) {
    if (!world || !out || !found || !bounded(x,100000) || !bounded(y,100000)
        || !bounded(dx,100000) || !bounded(dy,100000) || (dx==0 && dy==0)
        || !between(a,.001f,1000) || !bounded(angle,100000) || !bit(include_sensors)
        || (kind!=SP2_BOX && kind!=SP2_CAPSULE)
        || !between(b,kind==SP2_BOX ? .001f : 0.f,1000) || world->parallel_workers) return SP2_ARGUMENT;
    JPH::BodyID omitted;
    if (exclude) {
        const auto *slot=world->get(*exclude); if (!slot) return SP2_STALE;
        omitted=slot->id;
    }
    const QueryBodyFilter filter(include_sensors!=0,omitted,layers,mask);
    const auto &query=world->system.GetNarrowPhaseQuery();
    const auto pose=JPH::RMat44::sRotationTranslation(JPH::Quat::sRotation(JPH::Vec3::sAxisZ(),angle),JPH::RVec3(x,y,0));
    const JPH::Vec3 direction(dx,dy,0);
    const auto sweep=[&](const JPH::Shape &shape)->int32_t {
        const JPH::RShapeCast cast(&shape,JPH::Vec3::sReplicate(1),pose,direction);
        JPH::ShapeCastSettings settings;
        JPH::ClosestHitCollisionCollector<JPH::CastShapeCollector> collector;
        query.CastShape(cast,settings,JPH::RVec3::sZero(),collector,{},{},filter);
        if (!collector.HadHit()) { *found=0; return SP2_OK; }
        const auto &result=collector.mHit;
        sp2_hit hit{};
        hit.body=world->handle(result.mBodyID2); if (!hit.body.world) return SP2_NATIVE;
        const auto normal=-result.mPenetrationAxis.NormalizedOr(JPH::Vec3::sZero());
        hit.fraction=result.mFraction; hit.x=result.mContactPointOn2.GetX(); hit.y=result.mContactPointOn2.GetY();
        hit.nx=normal.GetX(); hit.ny=normal.GetY(); hit.sensor=world->bodies[hit.body.slot].sensor;
        if (!between(hit.fraction,0,1) || !std::isfinite(hit.x) || !std::isfinite(hit.y)
            || !std::isfinite(hit.nx) || !std::isfinite(hit.ny)) return SP2_NATIVE;
        *out=hit; *found=1; return SP2_OK;
    };
    if (kind==SP2_BOX) {
        const JPH::BoxShape shape(JPH::Vec3(a,b,.5f),std::min({a,b,.5f,.05f}));
        return sweep(shape);
    }
    if (b==0) { const JPH::SphereShape shape(a); return sweep(shape); }
    const JPH::CapsuleShape shape(b,a);
    return sweep(shape);
}

int32_t sp2_debug_lines(sp2_world *world, sp2_line *out, uint32_t capacity, uint32_t *needed) {
    if (!world || !needed || (!out && capacity)) return SP2_ARGUMENT;
    constexpr uint32_t circle_segments = 24;
    uint32_t total = 0;
    for (const auto &slot : world->bodies)
        if (slot.alive && slot.shape != SP2_TILES) total += slot.shape == SP2_BOX ? 4 : circle_segments + (slot.shape == SP2_CAPSULE && slot.half_y > 0 ? 2 : 0);
    *needed = total;
    if (total > capacity) return SP2_LIMIT;
    auto &api = world->system.GetBodyInterface();
    uint32_t cursor = 0;
    for (uint32_t slot_index = 0; slot_index < world->bodies.size(); ++slot_index) {
        const auto &slot = world->bodies[slot_index];
        if (!slot.alive || slot.shape == SP2_TILES) continue;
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
            const float stem = slot.shape == SP2_CAPSULE ? slot.half_y : 0.0f;
            const auto point = [&](unsigned i,float center) {
                const float angle = 2 * pi * float(i % circle_segments) / float(circle_segments);
                return JPH::Vec3(slot.half_x * std::cos(angle), center + slot.half_x * std::sin(angle), 0);
            };
            for (unsigned i=0; i<circle_segments; ++i) {
                const float center = i < circle_segments / 2 ? stem : -stem;
                line(point(i,center), point(i + 1,center));
            }
            if (stem>0) {
                line(point(0,-stem),point(0,stem));
                line(point(circle_segments/2,stem),point(circle_segments/2,-stem));
            }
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


int32_t sp2_allocation_stats(sp2_world *world, sp2_alloc_stats *out) {
    if (!world || !out) return SP2_ARGUMENT;
    *out = {alloc_requests.load(std::memory_order_relaxed), alloc_bytes.load(std::memory_order_relaxed)};
    #if defined(SPROUT_JOLT_ALLOC_SITES)
    profile_dump();
#endif
    return SP2_OK;
}

// One compilation unit intentionally owns the Jolt registry, allocator and
// worker protocol for both dimensions. Never initialize two Jolt factories.
#include "world3d_impl.inc"
