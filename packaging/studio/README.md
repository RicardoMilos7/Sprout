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

`build.py` stages the default game engine dependency chain as dev/release
compiled packages. If running `stage.py` manually, pass `--seed-libraries` to
do the same. Linux prepares these at staging time; macOS and Windows prepare
them against the finalized compiler inside their native packager. The
[archive layout and fallback rules](../../docs/development.md#installed-engine-archives)
explain what is cached. The installer check names reused archives and compares
the cold build with an all-source build. The native release and unsigned
rehearsal jobs require the archive receipt with `--require-archives`,
independently of `--require-notices`. An older source-only installation can
still be checked with the notices option alone. Unit coverage in
`packaging/studio` checks the manifest against wrong engine commits, compiler
pins, targets, profiles and flags; verifies seeding, notices and checksums;
and exercises `check_install.py` archive consumption, including the
source-only rejection path, without needing a built compiler.

[Linux dev smoke receipt](evidence/engine-archives-linux-dev.json): recorded
with compiler `21d84931de7f` (before the current `46770beb` pin), the
installed-layout launcher made a Mover game using an SDK in a relocated folder
with spaces. The cold offline build took 1.600 seconds with the SDK's archives
and 20.102 seconds from source, with separate clean caches. The linker used 20
named installed archives and no engine archive was regenerated. The two native
builds ran two frames and produced the same game output. This is one
dev-profile pair using the debug compiler from that pin, not a signed
installer, a release-profile comparison, or a result from another OS or the
reference PC. Current-pin package and cold-budget gates remain pending.

[Damaged-archive rehearsal](evidence/engine-archives-linux-corrupt-dev.json):
also recorded with `21d84931de7f`, the installed receipt rejected a same-size
modification of its 28,933,778-byte game archive. With a fresh writable cache,
the compiler did not link the damaged copy and linked an archive rebuilt from
source instead. The Linux Mover CLI produced the same two-frame result and one
live body. The healthy cold build took 1.168 seconds and the deliberately
damaged build took 12.354 seconds in that separate local dev run. No installed
system package was modified.

Extraction is not an OS installation, and checksum generation is not signing.
No installer, signature, signing identity, notarization ticket or tag is implied
by a source commit. Sprout itself is MIT; so is Carrot. This does not cover LLVM or
third-party payloads. Complete the distribution notice review before release.

## Tag and signing contract

`.github/workflows/studio-release.yml` runs **only on version tags**. The tag
must point into main and match `editor/desktop/carrot.toml`. First a build
job without signing secrets prepares the SDK on each native OS. The Apple job
rewrites Homebrew dependencies to bundle-local loader paths and rejects
unresolved libraries. Three separate fresh runners install, start and remove
the native packages. The Linux runner uses an actual Xvfb window; the Apple
runner checks Developer ID, Gatekeeper and the stapled ticket; Windows checks
the pinned, timestamped publisher of Setup, Studio and Uninstall. None of the
test runners installs or checks out a separate Carrot toolchain.

Only after all three pass does the protected job produce
`verified-studio-VERSION` containing:

- `sprout-studio-VERSION-linux-x64.deb`
- `sprout-studio-VERSION-macos-arm64.dmg`
- `sprout-studio-VERSION-windows-x64.exe`
- `SHA256SUMS` and its detached signature `SHA256SUMS.asc`

Only those five final artifacts should be attached to a release. Intermediate
`sdk-*` and `candidate-*` artifacts are not completed releases. The workflow
has only read access to repository contents: it cannot invent a tag, post a
release, change a setting or upload a file to a public release on its own.

## Rehearsal without keys

`.github/workflows/studio-rehearsal.yml` does everything of a release that needs
no key: it builds the SDK on the three systems, packages it, and installs,
starts and removes it on three other fresh machines, with `check_install.py`.
No release is planned for now ([#131](https://github.com/RicardoMilos7/Sprout/issues/131)),
so it runs only by hand: `gh workflow run "Studio packages, unsigned"`.

The packagers write these only when asked with `--unsigned` (`-Unsigned` on
Windows), and the files end in `-unsigned`: the checksum step of a release looks
for the exact release names and refuses them. A rehearsal proves neither the
publisher checks nor notarization, and the macOS one runs without the hardened
runtime, because Apple Silicon starts only signed programs and an ad hoc
signature has no publisher. Do not give these files to players or users.

## Licenses

Every package has `licenses/README.md`: each part, its license and a link to its
text. `check_install.py --require-notices` fails when a part or a text is missing.

## What to review

`python packaging/studio/review.py SDK contents.md` lists every native file of
an SDK with its size, digest and the libraries it asks the system for, and
the license of every part. A rehearsal attaches one list for each system
(`contents-*`) and shows it in its summary. It decides nothing: read the three
lists, then write `notices/DISTRIBUTION.md`.

The Windows SDK also carries Microsoft's `vcruntime140.dll`, from the folder of
the build tools that is meant to be passed on. A new Windows does not have it,
and the compiler and the graphics library do not start without it. The packager
stops when a program needs a part of that runtime which is not beside it; the
hosted machines have their own copy and would hide that.

**Owner prerequisites (never commit private keys):** review all redistribution
terms, retain Sprout's chosen MIT `LICENSE`, ensure `docs/third-party-notices.md` is
current, and add the reviewed notices under `packaging/studio/notices/`,
including `DISTRIBUTION.md` covering the exact pins and per-platform binaries.
Place the public checksum-verification key in
`packaging/studio/release-signing.asc` and publish its full primary fingerprint
through an independent trusted channel. Require reviewer approval for the
`sprout-release` environment and restrict its deployment tags. Set:

| Use | Protected secrets | Nonsecret expected values |
| --- | --- | --- |
| Developer ID + notarization | `SPROUT_MAC_P12_B64`, `SPROUT_MAC_P12_PASSWORD`, `SPROUT_MAC_NOTARY_P8_B64` | `SPROUT_MAC_IDENTITY` (certificate fingerprint), `SPROUT_MAC_TEAM_ID`, `SPROUT_MAC_NOTARY_KEY_ID`, `SPROUT_MAC_NOTARY_ISSUER` |
| Windows Authenticode | `SPROUT_WIN_PFX_B64`, `SPROUT_WIN_PFX_PASSWORD` | `SPROUT_WIN_THUMBPRINT`, `SPROUT_WIN_TIMESTAMP_URL` (HTTPS RFC3161) |
| Checksums | `SPROUT_GPG_PRIVATE_KEY`, `SPROUT_GPG_PASSPHRASE` | `SPROUT_GPG_FINGERPRINT` (full uppercase primary key fingerprint) |

Configure public `SPROUT_MAC_TEAM_ID` and `SPROUT_WIN_THUMBPRINT` as repository
variables as well, so the clean-runner checks do not need access to signing
credentials. The protected signing configuration must match them. Custody
requirements come first: owners using nonexportable hardware or hosted signing
must adapt the protected provisioning step to their provider, not export a key
or use a self-signed substitute. Never use an ad-hoc signing identity or turn
off notarization for a release. Only the two processes that intentionally load the user's game
dylib receive the macOS library-validation exception.

The user installation is per-user on Windows (`%LOCALAPPDATA%/Programs/Sprout
Studio`; Start Menu and `bin/sprout.exe`), a standard drag-to-Applications
bundle on macOS (the CLI is `Contents/Resources/engine/bin/sprout`), and
`/opt/sprout-studio` plus launchers on Linux. Uninstall through Windows Apps,
remove just the macOS bundle, or run `sudo apt remove sprout-studio` on Debian
or Ubuntu. None of these deletes game projects or per-user data.

Linux packaging and the installed SDK were exercised on a local engineering
build with the [standalone, static-LLVM compiler](linux-receipt.md#standalone-compiler-pass):
real Debian extraction, checked notices, two frames of a newly built
game, four isolated child crashes and Play/pause/step/restart. This is not a
claim that the public release was signed or that a native Mac or Windows
installer has already run. See [#131](https://github.com/RicardoMilos7/Sprout/issues/131)
for current release evidence.

The SDK carries original Sprout, Jolt, wgpu-native, WebGPU header, AccessKit
header, font, and Unicode notices under `licenses/`, with a SHA-256 index. It
also keeps per-asset license files with the examples. Release builds collect
license texts from the resolved compiler's target-specific Cargo dependency
graph, its exact LLVM distribution, and every copied Homebrew keg. Missing
notices fail the build; platform-specific reviewed copies can live in
`packaging/studio/notices/{llvm/PLATFORM,homebrew/FORMULA-VERSION,crates/NAME-VERSION}/`.
The AccessKit library comes from the release pinned in `toolchain/accesskit.json`.
Verify the actual embedded native
provider dependencies and Carrot's own redistribution rights in the review.

`check_install.py --gpu` additionally checks that actual native 2D and 3D
renderer readback has nonzero camera changes and no changes from chrome alone;
this works offscreen with a supported provider. `--require-notices` verifies
the installed copies against the originals and their digest manifest. Both
options are mandatory in tagged clean-runner jobs.

### Native prerequisites on a new personal computer

`sprout --check-native-tools` only inspects the local toolchain. It never
downloads software or changes PATH. If link tools are missing, you can still
open Studio and edit a project. To opt in to setup:

- **Windows x64:** run `sprout --setup-native-tools` from the installed
  `bin` directory, or choose **Set up native game-code tools** in the Start
  menu. It asks the OS package manager to show Microsoft's interactive C++
  Build Tools workload installer (including the Windows SDK). No agreements
  are accepted on your behalf. The same offer at the end of interactive
  installation is unchecked by default and absent from unattended installs.
- **Apple Silicon:** run `"/Applications/Sprout Studio.app/Contents/Resources/engine/bin/sprout" --setup-native-tools`
  to open Apple's Command Line Tools installer. You choose whether to proceed.
- **Debian/Ubuntu:** the native package declares the build tools as package
  dependencies. If you extracted it manually, the setup command prints the
  command to review; it does not use sudo on your behalf.

Carrot is under the MIT License too since
[Carrot #2170](https://github.com/RicardoMilos7/carrot/issues/2170). Its notice is
`LICENSE` in the source of the pin and goes into the installed `licenses/carrot`.
