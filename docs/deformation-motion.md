# Per-corner deformation motion (#184)

Animated meshes keep the current 48-byte corner stream and a separate
16-byte previous-position stream. Skinning computes the prior position using
the same joint weights, joint matrices and morph targets as the current
position. The normal/depth, color and shadow-only passes keep their existing
layout. The motion-only skinned pipeline is built lazily; traced lighting's
motion image uses that same output. RGB/motion retain the existing formats and
signed 16-bit UV displacement encoding. A new mesh with unknown history
writes invalid motion. Calling `deform` with the same pose after a moving
sample advances history without changing the current geometry/shadow stamp.
Blended sprites and particles deliberately write invalid history wherever
they contribute nonzero opacity, so they don't inherit unrelated background
motion. Pixels with no opacity leave the background's motion untouched.

For reusable pose slots, `GpuMesh.deform_from` and
`ForwardRenderer.deform_mesh_from` accept the actual previous palette and
morph coefficients, independently of the most recently submitted sample of
the GPU mesh. Empty previous slices mean unknown history. Invalid current or
prior arrays are rejected before a queue write. History adds 16 bytes per
corner and one additional joint/morph sample in the small frame buffer;
the existing 64 MiB total skin storage budget includes those bytes.

## Verification

Run the native fixture with a WebGPU provider:

```sh
carrot run games/skin-demo --locked --release -j1
```

With the pinned Carrot toolchain (21d84931de7f, LLVM 23.1.9) on
Linux x86_64, Mesa llvmpipe (LLVM 19.1.7), Vulkan software adapter:
ten valid joint/morph poses and rejected-pose preservation matched the CPU
position/normal oracle. The motion image was compared to independent
barycentric interpolation of the CPU-deformed prior triangle at 332 interior
pixels; maximum normalized displacement error 0.000015378, within the
signed-UNORM16 quantization bound. An additional identical pose drew zero
motion at every visible triangle pixel. The actual before/after raster
contained 267/374 pixels with no overlap. Exact render3d source/test check
and strict lint passed. Hardware rays, a moving AA reference comparison
and reference desktop performance remain unverified; this is not a
claim that #184 is fully implemented.
