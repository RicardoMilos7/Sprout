#include "world2d.h"
#include <array>
#include <atomic>
#include <cstdio>
#include <thread>
#define CHECK(x) do { if (!(x)) { std::fprintf(stderr,"line %d: %s\n",__LINE__,#x); return 1; } } while (0)
int main() {
    sp2_config cfg{512, 16, 8192, 0, -9.81f};
    sp2_world *w = nullptr;
    CHECK(sp2_create(&cfg,&w) == SP2_OK);
    sp2_body_desc d{};
    d.density = 1; d.friction = 0.3f; d.gravity_scale = 1;
    d.half_x = 20; d.half_y = 0.5f; d.y = -0.5f; d.motion = SP2_STATIC;
    sp2_handle floor;
    CHECK(sp2_spawn(w,&d,&floor) == SP2_OK);
    d.half_x = d.half_y = 0.4f; d.motion = SP2_DYNAMIC;
    std::array<sp2_handle,256> bodies{};
    for (size_t i=0; i<bodies.size(); ++i) {
        d.x = float(i%16)*1.0f - 8; d.y = float(i/16)*1.0f+1;
        CHECK(sp2_spawn(w,&d,&bodies[i]) == SP2_OK);
    }
    uint64_t worker_jobs = 0;
    for (unsigned frame=0; frame<10; ++frame) {
        CHECK(sp2_parallel_begin(w,4,4,1) == SP2_OK);
        std::array<std::thread,4> threads;
        std::atomic<bool> good{true};
        for (unsigned role=0; role<threads.size(); ++role)
            threads[role] = std::thread([&,role] {
                if (sp2_parallel_worker(w,role)!=SP2_OK) good=false;
            });
        for (auto &t:threads) t.join();
        sp2_step_report report{}; uint32_t traced = 0;
        CHECK(good && sp2_parallel_end(w,&report,&traced)==SP2_OK);
        CHECK(report.ticks==4 && !report.update_errors && !report.overflow);
        worker_jobs += traced;
    }
    CHECK(worker_jobs > 0);
    std::printf("Actual native dependency jobs executed on pump threads: %llu\n",
                static_cast<unsigned long long>(worker_jobs));
    sp2_destroy(w);
    return 0;
}
