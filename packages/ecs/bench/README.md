# Dense motion budget

The reference for this workload is `sprout-ecs-linux-01`: AMD EPYC 9V74
x86-64 VM, nine logical CPUs available, Debian 13/Linux 6.18.64, 10,206,448
KiB visible, debug-built Carrot driver pinned in toolchain/carrot.json,
LLVM 23.1.8, release workload. This is a shared headless CPU test, not a GPU
measurement or a Windows/macOS result. Choose a different identity for any
other machine.

100,000 distinct entities own independent 3 × f32 position and velocity
columns. The test accumulates velocity into position (three additions);
it does **not** time migration, creation, or destruction. A prepared plain
function runs once per matching entity. A separate pair of ordinary typed
Carrot lists runs the identical math as a baseline. Each pair alternates
which path runs first. 24 pairs warm up, then record 201 independent **frame
intervals** per implementation with a monotonic clock. Verify every output
row and a checksum after the last interval. Nearest-rank percentiles. The
plain-loop timing is a control for costs and machine noise, not another
engine. Report both the median and p99; the gate in ENGINE.md is 2 ms.

A distinct allocation-instrumented release test checks 32 frames (3.2 million
entity updates) after constructing a 100,000-entity world and binding a plain
function once. It checks that setup registered positive allocations and that
the counter does not increase across any of the 32 frames. Structural edits
and binding a fresh system every frame are not allocation-free.

From the repo root, with the pinned compiler on PATH:

```sh
python3 packages/ecs/bench/measure.py --machine-id MY-RUNNER --out result.json
carrot test packages/ecs --test queries "steady-state" --release --metrics
```

Compare subsequent equivalent measurements on the **same machine** with
`--baseline result.json`. Both timing medians and p99 from the ECS path must
remain within 10%; absolute p99 must stay below 2 ms. Raw frame samples,
verified checksum, toolchain pin, CPU and operating system accompany each
receipt. Do not compare this VM's noise against a hosted CI runner.

## Recorded result

On the [reference PC](../../../docs/reference-hardware.md) (Ryzen 7 5800X3D, Windows 11, Carrot
0.13.2, December 28, 2026): **0.169 ms median, 0.283 ms p99**, 0.292 ms worst; plain loop 0.117 ms
median, 0.181 ms p99. [All 201 pairs](windows-reference.json). The rest of this section is an
older Linux server.

[All 201 sample pairs](linux-reference.json): prepared ECS **0.469 ms median,
0.706 ms p99**, 1.388 ms worst; plain typed loop **0.231 ms median, 0.287 ms
p99**. No steady-state heap allocations in the independent 32-frame test.
Linux native execution only; Apple Silicon macOS and x64 Windows targets were
type-checked, not timed or executed here.

## Dense migration and selective joins (Carrot `857d02a`)

The legacy-filter replay checks SHA-256 for both source inputs and the rebuilt
intermediate, so the documented comparison does not rely on an unpublished
branch or a deprecated release asset.

These are different workloads from `move_100k`. Linux x86-64 native release,
AMD EPYC 9V74, LLVM 23.1.8, kernel 6.18.64, one CPU (8) on a shared VM.
Cross-target type checking is **not** native performance evidence. Times below
are **per entire frame**, not per entity, and are not guarantees on other hosts.

### Dense structural changes

1,024 entities carry a distinct payload and occupy 1 or 64 starting signatures.
An interval adds then removes an ordinary dense component for every entity
(2,048 structural edits). Setup/first-touch are excluded. There are 8 warmups,
61 measured intervals and six alternating Before/After process pairs. Both
release binaries compiled the same source, and verified every entity's payload
and all six marker memberships, including after repeated swapped-row removals.

| Starting signatures | Before p50 / p99 | Cached transitions p50 / p99 |
|---|---:|---:|
| 64 | 0.863 / 6.603 ms | **0.188 / 0.618 ms** |
| 1 | 0.110 / 0.695 ms | **0.113 / 2.096 ms** |

For 64 signatures, all six per-process median comparisons improved. For one
signature the pooled median is essentially flat and the tail **worsened**:
no blanket migration speedup is claimed. The change caches one edge per
traversed direction per source signature, **not** a bitset per entity or an
all-table matrix. Cold construction and first traversals still allocate.
An independent native allocation test verified **zero additional allocations**
across 32 warmed mixed dense migration + sparse query frames. See the
[raw churn receipt](linux-structural-churn.json) for paired medians and outliers.

### Sparse selections

100,000 distinct dense position/velocity rows, with 100, 10,000 or 100,000
sparse tags. Each pair calls the same bound system once in table order and
once in packed selector order, alternating which goes first. We warm up 12
pairs and measure 101 pairs per process; all positions are compared with the
independent final-value oracle. Four process pairs also compare the ordered
filter implementation before/after hoisting invariant membership checks.

