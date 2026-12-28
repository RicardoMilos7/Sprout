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

Reproduce with the commands in [README.md](README.md), writing only to fresh
directories. Exact package bytes depend on compiler/build inputs; verify a real
download with the fingerprint and signature of its release, not this receipt.

Sprout's own MIT license does not resolve the separate [Carrot toolchain
redistribution question](https://github.com/RicardoMilos7/carrot/issues/2170).
This engineering receipt does not authorize public distribution.
