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
`CARROT_CC=$PWD/scripts/clang-lsan`. That driver links two things into every test: an exception
for the signal stack that each Carrot thread leaks, and fontconfig and ALSA, which Carrot unloads
after use. LeakSanitizer then takes what they keep in their globals for lost. Every other leak
fails the test.

CI runs both profiles on native Linux x64, Windows x64 MSVC and Apple Silicon
macOS; it runs undefined-behavior checks on all three and ASan on Linux (Carrot
does not support ASan on the other two). These are configured gates, not a
claim that a platform passed before its job completes. See the [build-time
method and same-machine comparison](reference-hardware.md).

### What the desktop gates cover

`Desktop` runs the CLI, isolated child-process tests and native package tests on
all three supported systems. `M0 spike gates` additionally opens Studio and the
separate game window on Linux using Xvfb/Mesa. Its `--play-smoke`, `--window-smoke`
and `--game-smoke` come from the actual Studio executable. At this revision there
is **no native interactive Studio window/play/game CI smoke on Windows or macOS**:
no validated visible-window/GPU session is configured on those runners. Native
package checks there and Linux software rendering do not establish this coverage.
On a desktop with the native GPU provider, use the commands in the
[Studio smoke step](../.github/workflows/spikes.yml) for the corresponding mode;
`xvfb-run` is Linux-only.

The Windows bootstrap restores the compressed official LLVM archive and verifies
the pinned SHA-256 on both hits and downloads before extraction. It logs which
phase runs, refuses incomplete SDKs and leaves the existing test gates unchanged.
Repository-admin `main` branch protection is separate from defining tests in
YAML. This project also uses direct `main` checkpoints: don't enable a required
pre-merge policy silently or describe post-push checks as protection.

Put `// SAFETY: <why the operation is sound here>` immediately before each
`unsafe` block, or as the first line inside it. Name the live owner, lifetime,
size, thread or other invariant that applies; a label alone is insufficient.
`python3 scripts/unsafe_inventory.py` prints counts per Carrot file, including
runnable examples and spikes, and fails if a block lacks a marked explanation.
Code review, not word counting, verifies that the invariant is true.
