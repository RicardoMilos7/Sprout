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

Workspace members are discovered under `packages/*`. Standalone capability
spikes live under `spikes/` and have their own acceptance criteria; a green core
test is not a GPU, device, scripting or physics verification. Keep real
device and native execution evidence separate from cross-compilation.
