#pragma once

// Shared bounded contact queue for the plane-locked and unrestricted Jolt
// worlds. Every callback stores only copied POD data; no Jolt body or game
// reference escapes into another worker. Batch/set-tick/finish are called by
// the coordinator outside PhysicsSystem::Update, after all jobs join.
namespace sprout_jolt_detail {
// Bitwise tie-break for coincident body pairs with multiple subshapes.
// This remains a strict total ordering even if native data contains NaNs.
inline uint32_t float_key(float value) {
    uint32_t bits;std::memcpy(&bits,&value,sizeof(bits));return bits;
}
// The user data of a leaf shape that only holds up what comes from above.
constexpr JPH::uint64 one_way_leaf = 1;
inline bool is_one_way(const JPH::Body &body, const JPH::SubShapeID &leaf) {
    return body.GetShape()->GetSubShapeUserData(leaf) == one_way_leaf;
}
// Whether `tile` lets `mover` pass. `out` points out of the tile, `depth` is how
// far the mover is in it. What falls onto the top is at most as deep as it came
// in one step; anything deeper was inside or below before.
inline bool passes_one_way(const JPH::Body &tile, const JPH::Body &mover, JPH::Vec3 out, float depth, float seconds) {
    const auto up = tile.GetRotation().RotateAxisY();
    const float fall = up.Dot(tile.GetLinearVelocity() - mover.GetLinearVelocity());
    return out.NormalizedOr(JPH::Vec3::sZero()).Dot(up) < 0.5f || depth > 0.03f + 1.5f * seconds * std::max(0.0f, fall);
}
template<class Event, class Geometry>
class ContactQueue final : public JPH::ContactListener {
    struct Entry {
        bool used = false;
        JPH::SubShapeIDPair key;
        sp2_handle a{}, b{};
        uint32_t sensor = 0;
    };
    static constexpr size_t shard_count = 16;
    static size_t key_hash(const JPH::SubShapeIDPair &key) { return size_t(key.GetHash()); }
    struct Shard {
        std::mutex mutex;
        std::vector<Entry> cache;
        size_t mask = 0;
        size_t index(size_t hash) const { return (hash >> 4) & mask; }
        size_t locate(const JPH::SubShapeIDPair &key, size_t hash) const {
            size_t i = index(hash);
            for (size_t probes = 0; probes < cache.size(); ++probes, i = (i + 1) & mask) {
                if (!cache[i].used || cache[i].key == key) return i;
            }
            return cache.size();
        }
        void erase(size_t hole) {
            // Mark the hole immediately: even if a shard were completely
            // filled, backward-shift deletion must encounter a free slot.
            cache[hole].used = false;
            size_t i = (hole + 1) & mask;
            while (cache[i].used) {
                const size_t home = index(key_hash(cache[i].key));
                if (((i - home) & mask) >= ((i - hole) & mask)) {
                    cache[hole] = cache[i];
                    cache[i].used = false;
                    hole = i;
                }
                i = (i + 1) & mask;
            }
        }
    };
    uint64_t owner;
    uint64_t current_tick = 0;
    float step_seconds = 1.0f / 60.0f;
    std::array<Shard,shard_count> shards;
    std::atomic<size_t> next{0};
    std::atomic<bool> overflow{false};
    std::vector<Event> events;
    size_t max_size;

