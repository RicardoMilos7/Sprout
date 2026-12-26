# Acoustic priority-tier blending

Native Linux x64; pinned Carrot `857d02a`, LLVM 23.1.8; shared EPYC VM, one
logical CPU (3). Each batch performs 256 listener coefficient queries across
one or 128 overlapping zones, using six presets and varying priority, listener
position and distance weight. This does **not** render sound. Each result is
finite and contributes all five reverb/filter coefficients to an exact
fixed-point ordered checksum; both binaries match the pre-change checksums.
8 warmups, 41 sampled batches and 8 alternating Before/After process pairs.

| Zones | Before p50 / p99 | After p50 / p99 |
|---|---:|---:|
| 1 | 0.055 / 1.035 ms | **0.026 / 0.124 ms** |
| 128 | 6.630 / 23.479 ms | **1.944 / 23.582 ms** |

Every paired process median improved. The 128-zone pooled p99 was effectively
unchanged (slightly worse); shared-host stalls remain visible. The optimization
accumulates tiers in authoring order, folds active tiers in ascending priority,
and never allocates a diagnostic name from `sample_reverb`. The zero-allocation
coefficient-only regression compares all five returned fields with a full
evaluation and passes. Diagnostic `evaluate` still returns an owned zone name.
No physical audio, GPU or real-time mixer latency claim follows from this
separate CPU geometry result.

[Raw timing data](linux-reverb-tiers.json). The paired harness is shared with
[audio's benchmark](../../audio/bench/README.md): create the same detached
baseline worktree, copy the `packages/acoustics/bench/reverb_tiers` fixture
(manifest, lock and `src/main.ct`) into it, and build each with its pinned
compiler using `--locked --release`. Then compare with:

```sh
python3 packages/audio/bench/compare_mixer.py --fixture reverb \
  --before path/to/before --before-rev FULL_BEFORE_COMMIT \
  --after path/to/after --after-rev FULL_AFTER_COMMIT --out result.json
carrot test packages/acoustics/bench/reverb_tiers --locked --release --metrics -v
```
