#include "sprout_jolt.h"
#include <array>
#include <atomic>
#include <thread>

int main() {
    // All four threads enter the same library repeatedly. Unique initial heights
    // and samples catch registry corruption or results leaking between calls.
    std::array<std::thread, 4> callers;
    std::atomic<bool> good{true};
    for (unsigned n = 0; n < callers.size(); ++n) {
        callers[n] = std::thread([&, n] {
            for (unsigned round = 0; round < 8; ++round) {
                const float y = 2.0f + n + round;
                sprout_drop_sample out{};
                if (sprout_jolt_drop(n + 1, 0, y, &out) != SPROUT_DROP_OK ||
                    out.lowest_y != y || out.highest_y != y + n * 0.125f || out.sleeping != 0)
                    good = false;
            }
        });
    }
    for (auto &t : callers) t.join();
    return good ? 0 : 1;
}
