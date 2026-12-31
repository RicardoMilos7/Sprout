# sprout

Install with the [pinned toolchain](../docs/development.md):

```sh
carrot install --path cli --locked --no-modify-path
```

Put the resulting Carrot installation's `bin` on PATH. The CLI uses the
official `args` package for argument parsing/help. All scene edits call
`sprout_commands`; no shell or file paths are accepted by the shared command
layer.

See the [agent quickstart](../skills/sprout/SKILL.md) for a runnable scaffold,
build/run/test and scene-authoring walkthrough. `sprout create WORLD` alone
writes an empty scene to stdout; with `--project NAME --engine ROOT` it
creates a fresh starter project and checks it with the local compiler offline.
Explicit local scaffold, asset import and release export operations write files; scene JSON commands do not.

`sprout edit METHOD PARAMS_JSON ...` reads one scene from stdin, performs up to
256 edits in a private session, and returns a canonical scene only if every
command succeeds. Undo and redo apply inside that session. To persist, validate
the exit code before replacing the old snapshot. Never redirect output back to
the input file; ordinary shells truncate it before Sprout starts.

`sprout query commands`, `query schema METHOD`, `query components`,
`query component-schema NAME`, and `query scene` discover
and validate the current headless scene API. Errors are structured with
`--json`. Explicit local `build`, `run` and `test` call the installed
Carrot in the current project with fixed arguments and optional `--release`.
Machine mode emits one JSON status object and suppresses child stdout; compiler
stderr remains visible. The runtime doesn't require CLI code.

The scaffold's `scene.json` is separate from the headless runnable core
example; it is not a rendered game yet.

## Write and run a game

```sh
sprout game new my_game --engine path/to/Sprout
sprout game list my_game
sprout game run my_game --stick 1,0 --frames 120
sprout game run my_game --watch
```

`new` creates a [game package](../packages/game/README.md) with a scene.
`list` builds it and prints its components, resources, events and systems. `run` plays
`scene.sprout.json`, or `--scene FILE`, without a window: `--stick X,Y` and repeatable
`--hold ACTION` set the controls and `--seed` the random sequence. `--watch`
plays in real time and swaps in the code when it changes; a build that fails, or that was
made for another engine, leaves the old code playing. `glue` only writes the
`src/lib.ct` that joins the marked items; the other commands do it by themselves. The exit
status is 1 if the game could not run. With `--json` every log line, reload
and the final state is one JSON object per line.

Each running session owns its own library under `target/sprout-live/`. A failed
compile or migration discards only the candidate; a successful swap unloads the
old library before removing its directory. You don't need to clean this folder
between edits, and should not delete it while Studio or the CLI is playing.

Give entities components with the `set_game_component` scene command, set what a
resource starts with with `set_resource`, and switch systems with `set_system`. `run`
executes the package's native code, so only run packages you trust.

## Import a shipping asset pack

```sh
sprout import --json --project-root games/pong-desktop \
  --output court.spk src/art/court.srg
```

The required project root contains `carrot.toml`; every source filename is
explicit and project-relative. Each must have an adjacent `.sproutmeta`
containing its stable UUID, kind, source credit and license. Supply the entire
dependency closure, in any order. Real image, WAV and embedded static GLB
adapters, pre-cooked runtime records, text/shader/bytes, scenes and prefabs use
the same Sprout asset registry. To cook an authored component scene explicitly,
add a repeatable `--authoring scene.json` with a `text` sidecar. The tool does not
guess a license/identity, scan directories, follow glTF external URIs, change
source files or rewrite sidecars.

It validates the batch, builds the canonical SHA-checked SPK1 pack and
independently reopens/mounts it. The JSON receipt reports the pack's SHA-256,
size, ordered stable IDs, decoded count and resident payload bytes. Publish
uses a synced, unique sibling file and the standard library's atomic
no-replace rename:
`--output` must be a fresh portable root-level `.spk` filename. Existing
files, directories and symlink aliases cannot be overwritten. Filesystems
without an atomic no-replace rename fail closed. Path containment checks both
portable lexical names and actual canonical regular files (including
sidecars), not merely string prefixes. This is a trusted **local** project
tool, not a race-proof filesystem sandbox against another malicious process
renaming project directories concurrently. If a failed publication also
cannot clean staging, the error identifies the temporary name. All input/batch limits are inherited
from the actual bounded asset importer.

Run the real subprocess fixture:

```sh
python3 cli/tests/check_import.py target/carrot/debug/bin/sprout
```

