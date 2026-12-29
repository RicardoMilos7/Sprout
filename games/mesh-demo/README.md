# Stage-A offscreen GPU test

```sh
carrot test packages/render3d --locked
carrot run games/mesh-demo --locked
```

A real native `gpu` adapter is required (Mesa software Vulkan also works).
The program imports a CC0 GLB through the official glTF loader, cooks a
Sprout mesh, uploads it and registers its device vertex buffer. Every frame
uses `RenderQueue` and `ForwardRenderer`. Golden checks cover occlusion,
instancing, culling, masked/selectively blended geometry in depth order,
current/previous translation encoded into a separate motion surface (including
zero-code background); per-light frames cover absent, directional, point,
forward and backward spot. Brightness checks exclude clear pixels. The
orthographic square/triangle oracle compares all 4,064 non-boundary samples
in each 64×64 attachment; the 32 diagonal samples lie exactly on a shared edge.
Colors allow one quantization unit, two after blending, with exact background.
No window, physical display or 10k-mesh frame budget is implied by passing.

The same command feeds the actual renderer's color, motion and depth into the GPU temporal pass. A second 8×4 scene compares **every output channel** against the CPU linear-light variance-clipped reference, including a one-pixel shift and row-edge/out-of-bounds and invalid motion. A depth jump and a camera cut must match current color exactly; a minimum number of changed channels prevents a pass-through shader from passing. Test-only readback happens after each resolve, not in the renderer.

### Retained 10,000-mesh transfer probe

```sh
SPROUT_MESHES_BENCH=100 SPROUT_MESHES_POLICY=immediate carrot run games/mesh-demo --release --locked
SPROUT_MESHES_BENCH=100 SPROUT_MESHES_POLICY=resident carrot run games/mesh-demo --release --locked
```

Compare the same loaded mesh, orthographic camera, two materials, depth, and motion-vector attachment. A 100×100 lattice occupies 400×400 pixels. Every frame the two emissive material colors swap. Both modes keep the same prebuilt visibility list so differences are not attributed to culling or sorting. After 12 warm-ups, every sample waits for actual queue completion, then the final image is read once outside the timer: each of the 10,000 triangles must have the right interior color and a clear exterior sample. This is an offscreen transfer/control measurement, not a 1080p shadow-map or physical 60-FPS acceptance run.

Six counterbalanced release trials (A/B/B/A/A/B), Mesa Vulkan llvmpipe with four workers, Carrot `857d02a0`: all 10,000 interiors and all 10,000 exterior samples checked correctly in **every** run. The same-frame camera and instance writes dropped from **1,440,176 to 176 bytes**; both paths separately wrote 96 material bytes to make the visible scene change. Median per-process submission p50/p99 was 14.240/58.769 ms versus 13.757/53.734 ms. Median completion-fenced p50/p99 was 24.361/115.918 ms versus 23.844/72.544 ms. The shared software adapter was highly variable and neither path meets the 60 FPS gate. Do not extrapolate a physical-GPU speedup; the byte saving is exact. [Raw runs, setup and protocol](benchmarks/lavapipe-retained-linux.json).

The texture case uses an indexed four-corner quad with authored normals/UVs and a separate original CC0 2×2 PNG cooked through the official image package. All 4,096 pixels in both color and motion are checked in three modes: clamp/nearest, negative/repeated/mirrored UVs, and linear-light bilinear (red/green averages to 156/156 after tone mapping, not a dark gamma-space mix). An alpha-zero texel must leave a hole in both attachments; changing only corner normals must light the tilted mesh but not the geometric face in all 4,096 samples. The model case then imports `model.glb` through the real cooker: all 4,096 pixels must match hand-placed geometry with the same texture, covering UV quadrants, cut-out alpha and the normals of a mirrored instance.

The maps case compares each material map with a scene that needs no map: equal factors for metallic-roughness, emissive and occlusion, and hand-computed vertex normals for a normal map under five UV layouts (upright, mirrored, flipped, quarter turn, back face). All 15,488 covered pixels agree within one code value. A cooked model with all five maps must also match the same maps set by hand.

