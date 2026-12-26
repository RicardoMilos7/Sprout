# Native mobile platform spike

**Status: native triangle presentation is blocked, not shipped.** The same
Carrot scene, WGSL pipelines and click as the working browser demo compile
into mobile archives. Android and iOS hosts here pass actual window/touch
events and play Carrot's WAVE data using OS audio. Neither uses a substitute
renderer. If presentation cannot start, the host displays the failure, and
the user can still test the independent input/PCM path.

## What was observed

| Target | Observed on the pinned compiler | Still required |
|---|---|---|
| Linux native host | C test linked against the real Carrot archive. WAVE layout, length, signal, short-buffer guards, null and invalid calls passed. | This is an ABI/PCM test, not a mobile display or speaker. |
| Android ARM64 and x86_64 | ELF64 relocatable objects; five ABI exports; real NDK r27d/API 29 JNI shared objects with no undefined symbols at link; SDK 35 DEX, alignment, two-ABI APK and debug signature verified. | Install on an emulator/device, check touch, cancel and audible playback. Native presentation cannot pass until the Android GPU surface is implemented. |
| iOS device ARM64 and Apple Silicon Simulator | Mach-O ARM64 objects checked for separate device/Simulator platform IDs, iOS 15 minimum and all five ABI exports. | Xcode link and simulator execution; actual device execution and sound. No physical iOS device or Apple SDK was used for this result. |

C-level `sprout_mobile_open` returns typed status codes, writes zero to
the output on failure and never accepts a synthetic window ID. The input
layer retains the surface until after the Carrot renderer is closed, handles
orientation/size change by replacing the renderer, and drops it on pause or
view removal. The iOS and Android hosts never request microphone access.
The scene and click are authored in Carrot; the Objective-C/JNI/Java code
is OS hosting glue only, not a second implementation of the renderer or mixer.

## Repeat the checks

Use the project's pinned Carrot toolchain and official packages. The archive
gate also needs `llvm-ar` and `llvm-nm` on PATH (matched LLVM tools preferred).

```sh
python3 spikes/platforms/mobile/build.py host
python3 spikes/platforms/mobile/build.py archives
```

Android packaging requires JDK 17+ (with javac), SDK Platform 35, SDK Build
Tools 35.0.0 and an Android NDK. These commands do not install anything.

```sh
export ANDROID_SDK_ROOT=/path/to/sdk
export ANDROID_NDK_HOME=/path/to/android-ndk-r27d
python3 spikes/platforms/mobile/build.py android --out /tmp/sprout-unsigned.apk
# For an explicitly local smoke only, make a throwaway debug signature:
python3 spikes/platforms/mobile/build.py android --debug-sign --out /tmp/sprout-debug.apk
```

With a test device of your choice connected and selected, run
`adb install /tmp/sprout-debug.apk` and
`adb shell am start -n org.sprout.spike/.Probe`. The two bundled ABIs both
target API 29+. On the pinned version, expect status **-2** and no triangle;
tap the surface for the cue, background/resume, rotate, and tap again.
A different ephemeral debug signature cannot update an older installation.
No app store submission, network permission, distribution key or signing
credential is part of the build.

Apple Silicon macOS + Xcode are needed to build the unsigned-for-distribution
simulator probe. It is locally ad-hoc signed for Simulator; this does not
make a signed device app.

```sh
python3 spikes/platforms/mobile/build.py ios-sim --out /tmp/SproutProbe.app
xcrun simctl install booted /tmp/SproutProbe.app
xcrun simctl launch booted org.sprout.spike
```

Tap and release, rotate, and background/resume. A non-positive status is
not a successful GPU frame. Render status `-3` means the provider could
not open; `-4` means the retained CAMetalLayer could not be configured.
A physical device requires an owner-provisioned Xcode/signing workflow.
Never commit keys.

## Upstream gates and replacement plan

- [Carrot #2116](https://github.com/RicardoMilos7/carrot/issues/2116):
  the bundled GPU provider tool rejects all three mobile ARM64 triples;
  Android lacks an `ANativeWindow` surface; the Metal descriptor path is
  selected only under `Os.MacOs`, not `Os.Ios`. Run
  `python3 packages/gpu/tools/provider.py --target aarch64-linux-android /tmp/wgpu`
  (or `aarch64-apple-ios` / `aarch64-apple-ios-sim`) in the pinned Carrot
  checkout. Each reports “No pinned wgpu-native build for target triple”.
  Once a compatible provider and API land, update the Carrot pin, replace
  the explicitly blocked Android branch with the public Android surface
  constructor, and rerun the device/simulator probes. Require actual
  green/orange triangles, working touch cancel and audible cues before
  marking mobile presentation as working.
- [Carrot #2118](https://github.com/RicardoMilos7/carrot/issues/2118):
  the official audio package's DSP/PCM works, but `audio.detect_backend()`
  selects the Null backend unconditionally on Android and iOS. The
  application-supplied OS sinks use Carrot's actual clip as a workaround;
  they do not prove generic `audio.Player` playback. Minimal repro:
  `carrot build --lib spikes/platforms/mobile/repro/audio_backend.ct --target aarch64-apple-ios --release --emit llvm-ir-opt -o mobile.a`;
  repeat with `aarch64-linux-android`. In each target's `mobile.a.opt.ll`,
  `sprout_probe_has_live_default_audio` is exactly `ret i32 0`.
