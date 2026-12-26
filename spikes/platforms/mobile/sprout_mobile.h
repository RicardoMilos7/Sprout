#pragma once
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
uint32_t sprout_mobile_abi(void);
/* Null or insufficient capacity: return the required byte count, write nothing. */
size_t sprout_mobile_click(uint8_t *dst, size_t capacity);
/* All graphics calls must be serialized on the UI thread. out is valid and
   receives zero on failure. kind 1 accepts only a *real retained* Android
   ANativeWindow; kind 2 only a *real retained* iOS CAMetalLayer, not a UIView.
   Return: 1 ready; -1 invalid; -2 unsupported surface; -3 missing provider;
   -4 surface configuration; -5 scene resource; -6 draw/presentation.
   Keep the layer/window retained until *after* you close the handle. */
int32_t sprout_mobile_open(uint32_t kind, uintptr_t native_view,
                           uint32_t width, uint32_t height, uintptr_t *out);
/* Zero = not currently presented; 1 = presented; negative = a real error. */
int32_t sprout_mobile_draw(uintptr_t handle, int32_t pressed);
/* Exactly once per successful open. Afterwards discard the handle. */
void sprout_mobile_close(uintptr_t handle);
#ifdef __cplusplus
}
#endif
