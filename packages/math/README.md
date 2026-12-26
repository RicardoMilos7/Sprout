# sprout_math

Use `Transform2` and `Transform3` for affine local/world transforms, and the
official Carrot math types re-exported here for matrices, rotations and camera
projection (`Mat4f`, `Quatf`, `Vec3f`, `Vector<N>`). Sprout adds `Vec2f`
with two f32 components. None of the transform operations allocates.

## Coordinate contract

- Distances are world units (metres for physics); angles are radians.
  Right-handed 3D: +X right, +Y up, camera forward −Z. 2D is +X right and
  +Y up, not window pixels. Convert screen coordinates at the viewport boundary.
- Matrices store columns contiguously and act on column vectors. Translation
  is the fourth column of a 4×4 matrix. `parent.times(&child)` applies the
  **child first**; `trs(t, r, s)` applies scale, then rotation, then translation.
  Points are multiplied with w=1 and directions with w=0. Projective matrices
  belong to `Mat4f`, not `Transform3`.
- Positive 2D rotation is counterclockwise; 3D axis/angle follows the
  right-hand rule. Use `Quatf.from_axis_angle` rather than constructing an
  unnormalized quaternion. `q.times(&r)` matches matrix composition; inverse
  undoes the rotation.
- Affine composition preserves reflections, nonuniform scaling and shear. A
  zero scale is a legitimate projection but has **no inverse**. The checked
  methods return `None` on nonfinite input/output, overflow, or a rejected
  inversion. Inversion uses f64 intermediates and rejects linear bases with
  estimated infinity-norm condition number ≥ 1,000,000; this is scale-relative,
  not a fixed determinant cutoff. Uniformly small, well-conditioned transforms
  may be invertible. Translation does not enter the condition estimate.
- Output storage is f32. For the moderate coordinate magnitudes in these
  examples, comparisons use `|a-b| ≤ 2e-5 × (1+max(|a|,|b|))`. Avoid exact
  equality after rotation, composition or inversion. Source columns are not a
  general GPU-uniform ABI: pack buffer fields using the shader's required layout.

## Run it

```sh
carrot run games/math-demo --locked
# 2D: (12, 7)
# 3D: (3, 5, 1)
carrot test games/math-demo --lib --locked
carrot test games/math-demo --lib --locked --release --max-heap-allocs 0
```

[The complete example](../../games/math-demo/src/main.ct) imports only `sprout_math`.
Tests cover CPU/shader matrix orientation, parent-child order, translation vs
directions, normalized/invalid axes, degenerate bases, and inverse round
trips on 2D and 3D point grids.

The demo is a normal Carrot workspace package with an explicit path dependency,
so its executable and external API tests share the committed workspace lock. This avoids [Carrot #2123](https://github.com/RicardoMilos7/carrot/issues/2123)
without dropping locked-mode verification.
## Affine composition timing

`Transform3.times` now writes the column-major result directly without
constructing a temporary vector per column. All four terms remain in the
original order, preserving even signed zero; the finite affine validator
still rejects overflow. The native oracle compares all 16 float bit patterns
for 1,024 varied matrices, signed-zero inputs and overflow.

Ten alternating CPU-0 pairs of `games/animation-bench --release`, 201
measured frames per process, same pinned compiler and identical per-frame
palette result. Compared against the preceding direct-TRS animation
implementation: reusable p50 **34.492 → 31.828 µs** (7.7% lower), pooled
p99 133.211 → 113.742 µs; nine of ten per-process medians were lower.
Owning p50 36.335 → 34.927 µs. Shared VM, no production frame latency claim.

[Raw timing pairs](bench/affine-compose-linux-2026-12-26.csv). Baseline:
the earlier direct bone TRS checkpoint
[60b69e2](https://github.com/RicardoMilos7/Sprout/commit/60b69e24d6fa7d0e694833bc7454dfa737e7026a),
then this composition-only change. Build each with `carrot build
games/animation-bench --release --locked` and alternate the resulting
executables on the same logical CPU.