    void emit(const Event &event) {
        // Preallocated slots are never resized during callbacks. Each writer
        // owns one distinct index. Jolt's completed Update synchronizes the
        // writes before the coordinator reads/sorts the initialized prefix.
        const size_t i = next.fetch_add(1, std::memory_order_relaxed);
        if (i < max_size) events[i] = event;
        else overflow.store(true, std::memory_order_relaxed);
    }
    void contact(const JPH::Body &a, const JPH::Body &b,
                 const JPH::ContactManifold &manifold, uint32_t phase) {
        auto h1 = body_handle(owner, a), h2 = body_handle(owner, b);
        auto normal = manifold.mWorldSpaceNormal;
        JPH::RVec3 point = manifold.mBaseOffset;
        if (!manifold.mRelativeContactPointsOn1.empty()) point = manifold.GetWorldSpaceContactPointOn1(0);
        if (handle_key(h2) < handle_key(h1)) { std::swap(h1, h2); normal = -normal; }
        Event event{};
        event.a = h1; event.b = h2; event.tick = current_tick; event.phase = phase;
        event.sensor = uint32_t(a.IsSensor() || b.IsSensor());
        Geometry::set(event, point, normal);
        const JPH::SubShapeIDPair key(a.GetID(), manifold.mSubShapeID1, b.GetID(), manifold.mSubShapeID2);
        const auto hash = key_hash(key);
        auto &shard = shards[hash & (shard_count - 1)];
        {
            std::lock_guard<std::mutex> lock(shard.mutex);
            const size_t i = shard.locate(key, hash);
            if (i == shard.cache.size()) {
                overflow.store(true, std::memory_order_relaxed);
                return;
            }
            auto &record = shard.cache[i];
            record.used = true; record.key = key;
            record.a = h1; record.b = h2; record.sensor = event.sensor;
        }
        emit(event);
    }
    bool held(const JPH::SubShapeIDPair &key) {
        const auto hash = key_hash(key);
        auto &shard = shards[hash & (shard_count - 1)];
        std::lock_guard<std::mutex> lock(shard.mutex);
        const size_t i = shard.locate(key, hash);
        return i != shard.cache.size() && shard.cache[i].used;
    }
public:
    ContactQueue(uint64_t world, uint32_t event_cap, uint32_t contact_cap)
        : owner(world), events(event_cap), max_size(event_cap) {
        const size_t capacity = next_power(size_t(contact_cap) * 2) / shard_count;
        for (auto &shard : shards) {
            shard.cache.resize(capacity);
            shard.mask = capacity - 1;
        }
    }
    void begin_batch() {
        overflow.store(false, std::memory_order_relaxed);
        next.store(0, std::memory_order_relaxed);
    }
    void set_tick(uint64_t tick, float seconds) { current_tick = tick; step_seconds = seconds; }
    void finish_batch() {
        std::sort(events.begin(), events.begin() + size(), [](const Event &a, const Event &b) {
            const auto ak=std::make_tuple(a.tick,handle_key(a.a),handle_key(a.b),a.phase,a.sensor);
            const auto bk=std::make_tuple(b.tick,handle_key(b.a),handle_key(b.b),b.phase,b.sensor);
            return ak != bk ? ak < bk : Geometry::order(a) < Geometry::order(b);
        });
    }
    uint32_t size() const { return uint32_t(std::min(max_size, next.load(std::memory_order_relaxed))); }
    bool lost() const { return overflow.load(std::memory_order_relaxed); }
    uint64_t reserved_bytes() const {
        uint64_t bytes=uint64_t(events.capacity()) * sizeof(Event);
        for (const auto &shard : shards) bytes += uint64_t(shard.cache.capacity()) * sizeof(Entry);
        return bytes;
    }
    const Event *data() const { return events.data(); }

    JPH::ValidateResult OnContactValidate(const JPH::Body &a, const JPH::Body &b, JPH::RVec3Arg,
                                          const JPH::CollideShapeResult &hit) override {
        // The axis moves the second shape out of the first.
        const bool pass = (is_one_way(b, hit.mSubShapeID2)
                              && passes_one_way(b, a, -hit.mPenetrationAxis, hit.mPenetrationDepth, step_seconds))
            || (is_one_way(a, hit.mSubShapeID1)
                && passes_one_way(a, b, hit.mPenetrationAxis, hit.mPenetrationDepth, step_seconds));
        // What a tile has caught is still in it when its speed is gone already.
        // Contacts are kept with the lower body first, unlike here.
        const JPH::SubShapeIDPair key = a.GetID() < b.GetID()
            ? JPH::SubShapeIDPair(a.GetID(), hit.mSubShapeID1, b.GetID(), hit.mSubShapeID2)
            : JPH::SubShapeIDPair(b.GetID(), hit.mSubShapeID2, a.GetID(), hit.mSubShapeID1);
        return pass && !held(key) ? JPH::ValidateResult::RejectContact : JPH::ValidateResult::AcceptContact;
    }
    void OnContactAdded(const JPH::Body &a, const JPH::Body &b, const JPH::ContactManifold &manifold,
                        JPH::ContactSettings &) override { contact(a, b, manifold, SP2_BEGIN); }
    void OnContactPersisted(const JPH::Body &a, const JPH::Body &b, const JPH::ContactManifold &manifold,
                            JPH::ContactSettings &) override { contact(a, b, manifold, SP2_STAY); }
    void OnContactRemoved(const JPH::SubShapeIDPair &key) override {
        const auto hash = key_hash(key);
        auto &shard = shards[hash & (shard_count - 1)];
        Event event{};
        {
            std::lock_guard<std::mutex> lock(shard.mutex);
            const size_t i = shard.locate(key, hash);
            if (i == shard.cache.size() || !shard.cache[i].used) {
                overflow.store(true, std::memory_order_relaxed);
                return;
            }
            const auto &record = shard.cache[i];
            event.a = record.a; event.b = record.b; event.sensor = record.sensor;
            event.tick = current_tick; event.phase = SP2_END;
            shard.erase(i);
        }
        emit(event);
    }
};

struct Geometry2D {
    static void set(sp2_contact &e, JPH::RVec3 p, JPH::Vec3 n) {
        e.x = float(p.GetX()); e.y = float(p.GetY()); e.nx = n.GetX(); e.ny = n.GetY();
    }
    static auto order(const sp2_contact &e) {
        return std::make_tuple(float_key(e.x),float_key(e.y),float_key(e.nx),float_key(e.ny));
    }
};
} // namespace sprout_jolt_detail
