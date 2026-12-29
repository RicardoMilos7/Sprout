# Blocked work

A confirmed compiler/library gap belongs in RicardoMilos7/carrot as an issue with a minimal reproduction, expected/actual behavior, Carrot version, platform, impact and proposed direction. Link the Sprout issue and place `// BLOCKED(carrot#N): ...` at the affected source. Never silently weaken the acceptance gate.

## Come back when Carrot has them

Sprout works around or waits for these at the current pin (`b3790790df51`, a `main` build after 0.13.2).
Read this list at every new pin: run the case of the issue first, then undo the
workaround, then remove the line.

In the pin, still to be used here:

| Issue | What is wrong | Come back and do this |
| --- | --- | --- |
| [carrot#2155](https://github.com/RicardoMilos7/carrot/issues/2155) | A window is stretched while it is resized | Resize Studio by its edges and see whether `editor/desktop/src/window_frame.ct` still needs its own handling. |
| [carrot#2156](https://github.com/RicardoMilos7/carrot/issues/2156) | Round corners, outline and shadow for a window without decorations | Try a window without decorations in place of the native calls in `editor/desktop/src/window_frame.ct`. Keep them if snapping or the resize borders get worse. |
| [carrot#2167](https://github.com/RicardoMilos7/carrot/issues/2167) | Shared-library and `-g` builds compile every dependency again | An edit of `games/hop-demo` compiles in 1.6 s (4.2 s before), with `-g` in 4.8 s (9 s before). The goal is 1 s and the limit 3 s, so Studio only builds with `-g` for a debugger or after a crash. Measure on the hosted systems, and close [#36](https://github.com/RicardoMilos7/Sprout/issues/36) if the three desktop systems stay under 3 s. |

Still open in Carrot:

| Issue | What is wrong | Come back and do this |
| --- | --- | --- |
| [carrot#2180](https://github.com/RicardoMilos7/carrot/issues/2180) | `find` and `filter` do not compile for an iterator that owns its elements. | Write `find_reader` in `packages/export/src/native.ct` with `find`. |
| [carrot#2176](https://github.com/RicardoMilos7/carrot/issues/2176) | A toolchain does not contain the license of Carrot, which programs made with it have to include. | Take the notice from the toolchain in `licences` of `packages/export/src/native.ct`, and remove the copy in `packages/export/src/licenses`. Mobile exports embed it, so give them the file too. |
| [carrot#2182](https://github.com/RicardoMilos7/carrot/issues/2182) | Growing video memory stops a frame for about 9.5 ms on DirectX 12, and the block size cannot be chosen. | Choose a smaller block or make the memory ready while loading, then measure `spikes/world-services/check_content.py --only desktop-high` again. |
| [carrot#2183](https://github.com/RicardoMilos7/carrot/issues/2183) | Multisampled drawing has no depth and no RGBA16F, so 3D cannot use it. | Add MSAA and alpha-to-coverage to `packages/render3d` and to the comparison of all kinds of anti-aliasing ([#78](https://github.com/RicardoMilos7/Sprout/issues/78)). |
| [carrot#2257](https://github.com/RicardoMilos7/carrot/issues/2257) | On Linux and macOS a signal, such as from a debugger that attaches, makes `Command.output()` fail. | Remove `wait_for` and `SPROUT_DEBUG_READY` from `packages/editor_play/examples/debug_inspection.ct`, `packages/script_host/examples/live_world.ct` and `scripts/check-debugger.py`, or keep them if attaching to a loaded game is still what Studio does. |
| [carrot#2259](https://github.com/RicardoMilos7/carrot/issues/2259) | Starting a process while another thread writes to standard output can send a line twice or lose it. | Remove `once` from `check_platformer` in `cli/tests/check_script.py`, so that a repeated line fails again. |
| [carrot#2184](https://github.com/RicardoMilos7/carrot/issues/2184) | No hardware ray queries; wgpu-native does not expose them in C either. | Add the hardware path beside the traced one ([#73](https://github.com/RicardoMilos7/Sprout/issues/73)). Only `packages/render_trace/src/rays.wgsl` and `TraceScene` know how a hit is found. If `gpu` then links wgpu itself, exported games no longer carry `wgpu_native` and its license: look at `packages/export`, `scripts/check_game_export.py`, `CARROT_WGPU_LIBRARY`, the pinned wgpu-native of the hosted checks, and the phone and browser builds. |
| [carrot#2185](https://github.com/RicardoMilos7/carrot/issues/2185) | Closures of iterator adapters read garbage when the elements are references, without an error. | Use `fold` again in `TraceScene.memory` of `packages/render_trace`. Until then use a `for` loop over `[&T]` and `List<&T>`. |

Done at this pin (December 29, 2026): the workarounds for
[#2154](https://github.com/RicardoMilos7/carrot/issues/2154),
[#2157](https://github.com/RicardoMilos7/carrot/issues/2157),
[#2158](https://github.com/RicardoMilos7/carrot/issues/2158),
[#2159](https://github.com/RicardoMilos7/carrot/issues/2159),
[#2164](https://github.com/RicardoMilos7/carrot/issues/2164),
[#2165](https://github.com/RicardoMilos7/carrot/issues/2165) and
[#2166](https://github.com/RicardoMilos7/carrot/issues/2166) are gone. Studio
compiles again ([#2173](https://github.com/RicardoMilos7/carrot/issues/2173)),
and animated glTF files load ([#2169](https://github.com/RicardoMilos7/carrot/issues/2169)).

Unknown hardware/SDK availability is not by itself a compiler defect.
