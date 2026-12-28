# Building a Studio SDK

This is **Studio and its native code SDK**, not an exported game. A game export
does not contain the editor or compiler. The installed launcher finds its own
package rather than relying on a global Carrot installation. Its compiler,
official packages, Sprout sources, templates, Jolt archives and GPU provider
remain on the machine; your project and its writable build cache stay separate.

With the installed CLI:

```console
sprout game new my_game
sprout game run my_game --frames 2 --json
```

Source developers can still use `sprout game new my_game --engine /path/to/Sprout`.
The native system linker is required to build game code: C/C++ build tools on
Linux, Xcode Command Line Tools on Apple Silicon, or Visual Studio Build Tools
with the x64 C++ workload and Windows SDK on Windows. Studio does not install
developer tools, change system-wide PATH or write to the installed SDK.

## Build and inspect without releasing

Read `docs/development.md` for the pinned compiler's native dependencies.
With the pin in `.toolchain/carrot` and the matching build prerequisites:

```console
python packaging/studio/build.py 0.1.0 /tmp/studio-sdk /tmp/studio-build
python packaging/studio/debian.py /tmp/studio-sdk /tmp/packages
dpkg-deb --info /tmp/packages/sprout-studio-0.1.0-linux-x64.deb
dpkg-deb -x /tmp/packages/sprout-studio-0.1.0-linux-x64.deb /tmp/studio-inspect
python packaging/studio/check_install.py /tmp/studio-inspect/opt/sprout-studio
```

Use new output directories; neither the stager nor packager overwrites an
artifact. The compiler source commit and its actual binary receipt must match
the engine pin. The version must match the committed Studio manifest. On a
machine with a desktop, add `--windows` to the final command to present real
editor and game window frames (it means *window suite*, not Windows OS).
A developer build depending on a local shared libLLVM is not a distributable
release; `--allow-dev-llvm` is only a local engineering check.

Extraction is not an OS installation, and checksum generation is not signing.
No installer, signature, signing identity, notarization ticket or tag is implied
by a source commit. Before a public distribution the owner must approve the
license and third-party redistribution notices (#132).