## Start from a complete game

From a writable projects folder, use `sprout game new my_game --starter platformer --engine "/path/to/Sprout"`. The same four starters appear in Studio's Project Hub: `platformer`, `top-down`, `third-person`, and `empty`. Omit `--starter` for the older Mover example. Existing folders are never overwritten. [Tutorials and verified routes](../docs/guide/README.md).

## Export a game made in Studio

```sh
sprout export desktop --project-root games/hop-demo
sprout export desktop --project-root games/hop-demo --output hop.zip --replace
sprout export desktop --project-root games/room-demo --list-media --json
sprout export desktop --project-root games/room-demo --output room.zip --omit-unreferenced-media
```

A project with a scene and no program of its own becomes a ZIP with everything
a player needs, for the system that the command runs on. It is the same package
as **File → Export…** makes in Studio. Without `--output` it goes to
`exports/<Title>-<version>-<system>.zip` in the project. A player unpacks it and
starts `<Title>.exe`, `<Title>.app` or, on Linux, the file `<Title>`; neither
Sprout nor Carrot has to be there.

| In the package | What it is |
| --- | --- |
| The program | The game's code, linked with Sprout's player. Nothing of Studio is in it |
| `wgpu_native` | The graphics library; on Windows also `vcruntime140.dll`, which it needs |
| `data/` | Scenes, prefabs, controls, settings and project data; pictures, models and sounds are kept by default |
| `licenses/` | The licences of the libraries and fonts inside |
| `sprout-export.json` | The size and SHA-256 of each file |

`game.sprout.json` holds the title, the version, the icon, the size of the
window, and whether it starts in fullscreen. The start scene is the one that
the project's scenes name. Studio changes all of them in **File → Project
settings…**.

It also holds how the picture is made, in the same window under **Picture**:

| Name | Value |
| --- | --- |
| `edges` | `temporal` (also when empty), `supersampled`, `msaa`, `smaa`, `fxaa` or `off`. In 2D, all but `off` draw at twice the size |
| `drawn` | 50 to 100: the drawn size of 3D in percent of the window's, with `temporal` only. 0 is 100 |
| `hold_rate` | `true` draws 3D smaller while the graphics card is too slow for 60 frames a second |
| `rays` | Bounced light in 3D, with `temporal` only. `probes`: from a grid of probes around the camera. `screen`: also from the last picture. `low`, `medium`, `high`: by following rays from each pixel, with soft sun shadows and (from `medium`) reflections. `off` and empty leave it out. A graphics card that cannot do one gets the next lower one |

[What each looks like and costs](../games/aa-demo/README.md). With `--software` edges are not smoothed.

- `--list-media` previews source-file selection without compiling or creating
  a ZIP. With `--json`, see `files`, `missing`, `unreferenced_media` and
  `omitted_media`. A regular desktop export adds those last two media lists
  to its build receipt.
- `--omit-unreferenced-media` leaves out media not named by authored scenes,
  prefabs, materials, screens or the game icon. It does **not** analyze
  arbitrary game code or templated file names. It keeps all project `data/`.
  Preview the result and list any dynamically loaded files with repeatable
  `--file PATH` before making the trimmed archive. Without opt-in, all media
  is still shipped.
- A selected source model with required Draco or Basis Universal compression
  must have its decoder in the destination package. The exporter includes the
  pinned Carrot SDK's native Draco provider and original notices when a model
  is selected. A developer can explicitly set `SPROUT_DRACO_REDIST_DIR` to a
  reviewed directory containing the native `carrot_draco.dll`,
  `libcarrot_draco.dylib` or `libcarrot_draco.so`, plus `LICENSE-DRACO` and
  `NOTICE-DRACO.md` from that provider. Optional glTF compressed sources can
  still use their uncompressed core fallback. KTX2 is included in media
  selection and glTF dependencies; arbitrary code-based loads are kept with
  `--file`.
- KTX/Basis is an optional separate redistribution: `SPROUT_KTX_REDIST_DIR`
  must identify a publisher-reviewed directory containing `ktx.dll`,
  `libktx.4.dylib` or `libktx.so.4` and **complete original**
  `LICENSE-KTX.txt`/`NOTICE-KTX.txt`. The exporter checks the native ABI and
  nonempty, bounded notice files, not a publisher's distribution rights. It
  never copies an arbitrary `CARROT_KTX_LIBRARY` or system installation, nor
  downloads a decoder. Check upstream's complete license inventory before
  supplying it. The game resolves a bundled KTX library beside its executable
  or in its `lib/`; explicit `CARROT_KTX_LIBRARY` remains authoritative.