| Tagged rows | Ordered before p50 / p99 | Ordered now p50 / p99 | Packed `run_from<T>` now p50 / p99 |
|---|---:|---:|---:|
| 100 (0.1%) | 0.930 / 1.176 ms | 0.855 / 0.953 ms | **0.0027 / 0.0128 ms** |
| 10,000 (10%) | 0.970 / 1.199 ms | 0.906 / 1.090 ms | **0.219 / 0.294 ms** |
| 100,000 (100%) | 1.404 / 2.317 ms | **0.339 / 0.512 ms** | 2.012 / 2.402 ms |

Use `run_from<T>` when `T` is sparse and selective **and** callback order can
be its packed order. Prefer ordinary `run_filtered<T>(world, Filter.With)`
for dense coverage, cheap contiguous scans, and table-order change delivery.
The ordinary path did not silently change callback order. The three densities
illustrate a tradeoff, not a universal crossover threshold. See the
[raw selection receipt](linux-sparse-selection.json) for every sample.

### Reproduce

From the candidate checkout with the pinned compiler on `PATH`:

```sh
repo=$PWD
out=$repo/target/profile-ecs
mkdir -p "$out"
git worktree add --detach "$out/base" 5832171588620e8fa34c80e89eb4c68d9a096923
cp packages/ecs/examples/structural_churn.ct "$out/base/packages/ecs/examples/"
carrot build "$out/base/packages/ecs" --locked --release --example structural_churn -o "$out/churn-before"
carrot build packages/ecs --locked --release --example structural_churn -o "$out/churn-after"
python3 packages/ecs/bench/compare_churn.py --before "$out/churn-before" --after "$out/churn-after" \
  --before-rev "$(git -C "$out/base" rev-parse HEAD)" --after-rev "$(git rev-parse HEAD)" --out "$out/churn.json"

# Main may combine the sparse API and planner into one published commit.
# Retain its sparse API, but restore the exact measured pre-planner filter.
first=$(git log --reverse --format=%H -S 'fn run_from<T>' -- packages/ecs/src/world.ct | head -1)
git worktree add --detach "$out/first-sparse" "$first"
python3 packages/ecs/bench/replay_ordered_baseline.py "$first" > "$out/pre-planner.ct"
cp "$out/pre-planner.ct" "$out/first-sparse/packages/ecs/src/world.ct"
carrot build "$out/first-sparse/packages/ecs" --locked --release --example sparse_selection -o "$out/selected-before"
carrot build packages/ecs --locked --release --example sparse_selection -o "$out/selected-after"
python3 packages/ecs/bench/compare_selection.py --before "$out/selected-before" --after "$out/selected-after" \
  --before-rev "$first" --after-rev "$(git rev-parse HEAD)" --out "$out/selection.json"
carrot test packages/ecs --locked --release --metrics
```

Both Python comparators accept `--cpu N` on Linux. Use a CPU allowed to the
current process; record the local fixture, compiler, host, tails and medians
rather than comparing to the published VM numbers as a CI timing gate.

### Dense motion: borrow the columns once

The existing `move_100k` scene now borrows a matched archetype's two typed
columns once, rather than looking them up for each of its 100,000 rows. The
caller still cannot resize columns or access the world during a callback. This
uses the same function, input, row order, per-row borrow checks and 72,298,560
checksum as before. No new unsafe code. Rerunning that fixture as paired
release processes (same compiler/host as above) gave:

| Fixed CPU and process pairs | ECS p50, before → after | ECS p99, before → after | Plain loop p50, before → after |
|---|---:|---:|---:|
| [8, six pairs](linux-dense-motion-cpu8.json) | 0.383 → 0.312 ms | 0.662 → **2.450 ms** | 0.178 → 0.178 ms |
| [3, eight pairs](linux-dense-motion-cpu3.json) | 0.372 → 0.310 ms | 1.209 → **1.103 ms** | 0.177 → 0.180 ms |

Every paired process median improved (14/14). The first run **missed** the
2 ms p99 goal; the plain loop's tail also jumped from 0.332 to 1.216 ms. The
second passed. These shared-host results support a median improvement, not a
universal tail-latency guarantee or a clean reference-host performance gate.
The 32-frame heap allocation regression and every entity's result still pass.

To compare, build `--release --example move_100k` at the revision just before
the hoist and the current revision, then run:

```sh
python3 packages/ecs/bench/compare_motion.py \
  --before path/to/before/move_100k --before-rev FULL_BEFORE_COMMIT \
  --after path/to/after/move_100k --after-rev FULL_AFTER_COMMIT \
  --pairs 6 --out motion.json
```
