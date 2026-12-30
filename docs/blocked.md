# Blocked work

A confirmed compiler/library gap belongs in RicardoMilos7/carrot as an issue with a minimal reproduction, expected/actual behavior, Carrot version, platform, impact and proposed direction. Link the Sprout issue and place `// BLOCKED(carrot#N): ...` at the affected source. Never silently weaken the acceptance gate.

## Come back when Carrot has them

Sprout works around or waits for these at the current pin (`21d84931de7f`, a `main` build of 0.14).
Read this list at every new pin: run the case of the issue first, then undo the
workaround, then remove the line.

In the pin, still to be used here:

| Issue | What it brings | Come back and do this |
| --- | --- | --- |
| [carrot#2184](https://github.com/RicardoMilos7/carrot/issues/2184) | Hardware ray queries. On DirectX 12 they still need another shader compiler ([carrot#2254](https://github.com/RicardoMilos7/carrot/issues/2254)). | Add the hardware path beside the traced one ([#73](https://github.com/RicardoMilos7/Sprout/issues/73)). Only `packages/render_trace/src/rays.wgsl` and `TraceScene` know how a hit is found. |

Still open in Carrot:

| Issue | What is wrong | Come back and do this |
| --- | --- | --- |
| [carrot#2264](https://github.com/RicardoMilos7/carrot/issues/2264) | A shader that writes `sample_mask` crashes AMD's Vulkan driver. | Remove the test for Vulkan in `color_pipes` of `packages/render3d/src/forward.ct` and both in `games/aa-demo/src/check.ct`, then run `games/aa-demo --check --backend vulkan`. |

Done at this pin (December 30, 2026): windows open on Windows with Carrot's own graphics
library ([#2262](https://github.com/RicardoMilos7/carrot/issues/2262)), Studio's event loop
borrows and has no `unsafe` ([#2263](https://github.com/RicardoMilos7/carrot/issues/2263)), a game's
controls have a theme of their own in Studio ([#2270](https://github.com/RicardoMilos7/carrot/issues/2270)),
`Whole` and `Number` textures are `R32Uint` and `R32Float` ([#2271](https://github.com/RicardoMilos7/carrot/issues/2271)),
and exports take Carrot's license from the toolchain ([#2176](https://github.com/RicardoMilos7/carrot/issues/2176)).
There was nothing to undo for [#2265](https://github.com/RicardoMilos7/carrot/issues/2265) and
[#2267](https://github.com/RicardoMilos7/carrot/issues/2267).

Unknown hardware/SDK availability is not by itself a compiler defect.
