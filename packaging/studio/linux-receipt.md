# Local packaging qualification

This tested the **packager**, not an official release or a physical desktop.
The Linux x86-64 engineering payload used Studio from the source line starting
at `c59b837`, CLI/launcher changes through `434946d`, Jolt 5.3.0, the
digest-verified wgpu-native 29.0.1.1 provider and a compiler built from
`9a1bbdf13357e4f47b729085912cc215b9e572b3` (Carrot 0.13.1, LLVM 23.1.9).

- Created a real Debian package (45,455,376 bytes for this specific unstripped
  development build). `dpkg-deb --info` read its metadata and `dpkg-deb -x`
  unpacked it into a fresh root. The relative `usr/bin/sprout` link worked.
- With previous Carrot paths/settings removed, the installed launcher created
  a fresh game without `--engine`. Its bundled compiler built the user's
  native plugin; exactly two game frames ran and the Hero entity was present.
  Four isolated guest crashes preserved unsaved editor work. Play, pause,
  single-step, resume, restart and stop preserved the edit scene.
- The package's own wgpu and Studio passed native offscreen 2D and 3D pixel
  checks on Vulkan/llvmpipe. Chrome edits changed no scene pixels; camera
  navigation changed 21,533 2D pixels and 156,443 3D pixels. Tooltip and
  portal composition passed independently. This is not hardware-GPU timing.
- The test host would not allow Xvfb's Unix-domain listener, so OS window
  presentation was **not verified here**. Prior source-checkout CI is not a
  signed-package result. No Debian system install/uninstall, signing,
  notarization, macOS or Windows runtime is asserted by this receipt.
- An engineering compiler may require local shared LLVM. Public tag jobs
  separately require static LLVM on Linux/macOS, the verified DLL on Windows,
  full redistribution review and signing credentials, and fresh OS-level
  install, start, render, play and uninstall runs.

## Standalone compiler pass

A second Linux package bundled a real **static-LLVM** optimized Carrot 0.13.1
driver from the same pin. With no externally installed LLVM 23, no development
library paths and plain `/usr/bin:/bin`, `carrot --version` reported LLVM
23.1.9; `readelf -d` listed no LLVM shared library. The driver was
186,693,160 bytes. This specific engineering .deb was 71,674,712 bytes
(SHA-256 `0113e9d2ea50b2cb3a0a11640150082e7c11efde09f60910db66604012e999b4`).
It contained the engine MIT and nine first-party/native inventory rows, 40
original Cargo notices covering 20 locked crates, Rust standard-library
notices and the LLVM distribution's original notices.

From a fresh unpack of those bytes, `check_install.py --require-notices`
verified the compiler and notices, compiled a newly created game without
`--engine`, loaded its library and ran two frames, passed all four isolated
crashes preserving edits, and exercised Play/pause/step/restart. A second
clean invocation with `--require-notices --gpu` passed both native offscreen
2D/3D pixel oracles on Mesa Vulkan/llvmpipe with the installed provider,
without exposing a development LLVM or external wgpu path. The source
and unstripped Studio/CLI inputs are engineering snapshots; checks on them
are not a signed-release or hosted fresh-OS-install receipt.

Reproduce with the commands in [README.md](README.md), writing only to fresh
directories. Exact package bytes depend on compiler/build inputs; verify a real
download with the fingerprint and signature of its release, not this receipt.

When this was recorded, Sprout's own MIT license did not resolve the separate [Carrot toolchain
redistribution question](https://github.com/RicardoMilos7/carrot/issues/2170). Carrot has been MIT since.
This engineering receipt does not authorize public distribution.