The HDR case checks 32,608 pixels at four exposures against a CPU tone map of the known radiance, parity with the portable renderer, a bloom halo that appears only around super-white light, and a temporal history that keeps super-white values (largest channel error 1). `SPROUT_HDR_BENCH=300` measures each pass with GPU timestamps; see [the results](../../packages/render3d/README.md#hdr-exposure-and-bloom).

The same gate also renders two directional shadow cascades into a 512×256 atlas. A caster entirely outside the main frustum darkens a visible receiver first in the near split, then the far split. Lit controls guard against self-shadow; alpha-masking the caster by constant or texture restores the original pixel. Clearing the caster texture makes it cast again. This catches replacing world casters with camera-visible objects, reversed depth/UV, stale histories, and sampling the wrong cascade tile.

### The whole renderer at 1080p

```sh
SPROUT_NIGHT_BENCH=600 SPROUT_NIGHT_QUALITY=full SPROUT_NIGHT_POLICY=moving carrot run games/mesh-demo --release --locked
```

10,000 boxes of 12 triangles on a floor, lit by the moon and 999 lamps. The moon, four spot and three point lights cast
shadows. `moving` moves the camera and all lights, so bins, two or three sun tiles and 22 lamp tiles are made anew in every
frame; `still` keeps the shadows. `light` is the cheaper `RenderQuality`. `SPROUT_NIGHT_PICTURE=file` saves the last picture as
raw RGBA. After the timing the picture is compared with one that visits all 1,000 lights in every pixel: the largest
difference was 0 in every run. Another without lamp shadows must differ only by being brighter.

**On the [reference PC](../../docs/reference-hardware.md)** (Radeon RX 7800 XT, Dx12, December 29, 2026), 1,200 frames for
`moving`, 600 twice for `still`; [every sample of `moving`](../../benches/baselines/budgets-windows-reference.json).
A frame lasts until the graphics card is done with it; none took 16.7 ms.

| 1920×1080, ms | Median | p99 | Worst | Memory |
| --- | ---: | ---: | ---: | ---: |
| `full`, `moving` | 6.59 | 12.0 | 12.7 | 169 MB |
| `full`, `still` | 5.60–5.63 | 6.43–6.57 | 11.4 | 169 MB |
| `light`, `moving` | 5.75 | 8.22 | 11.0 | 45 MB |
| `light`, `still` | 5.15–5.71 | 6.09–6.50 | 11.0 | 45 MB |

| Median time of the graphics card, µs | Light bins | Sun shadows | Lamp shadows | Depth prepass | Color | Motion | Bloom, tone map |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `full`, `moving` | 490 | 151 | 69 | 80 | 3,723 | 183 | 205 |
| `light`, `moving` | 498 | 85 | 76 | – | 2,533 | – | – |

Memory of `full`: targets 33, HDR and bloom 22, sun shadows 67, lamp shadows 25, light bins 12, ambient occlusion 8, tables
1.5 MB. The processor needs about 4 ms of the moving frame, mostly to pick the boxes for the picture and
the shadows. The `still` rows and the times of the graphics card are from before boxes were grouped without a sort.

### Actual 1080p shadow gate

```sh
SPROUT_MESHES_SHADOW_BENCH=100 SPROUT_MESHES_SHADOW_POLICY=cached carrot run games/mesh-demo --release --locked
SPROUT_MESHES_SHADOW_BENCH=100 SPROUT_MESHES_SHADOW_POLICY=refresh carrot run games/mesh-demo --release --locked
```

This separate workload fills a 1920×1080 camera with 10,000 imported triangle instances. Raised columns project shadows onto neighboring columns under a directional light. Four 2048² directional cascades occupy a 4096² atlas. Material colors change each frame; `cached` retains the static atlas, and `refresh` rebuilds all four from *all 10,000 casters* each frame. Both paths use the same camera, geometry, material changes, color/motion/depth passes, and queue fence. After timing, every column is checked against an actual unshadowed reference: 1,000 darkened receivers, 9,000 unaffected lit interiors with the expected tint, and 10,000 clear exterior samples. Software-adapter results do not qualify a GPU for the physical 60-FPS gate.

**On the [reference PC](../../docs/reference-hardware.md)** (Radeon RX 7800 XT, Dx12, December 28, 2026), 1,000 frames each, twice:

| 10,000 meshes, 1920×1080, until the GPU is done | Median | p99 | Worst |
| --- | ---: | ---: | ---: |
| Four shadow cascades drawn anew each frame (`refresh`) | 2.60–2.62 ms | 3.50–3.57 ms | 8.4 ms |
| Shadows kept (`cached`) | 0.41–0.42 ms | 0.97–1.05 ms | 6.2 ms |

No frame came near 16.7 ms. `steps` waits for the GPU after the shadows and again after the picture: the four cascades take 2.34 ms (p99 3.07), and color, depth and motion together 0.42 ms (p99 1.04). Most of the shadow time is the CPU's, which sorts all 10,000 casters again. The meshes are single triangles, so this measures many objects, not many triangles.

[Software reference run](benchmarks/lavapipe-shadow1080p.json), release Carrot `857d02a0`, four llvmpipe workers: cached atlas p50/p99 completed frame **99.165/354.043 ms**, fully refreshed **121.334/267.711 ms**. Both completed 12 warmup + 100 measured frames and passed all 20,000 final visibility samples. These individual, noisy software trials **do not meet 60 FPS**; repeat on the named physical reference system.

The skybox probe compares all 4,096 pixels against independent view-ray and color references for six scene/camera configurations: procedural gradient+sun, an equirectangular panorama, translation without parallax, two rotations including the longitude seam, and an off-center orthographic camera. All background motion codes must remain invalid. Another 2×4,064 probes check opaque depth and transparent-over-sky blending against the actual sky before adding a mesh.

The mip oracle populates three GPU mip levels with distinguishable colors, checking 5×4,096 color and motion samples at level 0/1/2, halfway between 1 and 2, and an alpha-zero nonzero mip. A two-level panorama uses a deliberately wrong-color lower mip and a longitude seam *inside* a 2-pixel derivative quad: every pixel must stay on the correct level.

### Clustered forward+ equivalence and timing

The normal GPU gate checks a sloped, genuinely illuminated receiver against exhaustive point/spot shading. It changes camera projection and jitter, forces overflowing cells and an out-of-range depth slab, and checks that camera/rig changes cannot use stale bins. Benchmark the same 544 real finite lights (512 points, 32 spots), 131×97 color target, geometry and material on each path:

```sh
SPROUT_CLUSTERS_BENCH=40 SPROUT_CLUSTER_POLICY=all carrot run games/mesh-demo --release --locked
SPROUT_CLUSTERS_BENCH=40 SPROUT_CLUSTER_POLICY=clustered carrot run games/mesh-demo --release --locked
SPROUT_CLUSTERS_BENCH=40 SPROUT_CLUSTER_POLICY=rebuild carrot run games/mesh-demo --release --locked
```

`all` is the exhaustive fragment path, `clustered` reuses a static GPU grid, and `rebuild` also times a new compute dispatch each frame. Each run performs 10 warmups; each timed frame is completion-fenced, and the final full RGBA image is compared with an actual reference render outside the timer. The statistics table explicitly excludes overflowed cells from its retained-index count because their shading instead uses all lights.

[Counterbalanced Linux software results](benchmarks/lavapipe-clustered.json), three fresh release processes per mode, 100 measured frames each. Median completed-frame p50/p99: exhaustive **21.620/77.235 ms**; static bins **2.011/5.615 ms**; rebuilding every frame **4.860/16.198 ms**. All nine runs had 1,188 cells, 3,234 retained light indices, peak occupancy 24, no overflow and 613,008 index bytes. Each final image matched its full-light reference across all 12,707 illuminated pixels (±1 channel unit). This is a small offscreen scene on a software adapter, not a physical 1080p frame budget.

The optional one-pixel cluster guard is checked against three independent exhaustive jittered images (38,121 illuminated/color probes). An offset beyond the guard must stop reusing the grid, and a rejected non-finite request must preserve the previous valid table.

**Regression control:** also compare the fallback against the *older, pre-cluster renderer*, rather than just comparing three modes in the same binary. A unified shader initially cost 22.559 vs 18.249 ms median p50 in one historical/fallback block. Dedicated fragment variants and guarded accumulation removed most of that gap: 21.547 vs 20.826 ms in a six-process old/new block; 19.821 vs 20.633 ms in a separate balanced three-build comparison (the unspecialized variant was 22.800 ms). This is within several percent in both directions, **not** a speedup claim for the default renderer. The latter block's final retained/rebuilt GPU checks still matched all 12,707 illuminated pixels at 2.710/4.129 ms p50. [Protocols and every 100-frame run](benchmarks/lavapipe-exhaustive-specialization.json).

The same full mesh oracle also compares every pixel of ten 64×64 GPU draws against an independent CPU calculation of nine-coefficient, three-band diffuse SH: asymmetric direction and RGB per probe, interpolation along all three axes and at the volume boundaries, signed lobes cancelling before clamping, metal suppression, single-row update, replacement/clear, rejected invalid data and coexistence with a clustered grid. No per-frame readback is needed by the renderer; readback here is solely the test oracle.

**Measured probe cost:** `SPROUT_PROBE_BENCH=100 SPROUT_PROBE_POLICY=off|flat|grid carrot run games/mesh-demo --release --locked` (choose one policy). This isolates the price of sampling: ordinary hemisphere, a single SH probe, and a 3×3×3 volume all produce the same 49,152 verified RGB pixels at 256×192. In [nine counterbalanced software Vulkan processes](benchmarks/lavapipe-diffuse-probes.json), the median completed p50/p99 was **1.018/3.570 ms** off, **2.215/6.207 ms** for one probe, **4.915/22.999 ms** with spatial interpolation. Setup and test-only readback are outside the timer; precomputed coefficients are unchanged between draws. Spatial lighting is not free, and these low-resolution software measurements are not a physical 1080p budget.

**SSAO oracle:** a raised opaque or cutout plate over a plane is sampled under orthographic *and* perspective cameras. An independent CPU ray/plane model predicts all 101,376 checked GPU pixels across 4/8/16-sample configurations, including flat, detached, blended, alpha-cutout, one/two-sided back faces and SH/clustered cases. The fixture requires a nonzero contact footprint, no detached-silhouette halos, and untouched direct-plus-emissive radiance (3,072 additional exact pixels). A current-view resize is exercised too. Depth and color are read only by the test.

**SSAO cost and opaque fast path** (Linux software Vulkan, 256×192): select `SPROUT_SSAO_TAPS=0`, `4`, `8`, or `16`, then run `SPROUT_SSAO_BENCH=100 carrot run games/mesh-demo --release --locked` in the same environment. The two retained meshes are drawn with no motion pass; enabling SSAO adds two depth draws. The CPU geometric oracle validates all 49,152 pixels after timing, including respectively 0, 7,680, 12,864 and 16,256 visibly occluded samples. Across [12 counterbalanced runs](benchmarks/lavapipe-ssao.json), median completed p50/p99 (ms) was **1.112/4.159** off, **3.617/7.801** at 4 taps, **4.573/10.035** at 8 and **5.505/10.163** at 16. In a separate six-process A/B/B/A/A/B comparison at 8 taps, keeping a truly opaque scene in a position-only depth pass changed completed p50 **4.410 → 3.774 ms** (−14.4%) and CPU-submit p50 **0.717 → 0.530 ms**. Completed p99 was 13.981 vs 13.956 ms with substantial variance, not a tail-latency win. None of these software timings establishes a physical GPU budget.
