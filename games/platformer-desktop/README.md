# Pea Steps • desktop

Collect both seeds and reach the hillside flag. Your pea can jump just after
leaving a ledge or just before touching down. Falling below the course returns
you to the start; collected seeds survive a fall. The course, pixel shapes,
palette and short nonmusical sound effects were authored for Sprout. The
[course credit and license](../platformer/src/art/pea-steps.course.sproutmeta)
travel with the level. Jolt is pinned and carries its [MIT notice](../../packages/physics/licenses/Jolt-MIT.txt).

![Actual offscreen Pea Steps frame: a green pea jumping toward the second seed; HUD shows one seed and zero falls.](docs/pea-steps-tick-164.png)

This is the actual GPU readback at input tick 164, not a mockup. On Linux
x86-64, Mesa llvmpipe/Vulkan (software adapter) rendered the scene with its HUD
and the final focusable victory modal. The raw RGBA8 SHA-256 for this capture is
`02a6c3bd4f6baae17117d05a0521ac5561c93c79aa4bef3c80b9d9be9c1721ea`.
Different font rasterizers and GPU adapters need not reproduce that byte hash;
the runtime oracle checks expected geometry, compositing and sampled output.
Five actual jump/pickup events produced positive PCM samples at 48 kHz. This
is software-GPU and offline-audio evidence, not a physical display or speaker test.

## Run it

Build the pinned native physics dependency once. From the repository root:

```sh
cmake -S packages/physics -B target/pea-jolt -DCMAKE_BUILD_TYPE=Release
cmake --build target/pea-jolt --config Release --parallel
cmake --install target/pea-jolt --config Release --prefix "$PWD/target/pea-sdk"
export LIBRARY_PATH="$PWD/target/pea-sdk/lib${LIBRARY_PATH:+:$LIBRARY_PATH}"
carrot run games/platformer-desktop --locked --release
```

With a multi-config generator on Windows use the same CMake commands from a
developer shell; set its native library search path to the installed `lib`
directory (PowerShell: `$env:LIB="$PWD/target/pea-sdk/lib;$env:LIB"`). For a
cached or offline Jolt source tree, see the [shared dependency pin](../../cmake/SproutJolt.cmake).
You also need the native GPU provider and a working desktop session. With the
Sprout CLI installed, `cd games/platformer-desktop` and `sprout run --release`
launches the same project. For a machine without an audio endpoint, explicitly
use `carrot run games/platformer-desktop --locked --release -- --mute`.

| Control | Action |
| --- | --- |
| A / D or ← / → | Move |
| W, ↑ or Space | Jump |
| Esc | Pause or resume |
| Tab or ↑ / ↓, then Enter | Focus and activate a menu button |
| Left click | Activate a menu button |

The focusable menu offers Play/Resume, Restart course and Quit; the victory
screen offers Play again. Losing window focus pauses the game. Minimized windows
do not cause the simulation to advance in a catch-up burst.

## Reproduce the checks

```sh
carrot test games/platformer --locked
carrot test games/platformer-desktop --locked
carrot run games/platformer-desktop --locked --release -- --offscreen pea.rgba
carrot run games/platformer-desktop --locked --release -- --smoke --mute
```

The [271-tick recording](../platformer/src/art/reference.replay.json) is input,
not canned motion. The headless tests compare two independent Jolt worlds;
desktop tests send native-format key events through Sprout input and the real
focusable UI. The offscreen check plays the level, samples the mixer at 48 kHz,
composes a scene and HUD into a GPU texture and checks the readback. Its optional
file is raw top-to-bottom RGBA8, 768×384. The smoke check requires a native
desktop surface to present; a headless run or cross-build does not certify
physical keyboard/mouse handling, audio hardware or display presentation.
