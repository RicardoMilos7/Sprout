# Resident-catalog and pending-read frame costs

Native Linux x64, pinned Carrot `857d02a`, LLVM 23.1.8; shared EPYC VM, one
logical CPU (3). The benchmark loads 512 assets with independent four-entry
chains. It times batches of 32 ticks **after** loading, first with no outstanding
work and then with one outstanding read returning `Pending`. All frame reports,
resident resolutions and source poll counts are checked. After eight warmups,
61 measured batches per process and eight alternating baseline/candidate
process pairs run, with identical locked fixture code in both binaries.

| Work (32 ticks/batch) | Before p50 / p99 | After p50 / p99 | Measured native allocations before → after |
|---|---:|---:|---:|
| 512 resident assets, no pending work | 1.638 / 3.754 ms | **0.220 / 0.341 µs** | 40,576 → **0** |
| 512 resident assets, one pending read | 1.654 / 3.113 ms | **1.512 / 1.702 µs** | 40,736 → **0** |

All eight paired process medians improved. These extremely short candidate
intervals reflect bookkeeping-only work: the source is an in-process stub,
there is no real I/O, SHA validation, decode, upload or rendering during the
timed window. Actual streamer performance depends on pending depth, bytes,
provider and device; **do not** multiply the full game frame rate by these
ratios. The result shows removal of the repeated resident-catalog scans and
scratch allocation churn. Test metrics use native `__alloc_count()` on a
separate batch, not a byte/RSS measurement. Zero heap requests is enforced
for warmed idle and singleton-pending ticks; a new request, graph update or
larger active set can still allocate.

[Raw timing data](linux-resident-queue.json). Reproduce with the pinned compiler:

```sh
out=$PWD/target/stream-bench
mkdir -p "$out"
git worktree add --detach "$out/base" 57373ab0b6461d1f052952ce4fdbe0fe5b069eb7
mkdir -p "$out/base/packages/asset_stream/bench/resident_queue/src"
cp packages/asset_stream/bench/resident_queue/carrot.{toml,lock} "$out/base/packages/asset_stream/bench/resident_queue/"
cp packages/asset_stream/bench/resident_queue/src/main.ct "$out/base/packages/asset_stream/bench/resident_queue/src/"
carrot build "$out/base/packages/asset_stream/bench/resident_queue" --locked --release -o "$out/before"
carrot build packages/asset_stream/bench/resident_queue --locked --release -o "$out/after"
python3 packages/asset_stream/bench/compare_resident.py --before "$out/before" --after "$out/after" \
  --before-rev "$(git -C "$out/base" rev-parse HEAD)" --after-rev "$(git rev-parse HEAD)" --out "$out/result.json"
carrot test "$out/base/packages/asset_stream/bench/resident_queue" --locked --release --metrics -v
carrot test packages/asset_stream/bench/resident_queue --locked --release --metrics -v
```
