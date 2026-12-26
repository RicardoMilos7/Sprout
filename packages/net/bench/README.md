# Offline snapshot delta codec

Native Linux x64; pinned Carrot `857d02a`, LLVM 23.1.8; shared EPYC VM, one
logical CPU (3). Each batch performs 32 encode/apply round trips on snapshots
of 32 or 1,024 entities. The baseline arrives in reverse ID order, the current
snapshot is ordered, every fifth entity is replaced and every third surviving
entity is changed. Each round trip checks exact complete decoded state and a
frozen byte digest. Setup excluded. 8 warmups, 41 samples and 6 alternating
baseline/candidate process pairs.

| Entities | Identical wire size | Before p50 / p99 | After p50 / p99 | Native allocation requests per round trip |
|---|---:|---:|---:|---:|
| 32 | 97 B | 0.278 / 1.973 ms | **0.206 / 0.519 ms** | 17 → 16 |
| 1,024 | 3,517 B | 39.746 / 53.693 ms | **7.716 / 23.217 ms** | 38 → 37 |

Every paired process median improved. The measured workload includes both
codec paths and the oracle, not authentication, transport, fragmentation or
real network scheduling. The 3,517-byte object is a raw snapshot delta, **not**
an assertion that the larger object fits Sprout's 1,200-byte packet limit.
Wire checksums (`5368579855233568721`, `10101978186276424398`) are unchanged.
Allocation requests counted separately around a single encode/apply pair using
native `__alloc_count()`; no measured RSS/byte-saving claim.

[Raw timing data](linux-snapshot-delta.json). Reproduce with the pinned compiler:

```sh
out=$PWD/target/net-bench
mkdir -p "$out"
git worktree add --detach "$out/base" f55d659b32cae09453a970acdbbd795d1b23d11c
mkdir -p "$out/base/packages/net/bench/snapshot_delta/src"
cp packages/net/bench/snapshot_delta/carrot.{toml,lock} "$out/base/packages/net/bench/snapshot_delta/"
cp packages/net/bench/snapshot_delta/src/main.ct "$out/base/packages/net/bench/snapshot_delta/src/"
carrot build "$out/base/packages/net/bench/snapshot_delta" --locked --release -o "$out/before"
carrot build packages/net/bench/snapshot_delta --locked --release -o "$out/after"
python3 packages/net/bench/compare_delta.py --before "$out/before" --after "$out/after" \
  --before-rev "$(git -C "$out/base" rev-parse HEAD)" --after-rev "$(git rev-parse HEAD)" --out "$out/result.json"
carrot test "$out/base/packages/net/bench/snapshot_delta" --locked --release --metrics -v
carrot test packages/net/bench/snapshot_delta --locked --release --metrics -v
```
