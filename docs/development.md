# Developing Sprout

Sprout is an edition-2027 Carrot **workspace**, not part of the compiler.
`packages/core` is the lowest layer and depends on no other engine package.
For a path dependency use the public package name `sprout_core`; ordinary game
code can import its API with `use sprout_core.FixedClock`.

## Get the right compiler

The source commit, version, and LLVM series are pinned in
[`toolchain/carrot.json`](../toolchain/carrot.json). A stable release that happens
to report the same version does not necessarily contain the same fixes.
From the **Sprout repository root**, clone Carrot into an ignored directory:

```sh
git clone https://github.com/RicardoMilos7/carrot.git .toolchain/carrot
pin=$(python3 -c 'import json; print(json.load(open("toolchain/carrot.json"))["commit"])')
git -C .toolchain/carrot checkout --detach "$pin"
cd .toolchain/carrot
cargo build --locked -p carrot_driver
cd ../..
```

The build requires the Rust version in the compiler's `rust-toolchain.toml`, an
LLVM 23.1 development installation and a native linker. Use the
[upstream build instructions at the pin](https://github.com/RicardoMilos7/carrot#build-from-source).
If necessary set `LLVM_SYS_231_PREFIX` to the LLVM installation before running
Cargo. On Windows, run from a Visual Studio x64 developer prompt and put
LLVM's `bin` on PATH so `LLVM-C.dll` can be loaded.

From the Sprout root on Linux or macOS:

```sh
export PATH="$PWD/.toolchain/carrot/target/debug:$PATH"
export CARROT_PACKAGES="$PWD/.toolchain/carrot/packages"
carrot --version
```

Or in PowerShell on Windows:

```powershell
$env:PATH = "$PWD/.toolchain/carrot/target/debug;$env:PATH"
$env:CARROT_PACKAGES = "$PWD/.toolchain/carrot/packages"
carrot --version
```

On Linux and macOS, Studio also links OpenSSL 3, which Carrot's `tls` package uses:
install `libssl-dev`, or `brew install openssl@3` and
`export LIBRARY_PATH="$(brew --prefix openssl@3)/lib"`.

The compiler output must match the version, commit prefix and LLVM series in
`toolchain/carrot.json`. Run `python3 scripts/check.py --profile debug` to validate
the actual receipt before any workspace checks.
The compiler embeds its matching standard library; the official packages
come from the same checkout.

## Develop a package

```sh
carrot fmt packages/core
carrot check . --workspace --all-targets
carrot lint packages/core --deny-warnings
carrot test . --workspace
carrot test . --workspace --release
carrot run packages/core --example fixed_clock
```

Workspace members are declared in the root `carrot.toml`, including engine
packages, game examples, the CLI and editor. Standalone capability
spikes live under `spikes/` and have their own acceptance criteria; a green core
test is not a GPU, device, scripting or physics verification. Keep real
device and native execution evidence separate from cross-compilation.

## Installed engine archives

An SDK built by [the Studio packager](../packaging/studio/README.md) includes
checked engine packages and native libraries for a fresh `sprout game new`
project's dependency chain. The installed launcher points new projects at the
tracked engine mirror, `toolchain/packages/sprout-sdk`, inside the compiler's
package directory. Carrot uses portable source names there, so the resulting
archives still work after an SDK is moved or installed in a path with spaces.
Existing projects using the SDK's original `packages/` paths still build.

The read-only `toolchain/bin/lib/carrot` directory holds Carrot's ordinary
`.ctlib`, `.code`, and native archive files for the exact shipped binary, host
triple, and dev/release profiles. `sprout-archives.json` there records the
engine commit and version, compiler binary hash and pin, LLVM version, target,
profiles, default build flags (`debug`, sanitizer, CPU, checking-allocator,
package-override and direct-archive choices), and each file's size and SHA-256
digest. The manifest is checked against the installed SDK receipt and compiler
bytes before a new game is qualified. macOS and Windows finalize this cache
**after** relocating/signing the compiler but before packaging it. No archive
is compiled with a different compiler and rebranded.

The staged target is always the SDK's own native desktop triple. A desktop
export for that same target can reuse the archives. Browser, Android and iOS
exports, cross-target desktop builds, debugger-symbol builds, sanitizers,
non-default CPU targets, package profile overrides and ordinary `carrot test`
checking allocators use different Carrot archive keys or refuse library
linking, so they keep normal source resolution and cannot select a host
archive for another target. A stale engine commit, compiler binary or pin,
profile list, flag set, target or file digest is rejected by the installed
receipt check; a missing or damaged file is ignored by Carrot's own archive
lookup and rebuilt from source instead of linked. The receipt tests in
`packaging/studio/test_archives.py`, `test_stage.py` and
`test_check_install.py` exercise these rejection paths, staging checksums and
notices, and the clean-install new-game qualification without a compiler.

Builds outside that profile (for example browser/mobile, debugger symbols,
sanitizers, or locally changed engine code) keep normal Carrot source
resolution. Missing or invalid cached artifacts fall back to source; the
installed receipt check reports a damaged package rather than treating it as
qualified. The shipped cache is never a user write location; remove a game
project's ordinary target directory or the user `CARROT_HOME` cache to reset
that game's builds. `carrot build --offline -v` shows library-code work; it
never needs to download a Sprout engine dependency. To deliberately make a
source comparison use `CARROT_NO_STD_ROUND=1 CARROT_NO_LIBRARY_CODE=1`.

The clean-installer check builds a Mover game in empty caches both ways,
checks the shipped-file digests, records cold times and the Unix link inputs,
and compares the game's two-frame output. It does not imply a native cache
for WebAssembly, Android, iOS or every optional plugin. Source workspaces
and their tests do not require an installed archive cache. Installed SDK
caches are never written by games; updating or uninstalling Studio replaces or
removes the cache with the installation, while deleting a game's `target/`
directory or its `CARROT_HOME` cache resets only that user's builds.

## CI and unsafe code

`python3 scripts/check.py --profile debug` (or `release`) runs the pinned
toolchain checks, including formatting, every member's lint and tests, and an
executed public example. Set `CARROT_BIN` to an absolute path if multiple
compilers are installed. Tests do not reuse cached passing results. The native
gate validates the exact declared workspace membership, checks each locked
target and launches each package's tests in a separate process. Hosted CI
uses a dedicated compiler cache, pruning regenerable library variants at
package boundaries when its explicitly configured disk budget is exceeded.

The hosted sanitizer run on Linux uses `--tests-only --sanitize address,undefined` with
`CARROT_CC=$PWD/scripts/clang-lsan`. That driver links fontconfig and ALSA into every test, because Carrot unloads
them after use and LeakSanitizer would take what they keep in their globals for lost. Every
other leak fails the test.

CI runs both profiles on native Linux x64, Windows x64 MSVC and Apple Silicon
macOS; it runs undefined-behavior checks on all three and ASan on Linux (Carrot
does not support ASan on the other two). These are configured gates, not a
claim that a platform passed before its job completes. The [pinned desktop
qualification](native-toolchain-receipts.md) links one complete six-profile
Native matrix and records its separate failed or unavailable checks. See the [build-time
method and same-machine comparison](reference-hardware.md).

### What the desktop gates cover

`Desktop` runs the CLI, isolated child-process tests and native package tests on
all three supported systems. Its macOS and Windows debug jobs build Studio once,
then run the four modes of `python scripts/check_studio.py --suite all`: crash
recovery, Play controls, presentation of the editor's 2D/3D/code windows, and
an independently opened, presented and closed game window. The runner must
have a native display and the graphics library of the pinned Carrot. The harness
requires each mode's own completion line as well as a successful exit; an
early quit is not a pass. These are configured gates, not a claim that the
present revision already passed them. Linux runs the headless crash smoke in
`Desktop`; `M0 spike gates` runs the window checks under Xvfb/Mesa. Physical
input, scanout and interactive latency are not measured by these jobs.

To reproduce, set `CARROT_WGPU_LIBRARY` using the pinned compiler's
`packages/gpu/tools/provider.py` as in the workflows. From a signed-in graphical
session run `python scripts/check_studio.py --suite all`; add `--studio PATH` to
use an already-built executable. `python scripts/check_crash.py` remains the
headless crash-only entry point. All probes work on temporary fixture copies.

The Windows bootstrap restores the compressed official LLVM archive and verifies
the pinned SHA-256 on both hits and downloads before extraction. It logs which
phase runs, refuses incomplete SDKs and leaves the existing test gates unchanged.
Repository-admin `main` branch protection is separate from defining tests in
YAML. This project also uses direct `main` checkpoints: don't enable a required
pre-merge policy silently or describe post-push checks as protection.

`python scripts/fetch_accesskit.py` puts the pinned AccessKit library in
`.toolchain/accesskit`. Studio and exported games need it to talk to screen
readers, and work without it.

Put `// SAFETY: <why the operation is sound here>` immediately before each
`unsafe` block, or as the first line inside it. Name the live owner, lifetime,
size, thread or other invariant that applies; a label alone is insufficient.
`python3 scripts/unsafe_inventory.py` prints counts per Carrot file, including
runnable examples and spikes, and fails if a block lacks a marked explanation.
Code review, not word counting, verifies that the invariant is true.

For building or checking the installable editor (not an exported game), see
[Studio SDK packaging and release verification](../packaging/studio/README.md).

## Profiling game-code reload

With the pinned compiler and the native Jolt link inputs on your path (see
[the physics package](../packages/physics/README.md)), build the CLI and run:

```sh
carrot build cli --locked --offline -o /tmp/sprout
python3 benches/reload_profile.py /tmp/sprout --machine-id reference-pc --out reload.json --strict-goals
```

The benchmark runs temporary copies of **Cliff Hop** and **Realm**, never
modifies the checked-in games, and edits a system while the real CLI watches
and runs its scene. It waits for the new system's first executed log, rather
than using the compiler's finish time as a stand-in. The receipt includes wall
time, time from change detection to swap, and glue, parse/check, native
codegen, link, load and swap timings in milliseconds. It names the engine
revision, compiler pin, machine, and game order; the first game has an empty
compiler cache and the second shares only that compiler cache.

The 1-second median edit and 3-second first-frame goals are enforced only
with `--strict-goals`. Leave it off when finding bottlenecks on a development
machine; a report from another machine is not a reference-PC pass.
`SPROUT_BUILD_TRACE=1` also emits the same compiler and reload phase lines on
standard error for a normal `sprout game run <game> --watch --json`; the
standard output protocol stays unchanged.

The watcher no longer scans game and plugin sources twice just to include and
exclude the lockfile. `scan-before` and `scan-after` in the same trace show
those costs. To measure only the fingerprint on unchanged files:

```sh
carrot build packages/script_host --example fingerprint_cost --locked --offline -o /tmp/fingerprint
/tmp/fingerprint /path/to/your/game
```

In a native Linux x86-64 dev build, using the exact `21d84931de7f` compiler,
a warm 512-file fixture (8 MiB of source bytes) took a median **146.97 ms**
per pair with two traversals versus **66.53 ms** with one. Three A/B/B/A
groups, eight invocations per sample, verified identical fingerprints.
This is just source scanning, not compile, link, swap or frame latency.

The [cloud Linux x86-64 Realm receipt](../benches/baselines/reload-realm-linux-x64-2026-12-31.json)
records a **54.860 s** first running frame from an empty source compiler
cache and two successful edits at **6.403 s** and **6.126 s**. The enclosing
compiler interval took **3.805–3.973 s** and state swap **2.009–2.445 s** after
each edit. This baseline predates the paired fingerprint and snapshot-forwarding
changes; it is not an end-to-end speedup or a reference-PC pass.

The host forwards the old game library's already-quoted Save reply into the
replacement library's ordinary Restore request. The replacement still parses
and validates the snapshot before taking over. For a 4,773,020-byte quoted
fixture, the [host-only wire benchmark](../benches/baselines/reload-wire-linux-x64-2026-12-31.json)
measured **61.860 ms → 4.423 ms** per byte-identical request on this Linux run.
This excludes both libraries' work. The native trace now labels `snapshot`
and `restore` separately inside `swap`, so stage save/restore and later
compiler work can be measured without conflating them with host encoding.

Realm's field migration also compares directly against borrowed default values
and validates the original part if the new build still has every field. The
[restore-only paired receipt](../benches/baselines/reload-realm-restore-linux-x64-2026-12-31.json)
contains a real 6,725,567-byte Realm snapshot that re-saves byte-for-byte after
restoration. Median latency was **154.55 ms vs 155.59 ms** in this run:
no speedup established. The matching native `carrot test --metrics` case
requested **2,814,706 fewer heap bytes** across its save, restore and
re-save. Requested bytes are not peak memory. Re-run the two measurements:

```sh
carrot run games/realm-demo --example reload_restore --locked --offline -O1
carrot test games/realm-demo --test reload_restore --metrics --locked --offline
```

At the native boundary the host now copies each live guest reply in bulk and
still verifies UTF-8 before interpreting it. In the [host-copy probe](../benches/baselines/reload-reply-linux-x64-2026-12-31.json)
a 2,806,938-byte buffer copied and validated in a median **23.91 → 9.60 ms**
in dev and **7.55 → 1.78 ms** in release. These isolate the copy only; they
are not whole reload or simulation timings.
