# Singleton edit command cost

This measures the **command layer**, not input-to-screen latency. A one-object
translation was unnecessarily entering the private whole-scene candidate path,
then storing a one-element group which cloned the same scene again for undo
and redo. The existing public `Session.execute` already validates an individual
edit before mutating durable records and stores one inverse command. Forward
exactly one batch command through that path; multi-command groups retain all
previous private-candidate transactional semantics.

## Controlled result

Native Linux x86-64, AMD EPYC 9V74 shared VM, CPU affinity 8, Carrot 0.12.1
`857d02a0e024` LLVM 23.1.8, release workload. Same deterministic source,
10,000 canonical authored entities with one root and 9,999 children. Two
separate real binaries built from the two command sources. Four fresh runs in
A/B/B/A order; 24 warmups then 201 paired samples per run. Each pair alternates
which independent session runs first. Both build the exact same singleton
`SetPosition` request/list and undo a validated edit. The existing immediate
single-command `execute` is an independent semantic control, not a substitute
for measuring the changed public `execute_batch` implementation. Every edited
transform, inverse journal count and restored transform is checked; before,
after, redo and undo all compare the exact full serialized scene snapshot
between paths. No snapshot serialization is timed.

| Actual public singleton batch | Old p50 | New p50 | Old p99 | New p99 |
|---|---:|---:|---:|---:|
| Apply (pair 1) | 150.036 µs | 0.220 µs | 393.863 µs | 0.320 µs |
| Undo (pair 1) | 152.269 µs | 0.210 µs | 441.455 µs | 0.280 µs |
| Apply (pair 2) | 143.476 µs | 0.230 µs | 1994.624 µs | 0.250 µs |
| Undo (pair 2) | 146.060 µs | 0.210 µs | 1687.642 µs | 0.231 µs |

The singleton command median improved over **620×** in both paired runs,
since copying the complete 10,000-entity snapshot is no longer necessary.
The direct-control same-request median remained around 0.20–0.31 µs. Tail
latencies on this shared host are especially variable; the absolute claim is
limited to the measured command mechanism. Radish layout, GPU work, physical
presentation, multi-command batches and steady-state engine allocations are
not included. Actual editor interaction profiling is separately documented in
[`editor/desktop/bench`](../../../editor/desktop/bench/README.md).

All 804 measured pairs (four timings/pair), compiler receipt, source and binary
hashes: [linux-singleton-batch.json](linux-singleton-batch.json). The original
native measurements used a local example build with pinned offline sources;
its source is now stored here rather than making a synthetic Carrot workspace
example target. This keeps the ordinary locked workspace gates unchanged.

## Reproduction

Use two clean checkouts with the same compiler pin: the baseline immediately
before the singleton change and the candidate containing the change. The
script creates independent temporary Carrot **projects**, explicitly resolves
and pins their local path dependencies offline, builds them with `--locked`
and release optimization, runs A/B/B/A on the chosen CPU, validates every
receipt, and records the actual source tree and binary hashes. It does not
write an examples directory, dependency lock, or generated file to either
checkout.

```sh
python3 packages/commands/bench/measure.py --before-root /path/to/old-checkout \
  --compiler "$CARROT" --machine-id YOUR-UNIQUE-MACHINE --cpu 8 \
  --out .sprout/command-singleton.json
```

Omit `--cpu` unless the operating system supports affinity; use identical
conditions and report your own measured results. `carrot test packages/commands
--locked` and the same release suite cover both singleton and grouped rollback,
including unsuccessful singleton commands preserving existing redo history.
The actual native Linux runs passed 20/20 in both profiles; check, canonical
formatting and lint also passed. No Windows/macOS execution claim.
