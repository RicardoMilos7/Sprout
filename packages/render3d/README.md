# sprout_render3d

Stage-A forward 3D rendering building blocks for Sprout. Uses right-handed world space (`+Y` up, camera looks along `-Z`) and WebGPU clip-space depth `[0, 1]`.

## Modules

- `camera.ct`: `Bounds3`, `Frustum` (conservative 6-plane culling against full `projection * view * model`), `Camera3d` (motion history, explicit cuts, non-accumulating pixel jitter), and `OrbitRig`.
- `orbit.ct`: `OrbitCamera`, which looks at a point: orbit, fly, pan, zoom, `focus_on_bounds`, straight views (`ViewPreset`) and rays through a pixel (`PickRay`).
- `mesh.ct`: `MeshData` / `GpuMesh` conversion from `sprout_assets` triangles or authored triangle lists/indices into a bounded 12-float WGSL stream (`position.xyz + U`, `normal.xyz + V`, `color vec4`).
- `material.ct`: `AlphaMode` (`Opaque`, `Mask`, `Blend`), checked `PbrMaterial` validation, and `pack_f32()` std430-aligned 48-byte GPU packing (`MATERIAL_STRIDE_F32 = 12`, `MATERIAL_STRIDE_BYTES = 48`).
- `lighting.ct`:
  - `DirectionalLight`, `PointLight`, `SpotLight` with validation and std430 packing.
  - `SkyEnvironment` hemispherical sky gradient + sun glow with CPU reference `sample_sky(&self, dir)`.
  - `CascadeConfig` PSSM practical split scheme (`compute_cascade_splits()`) returning `cascade_count + 1` strictly increasing depths from `near` to `far`.
  - `LightRig` enforcing bounded budgets (`MAX_DIRECTIONAL_LIGHTS = 4`, `MAX_POINT_LIGHTS = 1024`, `MAX_SPOT_LIGHTS = 256`, `MAX_SHADOW_CASTERS = 8`) and producing `PackedLightUniforms`.
- `scene.ct`: `DrawInstance` (with `previous_world` for temporal motion vectors), `RenderQueue.build(&camera, instances)` frustum culling, `(mesh_id, material_id)` instanced `OpaqueBatch` grouping, back-to-front `TransparentDraw` sorting, `CullStats`, and 144-byte (`INSTANCE_STRIDE_F32 = 36`) instance packing.
- `pipeline.ct`: `ToneMapMode` (`AcesFilmic`, `Reinhard`, `Neutral`), `ExposureSettings` (EV100 -> linear scale), CPU reference `apply_tonemap`, `Render3dConfig`, and `STAGE_A_WGSL` (Cook-Torrance GGX PBR shader with HDR/tone-mapped color output and 2D screen-space motion vectors).

## WGSL Bindings (`STAGE_A_WGSL`, `@group(0)`)

| Binding | Kind | Struct |
| --- | --- | --- |
| `0` | `uniform` | `CameraUniform` |
| `1` | `storage, read` | `array<InstanceData>` (144 bytes/instance) |
| `2` | `storage, read` | `array<PbrMaterial>` (48 bytes/material) |
| `3` | `uniform` | `LightEnvironment` (header + sky) |
| `4` | `storage, read` | `array<DirectionalLight>` (32 bytes/light) |
| `5` | `storage, read` | `array<PointLight>` (48 bytes/light) |
| `6` | `storage, read` | `array<SpotLight>` (64 bytes/light) |

The portable pipeline uses one RGBA8 color pass and, when requested, a separate velocity pass with its own depth. Group 1 supplies the shadows of the sun and of spot and point lights, group 2 the five material maps and their settings; group 3 only supplies the matrix of the current shadow tile in the caster passes. Colour pipelines are compiled for what a renderer uses: `set_ssao`, `set_irradiance_probes` and `update_light_clusters` build theirs, and the first draw without any of them builds the plain one. On Direct3D 12 each takes about a second, so turn on what a scene needs before its first frame.

## Verification

```powershell
carrot fmt packages/render3d
carrot check packages/render3d
carrot lint packages/render3d --deny-warnings
carrot test packages/render3d
python scripts/unsafe_inventory.py
```

## Rendering the queue

`ForwardRenderer` connects these structures to Carrot's actual `gpu` API:
retained device buffers and pipelines, 48-byte position/normal/color vertex
input, depth-tested opaque+masked batches, premultiplied back-to-front
transparency, bounded light buffers, and sampled render/depth targets.
There is no editor or Radish dependency and no readback in the renderer.

