# Third-party notices and game exports

Sprout's original code and documentation are licensed under the [MIT License](../LICENSE).
This does not change the separate terms of third-party libraries, fonts or
sample assets. The older original procedural templates were also made available
under the terms stated in [`packages/templates/README.md`](../packages/templates/README.md).
Individual sample art/audio files retain their adjacent notices or sidecar metadata.

## What your game has to include

You may sell your game, keep its source closed and choose any license for it.
Sprout asks for no fee, no credit on screen and no logo.

1. **Ship the `licenses` folder of the export.** Sprout and what is inside every
   game (Carrot, Jolt, wgpu, the fonts, the Unicode tables) ask that their notices go along
   with copies. `sprout export` collects them, so leave the folder in the package: beside the
   game on Windows and Linux, and in `Contents/Resources/licenses` of a macOS app.
   If you build a game without `sprout export`, copy the files of the table below.
2. **Add the notices of what you added**: pictures, sounds, music, fonts, models and
   plugins. Sprout cannot know their terms.
3. **Sample art and sound** may be used in your game. What is CC0 needs no notice.
   The rest is MIT, which `Sprout-MIT.txt` in the `licenses` folder covers.

## Current inventory

| Work | Pinned source / notice | Distribution |
| --- | --- | --- |
| Carrot: standard library and official packages | Carrot pin: `LICENSE`, which every toolchain has | Part of every game and of Studio |
| Jolt Physics 5.3.0 | [Verified source pin](../cmake/SproutJolt.cmake), [MIT notice](../packages/physics/licenses/Jolt-MIT.txt) | Statically linked native physics builds |
| wgpu 31.0.1, behind the interface of wgpu-native | Carrot pin: `packages/gpu/native/LICENSE.MIT` and `LICENSE.APACHE`; `crates/carrot_gpu_provider` builds it | The graphics library beside desktop games and in Studio. It is built from Rust crates. Studio's downloads list them with their notices in `licenses/README.md`; an exported game has only the first two texts so far. The notices of crates that were published without one come from their repositories: [block2](../packaging/studio/notices/crates/block2-0.6.2/LICENSE-MIT.txt), [objc2](../packaging/studio/notices/crates/objc2-0.6.5/LICENSE-MIT.txt), [objc2-core-foundation](../packaging/studio/notices/crates/objc2-core-foundation-0.3.2/LICENSE-MIT.txt), [objc2-core-graphics](../packaging/studio/notices/crates/objc2-core-graphics-0.3.2/LICENSE-MIT.txt), [objc2-encode](../packaging/studio/notices/crates/objc2-encode-4.1.0/LICENSE-MIT.txt), [objc2-foundation](../packaging/studio/notices/crates/objc2-foundation-0.3.2/LICENSE-MIT.txt), [objc2-metal](../packaging/studio/notices/crates/objc2-metal-0.3.2/LICENSE-MIT.txt), [objc2-quartz-core](../packaging/studio/notices/crates/objc2-quartz-core-0.3.2/LICENSE-MIT.txt), [profiling](../packaging/studio/notices/crates/profiling-1.0.18/LICENSE-MIT), [spirv](../packaging/studio/notices/crates/spirv-0.4.0+sdk-1.4.341.0/LICENSE) |
| WebGPU C declarations | Carrot pin: `packages/gpu/native/LICENSE.webgpu` | BSD-3-Clause header notice |
| DejaVu (Carrot Mono) | Carrot pin: `packages/fonts/LICENSE-DEJAVU.txt` | Embedded bitmap fallback |
| Inter 4.1 (Carrot Sans) | Carrot pin: `packages/fonts/LICENSE-INTER.txt` | Embedded outlines, SIL OFL |
| Unicode data | Carrot pin: `packages/unicode/LICENSE-UNICODE.txt` | Embedded tables |
| AccessKit C 0.24.0 | [Verified release pin](../toolchain/accesskit.json); Carrot pin: `packages/radish/native/LICENSE.accesskit`; [Chromium notice](../packages/export/src/licenses/AccessKit-chromium.txt) for the parts that come from Chromium | The library for screen readers, beside desktop games and in Studio. It is built from Rust crates that the release does not list; the review of [#132](https://github.com/RicardoMilos7/Sprout/issues/132) covers them |
| LLVM 23.1 | Part of the Carrot compiler that Studio brings. Windows: [license](../packaging/studio/notices/llvm/windows-x64/LICENSE.TXT), [BLAKE3](../packaging/studio/notices/llvm/windows-x64/LICENSE-BLAKE3.txt) and [regex](../packaging/studio/notices/llvm/windows-x64/COPYRIGHT.regex) notices of the tag `llvmorg-23.1.7`, because its archive has none. Linux and macOS: taken from the installed LLVM while packaging | Studio's downloads only, never a game |
| Visual C++ runtime | `vcruntime140.dll` from the `Redist` folder of the build tools, under [Microsoft's terms](https://learn.microsoft.com/visualstudio/releases/2022/redistribution) | Beside Windows games and in Studio's Windows download |
| Original Studio icons | `editor/desktop/src/icons.ct`, brand files | Sprout-origin work; MIT |
| Original sample sounds and art | [Sound notice](../games/script-demo/sound/LICENSE.txt), [sprite notice](../games/nodes-demo/art/LICENSE.txt), [HUD notice](../games/hud-demo/art/LICENSE.txt); adjacent `.sproutmeta` sidecars | Include corresponding credits when redistributing the media |

## Media in this repository

Every picture, sound, model and font has a row here. The tests in
`scripts/tests/test_third_party.py` fail for a file without one, for a notice or a
downloaded source that this page does not name, and when a new Carrot brings a
notice that exports do not copy.

| Files | Origin | License |
| --- | --- | --- |
| `docs/images/*.png`, `editor/studio*.png`, `games/*/docs/*.png`, `games/*/results/*.png` | Screenshots of Sprout | MIT |
| `editor/icon/sprout.*`, `packages/export/src/default_icon.png` | Drawn for Sprout | MIT |
| `editor/demo/assets/botany/garden-plan.png` | Drawn for Sprout; see its sidecar | CC0-1.0 |
| `editor/desktop/src/preview_fixtures/*`, `packages/asset_import/src/fixtures/*`, `games/mesh-demo/src/fixtures/*` | Test files made for Sprout; see the README beside them | CC0-1.0 |
| `packages/asset_import/fuzz/corpus/gltf_bytes/*.glb` | Byte-identical copies of the original engine-owned and upstream CC0 importer fixtures; see [fixture provenance](../packages/asset_import/src/fixtures/README.md) | CC0-1.0 |
| `packages/game_physics/src/fixtures/root-linear.glb`, `packages/game_physics/src/fixtures/root-cubic.glb` | Byte-identical copies of the original engine-owned GLBs from asset_import fixtures; see [root-motion fixture provenance](../packages/game_physics/src/fixtures/README.md) | CC0-1.0 |
| `games/room-demo/art/*`, `packages/player/src/fixtures/crate.glb` | Written by [`make_sample_models.py`](../scripts/make_sample_models.py) | MIT |
| `packages/player/src/fixtures/sapling.glb`, `games/room-demo/art/sapling.glb` | Copies of the test file written by [`sapling.py`](../packages/asset_import/src/fixtures/sapling.py) | CC0-1.0 |
| `games/hop-demo/tiles.png`, `games/data-demo/data/island.png`, `games/realm-demo/art/*` | Drawn for Sprout | MIT |
| `games/world-web-demo/art/gardener.png` | Original pixel art for the browser world sample; see [sample README](../games/world-web-demo/README.md) | MIT |
| `editor/desktop/src/level_fixture/sheet.png` | Drawn for Sprout | MIT |
| `games/hud-demo/art/sprout.png` | Drawn for Sprout; see [its notice](../games/hud-demo/art/LICENSE.txt) | CC0-1.0 |
| `games/nodes-demo/art/walker.png` | Drawn for Sprout; see [its notice](../games/nodes-demo/art/LICENSE.txt) | CC0-1.0 |
| `packages/audio/src/fixtures/stream_boundary.*`, `packages/audio/src/fixtures/long_tiny.flac`, `packages/player/src/fixtures/long_tiny.flac` | Original technical ramp and silence fixtures; see [generation provenance](../packages/audio/src/fixtures/README.md) | MIT |
| `games/script-demo/sound/*.wav` | Made for Sprout; see [its notice](../games/script-demo/sound/LICENSE.txt) | CC0-1.0 |
| `spikes/gltf-materials/src/fixtures/*.glb` | Test files written by `make.py` beside them | CC0-1.0 |

The exact Carrot source is recorded in [`toolchain/carrot.json`](../toolchain/carrot.json).
Native system libraries such as OpenSSL, FreeType, HarfBuzz, fontconfig and the
Visual C++ runtime have their own redistribution terms when bundled; a
system-provided dependency is not necessarily a shipped file. A release must
audit the **actual** files, including transitive bundled provider dependencies,
and collect the notices from their matching distributions. The table above
is a starting inventory, not a blanket claim of clearance.

Desktop scene-game exports include the Sprout and Carrot MIT notices, adjacent Jolt notices and provider,
font and Unicode notices when the corresponding source is available. The
archive's manifest records the included bytes. A game author must check the
exported `licenses/` directory, include their own third-party asset notices
and meet any additional library obligations; on macOS notices live inside
`Contents/Resources/licenses/`. A published Studio installer must also include
its own complete notices. Signing or a passing runtime test does not establish
license compliance.
