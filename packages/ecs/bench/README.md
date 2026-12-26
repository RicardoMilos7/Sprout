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

[All 201 sample pairs](linux-reference.json): prepared ECS **0.469 ms median,
0.706 ms p99**, 1.388 ms worst; plain typed loop **0.231 ms median, 0.287 ms
p99**. No steady-state heap allocations in the independent 32-frame test.
Linux native execution only; Apple Silicon macOS and x64 Windows targets were
type-checked, not timed or executed here.
