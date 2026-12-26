// Standalone native ABI reference benchmark. Persistent C++ test workers
// exercise the identical begin/pump/end protocol used by Carrot Sprout jobs;
// this deliberately separates bridge/Jolt timings from Carrot executor costs.
#include "world2d.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <thread>
#include <vector>

namespace {
using Clock = std::chrono::steady_clock;
void require(bool ok, const char *why) { if (!ok) { std::fprintf(stderr, "%s\n", why); std::exit(1); } }
// No per-frame thread creation. Roles 1..n-1 wait for the coordinator.
struct Pumps {
    sp2_world *world;
    unsigned n;
    bool quit = false;
    unsigned epoch = 0, done = 0;
    std::mutex mutex;
    std::condition_variable cv;
    std::vector<std::thread> threads;
    explicit Pumps(sp2_world *w, unsigned count) : world(w), n(count) {
        for (unsigned role = 1; role < n; ++role) threads.emplace_back([this, role] {
            unsigned seen = 0;
            for (;;) {
                { std::unique_lock<std::mutex> lock(mutex);
                  cv.wait(lock, [&]{ return quit || seen != epoch; });
                  if (quit) return;
                  seen = epoch; }
                require(sp2_parallel_worker(world, role) == SP2_OK, "worker failed");
                { std::lock_guard<std::mutex> lock(mutex); ++done; }
                cv.notify_all();
            }
        });
    }
    ~Pumps() {
        { std::lock_guard<std::mutex> lock(mutex); quit = true; }
        cv.notify_all();
        for (auto &t : threads) t.join();
    }
    void step(sp2_step_report &report) {
        if (n == 1) { require(sp2_step(world, 1, &report) == SP2_OK, "serial step failed"); return; }
        require(sp2_parallel_begin(world, 1, n, 0) == SP2_OK, "begin failed");
        { std::lock_guard<std::mutex> lock(mutex); done = 0; ++epoch; }
        cv.notify_all();
        require(sp2_parallel_worker(world, 0) == SP2_OK, "coordinator failed");
        { std::unique_lock<std::mutex> lock(mutex); cv.wait(lock,[&]{ return done == n-1; }); }
        uint32_t worker_jobs = 0;
        require(sp2_parallel_end(world, &report, &worker_jobs) == SP2_OK, "end failed");
    }
};
uint64_t ns(Clock::duration d) { return std::chrono::duration_cast<std::chrono::nanoseconds>(d).count(); }
}
int main(int argc, char **argv) {
    constexpr unsigned count = 5000, cap = 131072, warmup = 180, samples = 201;
    const unsigned workers = argc >= 2 ? std::strtoul(argv[1], nullptr, 10) : 1;
    const bool tuned = argc == 3 && std::strcmp(argv[2],"tuned")==0;
    require(argc<=3 && (argc<3 || tuned),"optional third arg must be tuned");
    require(workers == 1 || workers == 4 || workers == 8, "workers must be 1, 4, or 8");
    sp2_world *world = nullptr;
    const sp2_config config{6000, 0, cap, 0.0f, -9.81f};
    const sp2_limits limits{131072,32768,8U*1024U*1024U};
    const auto rc=tuned?sp2_create_tuned(&config,&limits,&world):sp2_create(&config,&world);
    require(rc==SP2_OK,"create failed");
    {
    Pumps pumps(world, workers);
    const sp2_body_desc floor{0,-0.5f,0,65,0.5f,1,0.4f,0,1,SP2_BOX,SP2_STATIC,0,0,1,0};
    sp2_handle floor_handle{};
    require(sp2_spawn(world, &floor, &floor_handle) == SP2_OK, "floor failed");
    std::vector<sp2_handle> handles(count);
    std::vector<sp2_body_state> states(count);
    std::vector<sp2_contact> events(cap);
    std::vector<uint64_t> step, total;
    step.reserve(samples); total.reserve(samples);
    uint32_t max_contacts = 0, misses = 0, min_active = count;
    float max_z = 0;
    sp2_alloc_stats start{}, end{};
    for (unsigned i = 0; i < count; ++i) {
        const sp2_body_desc d{float(i%100)*1.05f-52, float(i/100)*1.05f+0.8f,0,0.45f,0.45f,1,0.4f,0,1,SP2_CIRCLE,SP2_DYNAMIC,0,0,0,0};
        require(sp2_spawn(world, &d, &handles[i]) == SP2_OK, "spawn failed");
    }
    for (unsigned frame = 0; frame < warmup+samples; ++frame) {
        if (frame == warmup) require(sp2_allocation_stats(world,&start) == SP2_OK, "stats failed");
        const auto begin = Clock::now();
        sp2_step_report report{};
        pumps.step(report);
        const auto step_ns = ns(Clock::now()-begin);
        require(!report.overflow && !report.update_errors && report.ticks == 1, "incomplete step");
        require(sp2_states(world, handles.data(), states.data(), count) == SP2_OK, "state read failed");
        uint32_t read = 0;
        require(sp2_contacts(world, 0, events.data(), cap, &read) == SP2_OK && read == report.contacts, "contact read failed");
        unsigned active = 0;
        for (const auto &s : states) {
            active += s.active;
            max_z = std::max(max_z, std::abs(s.z));
            require(std::isfinite(s.x) && std::isfinite(s.y), "non-finite body");
        }
        if (frame >= warmup) {
            const auto full_ns = ns(Clock::now()-begin);
            step.push_back(step_ns); total.push_back(full_ns);
            max_contacts = std::max(max_contacts, read);
            min_active = std::min(min_active, active);
            misses += full_ns > 16666667 ? 1 : 0;
        }
    }
    require(min_active == count && max_z <= 0.00001f, "invalid workload");
    require(sp2_allocation_stats(world,&end) == SP2_OK, "stats failed");
    // Stable oracle across bridge changes on the same host/pin. The state
    // vector contains only exact C scalars and no uninitialized padding.
    uint64_t hash = 14695981039346656037ull;
    for (const auto &s : states) {
        const unsigned char *p = reinterpret_cast<const unsigned char*>(&s);
        for (size_t i=0;i<sizeof(s);++i) { hash ^= p[i]; hash *= 1099511628211ull; }
    }
    std::sort(step.begin(), step.end()); std::sort(total.begin(), total.end());
    sp2_resources resources{};
    require(sp2_resource_stats(world,&resources)==SP2_OK,"resource stats failed");
    std::printf("workers=%u tuned=%u bodies=%u active_min=%u contacts_max=%u max_z=%g state_hash=%016llx\n", workers,unsigned(tuned),count,min_active,max_contacts,double(max_z),(unsigned long long)hash);
    std::printf("solver_pairs=%u solver_constraints=%u scratch_reserved_bytes=%llu contact_buffer_bytes=%llu\n",resources.max_body_pairs,resources.max_contact_constraints,(unsigned long long)resources.scratch_reserved_bytes,(unsigned long long)resources.contact_buffer_bytes);
    std::printf("native_alloc_requests=%llu native_alloc_bytes=%llu\n",(unsigned long long)(end.requests-start.requests),(unsigned long long)(end.bytes-start.bytes));
    std::printf("step_ns_p50=%llu step_ns_p99=%llu step_ns_worst=%llu\n",(unsigned long long)step[100],(unsigned long long)step[198],(unsigned long long)step[200]);
    std::printf("including_readback_ns_p50=%llu including_readback_ns_p99=%llu worst=%llu misses=%u\n",(unsigned long long)total[100],(unsigned long long)total[198],(unsigned long long)total[200],misses);
    }
    sp2_destroy(world);
}
