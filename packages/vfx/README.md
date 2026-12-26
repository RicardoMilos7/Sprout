# `sprout_vfx`

Budgeted GPU/CPU particle effects graph, deterministic CPU fallback simulator,
camera-sorted billboard/ribbon geometry helpers, and WGSL compute/render shaders
for Sprout (ENGINE.md §4.7, M16).

## Modules

- `budget` — std430 byte strides (`PARTICLE_STRIDE_BYTES = 64`), `VfxGlobalBudget`,
  and `VfxBudgetStats`.
- `graph` — validated `EffectGraph`, `EmitterShape`, `ForceNode`,
  `VfxRenderMode`, `VolumetricSmokeConfig`, `ColorStop`, `SizeStop`, and
  `VfxError`.
- `sim` — deterministic `SplitMix64` RNG, `Particle`, `RibbonVertex`,
  `VfxWorld`, CPU fallback simulation, back-to-front sorting, ribbon strip
  generation, GPU buffer packing, `VFX_COMPUTE_WGSL`, and `VFX_RENDER_WGSL`.

## Volumetric Effects Design Note

`sprout_vfx` models volumetric smoke and explosions as a scalable, budgeted
participating medium layered on top of the particle graph:

1. **Raymarch and froxel step budgeting**: Each volumetric `EffectGraph` declares
   `VolumetricSmokeConfig.max_raymarch_steps` (validated in `1..=128` when
   enabled). The global `VfxGlobalBudget.max_step_cost_units` caps total per-frame
   work across all active effects. On desktop tiers, shaders raymarch local
   billboard/bounding-volume slices or integrate into camera-aligned froxels
   with bounded step counts; when budget pressure occurs, `budget_clamped` is
   flagged and new spawns are culled before exceeding memory or step caps.
2. **Beer-Lambert absorption**: Optical depth `tau = density * absorption * dist`
   attenuates transmitted background radiance exponentially as
   `T = exp(-tau)`. Non-finite, negative, or extreme inputs are clamped so
   transmittance stays strictly within `[0, 1]`.
3. **Henyey-Greenstein scattering anisotropy**: Directional in-scattering uses
   `p(cos_theta, g) = (1 - g^2) / (4 * pi * (1 + g^2 - 2 * g * cos_theta)^(3/2))`
   with `g` constrained to `[-0.99, 0.99]`. Positive `g` produces forward
   silver-lining scattering around backlit smoke plumes; negative `g` yields
   back-scattering; `g = 0` degrades to isotropic scattering.
4. **CPU and billboard fallback tiers**:
   - **High / Desktop GPU**: Compute simulation (`VFX_COMPUTE_WGSL`) updates the
     std430 64-byte `Particle` buffer; render pass (`VFX_RENDER_WGSL`) runs
     bounded volumetric raymarching with Beer-Lambert extinction and HG phase.
   - **Medium / Budgeted GPU**: Fewer raymarch steps and lower
     `VfxGlobalBudget.low_spec()` caps; soft depth-faded camera-facing
     billboards blend back-to-front.
   - **CPU Fallback / Headless / Deterministic Replay**: `VfxWorld.step(dt)`
     runs identical validated force integration, ground-plane bounce collision,
     color/size curve sampling, ribbon ring generation, and camera-sorted
     `pack_gpu_particles()` upload buffers using seeded `SplitMix64` RNG with
     zero `unsafe` code.
