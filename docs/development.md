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
