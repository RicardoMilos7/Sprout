# Blocked work

A confirmed compiler/library gap belongs in RicardoMilos7/carrot as an issue with a minimal reproduction, expected/actual behavior, Carrot version, platform, impact and proposed direction. Link the Sprout issue and place `// BLOCKED(carrot#N): ...` at the affected source. Never silently weaken the acceptance gate.

## Come back when Carrot has them

Sprout works around or waits for these at the current pin (`21d84931de7f`, a `main` build of 0.14).
Read this list at every new pin: run the case of the issue first, then undo the
workaround, then remove the line.

Still open in Carrot:

| Issue | What is wrong | Come back and do this |
| --- | --- | --- |
| [carrot#2264](https://github.com/RicardoMilos7/carrot/issues/2264) | A shader that writes `sample_mask` crashes AMD's Vulkan driver. | Remove the test for Vulkan in `color_pipes` of `packages/render3d/src/forward.ct` and both in `games/aa-demo/src/check.ct`, then run `games/aa-demo --check --backend vulkan`. |
| [carrot#2273](https://github.com/RicardoMilos7/carrot/issues/2273) | On macOS the graphics library has its build folder as its name, so an exported game contains a path of its developer. | Remove `otool -D` from `system_only` in `scripts/check_game_export.py`: the name must then hold no path. |
| [carrot#2274](https://github.com/RicardoMilos7/carrot/issues/2274) | The path in a `DeError` leaves out the place in a list and the key of a map. | Let `blame` in `packages/game/src/entries.ct` follow the path alone, and remove what searches by line, column and field name. |
| [carrot#2275](https://github.com/RicardoMilos7/carrot/issues/2275) | `u128` says it implements `Deserialize`, but reading one does not compile. | In `problems` of `packages/game/src/entries.ct`, reach the items of a list through an interface implemented for `List<T>` instead of `T.params`. |
| [carrot#2278](https://github.com/RicardoMilos7/carrot/issues/2278) | `ellipsize()` cuts text that fits, at some scales. | In `inside` of `packages/player/src/table_view.ct`, use `text(…).ellipsize()` for all sides, without the paragraph. |
| [carrot#2281](https://github.com/RicardoMilos7/carrot/issues/2281) | A table that only has its visible rows cannot tell screen readers how many there are. | Say row and number of rows in `packages/player/src/table_view.ct`, and remove the limit from `docs/game-screens.md`. |
| [carrot#2283](https://github.com/RicardoMilos7/carrot/issues/2283) | On a plain Windows PC no face has Arabic, Chinese, Japanese, Korean, Hindi or Thai letters. | Remove the choice of a face in `packages/player/src/rich_text.ct`, take pictures of the chronicle of `games/realm-demo` in these scripts, and close #144. |
| [carrot#2286](https://github.com/RicardoMilos7/carrot/issues/2286) | A paragraph that is as wide as its text wraps at many positions. | Nothing to undo. Take the picture `--run point:640/400` of `games/atlas-demo` again: the tooltip and the texts below the map must be on one line each, and remove the limit from `docs/game-screens.md`. |

Done at this pin (December 30, 2026): windows open on Windows with Carrot's own graphics
library ([#2262](https://github.com/RicardoMilos7/carrot/issues/2262)), Studio's event loop
borrows and has no `unsafe` ([#2263](https://github.com/RicardoMilos7/carrot/issues/2263)), a game's
controls have a theme of their own in Studio ([#2270](https://github.com/RicardoMilos7/carrot/issues/2270)),
`Whole` and `Number` textures are `R32Uint` and `R32Float` ([#2271](https://github.com/RicardoMilos7/carrot/issues/2271)),
exports take Carrot's license from the toolchain ([#2176](https://github.com/RicardoMilos7/carrot/issues/2176)),
and traced light uses hardware for rays ([#2184](https://github.com/RicardoMilos7/carrot/issues/2184),
[#2254](https://github.com/RicardoMilos7/carrot/issues/2254)).
There was nothing to undo for [#2265](https://github.com/RicardoMilos7/carrot/issues/2265) and
[#2267](https://github.com/RicardoMilos7/carrot/issues/2267).

Unknown hardware/SDK availability is not by itself a compiler defect.

- [carrot#2288](https://github.com/RicardoMilos7/carrot/issues/2288): official audio decoding cannot seek through hour-long compressed files using bounded memory. Sprout #179 has bounded PCM16 WAV reading/refill, but Ogg/MP3/FLAC long-file decode awaits the official streaming API.
