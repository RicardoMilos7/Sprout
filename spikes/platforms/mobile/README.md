# Native mobile triangle, touch and sound

This is a runtime spike, not a shipping mobile editor. One Carrot scene defines
the WGSL triangle and the 960-frame, 16 kHz click. Android gives it an
`ANativeWindow` for Vulkan; iOS gives it a `CAMetalLayer` for Metal. The small
native hosts own input, lifecycle and playback of Carrot’s PCM. A failed
surface is reported; neither host draws a substitute triangle or requests a
microphone.

## What ran

Carrot 0.13.1 at `9a1bbdf13357`, LLVM 23.1, Release:

| Target | Observed, including after leaving and returning to the app |
| --- | --- |
| [Android 15/API 35 x86-64 emulator, SwiftShader](https://github.com/RicardoMilos7/Sprout/actions/runs/52395099388/job/162069174431) | The actual surface opened at 1080×2349, then 2400×1029 in landscape, and was recreated in portrait. Emulator touch input changed the triangle green → orange → green on screen. Android’s `AudioTrack` playback head reached exactly 960 frames on **both** taps. Host audio forwarding was disabled; this is in-device output instrumentation, not a listener’s report. |
| [iPhone 17 / iOS 26.2, ARM64 Simulator on Apple Silicon](https://github.com/RicardoMilos7/Sprout/actions/runs/52395099388/job/162069174813) | The Metal surface opened at 1206×2622, rotated to 2622×1206, and reopened in portrait. XCTest held and released the triangle before and after the return; screenshots checked the color and shape. Each tap measured **−12.8 dB** in `AVAudioPlayer` and completed 960 frames. |
| Linux native host / mobile archives | Independent C ABI tests exercise bounded PCM buffers, lengths and errors. The runnable APK contains both ARM64 and x86-64; building a device archive is not the same as running it on a physical device. |

The logs (`android-report.log`, `ios-report.log`) and screenshot sequences are
in the linked run’s **mobile-android** / **mobile-ios** artifacts. Physical
Android/iOS devices, hardware-speaker audibility and hardware-GPU performance
were **not** tested. This proves an instrumented OS sink, not the separate
portable `audio.Player` API on a handset.

## Reproduce

Use the [pinned compiler](../../../toolchain/carrot.json) and its official
packages. The ABI gate also needs matching `llvm-ar` and `llvm-nm`.

```sh
python3 spikes/platforms/mobile/build.py host
python3 spikes/platforms/mobile/build.py archives
```

**Android:** have JDK 17+, Android SDK platform/build tools 35 and NDK r27d
installed. `CARROT_SOURCE` below is the pinned Carrot checkout. Provider
downloads run only when explicitly requested.

```sh
export ANDROID_SDK_ROOT=/path/to/sdk ANDROID_NDK_HOME=/path/to/ndk
for target in aarch64-linux-android x86_64-linux-android; do
  python3 "$CARROT_SOURCE/packages/gpu/tools/provider.py" --target "$target" "/tmp/sprout-wgpu/$target"
done
python3 spikes/platforms/mobile/build.py android --release --debug-sign --wgpu /tmp/sprout-wgpu --out /tmp/sprout-probe.apk
python3 spikes/platforms/mobile/drive.py android --device emulator-5554 --apk /tmp/sprout-probe.apk --out /tmp/android-receipt
```

The automated driver uses a **disposable emulator**: it changes rotation and
clears its log. To try the app manually on your own selected device instead,
run `adb -s SERIAL install /tmp/sprout-probe.apk` then
`adb -s SERIAL shell am start -n org.sprout.spike/.Probe`. Hold and release
the green triangle, rotate, go Home, return and try again. A throwaway debug
signature cannot update an older installation signed with another key. No
distribution credentials or app store submission are involved.

**iOS:** Apple Silicon, Xcode with a booted iOS Simulator, XcodeGen, and
Pillow for the screenshot verifier:

```sh
python3 "$CARROT_SOURCE/packages/gpu/tools/provider.py" --target aarch64-apple-ios-sim /tmp/sprout-wgpu/aarch64-apple-ios-sim
python3 spikes/platforms/mobile/build.py ios-sim --release --wgpu /tmp/sprout-wgpu --out /tmp/SproutProbe.app
python3 spikes/platforms/mobile/drive.py ios --app /tmp/SproutProbe.app --device "$SIMULATOR_UDID" --out /tmp/ios-receipt
```

Use a non-positive surface status to diagnose a missing provider/drawable;
it is **never** a successful GPU frame. The simulator app is ad-hoc signed
locally, not a signed device build. Physical iOS deployment requires the
owner’s Xcode signing setup. Detailed runner settings live in the
[Mobile workflow](../../../.github/workflows/mobile.yml).