- `--replace` puts the package in place of an older one.
- `--engine FOLDER` names the folder with Sprout's source for a project without
  code. A project with code names it in its `carrot.toml`.
- The first export builds the player in release mode, which takes a minute or so.
- The program is not signed. Windows SmartScreen and macOS Gatekeeper warn
  about it until you sign it, and on macOS notarize it, yourself.
- Linux needs a Vulkan driver and a compatible C library. Check the versioned
  glibc requirements of a bundle with
  `python3 scripts/check_game_export.py linux-floor game.zip --at-most 2.36`.
  This does not substitute for launching it with your target's display and
  graphics drivers.
- `<program> --frames 300 --picture shot.png` plays that many frames, saves the
  last one and prints what was seen and heard, to check a package.

`scripts/check_game_export.py` makes such packages and plays them in a clean
folder with real key presses; CI does so on machines without Sprout.

## Export a package that is a program, or a browser site

```sh
sprout export desktop --project-root games/pong --output pong-release.zip
sprout export aarch64-unknown-linux-gnu --project-root games/pong --output pong-arm64.zip
sprout export web --project-root games/sprites-web --file verify.mjs --output web-release.zip
sprout export web --project-root games/pong/web --file host.mjs --output pong-web.zip
sprout export web --project-root games/screens-demo --output market-web.zip
```

`desktop` packages a program for this machine. A standalone Carrot program can
also request `x86_64-unknown-linux-gnu`, `aarch64-unknown-linux-gnu`,
`x86_64-pc-windows-msvc`, `aarch64-pc-windows-msvc` or `aarch64-apple-darwin`.
Supply Carrot's target SDK, compiler driver and native libraries before a
cross build, for example `CARROT_CC_AARCH64_UNKNOWN_LINUX_GNU` and
`CARROT_SYSROOT_AARCH64_UNKNOWN_LINUX_GNU`. The ZIP verifies the requested CPU
and executable format. It includes your explicit `--file` resources, not the
other system's library files or a Studio scene player. To export a Studio
scene project today, run `sprout export desktop` on its target system.

For a package with several binary targets, select `--bin NAME`. The browser
target is `web` or `wasm32-browser`; it requires
the game's own root `index.html`. Build the host to load the generated
`sprout.mjs` and `sprout.wasm` in the same directory, as the real sprite sample
does. This tool deliberately does not invent a generic asynchronous WebGPU
host or rewrite the game's HTML. Include each required host script, stylesheet,
image or other resource with repeatable `--file PROJECT_RELATIVE_PATH`.
A Studio project containing only a native game-script library is **not** a
browser program. Use a static browser entry and host, or export that game for
desktop. The CLI reports a missing web host or native-only game before compiling.
See [browser scene export status](../docs/browser-scene-export.md) for what
that means for Cliff Hop, Crate Room and the network demo.
When exporting a game outside the source tree, pass `--engine /path/to/Sprout`
or set `SPROUT_ROOT` to that directory. The generic package includes the engine’s
original text under `licenses/Sprout-MIT.txt`. A generated project’s
`Sprout-LICENSE.txt` is used when no engine source is available. This notice
covers Sprout, not your code or art; include the asset creators’ own notices with
`--file`.

Use repeatable `--asset-pack PROJECT_RELATIVE_SPK` for explicitly selected,
integrity/graph-validated shipping packs created by `sprout import`. Their
project-relative names are preserved. No project tree, hidden files or
credentials are automatically copied. The desktop entry is `sprout-app`
(`sprout-app.exe` on Windows); extract the ZIP and run it using the platform
runtime/provider dependencies required by your actual game. Dynamic GPU or
other native providers are **not** silently bundled; explicitly include
the permitted local resources your application needs.

The explicit trusted local compiler runs the pinned release build in a
fresh project-local staging directory, using `--locked --offline` and bounded
compiler parallelism. Packaging verifies the actual native executable or
browser Wasm signature and generated module, sorts portable ZIP entries,
preserves native executable permission bits and includes
`sprout-export.json` with target, entry point and per-file SHA-256. The
archive is reopened and every file digest and permission is checked before
atomic no-replace publication to the requested fresh root-level ZIP. ZIP
timestamps are normalized; independent compiler builds are not claimed
byte-identical. Input resources are bounded (32 MiB/file and 64 MiB total,
64 files), canonical ordinary project files only, and the same trusted-local
path/atomic publication contract as import applies. No arbitrary shell
commands, remote execution, project signing, notarization, app-store
distribution or cross-platform SDK setup are implied.

