#include <stdint.h>
/* An executable suitable for an Android adb smoke run or an Apple SDK link.
   No UI, signing, activity lifecycle or OS integration is claimed by this spike. */
extern int32_t sprout_box_probe(void);
int main(void) { return (int)sprout_box_probe(); }
