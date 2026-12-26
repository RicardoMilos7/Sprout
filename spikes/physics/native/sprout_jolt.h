#ifndef SPROUT_JOLT_SPIKE_H
#define SPROUT_JOLT_SPIKE_H
#include <stdint.h>
#if defined(_WIN32)
# if defined(SPROUT_JOLT_BUILD)
#  define SPROUT_JOLT_API __declspec(dllexport)
# else
#  define SPROUT_JOLT_API __declspec(dllimport)
# endif
#else
# define SPROUT_JOLT_API __attribute__((visibility("default")))
#endif
#ifdef __cplusplus
extern "C" {
#endif

typedef struct sprout_drop_sample {
    float lowest_y;      /* min center height, metres */
    float highest_y;     /* max center height, metres */
    uint32_t sleeping;   /* count asleep at the final tick, not cumulative */
} sprout_drop_sample;

enum sprout_drop_status {
    SPROUT_DROP_OK = 0, SPROUT_DROP_ARGUMENT = 1, SPROUT_DROP_ENGINE = 2
};

/* Simulate 1..64 boxes for 0..600 fixed 1/60 s steps in an isolated world.
   initial_y is the first box's center height, finite and in [1,32] metres.
   out must be writable and aligned (or null); on failure it is not modified.
   No pointer survives the call; the bridge owns all native lifetime and jobs. */
SPROUT_JOLT_API int32_t sprout_jolt_drop(uint32_t count, uint32_t ticks,
                                         float initial_y, sprout_drop_sample *out);
#ifdef __cplusplus
}
#endif
#endif
