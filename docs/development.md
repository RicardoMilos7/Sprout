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
git -C .toolchain/carrot checkout --detach 831b822ad5d169dc7203901125bfe1020b076fd0
cd .toolchain/carrot
cargo build --locked -p carrot_driver
cd ../..
```

The build requires the Rust version in the compiler's `rust-toolchain.toml`, an
LLVM 23.1 development installation and a native linker. Use the
[upstream build instructions at the pin](https://github.com/RicardoMilos7/carrot/tree/831b822ad5d169dc7203901125bfe1020b076fd0#build-from-source).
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

The compiler output must include `carrot 0.12.1` and `commit: 831b822ad5d1`.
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

Workspace members are discovered under `packages/*` and `games/*`. Standalone capability
spikes live under `spikes/` and have their own acceptance criteria; a green core
test is not a GPU, device, scripting or physics verification. Keep real
device and native execution evidence separate from cross-compilation.

## CI and unsafe code

`python3 scripts/check.py --profile debug` (or `release`) runs the pinned
toolchain checks, including formatting, every member's lint and tests, and an
executed public example. Set `CARROT_BIN` to an absolute path if multiple
compilers are installed. Tests do not reuse cached passing results.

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
