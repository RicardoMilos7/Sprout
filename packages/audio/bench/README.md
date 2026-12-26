# Active voice mixer CPU costs

Native Linux x64; pinned Carrot `857d02a`, LLVM 23.1.8; shared EPYC VM, one
logical CPU (3). Each timed batch renders eight 256-frame stereo blocks at
48 kHz into a prepared `RtBuffer` (2,048 frames). The mixer always reserves
128 slots. Each active voice loops the same four-frame nonmusical numeric PCM
fixture, routed round-robin to the four buses. Warmup includes draining the
32-command per-block budget. Every observed block is checked against an
independent per-channel arithmetic oracle; three exact end checksums agree.
8 warmups, 41 measured batches and 8 alternating Before/After process pairs.

| Live voices | Before p50 / p99 | After p50 / p99 |
|---|---:|---:|
| 0 / 128 | 0.333 / 1.627 ms | **0.027 / 0.096 ms** |
| 4 / 128 | 0.411 / 1.417 ms | **0.087 / 0.283 ms** |
| 128 / 128 | 2.093 / 6.191 ms | 2.018 / 6.935 ms |

Every paired median improved for idle/sparse occupancy. With all 128 voices
active the paired median ratio was 1.001 (4/8 faster), and the pooled tail got
worse. We claim **no full-occupancy speedup**. The optimization removes dormant
slot scanning per output sample, but preserves ascending slot accumulation,
stream underruns, voice finishes and stateful filter tails. Valid buffers are
fully overwritten without an initial redundant clear; invalid/closed buffers
still clear to silence. No callback allocations introduced. The synthetic
PCM tests do not establish physical speaker/device behavior or real-time
scheduling on other target hardware.

[Raw timing data](linux-active-mixer.json). To reproduce:

```sh
out=$PWD/target/audio-bench
mkdir -p "$out"
git worktree add --detach "$out/base" 24f99bea8497b7ff504eb77d15c065ec4e65acf6
mkdir -p "$out/base/packages/audio/bench/active_mixer/src"
cp packages/audio/bench/active_mixer/carrot.{toml,lock} "$out/base/packages/audio/bench/active_mixer/"
cp packages/audio/bench/active_mixer/src/main.ct "$out/base/packages/audio/bench/active_mixer/src/"
carrot build "$out/base/packages/audio/bench/active_mixer" --locked --release -o "$out/before"
carrot build packages/audio/bench/active_mixer --locked --release -o "$out/after"
python3 packages/audio/bench/compare_mixer.py --fixture mixer --before "$out/before" --after "$out/after" \
  --before-rev "$(git -C "$out/base" rev-parse HEAD)" --after-rev "$(git rev-parse HEAD)" --out "$out/result.json"
carrot test packages/audio/bench/active_mixer --locked --release --metrics
```
