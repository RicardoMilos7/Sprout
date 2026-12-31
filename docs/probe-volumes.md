# Authored probe volumes (#182)

In Studio's **3D → ProbeVolume3D** node picker, position a volume in the room
and scale its transform to the room's dimensions. The guide shows its
world-aligned box and lattice lines; rotation deliberately does not rotate
the world-space light lattice. Edit spacing, ray count, update turns,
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
