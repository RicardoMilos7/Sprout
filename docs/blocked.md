# Blocked work

A confirmed compiler/library gap belongs in RicardoMilos7/carrot as an issue with a minimal reproduction, expected/actual behavior, Carrot version, platform, impact and proposed direction. Link the Sprout issue and place `// BLOCKED(carrot#N): ...` at the affected source. Never silently weaken the acceptance gate.

## Come back when Carrot has them

These were the blockers at the earlier pin (`21d84931de7f`, a `main` build of 0.14).
Read this list at every new pin: run the case of the issue first, then undo the
workaround, then remove the line.

At the pin of the open-issue branch (`ad09f0d535b6`, January 1, 2027) only #2264, #2347 and
#2349 are open in Carrot. The other rows have their fix in the pin and still need the step on the right.

| Issue | What is wrong | Come back and do this |
| --- | --- | --- |
| [carrot#2264](https://github.com/RicardoMilos7/carrot/issues/2264) | A shader that writes `sample_mask` crashes AMD's Vulkan driver. | Remove the test for Vulkan in `color_pipes` of `packages/render3d/src/forward.ct` and both in `games/aa-demo/src/check.ct`, then run `games/aa-demo --check --backend vulkan`. |
| [carrot#2273](https://github.com/RicardoMilos7/carrot/issues/2273) | On macOS the graphics library has its build folder as its name, so an exported game contains a path of its developer. | Remove `otool -D` from `system_only` in `scripts/check_game_export.py`: the name must then hold no path. |
| [carrot#2351](https://github.com/RicardoMilos7/carrot/issues/2351) | A PNG whose header names a bit depth that its colour type lacks panics the `images` decoder. The glTF fuzzer found it. | Delete `packages/core/src/picture.ct` and its calls before every decode. |
| [carrot#2286](https://github.com/RicardoMilos7/carrot/issues/2286) | A paragraph that is as wide as its text wraps at many positions. | Nothing to undo. Take the picture `--run point:640/400` of `games/atlas-demo` again: the tooltip and the texts below the map must be on one line each, and remove the limit from `docs/game-screens.md`. |
| [carrot#2347](https://github.com/RicardoMilos7/carrot/issues/2347) | `?` on a view into a value without a name frees the value before the view is used. | Read the snapshot in place in `counted` and `row_number` of `packages/player/src/table_tests.ct`. |
| [carrot#2350](https://github.com/RicardoMilos7/carrot/issues/2350) | The built-in shaper of the system fonts draws Chinese and Japanese punctuation in its vertical forms, and puts Thai and Hindi marks over the wrong letters. | Nothing to undo. Draw the four texts of the issue in a screen, compare them with a Windows text field, remove the limit from `docs/game-screens.md` and `games/realm-demo/README.md`, and close #144. |
| [carrot#2349](https://github.com/RicardoMilos7/carrot/issues/2349) | On macOS, `build -g -o` of a shared library leaves its `.dSYM` beside the staged copy, not beside the output. | Remove `keep_dsym` and `copy_file` from `packages/script_host/src/project.ct` and check that the Apple Silicon debugger check passes. |

Undone at `ad09f0d535b6`: data errors follow the path and the position of the reader
([#2274](https://github.com/RicardoMilos7/carrot/issues/2274),
[#2275](https://github.com/RicardoMilos7/carrot/issues/2275)), tables cut text with `ellipsize()`
and say their rows ([#2278](https://github.com/RicardoMilos7/carrot/issues/2278),
[#2281](https://github.com/RicardoMilos7/carrot/issues/2281)), and rich text has one face with
the letters of the system ([#2283](https://github.com/RicardoMilos7/carrot/issues/2283); their
pictures found [#2350](https://github.com/RicardoMilos7/carrot/issues/2350), which #144 waits
for).

Done at the earlier pin (December 30, 2026): windows open on Windows with Carrot's own graphics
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

- [carrot#2288](https://github.com/RicardoMilos7/carrot/issues/2288): official audio decoding cannot seek through hour-long compressed files using bounded memory. The earlier engine only had bounded PCM16 WAV refill. The development pin now supplies FileDecoder, and Sprout #179 migrates all four codecs through the producer; native tests and live-cursor save acceptance remain separate.

## December 31 open-issue integration: additional upstream reports

Filed against the pinned Carrot compiler and official packages during Sprout implementation. The linked reports distinguish reproduced failures from missing APIs or deliberate language/backend limitations; a filed issue does not certify the corresponding Sprout acceptance gate. Recheck these when upgrading the compiler/provider pin.

- [carrot#2288](https://github.com/RicardoMilos7/carrot/issues/2288): audio: add a bounded-memory seekable streaming decoder for WAV, FLAC, MP3 and Ogg Vorbis
- [carrot#2289](https://github.com/RicardoMilos7/carrot/issues/2289): gpu: safe persistent pipeline caches, backend compatibility keys, and DX12 shader cache support
- [carrot#2290](https://github.com/RicardoMilos7/carrot/issues/2290): CLI: `carrot check --example` is advertised but rejected; allow checking one example
- [carrot#2291](https://github.com/RicardoMilos7/carrot/issues/2291): Implement collection serialization for built-in Set<T>
- [carrot#2292](https://github.com/RicardoMilos7/carrot/issues/2292): Add a bounded JSON writer for parsed Document and Value
- [carrot#2293](https://github.com/RicardoMilos7/carrot/issues/2293): LLVM: `?` in an inferred Option-returning `and_then` closure generates mismatched return type
- [carrot#2294](https://github.com/RicardoMilos7/carrot/issues/2294): Test runner: avoid code-generating unselected test bodies in large filtered runs
- [carrot#2295](https://github.com/RicardoMilos7/carrot/issues/2295): gltf: preserve core vertex COLOR_n attributes, including normalized RGB/RGBA
- [carrot#2296](https://github.com/RicardoMilos7/carrot/issues/2296): fs.hard_link can report success when the destination already exists
- [carrot#2297](https://github.com/RicardoMilos7/carrot/issues/2297): Allow payload-free enum cases as defaults for non-materializable payload types
- [carrot#2298](https://github.com/RicardoMilos7/carrot/issues/2298): stdlib: atomic no-replace rename for complete files and save slots
- [carrot#2299](https://github.com/RicardoMilos7/carrot/issues/2299): gltf: implement KHR_texture_transform on each material texture reference
- [carrot#2300](https://github.com/RicardoMilos7/carrot/issues/2300): gltf: support KHR_texture_basisu and KTX2 material textures through the images package
- [carrot#2301](https://github.com/RicardoMilos7/carrot/issues/2301): stdlib: expose metadata on an opened File and explicit no-follow open options
- [carrot#2302](https://github.com/RicardoMilos7/carrot/issues/2302): gltf: caller-configurable bounded model/decode budgets for large scenes and materials
- [carrot#2303](https://github.com/RicardoMilos7/carrot/issues/2303): Compiler E0224 internal materialization error for default struct argument with List<struct> and Option
- [carrot#2305](https://github.com/RicardoMilos7/carrot/issues/2305): gltf: decode bounded KHR_draco_mesh_compression and EXT_meshopt_compression geometry
- [carrot#2306](https://github.com/RicardoMilos7/carrot/issues/2306): quic: WebTransport HTTP/3 server API for real browser game transports
- [carrot#2307](https://github.com/RicardoMilos7/carrot/issues/2307): gltf: material extension metadata for KHR_materials_unlit and KHR_materials_emissive_strength
- [carrot#2308](https://github.com/RicardoMilos7/carrot/issues/2308): gpu provider: discover and validate application-local DXC pairs before SDK search, matching the process architecture
- [carrot#2309](https://github.com/RicardoMilos7/carrot/issues/2309): Radish: child-only lazy memoization for moving/repositioned virtual rows
- [carrot#2310](https://github.com/RicardoMilos7/carrot/issues/2310): Radish: separate Tab order from programmatic focusability for roving row/drag navigation
- [carrot#2311](https://github.com/RicardoMilos7/carrot/issues/2311): Cross-target library builds check native-only test blocks even though their consumers are portable
- [carrot#2312](https://github.com/RicardoMilos7/carrot/issues/2312): gpu: depth textureLoad compiles on Vulkan but fails on advertised OpenGL backend; expose a usable fallback/capability
- [carrot#2313](https://github.com/RicardoMilos7/carrot/issues/2313): Avoid heap-allocating a non-escaping capturing predicate on every Iterator.position call
- [carrot#2314](https://github.com/RicardoMilos7/carrot/issues/2314): Provide a safe Option.as_ref so migration code can inspect an optional owned value without copying
- [carrot#2315](https://github.com/RicardoMilos7/carrot/issues/2315): Decision: add an opt-in compatible C++ exception runtime for freestanding browser Wasm archives
- [carrot#2316](https://github.com/RicardoMilos7/carrot/issues/2316): Radish/graphics: scoped additive and multiply composition with matching CPU and GPU canvas output

- [carrot#2317](https://github.com/RicardoMilos7/carrot/issues/2317): Decision: improve mixed target/runtime condition analysis so unreachable native branches on browser targets need not be checked.

- [carrot#2318](https://github.com/RicardoMilos7/carrot/issues/2318): Decision: checked owned-byte copy helper for native FFI.
- [carrot#2319](https://github.com/RicardoMilos7/carrot/issues/2319): Decision: shared archive-store reporting and pruning.

- [carrot#2320](https://github.com/RicardoMilos7/carrot/issues/2320): Decision: explicit bounded multipart browser-host transfers for larger payloads.
- [carrot#2321](https://github.com/RicardoMilos7/carrot/issues/2321): Decision: origin-proven input-derived borrowed closure results.

- [carrot#2322](https://github.com/RicardoMilos7/carrot/issues/2322): Qualified generic associated function calls fail to resolve (imported calls work).

- [carrot#2323](https://github.com/RicardoMilos7/carrot/issues/2323): System font semibold fallback can lose Arabic coverage; preserve native regular glyphs until weight-specific fallback is fixed.

### Upstream-first migration at the development pin

[Carrot PR #2335](https://github.com/RicardoMilos7/carrot/pull/2335) supplies the
repairs for the December 31 findings. The active engine development branch uses
its exact public revision `46770beb526b` (0.14.0, LLVM 23.1.9). CI has not yet
qualified that revision; these are migration candidates, **not automatically
resolved engine issues**. Native and actual browser receipts in the upstream
PR are specific to their test providers. DX12/Metal cache persistence, ordinary
public-CA browser WebTransport, WASI GPU capability, physical devices and
native cross-platform execution remain distinct gates.

The new upstream reproductions #2327–#2334 are also tracked in the PR:
production-only test helpers, nested Cargo output exclusion, malformed Vorbis,
portable image decoding, missing WASI GPU stub (#2331 remains open), browser
stack configuration, generated fixture bytecode and 32-bit image padding.
Do not remove a Sprout workaround until its corresponding engine regression
passes with the new pin. See [integration status](open-issue-integration-2026-12-31.md).

### Workaround details

- [carrot#2311](https://github.com/RicardoMilos7/carrot/issues/2311): the earlier direct library check included native-only tests. The new production-root option exists; check each package separately. In particular, native-only C ABI declarations are still rejected where reachable.
- [carrot#2313](https://github.com/RicardoMilos7/carrot/issues/2313): a capturing iterator predicate allocates even when it cannot escape the lookup. Stage's reload schema comparison uses a direct loop instead.
- [carrot#2314](https://github.com/RicardoMilos7/carrot/issues/2314): the old pin lacked a safe `Option.as_ref`. The current development pin provides it; the carry path now uses a borrowed Option. Source checks passed; native regression qualification is pending.
- [carrot#2315](https://github.com/RicardoMilos7/carrot/issues/2315): decision on opt-in compatible C++ Wasm exception linkage. Freestanding exception-free C objects work; Sprout still needs a production browser physics bridge, not the native archive.

- [carrot#2324](https://github.com/RicardoMilos7/carrot/issues/2324): the interpreter cannot resize an initially empty List; minimal native test passes. Use native test evidence for affected Stage/codec paths.

- [carrot#2325](https://github.com/RicardoMilos7/carrot/issues/2325): dynamic skip/assume tries to write a native test-result file on the browser target (E0315). Use static target skips for native-only cases and real portable workload for the rest.

- [carrot#2336](https://github.com/RicardoMilos7/carrot/issues/2336): safe mutable Option projection (Option.as_mut). Current owned parallel resource projection safely takes/reinserts the value; this is an ergonomic gap, not a runtime blocker.

- [carrot#2337](https://github.com/RicardoMilos7/carrot/issues/2337) (done at `ad09f0d535b6`): long compressed audio is indexed. The tail of a 1-hour mono MP3 took 30,626 ms to reach before and takes 17 ms now. FLAC and Ogg Vorbis are still read up to the place: 3 s at the end of an hour of 48 kHz stereo, on the reading thread.

- [carrot#2338](https://github.com/RicardoMilos7/carrot/issues/2338): interpreter raw-tuple defaults for owned List/Map break `as_slice`/`insert` and omitted serde default collections. Minimal native controls passed, interpreter failed; native campaign restore is not implicated. #2324's empty List.resize control passes with the new pin.

- [carrot#2339](https://github.com/RicardoMilos7/carrot/issues/2339) (decision): allow per-package optimization levels, so live-reload entry code can build at O0 while stable engine libraries use cached O2. Exact BP7 reproducer rejects the opt-level override; Release C-boundary 167–219ms is not an end-to-end live development reload benchmark.

- [carrot#2340](https://github.com/RicardoMilos7/carrot/issues/2340): KTX2 provider error recovery. Invalid-image testing observed a provider process abort. Valid-image decode tests pass; robust error recovery remains upstream work.

- [carrot#2341](https://github.com/RicardoMilos7/carrot/issues/2341): formatter rejects a valid long match guard containing a closure. Standalone source check passed; formatting failed without changing bytes. Sprout uses equivalent, formatted arm-body validation instead of disabling checks.

- [carrot#2342](https://github.com/RicardoMilos7/carrot/issues/2342): bounded WebTransport fleet capacity. The current native H3 provider caps active sessions at 64; the 200-seat Sprout scale acceptance needs an explicit supported capacity or coordinated multi-endpoint admission.

- [carrot#2343](https://github.com/RicardoMilos7/carrot/issues/2343): public checked partial R32 texture uploads and buffer-to-texture regions. Whole numeric texture updates now avoid a second persistent padded buffer; sparse edits or explicit storage binding still require the stable duplicate backing. Native GPU parity for the new path is queued.

- [carrot#2344](https://github.com/RicardoMilos7/carrot/issues/2344): capability-gated write-only R32Uint/R32Float storage bindings for GPU-side sparse scatter. Separate from #2343's CPU and buffer-region upload APIs. Until supported, keep the storage-buffer-to-sampled-image fallback.
- [carrot#2345](https://github.com/RicardoMilos7/carrot/issues/2345): concurrent manifest edits can be lost when a Git dependency resolver finishes. Exact-pin local Git test paused the resolver after its manifest read; an intervening editor comment was lost despite exit 0. Sprout validates project/manifest identity immediately before the action; noncooperating edits during the upstream dependency transaction still require a compiler/CLI fix.