```carrot
let config = Render3dConfig.portable(width, height)
let mut renderer = ForwardRenderer.new(&device, config, 10000, 256)?
let bounds = mesh_data.bounds()
let mesh = renderer.add_mesh(mesh_data.upload(&device)?)?
let material = renderer.add_material(PbrMaterial.default())?
renderer.set_lights(&lights)?
let objects = [DrawInstance.new(mesh, material, transform, bounds)]
let queue = RenderQueue.build(&camera, objects[0..1])
let stats = renderer.draw(&device, &camera, &queue, 0x101018ff)?
let displayed = renderer.output() // Pass this texture to a compositor; no CPU copy.
```

Upload meshes/materials once; change lights only when they change.
`resize` replaces sized attachments atomically, retaining meshes, pipelines
and material IDs. Transparent draws must use a blended registered material,
opaque/masked batches a non-blended material. Unknown or mismatched IDs and
insufficient capacity fail before frame submission.

`Render3dConfig.portable` lights in linear shader floats and **tone maps
before** its RGBA8 target, so light brighter than white is gone afterwards. Use
[`Render3dConfig.hdr`](#hdr-exposure-and-bloom) to keep it.
Motion can be disabled. When enabled a
second pass records nearest visible, non-discarded geometry (separate depth,
so it does not disturb color depth) into a sampleable, straight RGBA8 texture.
Motion is current-minus-previous target UV (+right/+down); RG and BA are
little-endian signed-normalized 16-bit biased components, rounded within
1/65,534 on [-1,1], saturating outside. `unpack_motion` returns None for
background/invalid history. Do not alpha-blend or gamma-convert motion data
and use raw readback if inspecting the bytes.

### HDR, exposure and bloom

Set `config.samples` to `EdgeSamples.Four` to look at the outline of everything four times a pixel, or to `.Cutouts` to do the same with the holes of `AlphaMode.Mask` materials. It costs four times the color and depth memory of the renderer. `depth()` then stays empty, and traced light is refused. On Vulkan `.Cutouts` is `.Four` ([carrot#2264](https://github.com/RicardoMilos7/carrot/issues/2264)). [Smooth edges, compared](../../games/aa-demo/README.md) has numbers for it.

`Render3dConfig.hdr` stores linear radiance in an RGBA16F attachment. A separate pass then applies exposure, bloom and
tone mapping, and writes the same display-ready sRGB RGBA8 `output()`:

```carrot
let mut renderer = ForwardRenderer.new(&device, Render3dConfig.hdr(width, height), 10000, 256)?
renderer.set_exposure(12.5)? // EV100; takes effect with the next draw
renderer.set_bloom(&device, Option.Some(BloomConfig.default()))?
```

- `BloomConfig.threshold` is in exposed units: 1.0 is where a clamped target would clip. Bloom needs HDR, and the
  portable renderer refuses it.
- `set_detail_bias(log2(drawn / shown))` keeps textures as fine as the shown size when a
  picture is enlarged later. `set_specular_filter(0..1)` softens highlights smaller than a
  pixel on bent surfaces; it is off, because it widens the highlights of small balls.
  `FrameClock` tells how long the graphics card took, four frames late and without waiting.
- For temporal antialiasing, call `set_auto_present(false)?`, resolve `radiance()` with
  [`sprout_render_advanced`](../render_advanced/README.md), then pass the result to `present`.
- `present_timed` writes GPU timestamps, and `hdr_memory()` reports the bytes HDR adds.
- HDR targets are limited to 7680×4320 pixels. The output is ordinary sRGB: this is not wide-gamut or HDR-display
  output.

At 1920×1080 the radiance target takes 16.6 MB and the bloom chain 5.5 MB. On an AMD Radeon RX 7800 XT (Windows 11,
DirectX 12, Release, four runs of 100–300 frames), the median GPU time was 23–25 µs for tone mapping alone, or 84–88 µs
of bloom plus 40–43 µs of tone mapping. The one-wall scene pass varied between 265 and 583 µs with the GPU's clock, so
treat these as the cost on one idle desktop GPU, not a budget for other hardware. Reproduce with
`SPROUT_HDR_BENCH=300 carrot run games/mesh-demo --release --locked`.

### Authored vertices and material textures

`MeshData.from_vertices(corners)?` accepts a triangle list. For indexed source geometry use `MeshData.from_indexed(vertices, indices)?`; split vertices at discontinuous UVs or normals. Each `MeshVertex` contains position/normal (3 floats each), linear RGBA color, and UV (+V down). Both constructors validate referenced vertices, normalize normals, skip degenerate triangles and produce the same 48-byte GPU vertex stream; indexed **input** is expanded, not a compressed GPU index buffer.

To use a cooked `sprout_assets` RGBA image with a registered material:

```carrot
let image = artifact.texture()?
let tex = device.rgba_texture(image.width, image.height, image.pixels)?
renderer.set_base_color_map(&device, material, &tex, MapOptions.linear())?
```

The optional map uses straight RGBA8; RGB is decoded from sRGB before filtering and lighting, while alpha remains linear. `MapOptions.nearest()` clamps both axes; `linear()` repeats and bilinearly filters. Set `u` and `v` independently to `.ClampToEdge`, `.Repeat`, or `.MirrorRepeat`. Single-level textures sample LOD 0; a populated `device.rgba_mip_chain` uses screen-space UV gradients for nearest-level nearest filtering or trilinear filtering in **linear light**. Upload every intended level with `device.update_rgba_mip`; the renderer does not invent missing mips or claim anisotropic filtering. Panorama longitude derivatives follow the short arc across the wrap seam. A map is uploaded upon creation, not per draw. `clear_base_color_map(material)?` restores the material factor alone. Color, motion, and masked sun-shadow passes share the same UV/alpha semantics.

**Other material maps:** `set_material_map` binds the remaining glTF images, each with its own wrap and filter:

```carrot
renderer.set_material_map(&device, material, MaterialMap.Normal, &bumps, MapOptions.linear(), 0.8)?
renderer.clear_material_map(material, MaterialMap.Normal)?
```

| Map | Channels | `strength` |
| --- | --- | --- |
| `MetallicRoughness` | linear; roughness in green, metallic in blue, times the factors | 1 |
| `Normal` | linear tangent space, +Y toward the top of the image | scales the tilt |
| `Occlusion` | linear red; dims ambient light only | 0 ignores it, 1 is full |
| `Emissive` | sRGB, times the emissive factor | 1 |

The normal map's tangent frame comes from screen-space derivatives of position and UV, so mirrored and rotated UVs work
without vertex tangents. Tangents stored in a model are kept in the artifact but not used; a map baked against
interpolated tangents can differ slightly on curved, low-polygon surfaces. Shadow bias and SSAO use the unmapped normal.

**Imported models:** a GLB with normals, UVs or textures cooks to one SMH2 artifact, which `add_model` uploads whole:

```carrot
let loaded = renderer.add_model(&device, &artifact.model()?)?
let queue = RenderQueue.build(&camera, loaded.instances(world).as_slice())
```

All factors, alpha modes and maps of the source material are used. Maps with a linear filter get mip levels at upload:
colors average in linear light weighted by alpha, other maps as plain data.

### Retaining a static scene

`renderer.prepare(&device, queue)?` uploads its packed instance matrices once, takes ownership of the queue, and keeps only sorted draw ranges on the CPU. Draw it with `renderer.draw_prepared(&device, &camera, clear)?`. Material colors, lights, exposure history, and immediate `draw` calls do not overwrite its matrices. The prepared path conservatively rejects a changed view or frustum: rebuild with `RenderQueue.build` and prepare after moving the camera, jittering the culling volume, or moving an instance. A viewport resize or material change across the opaque/blended boundary invalidates the prepared scene. Re-preparing reuses a large-enough existing device buffer; `clear_prepared()` releases it. Counts in `ForwardStats.uploaded_frame_bytes` describe camera+instance queue writes, not material/light updates, raster traffic or total device memory.

### Cascaded directional shadows

Set `casts_shadow: true` on a directional light, upload the `LightRig`, then build its shadow atlas from **all potentially casting world instances** (not a main-camera visibility list):

```carrot
let config = CascadeConfig { cascade_count: 3, near: 0.1, far: 60.0, split_lambda: 0.75, shadow_map_size: 1024 }
let shadow = renderer.update_sun_shadows(&device, &camera, sun_index, world_instances, config, 20.0, 0.001)?
let _ = renderer.draw(&device, &camera, &visible, 0x182338ff)?
```

The optional last two numbers are upstream caster reach in world units and receiver bias in normalized light depth. One selected directional light supports 1–4 PSSM splits: the fitter intersects the actual perspective/off-center/orthographic camera frustum, snaps a stable radius to shadow texels, and extends toward the light for offscreen occluders. Opaque and alpha-masked geometry writes a tiled GPU depth atlas; blended objects do not cast. The forward BRDF uses tile-clamped 3×3 PCF and receiver-plane depth correction. Opaque casters are drawn from positions alone, without a fragment shader; the first caster with cutouts adds a second pass and its color attachment.

The atlas is retained across frames. Refresh it after moving a caster or receiver camera; a changed camera or light direction deliberately falls back to **unshadowed** rather than applying a stale map. Same-view raster jitter does not require refitting. Use `clear_sun_shadows()` to turn it off. Tile size is subject to the device texture limit and a 16-million-texel atlas budget. Cascades do not currently overlap/fade at splits.

### Shadows of spot and point lights

Set `casts_shadow: true` on the lights of the rig, then hand over **all** instances that may cast, as for the sun:

```carrot
renderer.set_lights(&rig)?
let stats = renderer.update_local_shadows(&device, world_instances, LocalShadowConfig.default())?
```

- At most eight lights of a rig cast shadows, the sun included. A spot light has one tile, a point light six, in one
  depth atlas of at most 48 tiles and 16 million texels. `tile_size` is a power of two from 64 to 2048.
- Call it in every frame. A light's tiles are drawn again only if the light changed, or an instance, mesh or cutout
  within its range did; `stats.redrawn` says how many lights that was. The camera does not matter.
- A light that moved has no shadow until the next update. `clear_local_shadows()?` turns them all off.
- The filter is 3×3 with a smooth edge. `bias_texels` moves the receiver off its surface in texels of its distance, so
  one value suits near and far surfaces. Blended objects do not cast.

`games/mesh-demo` compares both kinds with the exact geometric shadow on each of the six sides of the light, with and
without light bins.

### Quality, times and memory

`RenderQuality.full()` and `RenderQuality.light()` bundle the choices above. The light one is meant for phones, browsers
and computers without a graphics card: one 8-bit color pass, two 1024² sun tiles, 256² lamp tiles, no ambient occlusion,
motion or bloom. Games and Studio use it when the processor draws. It has not been measured on a phone or in a browser.

```carrot
let quality = RenderQuality.light()
let mut renderer = ForwardRenderer.new(&device, quality.settings(width, height), 10000, 256)?
renderer.update_sun_shadows(&device, &camera, 0, world, quality.sun(0.1, 60.0))?
renderer.update_local_shadows(&device, world, quality.lamps)?
```

`memory()` lists the bytes behind targets, atlases, tables and meshes. With `set_pass_timing(&device, true)?` on a device
that has the `timestamp_query` feature, `start_pass_times()?` before a frame and `read_pass_times(&device)?` after it give
the graphics card's time for each stage. [The night scene](../../games/mesh-demo/README.md#the-whole-renderer-at-1080p)
reports both for 1,000 lights and 10,000 boxes.

### Sky background

By default the renderer leaves the clear color behind your scene. Enable a procedural sky from the current `LightRig` or switch to an authored equirectangular image:

```carrot
renderer.set_procedural_sky(&device)?
// Or upload once: straight RGBA8 panorama, sRGB RGB. Texture alpha is ignored.
renderer.set_sky_panorama(&device, &panorama)? // optional third argument: .Nearest or .Linear
// Later: restore plain clears and release the panorama binding.
renderer.clear_sky_background()
```

The optional background draws one far-depth triangle **after opaque geometry and before transparency**, with no depth writes. It reconstructs viewing rays from the actual projection (including off-center or orthographic views), responds to camera rotation and raster jitter, and has no translation parallax. In a panorama `-Z` is the horizontal center, `+X` the three-quarter meridian, `+Z` the wrap seam; `+Y` is the top pole. U repeats and V clamps; the default filter blends texels in linear light. Both sky modes share the scene's exposure and tone-map. Sky pixels have invalid motion so the portable temporal resolver displays current sky, rather than inventing object motion at infinity. A sky panorama is a **background**, not a substitute for reflection probes, image-based lighting, a floating HDR attachment, or physical GPU evidence.

### Optional clustered forward lighting

By default the fragment shader evaluates every registered local light. For spatially sparse light rigs, build a camera-specific GPU index instead:

```carrot
renderer.set_lights(&rig)?
let grid = renderer.update_light_clusters(&device, &camera, ClusterConfig.default())?
let visible = RenderQueue.build(&camera, instances)
let _ = renderer.draw(&device, &camera, &visible, 0x182338ff)?
```

The compute shader intersects each tile and logarithmic depth slice with conservative world-space point/spot range spheres using the actual jittered projection. The fragment shader then evaluates the **original** PBR functions in original source order for just those candidates. Directional lights remain global. The default is 32-pixel tiles, 16 slices from 0.1–250 view-space units and up to 40 candidates per cell. Tune `tile_pixels`, `depth_slices`, `near`, `far` and `lights_per_cell` for the scene. The checked table is bounded by the device storage limit, 262,144 cells, and 16 MiB. `grid.index_bytes` is the index allocation required, not total renderer VRAM.

**Correctness takes priority over occupancy:** a full cell evaluates *every* light instead of dropping contributions; so do fragments outside the specified depth range. The table can be reused across frames and moving mesh instances. Rebuild after a changed view/projection, viewport or light rig; drawing before rebuilding uses the exhaustive reference automatically. By default jitter changes also invalidate the grid. For temporal AA, pass a bounded guard (for example `update_light_clusters(&device, &camera, config, 1.0)?`): cells expand conservatively and the stable view can reuse the same table across raster offsets of up to one pixel in either direction. A larger offset falls back; this is a tradeoff between rebuild cost and slightly larger lists. `clear_light_clusters()` opts out. Optional `read_light_cluster_census(&device)?` reads only four counters for inspection (normal and overflowing cells, retained local-light indices, largest normal occupancy). Leave synchronous readback outside the frame loop. Dense full-screen lights may not benefit; compare build cost as well as steady-state draw time.

### Diffuse lighting from an authored probe volume

Use `ProbeGrid` and `ShCoeffs` from `sprout_lighting_probes` (also reexported by `sprout_render_advanced`). For example, light a room from two authored samples, then change only one when a nearby lamp turns on:

```carrot
let mut grid = ProbeGrid.new(Vec3f.new(-2.0, 0.0, 0.0),
    Vec3f.new(4.0, 1.0, 1.0), 2, 1, 1).unwrap()
let mut left = ShCoeffs.zero()
left.add_ambient([0.03, 0.06, 0.09])
left.add_directional_light(Vec3f.new(0.5, 0.8, 0.1), [1.0, 0.4, 0.1])
let _ = grid.set_probe(0, 0, 0, left)
let mut right = ShCoeffs.zero()
right.add_ambient([0.08, 0.09, 0.12])
let _ = grid.set_probe(1, 0, 0, right)
let bytes = renderer.set_irradiance_probes(&device, &grid, 1.0)? // 224 coefficient bytes
right.add_directional_light(Vec3f.new(-0.2, 0.9, 0.4), [0.2, 0.5, 1.0])
let patched = renderer.update_irradiance_probe(1, 0, 0, &right)? // only 112 bytes
// To use the ordinary sky ambient again and release the volume:
renderer.clear_irradiance_probes()?
```

The forward shader trilinearly interpolates L2 RGB irradiance using each fragment's **world position and shaded normal**, then adds Lambertian diffuse (`irradiance × albedo × (1 − metallic) / π`). The volume replaces only the legacy sky ambient. Direct lights, emissive materials, shadows, background, exposure and motion keep their existing behavior. It works with and without clustered lights; changing one probe does not re-bin those lights. Out-of-volume positions clamp to the nearest boundary, so fully enclosed rooms should use an appropriately placed volume. This regular grid has no per-cell geometry/visibility; it can leak light across thin walls. It does **not** bake the scene, trace rays, produce dynamic bounced lighting or add specular reflections.

Upload validates finite coefficients and finite positive dimensions/spacing; at most 131,072 probes (14 MiB of coefficient rows, subject to adapter limits). Strength is finite in [0,64]. The checked GPU representation is 112 bytes per cell plus a 48-byte volume header; `set_irradiance_probes` returns the **coefficient bytes**, excluding that header. The renderer owns the upload independently of the source grid; after a CPU-side edit, explicitly patch or replace the GPU volume. Failed replacement or out-of-range updates leave the previous volume active. Native tests run on software Vulkan; physical GPU/device acceptance is separate.

### Optional screen-space ambient occlusion

```carrot
renderer.set_ssao(&device, SsaoConfig { radius: 0.5, bias: 0.012, strength: 0.8, samples: 8 })?
let stats = renderer.draw(&device, &camera, &queue, 0x182338ff)?
// stats.occlusion_depth_draws: extra opaque/cutout batches; zero when disabled.
renderer.clear_ssao()?
```

Off by default. When enabled the renderer captures **this frame's** opaque and alpha-tested geometry into a separate sampleable Depth24Plus image before the forward pass. The shading pass projects 4, 8, or 16 deterministic surface-hemisphere samples and checks their separation from the visible depth in world/view units, not normalized device-depth units. More samples trade cost for less directional banding. Bias must be nonnegative and smaller than the radius; strength must be in [0,1]. Out-of-view, clear, behind-camera and too-distant contacts do not darken the surface. Both ordinary sky ambient and authored SH diffuse are affected. **Direct sun/point/spot light and emission are not multiplied by an AO map.** Blend-mode surfaces neither occlude nor receive, preserving transparent compositing. No readback, depth history or floating-point color attachment is used.

The extra depth image matches the view after resize (limited to 8,388,608 pixels) and is released on clear. For purely opaque geometry this is a position-only, vertex-only pass with **no color attachment or material textures**, using the material’s current one/two-sided culling. If any cutout is visible, the alternative pass can sample material opacity and discard holes; it reuses the main color attachment with all color writes disabled, then clears the target for normal shading. The final shader samples only the depth image, never the temporary color. `stats.occlusion_alpha_test` distinguishes those paths. This effect only sees front-most screen depth. It cannot provide offscreen occlusion, hidden-side geometry, true GI, long-range shadows, or temporally denoised contact shadows. Compare against the default off mode on the target device.

## GPU deformation

Use one `SkinPipeline` per device, shared across animated meshes. A mesh
takes fixed four-joint weights per **emitted corner** (after indexed expansion
and removal of degenerate triangles). Morphs are target-major: all corners
of target zero first, then all corners of target one. Each target has position
and normal deltas; UVs and vertex colors pass through unchanged.

```carrot
let pipe = SkinPipeline.new(&device)?
let layout = SkinLayout { joints: skeleton.len(), morphs: 2, bounds: animated_bounds }
let mesh = mesh_data.upload_skinned(&device, &pipe, layout, skin.as_slice(), shapes.as_slice())?
let id = renderer.add_mesh(mesh)?

// Update the same drawable. No per-frame geometry upload or CPU readback.
clip.sample(seconds)?
workspace.evaluate(clip.pose().unwrap(), &skeleton, inverse_bind.as_slice())?
renderer.deform_mesh(&device, id, &pipe, workspace.skinning_matrices().unwrap(),
                     clip.morph_weights().unwrap())?
```

Include the full animation envelope in `animated_bounds` and in the matching
`DrawInstance`; the static bounds must fit inside it. Skin weights must sum to
one (tolerance 0.0001), and only positive-weight joints need a valid index.
The shader applies signed morphs before linear-blend skinning and transforms
normals by the inverse transpose of the blended basis. On collapsed normals it
uses the morphed/authored direction instead of producing a NaN.
The deformation budget is 64 MiB total per mesh, further constrained by the
device's per-binding limit, 256 bones, and 256 morphs. The same updated stream
feeds color, depth and shadow draws. The motion-vector attachment still
represents **object/camera motion**, not per-vertex deformation history.

See the [real GPU leaf example and its measured oracle](../../games/skin-demo/).
It builds the rig explicitly in Carrot; it is **not** a glTF animation importer.

An unchanged valid palette and morph sample reuses the computed stream and
does not invalidate the cached shadow draw. Use `GpuMesh.deform_if_changed`
if you need to know whether a submit occurred. If your own pass overwrites the
raw buffer, call `mesh.invalidate_deformation()` before sampling the same
pose. Invalid input never changes the last successfully submitted sample.
**OpenGL and other backends without direct depth texel loads:** the forward
renderer detects this capability once. It preserves the same real depth
attachment for depth testing and writes its exact normalized 24-bit depth
into a linear opaque RGBA8 auxiliary image. The ordinary opaque prepass
still submits positions only, now through a tiny depth encoding fragment;
alpha-tested and custom shader cutouts use the same material coverage as
the main pass. The SSAO shader unpacks RGB bytes without interpolation, and
the sun/point/spot shadow filters compare the same tile-clamped texels
through a nearest LessEqual comparison sampler instead of loading depth.
There is no CPU readback. The auxiliary AO image costs another four bytes per
pixel and is counted in renderer memory. Native depth-capable backends retain
their depth-only fast path. `ForwardRenderer.uses_packed_ao_depth()` exposes
the selected path; `ForwardRenderer.new(..., packed_depth: true)` explicitly
forces it for qualification.

The independent SSAO fixture can be run on real native OpenGL, default Vulkan,
or Vulkan with the packed path forced:

```sh
SPROUT_SSAO_ONLY=1 SPROUT_TEST_GL=1 carrot run games/mesh-demo --locked -O0
SPROUT_SSAO_ONLY=1 SPROUT_TEST_PACKED_DEPTH=1 carrot run games/mesh-demo --locked -O0
SPROUT_SHADER_CUTOUT_ONLY=1 SPROUT_TEST_GL=1 carrot run games/mesh-demo --locked -O0
SPROUT_SHADER_CUTOUT_ONLY=1 SPROUT_TEST_PACKED_DEPTH=1 carrot run games/mesh-demo --locked -O0
```

With Mesa llvmpipe this exercises 101,376 GPU-versus-analytic pixels,
8,256 contact probes, 3,072 exact direct/emissive preservation pixels,
resize, and exact custom cutout shadow/SSAO images (sun, lamp, contact).
This is an actual native software driver receipt, not a physical GPU budget. On providers without direct depth loads, temporal history/upscaling and live traced lighting still require a future equivalent sampling path; the Player and Studio game view choose full-size FXAA/raster instead of launching unsupported shaders. Explicit temporal/traced APIs return a capability error before pipeline creation. 2D and other spatial antialiasing choices are unchanged.


### Draw the right mesh for the view

Build a `sprout_streaming.LodChain` once. Each `LodLevel.mesh_id` must be a **renderer mesh handle** returned by
`ForwardRenderer.add_mesh`, not a persistent asset ID. Supply measured local-space geometric error in metres,
the triangle count and a bounding box covering **every** representation. Prepare the lens once per camera after
you know its render-target height. Keep a separate `MeshLodHistory` for every instance **and view**; reset it
before reusing an instance slot or replacing its chain.

```carrot
let lens = MeshLodView.new(&camera, target_height, 2.0, 0.15)?
let pick = history.select(&lens, &chain, authored_instance)
visible.push(pick.draw)
```

Submit that same instance list to `RenderQueue.build` and, for shadow casters, `RenderQueue.casters`.
Selection preserves the authored material, motion history and transform. An impostor level can use a
separately uploaded authored proxy. Non-uniform scale, mirror transforms, nearest forward bounds depth,
orthographic zoom and split-screen views are respected. This path switches a single mesh with hysteresis;
it does **not** generate an impostor, add transparency to a material, or draw two opaque meshes on top of
one another. For an atlas with a different material, set the selected draw's material before queuing it.

**Reproduce:** `carrot run packages/render3d --example lod_traverse --locked --release`.
The oracle uploads three distinct geometries, moves the camera out and back, and checks every RGBA pixel
against an independently selected reference mesh. It also checks that the alternative mesh actually renders
differently. One Linux x86-64 offscreen Mesa **software Vulkan** run (96×96, 16 warm-up, 128 measured frames)
submitted 520 rather than 1,024 triangles across 48 mesh transitions, with **1,179,648** measured pixels
matched. Camera/selection/submit/synchronized readback p50/p99/worst were **0.576/3.217/3.611 ms**;
0 samples exceeded 16.67 ms; process peak RSS was **128,860 KiB** including driver and startup. This is not
a physical GPU, desktop presentation time, or a full-game 60 Hz claim. The separate [65,536-instance CPU
sweep](../streaming/bench/LOD.md) measures selector cost without a GPU.

For groups, select using **the group's** conservative union bounds. Then
`selection.submit_group(children, &mut submitted)` emits the independently
posed/materialled children at full detail, or exactly one aggregate mesh at
coarse levels. Nested groups may be composed; empty groups remain empty. For a
camera-facing atlas use
`selection.facing_impostor(&camera, &previous_camera, proxy_bounds, material, AlphaMode.Mask)`
to derive the draw (or replace `selection.draw` before submitting a group).
Local +X follows camera right, +Y follows camera up (including roll), +Z faces
the lens. Both current **and previous** pivot/axis lengths are retained for
motion; on a cut supply the current camera twice. A non-impostor level keeps
its authored pose and material. If a pathological transformed axis cannot be
represented, the method returns None instead of submitting invalid matrices.
The traversal oracle also renders and compares the hierarchy approaching,
viewing it from the side, and returning: 2 children → 1 facing proxy → 2
children. An unaligned side-on proxy is explicitly required to produce a
different image. This is runtime selection/drawing of supplied meshes, not an
offline automatic simplifier or atlas baker.

### Generate a terrain LOD at import or stream time

`simplify_heightfield(width, depth, spacing_x, spacing_z, heights, stride)`
takes row-major regular height samples in metres and returns actual uploadable
`MeshData`, triangle count, and a conservative world-space geometric error.
Stride 1 gives the original surface. A higher stride must divide both cell
counts. Interior cells become two triangles; an outer rim fans to the **original
boundary vertices even when the neighbouring patch uses a different level**.
Flat patches have zero positional error; a non-flat coarse cell uses a safe
(upward-rounded) bound from its full height range, so steep smooth ramps can be
assigned more error than strictly necessary. Drop redundant levels when two
error bounds coincide. Source-derived normals/UVs are retained at surviving
vertices; independently authored boundary normals can still need stitching to
match lighting, even when geometry is watertight. Reject holes, multiple
heights per XZ point and arbitrary skinned/material-split meshes rather than
assuming they are heightfields. Supply those meshes' own authored LODs.

The native regression ray-checks 1,089 positions on a jagged patch, including
all four mixed-resolution boundaries; compares full/coarse hit depth to the
declared bound; tests flat, nonfinite, over-limit and nondivisible inputs.

### Picture-space selection building blocks

`ScreenIndex` groups projected bounding rectangles of drawable parts, with
object IDs and layer bitmasks, independently of physics. It uses compact
Morton keys, stable radix sorting, and a balanced tree; a query traverses a
fixed stack and invokes the provided callback for each candidate without a
query-time allocation. The order is spatial, so the narrow phase must use
the actual surface depth rather than the index order. `ScreenTriangle` tests
points with inclusive barycentric weights and finite concave outlines by
testing both containment and edge intersections. A caller can use the weights
for perspective-correct depth or to sample an alpha mask.

Run these gates with the pinned compiler:

```sh
carrot test packages/render3d --locked --release 'screen broad phase' 'screen triangle'
carrot test packages/render3d --locked --release --ignored -v 'screen selection index'
```

On Linux x64 (Carrot `21d84931de7f`, release, exact module source run in
isolation), 10,000 indexed rectangles matched a brute-force scan for point
and box queries; a 1,000-query sample reported a 2.201 ms build, point
p50/p99 0.291/0.511 µs and box p50/p99 1.202/2.604 µs. Those numbers
measure **only** broad-phase CPU candidates, not a game-view pick including
camera transforms, model intersection, alpha or UI occlusion, and not the
reference Windows PC. This is a building block for #149; it does not yet
connect selection to the live game host.


### Imported texture transforms and unlit surfaces (#178)

SMH4 imported material maps may carry independent finite UV transforms:
scale, rotate in radians, then translate. The renderer applies that affine
map to sampling coordinates and its linear portion to both texture
derivatives, including the tangent-space normal map. Old maps keep literal
identity transforms. The unlit material flag multiplies base color, vertex
tint and the base texture with ordinary alpha/sidedness and motion, but
skips incident illumination and occlusion. It uses the same scene color
management as other material results. Secondary traced base-map sampling
uses the transform; unlit hits return their visual color without a lit BRDF
(this is a visual approximation, not physical emissive material authoring).
SMH5 retains genuinely distinct raw charts of the five maps, including
different per-face UV islands. Only a mesh with differing map coordinates
uploads an immutable extra 32 bytes per emitted corner. Its base 48-byte
vertex stream is unchanged, so motion, alpha-tested shadows and skin/morph
positions keep their existing layouts. The forward renderer lazily builds
the corresponding material shader with two packed UV varyings, reads each
map's own UV and derivatives, and keeps independent mesh/material bind
groups (bounded retained cache, invalidated when texture or mesh changes).
Ordinary/equal-stream meshes keep their old shader and buffer paths. The
surface normal/roughness pass uses the same per-map shader; alpha coverage
and motion still read base UV. Directly authored meshes can use
`MeshData.set_secondary_uvs` with four coordinate pairs in metal/roughness,
normal, occlusion, emission order per emitted nondegenerate corner.
`secondary_vertex_bytes()` reports this additional storage. The standalone
ray-scene material consumes the base-color texture, as before, not every
raster-only map.

Run the portable shader oracle with the actual GPU provider:

```sh
carrot run packages/render3d --example material_extensions --release
```

It compares the transformed base map with independent, explicitly baked UVs,
and checks an unlit surface under dark and bright lighting.

The full independent-coordinate GPU oracle uses a cooked SMH5 asset with
different charts on adjacent triangles and all five maps, and compares
against two ordinary meshes with independent material transforms:

```sh
carrot run packages/render3d --example uv_channels --locked -O0
SPROUT_TEST_GL=1 carrot run packages/render3d --example uv_channels --locked -O0
```

Actual native Mesa llvmpipe Vulkan and OpenGL, both single sample and 4x
MSAA, each matched all 16,384 RGBA channels exactly against the independent
reference. Shared-UV rendering changed 9,993 / 9,989 channels respectively;
the repeated real draw matched byte-for-byte. The expanded fixture also
matched after splitting the charts into two meshes sharing one material,
switching between ordinary and secondary pipelines in both orders, and
replacing the emission image after the groups were cached. Vulkan's
single-sample indirect path matched the direct frame byte for byte; the
world-normal/roughness surface pass matched independently read-back
reference pixels, including both mixed orders. OpenGL runs the raster
comparisons; it intentionally skips the direct-depth traced surface and
Vulkan-only indirect checks. These are software-rendered correctness
checks, not physical GPU timing claims.
