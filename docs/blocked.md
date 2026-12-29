# Blocked work

A confirmed compiler/library gap belongs in RicardoMilos7/carrot as an issue with a minimal reproduction, expected/actual behavior, Carrot version, platform, impact and proposed direction. Link the Sprout issue and place `// BLOCKED(carrot#N): ...` at the affected source. Never silently weaken the acceptance gate.

## Come back when Carrot has them

Sprout works around or waits for these at the current pin (`9a1bbdf13357`, 0.13.1).
Read this list at every new pin: run the case of the issue first, then undo the
workaround, then remove the line.

Fixed on Carrot `main` after 0.13.2, waiting for a release:

| Issue | What is wrong | Come back and do this |
| --- | --- | --- |
| [carrot#2154](https://github.com/RicardoMilos7/carrot/issues/2154) | A static atomic leaks its cell at each unload | Run `check_script.py --soak-only --cycles 10000` and compare the growth per reload (`packages/core/src/domain.ct` has such a static in every game). Update the module-level atomics entry of `docs/friction-log.md`. |
| [carrot#2155](https://github.com/RicardoMilos7/carrot/issues/2155) | A window is stretched while it is resized | Resize Studio by its edges and see whether `editor/desktop/src/window_frame.ct` still needs its own handling. |
| [carrot#2156](https://github.com/RicardoMilos7/carrot/issues/2156) | Round corners, outline and shadow for a window without decorations | Try a window without decorations in place of the native calls in `editor/desktop/src/window_frame.ct`. Keep them if snapping or the resize borders get worse. |
| [carrot#2157](https://github.com/RicardoMilos7/carrot/issues/2157) | Every thread leaks its signal stack on Unix | Remove `scripts/lsan_threads.c` and the `--wrap=sigaltstack` of `scripts/clang-lsan`; keep the part about fontconfig and ALSA. The Linux sanitizer jobs must stay green. |
| [carrot#2158](https://github.com/RicardoMilos7/carrot/issues/2158) | Screen reader names for a window the program drives itself | Hand the names of a game's menus to the system and finish [#108](https://github.com/RicardoMilos7/Sprout/issues/108); update `docs/game-hud.md`. |
| [carrot#2159](https://github.com/RicardoMilos7/carrot/issues/2159) | Two builds of one shared library at once lose the output | See whether the lock around the build in `packages/script_host/src/project.ct` and the separate `CARROT_TARGET_DIR` in `cli/tests/check_script.py` can go. |
| [carrot#2164](https://github.com/RicardoMilos7/carrot/issues/2164) | macOS keeps a slot of the exit hook at each unload | Remove `cli/tests/reload_hooks.c`, `reload_control.c` and their branch in `check_script.py`: macOS then has the same 1 MiB limit as the others. |
| [carrot#2165](https://github.com/RicardoMilos7/carrot/issues/2165) | `match`, `if let` and `while let` on a view of a value without a name read freed memory | Until then give the value a name first. Afterwards remove the note in `packages/script_host/src/shapes.ct`; the macOS and Linux sanitizer jobs must stay green. |
| [carrot#2166](https://github.com/RicardoMilos7/carrot/issues/2166) | C code linked into a page has 64 KiB of stack | Ask for a larger stack in `spikes/physics/web/build.py` and remove `sprout_with_stack` from `web/support.cpp`. |
| [carrot#2167](https://github.com/RicardoMilos7/carrot/issues/2167) | Shared-library and `-g` builds compile every dependency again | Measured with 0.13.2-dev.88ec79a98e23: an edit of `games/hop-demo` compiles in 1.6 s (4.2 s before), with `-g` in 4.8 s (9 s before). The goal is 1 s and the limit 3 s, so Studio only builds with `-g` for a debugger or after a crash. Measure again when the release is the pin, and close [#36](https://github.com/RicardoMilos7/Sprout/issues/36) if the three desktop systems stay under 3 s. |

Still open in Carrot:

| Issue | What is wrong | Come back and do this |
| --- | --- | --- |
| [carrot#2176](https://github.com/RicardoMilos7/carrot/issues/2176) | A toolchain does not contain the license of Carrot, which programs made with it have to include. | Take the notice from the toolchain in `licences` of `packages/export/src/native.ct`, and remove the copy in `packages/export/src/licenses`. Mobile exports embed it, so give them the file too. |
| [carrot#2169](https://github.com/RicardoMilos7/carrot/issues/2169) | **Fixed in Carrot at `4895217d3` (December 29, 2026); needs a toolchain with that commit and the pin moved to it.** Before it, the official glTF loader rejects an animated triangle; its public model represents only static geometry. | Re-run the two original GLBs in [the import fixtures](../packages/asset_import/src/fixtures/README.md) with the new API. For [#46](https://github.com/RicardoMilos7/Sprout/issues/46) sample the joint, translation and morph weights against the documented mid/end poses, then fuzz the decoded animation accessor budgets. Do not silently flatten clips or ship another glTF parser. |
| [carrot#2173](https://github.com/RicardoMilos7/carrot/issues/2173) | A program may have 200,000 functions and types (`E0181`). The official packages alone take 146,000, so Studio stopped compiling at `1fddd07`. With the dev compiler it also reports `E0123` in `editor/desktop/src/asset_catalog.ct`. A private build of 88ec79a98e23 with a limit of 1,000,000 compiles Studio without that error (release build 83 s), and its 213 tests and smoke checks pass. | Build Studio with the released fix and move the pin: no build of Studio works with an older compiler. |

Unknown hardware/SDK availability is not by itself a compiler defect.
