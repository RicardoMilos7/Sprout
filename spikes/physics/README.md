# M0: Jolt falling boxes

Sprout drops **real Jolt rigid bodies** from Carrot. The program prints a table
of center heights (metres) and sleeping bodies at 0, 20, 60, 120 and 240 ticks.
There is no window; the numbers come from Jolt's body interface, not a ballistic
approximation. One call builds an isolated scene, advances every body in one
batch, and releases it. This is the M0 bridge experiment, not the public
engine physics API or a renderer.

## Run on your desktop

Install the [pinned Carrot compiler](../../toolchain/carrot.json), Python 3,
CMake 3.20+, a C++17 toolchain and a working native Carrot linker. You do not
need a Git checkout of Jolt. On Windows run in an x64 MSVC developer prompt; on Apple
Silicon use Xcode's command-line tools. From the repository root:

```sh
python3 spikes/physics/verify.py
```

On Windows use `py -3 spikes/physics/verify.py`. The default first build
downloads the pinned source; for an offline build add `--archive /path/to/jolt.tar.gz`.
The same SHA-256 is required either way. The runner builds both static
libraries, runs the C ABI and threaded tests, exposes the archives to the
linker without installing them system-wide, and runs Carrot formatting, checks,
lint, tests and the demo in debug and release. `--carrot`, `--cmake`,
`--build-dir` and `--jobs` are available. Nothing is loaded from a local
Jolt DLL at runtime.

The first Linux x86-64 run on Carrot 0.12.1 dev (`831b822ad5d1`) placed all
eight boxes asleep above the floor by tick 120. At tick 0 the lowest center was
4.0 m; at tick 20 it was 3.4312334 m; at tick 120 it was 0.47999972 m.
Tests use physical bounds, not universal bit-identical reference positions.

## Compare platforms

```sh
python3 spikes/physics/probe_targets.py --llvm-bin /path/to/llvm/bin
```

Without a foreign SDK this **does not run Jolt on another OS**. It compiles
the real Carrot API and its C-callable smoke test for Windows x64, macOS ARM64,
Android ARM64/x86-64 and iOS ARM64 device/Simulator. It checks each archive's
machine and symbols and checks that an iOS device object cannot be mistaken
for a Simulator object. The exported `sprout_box_probe()` returns zero only if
eight simulated boxes fall, settle on the floor, and sleep.

To link the complete Carrot–C++–Jolt executable using a real mobile SDK:

```sh
# Android NDK r27d; API 29 mobile binaries, statically linked C++ runtime.
python3 spikes/physics/probe_targets.py --ndk "$ANDROID_NDK_HOME" \
    --target aarch64-linux-android --target x86_64-linux-android

# On Apple Silicon with Xcode: distinct iOS device and Simulator SDKs, iOS 15+.
python3 spikes/physics/probe_targets.py --xcode \
    --target aarch64-apple-ios --target aarch64-apple-ios-sim
```

The executables are left in `spikes/physics/build/targets/<triple>/sprout_probe`.
For a connected Android API 29+ phone (or x86-64 emulator with the corresponding
binary):

```sh
adb push spikes/physics/build/targets/aarch64-linux-android/sprout_probe /data/local/tmp/sprout_probe
adb shell chmod 755 /data/local/tmp/sprout_probe
adb shell /data/local/tmp/sprout_probe
```

Expect exit 0. These are command-line/SDK smoke tests, not APK packaging or
iOS app lifecycle tests. For an iOS runtime check call `sprout_box_probe()` from
a device/Simulator app linked to the three like-target archives. Never substitute
the device ARM64 object for Simulator ARM64. A cross-built archive is **not**
a Windows/macOS/iOS/Android execution result.

## Run in a browser

```sh
# A WASI SDK holds clang and the C++ headers; the ones of version 35 are used in CI.
python3 spikes/physics/web/build.py --sdk /path/to/wasi-sdk --chromium /path/to/chrome
```

`--llvm-bin` and `--sysroot` name an LLVM and a WASI sysroot separately, and
`--archive` an offline copy of Jolt. The script compiles the same pinned Jolt and
the same C bridge to WebAssembly, runs the table above under Node, then opens a
page in the browser, in debug and in release.

A Carrot page has no C++ library, no exceptions, and nothing that runs before
`main`. So:

- `web/support.cpp` supplies the few functions Jolt expects. Locks do nothing,
  because a page has one thread. No library file of the SDK is linked, only its
  headers are read.
