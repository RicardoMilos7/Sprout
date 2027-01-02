# Carrot friction log

Record each forced clone, workaround, unexpected `unsafe`, poor diagnostic or performance gap, with the compiler pin and a reproducible example. Distinguish intended language behavior from defects; file confirmed defects upstream rather than patching the compiler here.

- **Fixed at pin `548149280f38`:** carrot#2116 to #2126, #2129 and #2130 (mobile GPU and audio, browser C objects, target-aware lint, `-p` with `--test`, borrowed `any` downcasts, array serialization, locked example targets, browser `f32.parse`, borrowed lock callbacks, multi-unit metrics, rich glTF, RGBA16F). Each fix that Sprout uses was run here before its workaround was removed; the mobile ones were only type-checked. The Linux results elsewhere in the docs come from older pins.
- **Nested calls on `&mut self`:** Carrot has no two-phase borrows, so `game.shift(game.stick())` is `E0110` when both methods take `&mut self`. The first script API, `sprout_script.Game`, therefore held its world behind a raw pointer and took `&self`. The cost was one `unsafe` borrow whose rule is that no script code runs under it.
- **`Path.walk` is relative:** it returns paths relative to the directory it walks. Passing them to `fs.metadata` fails quietly if the error is ignored; that hid every source edit from the script watcher until an end-to-end check caught it.
- **Lint `L0022` on `for x in (a orelse return) {`:** the suggested form without parentheses does not parse, because the block is read as part of `orelse return`. Bind the list first.
- **Lock callbacks:** at this pin a closure literal that captures something still allocates each time it is passed to `lock` or `wait_until`. A captureless literal, a named function, or a closure built once and lent with `&f` does not. `sprout_jobs` keeps one closure per worker for this reason.
- **Module-level atomics:** until Carrot 0.13.2 a static `AtomicI32.new` cell was not dropped when its library was unloaded (carrot#2154): about 156 KiB per 1,000 code reloads. At `b3790790df51` 1,000 reloads of a debug build stay between 3,628 and 4,172 KiB without a trend.
- Expanded 72-member workspace check was externally killed (exit 137) during
  simultaneous compiler runs on a 9.7 GiB shared host. This is not a language
  diagnostic or proof of compiler leakage. Host gates run each declared member
  in a separate bounded process with explicit coverage validation, retaining
  all locked targets, lints, tests, and native sanitizer invocations.


- **In the pin since 0.13:** [carrot#2132](https://github.com/RicardoMilos7/carrot/issues/2132): the
  Radish Dock inactive tab uses the primary button hover token behind normal
  text, whereas the primary button uses its on-accent text. In a neutral black
  Studio this makes either the tab or the primary label illegible. Keep quiet
  dock interaction tokens and explicit contrasting primary control fills until
  the upstream hover recipe separates the two roles. Regression tests check the
  palette's actual contrast. No Carrot code is changed in this repository.

- **In the pin since 0.13, used by `editor_gpu.ct`:** [carrot#2133](https://github.com/RicardoMilos7/carrot/issues/2133):
  host-composited external GPU viewports can inspect actual Radish portal and
  modal bounds, but the currently painted free-tooltip rectangle is private.
  Exact portal scissor subtraction preserves the visible and interactive panel
  without readback; full tooltip geometry remains an API gap identified in
  source, not a separately executed tooltip pixel reproduction.

- **Native first-use render pipelines (Sprout #134):** the pinned public
  `gpu` API creates native shader modules/pipelines synchronously and exposes
  neither a native asynchronous render-pipeline request nor a serializable
  cross-process pipeline cache. The application cannot retain independent
  mutable access to the same context on the UI and worker threads. Studio's
  narrow native handoff moves the only active GPU owner to one worker on
  Metal, D3D12 or Vulkan; windows and event dispatch remain on the host. A
  guard joins before any dormant resources are destroyed. It does not declare
  generic GPU handles thread-safe, and does not migrate GL contexts.

### Development pin 46770beb526b (December 31)

- [carrot#2336](https://github.com/RicardoMilos7/carrot/issues/2336): missing
  safe `Option.as_mut`; owned resource projections take and reinsert instead.
- [carrot#2337](https://github.com/RicardoMilos7/carrot/issues/2337): exact
  one-hour compressed MP3 tail seek replays history for ~30.6 seconds.
  Keep decoder work cancellable/off the mixer thread; progress may starve
  while seeking, and memory is bounded.
- [carrot#2338](https://github.com/RicardoMilos7/carrot/issues/2338): the
  interpreter's List/Map default values materialize as raw tuples. Omitted
  serde default collections hit this on campaign decoding; use actual native
  tests until repaired, not synthetic interpreter success.
- [carrot#2339](https://github.com/RicardoMilos7/carrot/issues/2339): opt-level
  cannot be overridden per package under BP7. Fast live reload needs a
  consistent optimized engine / minimally compiled game profile; this is a
  decision request, not a measured paired performance claim.

- [carrot#2343](https://github.com/RicardoMilos7/carrot/issues/2343) (fixed and used): small edits of a numeric texture are written into its image. A padded storage backing is made only for a buffer binding or an edit of more than 256 separate places; a 2048×2048 R32 map without one saves 16 MiB. The retained-byte calculation is not a GPU benchmark.

- [carrot#2344](https://github.com/RicardoMilos7/carrot/issues/2344): native numeric image editing lacks a capability-gated public write-only storage binding. Keep explicit sampled image and storage buffer fallback; region uploads are tracked separately.
- [carrot#2345](https://github.com/RicardoMilos7/carrot/issues/2345) (fixed): `carrot add` could overwrite a manifest edit made while it resolved a Git dependency. It now keeps that edit. Sprout's review still binds filename, manifest bytes and installed checkout.
