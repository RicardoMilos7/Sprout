/* Sprout native-rgba-v1; the OS host owns UI-thread lifetime, dimensions and
 * the output allocation. Game code is statically linked, not remotely loaded. */
#ifndef SPROUT_GAME_MOBILE_H
#define SPROUT_GAME_MOBILE_H
#include <stdint.h>
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif
uint32_t sprout_game_mobile_abi(void);
uint32_t sprout_game_mobile_width(void);
uint32_t sprout_game_mobile_height(void);
uintptr_t sprout_game_mobile_open(void);
/* action: 0 down, 1 move, 2 up, 3 cancel. Virtual-court integer coordinates.
 * The same stable id follows each contact through its lifetime. */
int32_t sprout_game_mobile_touch(uintptr_t game, uint32_t action, uint32_t id, int32_t x, int32_t y);
/* active = 0 suspends/clears held inputs; active = 1 resumes the same game. */
int32_t sprout_game_mobile_active(uintptr_t game, uint32_t active);
/* elapsed microseconds; destination contains width*height aligned uint32_t
 * pixels, row-major, opaque sRGB 0xFFRRGGBB; capacity is a PIXEL count. */
int32_t sprout_game_mobile_frame(uintptr_t game, uint32_t elapsed, uint32_t *buffer, size_t capacity);
/* Exactly once per successful open. No calls after close. */
void sprout_game_mobile_close(uintptr_t game);
#ifdef __cplusplus
}
#endif
#endif
