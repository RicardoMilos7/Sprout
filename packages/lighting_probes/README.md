# sprout_lighting_probes

A GPU-independent regular grid of RGB, order-2 spherical harmonics (nine coefficients). Create `ProbeGrid.new(origin, spacing, nx, ny, nz)`, populate `ShCoeffs` with ambient or directional radiance, and sample diffuse cosine-convolved irradiance along a surface normal. Sampling clamps world positions at grid boundaries and interpolates coefficients *before* clamping any negative ringing. The original `sprout_render_advanced` reexports both types.

The grid rejects invalid dimensions, non-positive spacings, checked-product overflow and more than 131,072 probes. `packed_irradiance` converts each probe to seven aligned vec4s (112 bytes) suitable for GPU polynomial evaluation. This is a representation of supplied lighting; it does not bake probes, trace bounces, solve visibility, or supply specular reflections.
