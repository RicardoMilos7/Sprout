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

## Build and export the mobile game

This game sets `"jolt": true` in `sprout.mobile.json`. Set up the SDK described
in the [CLI guide](../../../cli/README.md#android-and-ios). Prepare the
officially pinned Jolt build **once per target**, outside the game or repository:

```sh
export SPROUT_MOBILE_JOLT="$HOME/.sprout/mobile-jolt/5.3.0"
# On the Android build host with ANDROID_NDK_HOME set:
python3 scripts/prepare_mobile_physics.py android --out "$SPROUT_MOBILE_JOLT" --jobs 3
# On an Apple Silicon Mac with Xcode:
python3 scripts/prepare_mobile_physics.py apple --out "$SPROUT_MOBILE_JOLT" --jobs 3
```

With a pre-downloaded Jolt source archive, also pass `--archive /path/to/jolt.tar.gz`;
the source hash must match the engine pin even offline. The provider root has
`arm64-v8a/`, `x86_64/`, `iphoneos/` and/or `iphonesimulator/`; each contains
`lib/libsprout_physics2d.a`, `lib/libJolt.a` and the installed Jolt notice.
No shell commands, custom compiler flags or arbitrary linker paths are read
from the game manifest. A missing provider is an error; no alternative solver
silently takes over.

```sh
sprout export android --project-root games/platformer/mobile --output peas.apk --file README.md
sprout export ios --project-root games/platformer/mobile --output peas.ipa --file README.md
sprout export ios-simulator --project-root games/platformer/mobile --output peas-sim.zip --file README.md
python3 scripts/check_mobile_game.py android --game platformer --cli /path/to/sprout
python3 scripts/check_mobile_game.py apple --game platformer --cli /path/to/sprout
```

The archive preserves separate engine, Jolt and (Android static C++ runtime)
SDK notices. The embedded course retains its original source and sidecar
(`LicenseRef-Sprout-Original`); the engine notice is not a license grant for
user-supplied assets. No keys are generated, no app is signed or installed.
For the portable two-finger/relaunch and true collision proof, run
`python3 scripts/check_mobile_game.py portable --game platformer --jolt-native-lib /path/to/desktop/stage/lib`.
