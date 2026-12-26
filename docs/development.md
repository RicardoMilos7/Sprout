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

CI runs both profiles on native Linux x64, Windows x64 MSVC and Apple Silicon
macOS; it runs undefined-behavior checks on all three and ASan on Linux (Carrot
does not support ASan on the other two). These are configured gates, not a
claim that a platform passed before its job completes. See the [build-time
method and same-machine comparison](reference-hardware.md).

Put `// SAFETY: <why the operation is sound here>` immediately before each
`unsafe` block, or as the first line inside it. Name the live owner, lifetime,
size, thread or other invariant that applies; a label alone is insufficient.
`python3 scripts/unsafe_inventory.py` prints counts per Carrot file, including
runnable examples and spikes, and fails if a block lacks a marked explanation.
Code review, not word counting, verifies that the invariant is true.