- Jolt's static data moves into a function that the bridge calls first. Only
  the 103 files that the bridge reaches are linked.
- The bridge runs on a stack of 1 MiB of its own. Carrot gives a page 64 KiB
  ([carrot#2166](https://github.com/RicardoMilos7/carrot/issues/2166)), and the
  first contact between two boxes needs more.

On December 28, 2026 the eight boxes in headless Chrome on Windows were at 4 m,
3.4312334 m and 0.47999972 m at ticks 0, 20 and 120, all asleep at tick 120:
the same numbers as the native Linux run. A step took about 0.003 ms on average
over 600 ticks, most of them with the boxes asleep. Jolt's SIMD code and its
threads are not used there.

### Independently observed target results (December 28, 2026)

All six linked job logs print **Carrot 0.13.1, commit `9a1bbdf13357`**.
These are receipts for the pinned M0 Jolt 5.3.0 **falling-box spike**, not
claims about every physics-engine feature, the current status of every CI job,
or the performance of hardware we did not run.

| Native/hosted target | Actual result |
| --- | --- |
| [Linux x86-64](https://github.com/RicardoMilos7/Sprout/actions/runs/52372533464/job/162010727718) | Native ABI/concurrent callers and Carrot test/demo in debug and release. |
| [Windows x64 MSVC](https://github.com/RicardoMilos7/Sprout/actions/runs/52372533464/job/162010728470) | Native ABI/concurrent callers and Carrot test/demo in debug and release. |
| [macOS Apple Silicon](https://github.com/RicardoMilos7/Sprout/actions/runs/52319465058/job/161848299438) | Native ABI/concurrent callers and Carrot test/demo in debug and release; not Intel macOS. |
| [Android](https://github.com/RicardoMilos7/Sprout/actions/runs/52395099388/job/162069174431) | NDK produced both ARM64 and x86-64 executables; the x86-64 executable actually ran on the Android emulator and passed the fall/contact/sleep oracle. No physical ARM64 device run. |
| [iOS](https://github.com/RicardoMilos7/Sprout/actions/runs/52395099388/job/162069174813) | Xcode linked separate device and Simulator ARM64 executables; the Simulator executed the correct binary and passed the same oracle. Device linking is not physical iPhone execution. |
| [Web: Node and Chrome](https://github.com/RicardoMilos7/Sprout/actions/runs/52391473011/job/162058476002) | Both debug and release ran the real linked Wasm Jolt bridge; Chrome reported 8/8 asleep. The earlier web object/archive restriction [Carrot #2117](https://github.com/RicardoMilos7/carrot/issues/2117) is closed. |

All three desktop logs show 4/4 Carrot tests in each profile, 2/2 CTests,
and the same eight-body trace: the lowest box moved from 4.0 m at tick 0 to
3.4312334 m at tick 20, settling at 0.47999972 m with all eight asleep at
tick 120 and 240. The browser's Node trace matched, and Chrome independently
checked the heights. The mobile command returns zero only if the physical
checks pass. Simulator, emulator and browser runs do not establish device
performance or a production browser-physics feature beyond this bounded spike.

## Boundary and scope

`src/falling.ct` exposes `falling_boxes(count, ticks, initial_y)`: 1–64 boxes,
0–600 fixed 1/60 s steps, finite height 1–32 m. Only a fixed-size, caller-owned
record crosses the boundary; no raw body handles or callbacks reach Carrot.
The C layer validates raw callers independently and never retains or writes
the output on failure. The bridge serializes ownership of Jolt's global type
registry, steps single-threaded, and removes and destroys each successfully
created body on every exit. The tests cover the limits, NaN and infinity,
gravity, contact, sleeping, replay isolation, and concurrent callers. Rebuilding
a scene per call makes the spike repeatable; persistent worlds, contacts and
engine job-system integration belong to the physics milestone.

Native dependency: Jolt Physics 5.3.0, commit
[`0373ec0d`](https://github.com/jrouwe/JoltPhysics/commit/0373ec0dd762e4bc2f6acdb08371ee84fa23c6db),
MIT. CMake verifies the tarball against
`834644d7e9dffee9be0220748015667649d3361611b01c7e6839a5eb58e89711` and
installs the [license notice](licenses/Jolt-MIT.txt) with the archives. The
upstream source, SDKs and binaries are not vendored.
