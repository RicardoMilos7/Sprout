# Authored probe volumes (#182)

In Studio's **3D → ProbeVolume3D** node picker, position a volume in the room
and scale its transform to the room's dimensions. The 3D pane shows
every authored volume's world-aligned box. Selecting a volume reveals its
actual anisotropic lattice on three faces (with a bounded number of
subdivisions for large rooms); rotation deliberately does not rotate the
world-space light lattice. Edit spacing, ray count, update turns,
history retention and priority in the existing node inspector. The typed
`sprout_game.ProbeVolume3D` component exposes the same settings to scripts.

With traced/probe lighting enabled, the shared Player/Studio painter selects
a valid enabled room whose bounds contain the camera. Higher priority wins;
at equal priority the smaller room wins, then stable scene order. Smaller
rooms can have more closely placed probes without allocating the former
global grid. The existing camera-following field is used outdoors. The
live tracer keeps its pipelines when the layout changes; the field
replacement is validated and built before discarding the old one.
Unchanged layouts allocate nothing. A zero-sized or over-budget volume
does not override the fallback. Only one active volume is sampled at a
time; overlapping/multi-room simultaneous grids and warm field retention
across room transitions remain future work.

The baked probe binary now binds its header to the exact origin, spacing
and dimensions and authenticates corruption with SHA-256. A moved or
resized volume with the same counts, an old unqualified format, a truncated
or corrupt payload, and a camera-following field are rejected. Rebake older
files. The public `ProbeField.bake/save/load` path remains usable with
a fixed volume; Studio's project bake button and asset binding still need
work. No wall-leak threshold or actual reference-PC frame budget is claimed.

**Potential thin-wall leak guide.** When a volume is selected in the 3D
Studio pane, orange outlines flag ordinary opaque cube/plane walls which
intersect the authored field and are thinner than a cell projected onto
the wall's local thin axis. This respects rotated boxes and the actual
per-axis spacing. It skips transparent, custom-shader and ordinary thick
objects; it is a conservative warning, not a ray-traced measurement.
For responsive editing, it examines up to eight selected valid volumes,
renders up to 128 visible warning boxes and bounds overlay quad growth.
A finer spacing or separate room volumes may help. Imported geometry
and arbitrary shader wall surfaces still need inspection: absence of an
orange marker does not establish absence of a light leak. This guide
does not bake or modify the scene.

```sh
carrot run packages/render_trace --example authored_probe_volume --locked --release -j1
carrot test packages/render_trace "baked lights cannot" --locked --release -j1
```

Pinned Carrot 21d84931de7f/LLVM 23.1.9, Linux x86_64 Vulkan llvmpipe:
the example source ran in a small standalone native test harness, same
64 rays and 4 turns, no geometry, sky-only trace scene. Eight measured
updates after four warm-ups, one GPU fence per update:

| Field | Probes | Retained texture/working GPU bytes | Median blocked update |
| --- | ---: | ---: | ---: |
| Camera-following default | 5760 | 53,968,896 | 131.147 ms |
| Authored 4×2×4 m room, 0.75 m spacing | 196 | 1,831,424 | 6.395 ms |

This reduced retained field bytes by 96.6% and software-renderer update
time by 95.1%. This does not measure illumination convergence or reference
hardware. Real GPU bake saved 903,240 bytes, restored byte-for-byte, and
rejected a moved layout and a changed payload byte. Exact native unit
receipt for header validation 1/1; render_trace strict lint,
all-target source check, Player tests source check and Editor desktop tests
source check passed. The full Studio/native Player executables and
physical device tests were not run here.
