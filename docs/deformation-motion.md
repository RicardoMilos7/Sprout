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

The native player/Studio shared painter records the previous picture's actual
sampled pose groups by entity ID and asset identity. A group can share a GPU
stream only if its current pose **and** predecessor match. Reordered entities,
reused mesh slots and newly split/merged pose groups therefore do not sample
another character's prior deformation. Unidentified/new objects receive
unknown motion on the first picture. A focused host regression covers lookup
of three distinct entity IDs across two old groups and discarding stale IDs;
it passes exact `carrot check packages/player --locked -j1 --tests` (the
monolithic native Player test executable is not verified on this host).

```sh
SPROUT_SKIN_INSTANCES=1 carrot run games/skin-demo --locked --release -j1
```

Actual software Vulkan: 10,000 animated instances with one shared pose (three
corners each), 512×512, one color draw and one deformation dispatch per frame.
65,320 pixels changed. The GPU timestamp for the motion pass across eight
measured frames was 6.040 ms median and 6.977 ms maximum. Whole-frame fenced
times including warm-up across nine frames were 17.341 ms median and 117.813
ms maximum. These are software-renderer results, not a reference gaming PC
or independently posed 10,000-character measurement.

## Walking character reference

`games/aa-demo` now has a six-joint walking robot in the yard. Its arms and
legs swing in opposite directions and its torso morphs; all the parts are
one mesh and use the explicit current/prior skin sample. The 64 independently
jittered reference frames use the very same current pose and lighting.

```sh
carrot run games/aa-demo --locked --release -j1 -- --case walker --mode off,taa,tsr67 --size 160x90
```

The exact AA demo source check passed. The same world, painter and reference
modules, assembled into a small standalone native test harness (avoiding the
large Editor/Player acceptance binary), ran on the Vulkan software adapter at
160×90. Eight moving frames following 48 warm-up frames were compared to
64 shifted samples each. 576 reference pixels changed between the first and
last measured frames.

| Mode | PSNR (dB, higher better) | Flicker error | Trail error |
| --- | ---: | ---: | ---: |
| Off | 24.695 | 0.310 | 9.768 |
| TAA | 33.422 | 1.102 | 6.900 |
| TSR67 | 31.095 | 1.237 | 9.230 |

TAA improved spatial agreement and trail error on this scene (+8.727 dB,
29.4% less trail error); temporal flicker error increased with both
reconstruction modes. This is not a claim that every metric improved.
The full AA executable and reference graphics hardware were not run here.

## On a graphics card

2027-01-01, Windows, Radeon RX 7800 XT, Direct3D 12: `carrot run games/skin-demo`
matched ten poses against the CPU and 332 pixels of the motion image with a largest
normalized error of 0.000020. The walking character of `games/aa-demo` at 960x540
gave PSNR 31.16 (off), 40.21 (taa) and 38.01 (tsr67); Vulkan gave 31.16, 40.20 and
38.01. The table is in the [demo's README](../games/aa-demo/README.md). With 500 independently
posed characters of 3456 corners at 1920x1080 the motion pass took 0.76 to 0.92 ms.
