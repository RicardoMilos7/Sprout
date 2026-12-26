# Local pathfinding benchmark

Native Linux x64; same pinned Carrot (`857d02a`, LLVM 23.1.8), shared EPYC VM,
one logical CPU (3). A 64×64 walkable grid with disconnected 2×2 obstacle
islands merges into 274 polygons. Each frame issues 256 local paths detouring
around islands, with 0.2 clearance, smoothing and a 64-expansion budget. All
starts, ends and path segments must validate, with complete ordered waypoint
coordinates hashed at 1/65536 world-unit precision. Both binaries matched the
same independently observed pre-change digest `3784780866599298262` on every
batch. Setup excluded from timing. 8 warmups, 61 measured intervals and 8
alternating Before/After process pairs.

| Metric | Old default | Compact default |
|---|---:|---:|
| Batch p50 | 2.168 ms | **1.692 ms** |
| Batch p99 | 5.057 ms | **4.313 ms** |
| Native allocations per 256-query batch, setup excluded | 3,858 | **2,834** |

All 8 paired process medians improved. Allocation requests measured separately
through Carrot's native `__alloc_count()`: 1,024 fewer requests (four per query
on this fixture). Generic metrics reported null byte counters, so **no**
measured peak-memory or byte-saving percentage is claimed. These results are
for this particular workload, on this host. Long corridors, smoothing costs,
mesh construction, and other hardware have not been compared by this receipt.
The reusable workspace further removes repeated scratch creation; tests verify
fewer requests than the fresh default, but this benchmark reports default vs
default, not a pre-warmed-workspace timing claim.

[Raw timing data](linux-local-routes.json). Reproduce with the pinned compiler:

```sh
out=$PWD/target/nav-bench
mkdir -p "$out"
git worktree add --detach "$out/base" fd40b152a97ac4c745585178edb8eedf55678522
mkdir -p "$out/base/packages/nav/bench/local_routes/src"
cp packages/nav/bench/local_routes/carrot.{toml,lock} "$out/base/packages/nav/bench/local_routes/"
cp packages/nav/bench/local_routes/src/main.ct "$out/base/packages/nav/bench/local_routes/src/"
carrot build "$out/base/packages/nav/bench/local_routes" --locked --release -o "$out/before"
carrot build packages/nav/bench/local_routes --locked --release -o "$out/after"
python3 packages/nav/bench/compare_routes.py --before "$out/before" --after "$out/after" \
  --before-rev "$(git -C "$out/base" rev-parse HEAD)" --after-rev "$(git rev-parse HEAD)" --out "$out/result.json"
carrot test "$out/base/packages/nav/bench/local_routes" --locked --release --metrics -v
carrot test packages/nav/bench/local_routes --locked --release --metrics -v
```
