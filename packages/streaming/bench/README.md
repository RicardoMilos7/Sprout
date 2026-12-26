# World-sector bookkeeping and deterministic handoff

Native Linux x64; same pinned Carrot (`857d02a`, LLVM 23.1.8), shared EPYC VM,
one logical CPU (3). The fixture uses 50 m cells around sector `(1_000_000, 0,
-1_000_000)` and 512 persistent entities. Each batch executes 32 ticks. The
settled case holds a radius-6 cube (2,197 resident cells); the moving case uses
a radius-3 load cube, 90 m/s lookahead, and repeatable sector crossings and
teleports. Load/unload budget remains enabled. All 1,568 ticks contribute to
an ordered handoff digest, and attachment invariants are checked each batch.
The moving run emits exactly **143,529 events**, of which 8,568 attach and 8,536
detach, ending with 539 tracked cells. Both binaries produce the identical
ordered event sequence receipt. Neither run reads files, generates GPU
resources, or renders a frame: this isolates residency bookkeeping.

8 warmup batches, 41 samples and 6 alternating Before/After process pairs.

| Work (32 ticks/batch) | Before p50 / p99 | After p50 / p99 |
|---|---:|---:|
| Settled 2,197-cell region | 7.092 / 17.794 ms | **1.652 / 1.793 µs** |
| Moving viewer, prefetch and handoff | 2.847 / 7.894 ms | **1.443 / 2.556 ms** |

All six paired process medians improved in both fixtures. The settled result
measures the very narrow unchanged-region no-work path, not game frame time;
actual asset loading, eviction, physics and rendering are excluded. A distinct
native allocation probe over the same settled region's 32 ticks recorded
141,408 → **0** heap requests (setup excluded), and unit tests enforce zero
settled allocation. Moving frames can still allocate candidates/events.
Exact event order is preserved; no weakened load/unload budget.

[Raw timing data](linux-world-traverse.json). Reproduce with the pinned compiler:

```sh
out=$PWD/target/world-stream-bench
mkdir -p "$out"
git worktree add --detach "$out/base" 841b5884e65735656c8c96dbd4b5cbd5b35f3e1f
mkdir -p "$out/base/packages/streaming/bench/world_traverse/src"
cp packages/streaming/bench/world_traverse/carrot.{toml,lock} "$out/base/packages/streaming/bench/world_traverse/"
cp packages/streaming/bench/world_traverse/src/main.ct "$out/base/packages/streaming/bench/world_traverse/src/"
carrot build "$out/base/packages/streaming/bench/world_traverse" --locked --release -o "$out/before"
carrot build packages/streaming/bench/world_traverse --locked --release -o "$out/after"
python3 packages/streaming/bench/compare_world.py --before "$out/before" --after "$out/after" \
  --before-rev "$(git -C "$out/base" rev-parse HEAD)" --after-rev "$(git rev-parse HEAD)" --out "$out/result.json"
carrot test "$out/base/packages/streaming/bench/world_traverse" --locked --release --metrics -v
carrot test packages/streaming/bench/world_traverse --locked --release --metrics -v
```
