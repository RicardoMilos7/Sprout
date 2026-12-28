# Pea Steps on a touch screen

This is the original [Pea Steps](../) Carrot game, not a playback or a
different mobile physics engine. The same 24×12 course, sensors and real
plane-constrained Jolt world determine every step, jump and landing.

Hold the left, right or up-arrow third of the screen to go left, go right
or jump. Jump accepts a quick tap while another finger keeps running. Collect
both seeds and reach the purple gate. The bar turns gold when you finish;
tap jump to start a new course. Pausing discards touches and background time,
not the stage. Use device rotation freely: previous touch locations do not
carry over into the new letterboxed/safe-area viewport.

The game produces 384×224 opaque sRGB pixels through
[`native-rgba-v1`](../../../cli/src/mobile_sdk/sprout_game.h). This profile is
CPU-rendered; it does not promise audio, haptics, store signing or GPU speeds.
Credit: the bundled course/metadata were authored for Sprout. Native physics
uses Jolt 5.3.0 under the separately shipped Jolt MIT notice.

The release test calls the public game from C, supplies the same 271 input
ticks as desktop **as touches**, and reads the victory pixels. The Carrot test
additionally checks three real jumps, both seed sensors, zero deaths and
restart. These Linux checks do not substitute for a device or simulator.
