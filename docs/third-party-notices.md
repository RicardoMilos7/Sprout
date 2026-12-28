# Third-party notices and game exports

Public source is not an engine-wide license. The engine owner must choose its
license before Sprout 1.0, tracked in [#132](https://github.com/RicardoMilos7/Sprout/issues/132).
The original procedural templates have their own stated terms in
[`packages/templates/README.md`](../packages/templates/README.md); individual
sample art/audio files have adjacent notices or sidecar metadata. These do not
grant a license to the whole engine.

## Current inventory

| Work | Pinned source / notice | Distribution |
| --- | --- | --- |
| Jolt Physics 5.3.0 | [Verified source pin](../cmake/SproutJolt.cmake), [MIT notice](../packages/physics/licenses/Jolt-MIT.txt) | Statically linked native physics builds |
| wgpu-native 29.0.1.1 | Carrot pin: `packages/gpu/native/LICENSE.MIT` and `LICENSE.APACHE` | Native graphics provider |
| WebGPU C declarations | Carrot pin: `packages/gpu/native/LICENSE.webgpu` | BSD-3-Clause header notice |
| DejaVu (Carrot Mono) | Carrot pin: `packages/fonts/LICENSE-DEJAVU.txt` | Embedded bitmap fallback |
| Inter 4.1 (Carrot Sans) | Carrot pin: `packages/fonts/LICENSE-INTER.txt` | Embedded outlines, SIL OFL |
| Unicode data | Carrot pin: `packages/unicode/LICENSE-UNICODE.txt` | Embedded tables |
| AccessKit C 0.24.0 | Carrot pin: `packages/radish/native/LICENSE.accesskit` | Optional native Studio accessibility provider |
| Original Studio icons | `editor/desktop/src/icons.ct`, brand files | Sprout-origin work; engine license pending |
| Original sample sounds and art | [Sound notice](../games/script-demo/sound/LICENSE.txt), [sprite notice](../games/nodes-demo/art/LICENSE.txt), [HUD notice](../games/hud-demo/art/LICENSE.txt); adjacent `.sproutmeta` sidecars | Include corresponding credits when redistributing the media |

The exact Carrot source is recorded in [`toolchain/carrot.json`](../toolchain/carrot.json).
Native system libraries such as OpenSSL, FreeType, HarfBuzz, fontconfig and the
Visual C++ runtime have their own redistribution terms when bundled; a
system-provided dependency is not necessarily a shipped file. A release must
audit the **actual** files, including transitive bundled provider dependencies,
and collect the notices from their matching distributions. The table above
is a starting inventory, not a blanket claim of clearance.

Desktop scene-game exports already collect adjacent Jolt notices and provider,
font and Unicode notices when the corresponding source is available. The
archive's manifest records the included bytes. A game author must check the
exported `licenses/` directory, include their own third-party asset notices
and meet any additional library obligations; on macOS notices live inside
`Contents/Resources/licenses/`. A published Studio installer must also include
its own complete notices. Signing or a passing runtime test does not establish
license compliance.