### Android and iOS

For a portable native game such as [Pong](../games/pong/mobile), build an
unsigned app from a locked, offline Carrot static library and its local SDK:

```sh
sprout export android --project-root games/pong/mobile --output pong.apk
sprout export ios --project-root games/pong/mobile --output pong.ipa
sprout export ios-simulator --project-root games/pong/mobile --output pong-sim.zip
```

All output names are **fresh files in the project root**. Android requires
JDK 17+, Android SDK Platform 35, Build Tools 35.0.0 and NDK 27.3.13750724;
set `ANDROID_SDK_ROOT` and optionally `ANDROID_NDK_HOME`. Packages contain
arm64-v8a and x86_64 libraries; Android 10/API 29 is the minimum OS. Apple
packages require Apple Silicon macOS and Xcode: device and Simulator are
**different ARM64 platforms**, so choose the matching command. Minimum iOS
is 15. Export never installs apps, starts a simulator, signs a binary, fetches
an SDK, grants permissions, notarizes it or submits it to a store. A device
IPA alone cannot be installed without the owner's certificate and profile.
Signing, provisioning and any device-install steps are separate: the receipt says
`"signing": "unsigned"`, `"installed": false` and `"executed": false`.

**Sign it yourself**, with keys that stay outside the project and the repository:

- Android: `apksigner sign --ks YOUR.keystore --out signed.apk pong.apk`, then
  `adb install signed.apk`. The package is already aligned; do not run `zipalign` after signing.
- iPhone: put your provisioning profile into `Payload/SproutGame.app/embedded.mobileprovision`,
  then `codesign --force --sign "Apple Development: …" --entitlements YOUR.plist Payload/SproutGame.app`
  and zip `Payload` again. The bundle ID must be the profile's.
- Simulator: `codesign --force --sign - SproutGame.app`, then `xcrun simctl install booted SproutGame.app`.

**What the app does with the screen.** The picture is 32-bit sRGB in the size that the game
names, at most 2048 by 2048. It is enlarged without smoothing to fit between notches, bars and
round corners, and centered. No compressed textures are used, so there is nothing to choose
between ASTC and ETC2. Up to eight fingers keep their own number. Leaving the app or turning
the screen lets go of all fingers, and time away does not count. The match is kept while the
app stays in memory; a new start begins a new one.

`python3 scripts/play_mobile_game.py` plays an exported package on an emulator or simulator and
judges pictures of the screen. The **Mobile spikes** workflow does so for both sample games.

Set the application ID, display name, version and build in
`sprout.mobile.json`; see the [sample and C ABI](../games/pong/mobile).
This `native-rgba-v1` profile presents opaque pixels supplied by **your
Carrot game** and forwards multiple touches, pauses and orientation changes.
It is not a GPU renderer or a mobile port of arbitrary desktop Studio
projects. Select additional resources/notices with repeated `--file`
project-relative paths; the engine's MIT notice is included independently.

Extract the browser release and serve its directory over a local HTTP server;
WebGPU requires a suitable browser/secure context and adapter. Verify actual
native execution and the original browser export with:

```sh
python3 cli/tests/check_export.py target/carrot/debug/bin/sprout --chromium /path/to/chrome-headless-shell
```

Omit `--chromium` only for an explicitly compile/package-only browser check.
The browser option runs the exported Wasm, generated JS glue and packaged host
module through the real project's pixel/presentation oracle; it is not a
mock-render test.

The registered component example `sprout.Actor` has a real versioned type
descriptor. Use `sprout query component-schema sprout.Actor --json` to get its
exact ID, then `sprout query component ENTITY --component sprout.Actor
--type-id ID --path /health --json < scene.json` to query an attached value.
The agent quickstart includes the corresponding add and edit operations.

Authoring documents accept up to **16,384 entities** and **8 MiB** of JSON.
These are shared scene limits, not limits on a smaller transport page or the
runtime ECS. Each individual command JSON is bounded to 4 KiB.

For the second mobile game, [Pea Steps](../games/platformer/mobile), use
`"jolt": true` and prepare target-specific physics archives under
`SPROUT_MOBILE_JOLT`. The real game and its native C++ solver are statically
linked per ABI, with the original Jolt and appropriate SDK notices.
**No Jolt provider is needed for Pong.**
