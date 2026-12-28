# Native mobile Pong

The Android and iOS adapters link the same `sprout_pong` Carrot game as the
desktop and browser builds. This profile renders opaque 320×180 sRGB pixels in
Carrot; the platform only presents the buffer and forwards touch/lifecycle.
It is not a WebView, Jolt or a GPU-performance demonstration.

Tap the middle third to serve immediately, or wait for the serve countdown.
After either player reaches seven, tap the middle again for a new match. Touch the upper or lower half on either side to
move its paddle; two players can hold independently. A cancelled pointer only
releases its own control. The original fixed-step rules and score apply.

The project specifies an application ID and version in `sprout.mobile.json`.
Native calls are documented in [sprout_game.h](../../../cli/src/mobile_sdk/sprout_game.h).
The host owns the game on one UI thread throughout its lifetime, even when it
recreates its drawable. Frame capacity is measured in pixels, never bytes.
An invalid buffer is rejected before the game advances. Open/close a fresh game
on a genuine process restart; do not pretend that the OS persisted a match.

## Reproduce the portable gate

From the repository root on Linux, with the pinned compiler and a C compiler:

```sh
carrot test games/pong/mobile --locked --offline
carrot build games/pong/mobile --release --locked --offline -o /tmp/pong.a
cc -O2 -Wall -Wextra -Werror -Icli/src/mobile_sdk scripts/fixtures/mobile_game_smoke.c /tmp/pong.a -lm -ldl -lpthread -o /tmp/pong-check
/tmp/pong-check
```

This exercises the actual ABI: independent touches, short-buffer rejection,
pause/resume while exchanging the 57,600-pixel output, and a fresh game.
It is a host test, **not Android or iOS execution**.

## Produce real apps

Use the Sprout CLI with the locked code; unlike a generic native desktop
project, this package explicitly provides all eight mobile entry points. A
different game can implement the same header and provide its own metadata.
It does not have to implement Pong or reuse this rasterizer.

| Target | Output | Required build host |
| --- | --- | --- |
| `android` | Unsigned APK, ARM64 + x86-64, Android 10+ | JDK 17+ and Android Platform 35, Build Tools 35.0.0, NDK r27d |
| `ios-simulator` | ZIP with ARM64 Simulator `SproutGame.app` | Apple Silicon macOS with Xcode and iOS Simulator SDK |
| `ios` | Unsigned IPA, ARM64 iOS 15+ | Apple Silicon macOS with Xcode and iPhoneOS SDK |

From the engine checkout, with a built `sprout` on PATH:

```sh
sprout export android --project-root games/pong/mobile --output pong.apk --file README.md
sprout export ios-simulator --project-root games/pong/mobile --output pong-sim.zip --file README.md
sprout export ios --project-root games/pong/mobile --output pong.ipa --file README.md
```

The output and digest appear in the JSON receipt. Output files live inside the
project; an existing name is never replaced. Set `ANDROID_SDK_ROOT` to your
Android SDK and, if not in its standard subdirectory, `ANDROID_NDK_HOME`.
Set `DEVELOPER_DIR` if Xcode isn't your system default. No host is downloaded.
**No signer, installer, store account or connected device is used by export.**
Use your own Android signing process or Apple's signing/provisioning workflow
if you decide to distribute/install the device build. A Simulator archive is
not an iPhone package despite the shared ARM64 CPU.

Independent artifact gates (run the appropriate one on each SDK host):

```sh
python3 scripts/check_mobile_game.py portable
python3 scripts/check_mobile_game.py android --cli /path/to/sprout
python3 scripts/check_mobile_game.py apple --cli /path/to/sprout
```

The Android audit verifies launcher metadata, compiled DEX, 16 KiB native
library alignment, both actual JNI library architectures, symbols, and that
the APK is unsigned. The Apple audit checks Info.plist, native executable
platform and permissions, unsigned status, resources and notices. Packaging
is **not** a device/emulator execution or hardware performance test.

When you choose to run an installed build on a device: check the score and
two paddles appear; move them with independent fingers; lift only one, tap the
middle to serve, rotate, background the app and restore it. The game must
preserve the current match while discarding held input and background time.
After a full process restart a fresh match is expected. Check portrait,
landscape and cutout/safe-area edges. Record OS, device and outcome; a desktop
or emulator pass does not prove a physical device passed.
