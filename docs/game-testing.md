# Game ECS regression gates

These are tests of the game-facing ECS and source scanner, not just of the
lower-level storage crate. Run from the repository root with the compiler
pinned by `toolchain/carrot.json`.

```sh
carrot test packages/game 'seeded game ECS' --locked
carrot test packages/game 'access claims reject' --locked
carrot test packages/script_host 'scanner tolerates' --locked
carrot test packages/game --locked --sanitize=address,undefined
python cli/tests/check_script.py --soak-only --cycles 10000 --release
```

The list-model differential drives 2,048 actual Stage ticks across four fixed
seeds, with spawns, despawns, membership changes, optional and mutable query
lanes, include/exclude filters, events, and 32 independent snapshot reloads.
Every live entity/component value and the observer's totals are checked by an
independent plain list. Access checks exercise both parameter orders, including
optional resources, overlapping/disjoint filters, repeated tuple lanes,
read/write events, private locals, global poses, and deferred commands.
Existing exclusive-world tests separately verify that it cannot be combined
with other parameters.

The scanner gate tests every UTF-8 prefix of six source examples and 1,536
seeded edit/mutation cases, including malformed brackets, Unicode comments and
literals. A real failure in the original scanner's bracket counter was
reproduced before fixing it; results must be deterministic and reported source
positions stay within the edited buffer. This is bounded fuzz coverage, not
proof all possible input is accepted.

The nightly workflow runs optimized game/scanner tests, AddressSanitizer and
UndefinedBehaviorSanitizer on a native Linux runner, and independently builds
two pinned native game libraries before swapping them 10,000 times, preserving
the frame number. The first 1,000 swaps warm memory; external measurements at
each tenth retain a fixed 1 MiB drift budget independent of run length. An
unexpected report, hang, failed exit or excess drift fails the job. Windows and
Apple Silicon still run the existing Desktop and M0 gates. Nightly hosted
results remain to be observed.

Local Linux: differential tests passed in Debug and Release, and the original
scanner crash was fixed and regression passed. Address/undefined sanitizer
execution also passed with LeakSanitizer disabled for the isolated local
sandbox, which denies its ptrace operations. That is not a leak-test pass;
the hosted sanitizer job uses the default sanitizer settings.

A native Debug 1,000-swap run (Carrot `9a1bbdf13357`, Linux x64) recorded
private KiB per tenth `[6424, 6452, 6472, 6476, 6488, 6496, 6464, 6556, 6568, 6576]`
(+152 KiB, within the fixed 1 MiB budget). The local optimized runner build
was killed by the shared host; no optimized soak result is claimed.

A second native Debug run with **10,000 actual library swaps** recorded
private KiB `[6628, 6704, 6768, 6844, 6936, 7000, 7064, 7084, 7212, 7348]`.
The post-warmup drift was +720 KiB and the fixed budget passed; the series
still trends upward, so this is not a proof of flat memory or absence of a
leak. Repeat the optimized/nightly test and investigate the remaining drift
before declaring that acceptance criterion met.

The Linux gate now verifies the real process's `/proc/PID/maps` at every
sample: the retired library must be unmapped and exactly the expected image
must remain. A repeat 1,000-swap run passed all 10 mapping checks and drifted
+148 KiB (6,352 to 6,500 private KiB). This rules out accumulated *library
image mappings* in that test, not all forms of retained heap memory.

## Parallel game systems

Register a **pure row map** to let Sprout run independent, CPU-heavy component
updates together. The world stays on the Stage thread. Each worker receives
owned copies of the input rows; the Stage commits results in schedule order
before dependent systems run. Both component types must be `Copy + Send`.
Return the updated first component. Do not rely on side effects in the callback:
neither thread identity nor the order of two independent callbacks is stable.

```carrot
app.set_workers(4)? // set to 0 or 1 to run the same code inline
app.parallel_rows<Heat, Sun>(SystemNote.new("warm"), |h, sun| Heat { n: h.n + sun.n })
app.parallel_rows<Growth, Sun>(SystemNote.new("grow"), |g, sun| Growth { n: g.n + sun.n })
```

These two maps can overlap: both read Sun, but each writes a different type.
A later map that reads Heat waits for `warm`. Explicit dependencies, groups,
state gates, conditions, ordinary callbacks with arbitrary game parameters,
and observer delivery stay serial. Browser targets and apps without a usable
worker pool keep the inline path. `Stage.parallel_stats()` reports completed
parallel batches and the worker bitmask, not an estimated speedup. Copying
and publishing rows has a cost, so use the ordinary query API for cheap work.
