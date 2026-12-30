# Blocked work

A confirmed compiler/library gap belongs in RicardoMilos7/carrot as an issue with a minimal reproduction, expected/actual behavior, Carrot version, platform, impact and proposed direction. Link the Sprout issue and place `// BLOCKED(carrot#N): ...` at the affected source. Never silently weaken the acceptance gate.

## Come back when Carrot has them

Sprout works around or waits for these at the current pin (`57cbb9ceb349`, a `main` build after 0.13.2).
Read this list at every new pin: run the case of the issue first, then undo the
workaround, then remove the line.

In the pin, still to be used here:

| Issue | What it brings | Come back and do this |
| --- | --- | --- |
| [carrot#2184](https://github.com/RicardoMilos7/carrot/issues/2184) | Hardware ray queries. On DirectX 12 they still need another shader compiler ([carrot#2254](https://github.com/RicardoMilos7/carrot/issues/2254)). | Add the hardware path beside the traced one ([#73](https://github.com/RicardoMilos7/Sprout/issues/73)). Only `packages/render_trace/src/rays.wgsl` and `TraceScene` know how a hit is found. |

Still open in Carrot:

| Issue | What is wrong | Come back and do this |
| --- | --- | --- |
| [carrot#2262](https://github.com/RicardoMilos7/carrot/issues/2262) | **Nothing opens a window on Windows** with the graphics library of this pin: `Device.surface` fails, because the display handle is missing. | Move the pin to the fix. Until then set `CARROT_WGPU_LIBRARY` to a library with the two-line fix from the issue. Also in that move: `mobile.yml` needs the Rust targets and linkers for phones, because the library is built by Cargo now, and `packaging/studio/notices.py` has to list its crates. |
| [carrot#2263](https://github.com/RicardoMilos7/carrot/issues/2263) | `radish.next_event_live` takes a callback that cannot borrow, so Studio passes pointers. | Take the references directly in `next_event` of `editor/desktop/src/host.ct`, and remove its `unsafe`. |
| [carrot#2264](https://github.com/RicardoMilos7/carrot/issues/2264) | A shader that writes `sample_mask` crashes AMD's Vulkan driver. | Remove the test for Vulkan in `color_pipes` of `packages/render3d/src/forward.ct` and both in `games/aa-demo/src/check.ct`, then run `games/aa-demo --check --backend vulkan`. |
| [carrot#2271](https://github.com/RicardoMilos7/carrot/issues/2271) | `gpu` has no textures of whole numbers or 32-bit floats. | Make `Whole` and `Number` textures `R32Uint` and `R32Float` in `packages/player/src/made_gpu.ct` and its shader, and remove `own_bits`, `own_whole`, `own_number` and `own_kinds` from `packages/game_shader`. |
| [carrot#2265](https://github.com/RicardoMilos7/carrot/issues/2265) | A borrow in one arm of a `match` conflicts with a move in another. | Nothing to undo: `backend_named` in `games/aa-demo/src/main.ct` reads well. |
| [carrot#2267](https://github.com/RicardoMilos7/carrot/issues/2267) | `json` cannot read back a tuple that is in a struct. | Nothing to undo: `Field` in `packages/screens/src/element.ct` reads better in a file than a tuple. |
| [carrot#2270](https://github.com/RicardoMilos7/carrot/issues/2270) | A part of a Radish tree cannot have a theme of its own, so in Studio some parts of a game's controls (the box of a check, the frame of an input, the scroll bar) have the colours of Studio. | Give `SCREENS_KEY` and the controls of `GameHud.widgets` in `packages/player` the dark theme, and remove `game_style`. |
| [carrot#2176](https://github.com/RicardoMilos7/carrot/issues/2176) | A toolchain does not contain the license of Carrot, which programs made with it have to include. | Take the notice from the toolchain in `licences` of `packages/export/src/native.ct`, and remove the copy in `packages/export/src/licenses`. Mobile exports embed it, so give them the file too. |

Done at this pin (December 30, 2026): a streamed world makes its video memory ready
ahead ([#2182](https://github.com/RicardoMilos7/carrot/issues/2182)), MSAA in 3D ([#2183](https://github.com/RicardoMilos7/carrot/issues/2183)), Studio draws while its
window is resized ([#2260](https://github.com/RicardoMilos7/carrot/issues/2260)), and the workarounds for [#2180](https://github.com/RicardoMilos7/carrot/issues/2180),
[#2185](https://github.com/RicardoMilos7/carrot/issues/2185) and [#2259](https://github.com/RicardoMilos7/carrot/issues/2259) are gone. An edit of a game is seen in under 3 s on all three
systems ([#2167](https://github.com/RicardoMilos7/carrot/issues/2167)). `debug_inspection.ct` still waits for the loaded game, on purpose
([#2257](https://github.com/RicardoMilos7/carrot/issues/2257)).

Unknown hardware/SDK availability is not by itself a compiler defect.
