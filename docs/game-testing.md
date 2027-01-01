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

For hot-reload input detection run `carrot test packages/script_host 'hot reload' --locked`.
The watcher reads authored source, manifests and dependency locks on a background
worker. The game loop polls a bounded mailbox; it does not walk packages or read
files. Identical bytes do not start a build just because an editor touched the
file. The CLI walkthrough in `cli/tests/check_script.py` changes the text of a
running system while preserving its exact previous size and modification time
and checks that the new output continues the same frame and component count.
This tests detecting edits, not [the 3 s compiler target](https://github.com/RicardoMilos7/carrot/issues/2167).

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

### Systems that share no data run at the same time

Systems of one phase run on several threads by themselves; nothing has to be
written for it. The game does the same as on one thread: saved games and logs
are identical for every number of threads.

What a system shares comes from its parameters. Two systems that only read a
component or a resource can run together. One that changes it (`&mut`,
`ResMut`, `EventWriter`, `State`) does not run beside another that uses it, and
`Changed<T>` and `Index<T>` count as reading `T`.

Systems run together only when they follow each other in schedule order, the
order of their files and lines. Such a group ends:

- before a system that shares data with one already in it;
- before a system that follows one changing a relation, because a relation that
  breaks is removed and that changes the order in which queries see entities;
- after a system with `Commands`, because what it asks for is done before the
  next system runs, and after one whose events or relations can set off an
  observer;
- between two systems that `after` or `before` puts in order, and between groups
  that are ordered;
- before a system whose condition (`run_if`) looks at what one in the group
  changes. Conditions are asked just before a group starts, so a system whose
  condition changes something other than its own `Local`, or uses `Commands`,
  runs alone.

A system with `Exclusive`, `Screens`, `Graphics`, `Tiles`, `PhysicsQueries` or
`KeptRows` runs alone, as before, and so do observers. A system also runs alone
when its function or a value it is given cannot move to another thread. In a
game with such a component or resource, systems with `Commands` run alone too.

There is a thread for each processor, up to 8. `app.set_workers(n)` changes the
number, from `#[app_setup]` for example; 0 or 1 runs everything on one thread,
as browser and WASI builds always do. Waking the threads costs time, so a group
that would gain less than 60 µs, judged by what its systems took last time, runs
on one thread. `app.set_batch_floor(0.0)` always uses the threads.

Systems that run together have no order between them, so do not rely on the
order of effects outside the game's data, such as `println` or a counter of your
own. Write `after` or `before` where that matters. The profile in World → Cost
shows which threads ran each system and how long the tick waited for them.

```sh
carrot run packages/game --example parallel_systems --locked --release
```

On Windows 11 with a Ryzen 7 5800X3D and 8 threads, four systems that each
work through 100,000 entities took a median 38.5 ms per tick on one thread and
10.3 ms by default, with the same saved game. 32 small systems over 100
entities took 0.35 ms either way.

### Row maps

In an ordinary Studio or CLI game, annotate an owned row function. The game
build discovers it and generates the registration; no handwritten App or glue
file is needed. The first parameter and return are the same component, the
second is a different component, and both must implement `Copy + Send`.

```carrot
priv use sprout_game.{component, parallel_rows, system}

#[component]
struct Growth : Copy, Clone { n: i32 }
#[component]
struct Sun : Copy, Clone { n: i32 }

#[system, parallel_rows]
fn grow(growth: Growth, sun: Sun): Growth {
    Growth { n: growth.n + sun.n }
}
```

This form does not accept a Query, reference, resource, command buffer or a
different return type. For two typed resources see `parallel_resources` below;
use a regular `#[system]` for the other shapes. Pure means the
callback only computes its returned value: the signature isolates Sprout
storage, not arbitrary external effects written in user code.

[The generated greenhouse game](../spikes/game-scale/authored/src/greenhouse.ct)
contains only normal annotated source. Exercise the scanner, native dynamic
library and host inspection together:

```sh
carrot run packages/script_host --example parallel_rows --locked -- spikes/game-scale/authored
```

The check generates the game glue, builds and loads the shared library, ticks
four frames and inspects all three results: Growth 12, Heat 24, Harvest 30.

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
A later map that reads Heat waits for `warm`. Maps follow the rules above for
which systems run together. Browser targets and apps without a usable
worker pool keep the inline path. `Stage.parallel_stats()` reports completed
parallel batches and the worker bitmask, not an estimated speedup. Copying
and publishing rows has a cost, so use the ordinary query API for cheap work.

The [greenhouse example](../spikes/game-scale/src/rows.ct) runs the same
two independent systems and a dependent harvest on native and browser targets:

```sh
carrot run spikes/game-scale --example rows --locked
python3 spikes/game-scale/check_browser.py --chromium /path/to/chrome
```

With a native pool the four frames run four parallel batches; the actual
headless-Chromium Wasm run executes no native batch even when four workers
are requested. Both produce growth 12, heat 24 and harvest 30.

A system that needs longer than a tick hands a **copy** of its data to
`TickWork` and names the tick that reads the answer. The game sees it at that
tick on every machine: a fast one does not see it sooner, and a slow one waits
for it there. Register such a system with `App.system1` and its siblings, so the
closure can own the `TickWork`; the test "a system gets a long calculation on a
copy at the tick it named" in [kernel_tests.ct](../packages/game/src/kernel_tests.ct)
is a whole example. A pending calculation is not part of a save, so start it
again after a load.

The desktop CI runs the job pool, the mailbox and the parallel game systems
under ThreadSanitizer on Linux. To do the same on a Linux PC:

```sh
carrot test packages/jobs --locked --sanitize thread
carrot test packages/game "parallel" --locked --sanitize thread
```

## Whole-game scale gate

```sh
python3 benches/game_stage.py --machine-id your-machine-id --out .sprout/stage.json
# After a change, on the same host and pinned compiler:
python3 benches/game_stage.py --machine-id your-machine-id --baseline .sprout/stage.json --out .sprout/stage-next.json
```

At **1,000, 10,000 and 100,000 entities**, this workload creates objects through
`Commands.spawn`, moves every transform through a game query, receives one
numbered event per entity in two-generation batches, and removes all objects
through deferred commands. Every measured host frame compares real Sprout
state. It verifies all emitted persistent IDs, transform values, event order
and removal order. Iteration and host comparison are timed independently:
a sub-2-ms kernel does not imply a sub-2-ms whole frame.

Timing comes from the optimized standalone binary, not a checking allocator;
a separate native test run counts actual allocation requests around the same
operations. Setup, compilation, println and oracle loops are outside the timed
intervals. The CI job checks zero warm allocations for both idle frames and moving
frames (iteration and diff independently) at all three sizes. It keeps raw timings, and rejects median or p99 regressions above 10%
(of a p99 only when it is also more than 0.02 ms, which one interruption can cost)
against **the same workload on the same runner** when a base is available.
The reference desktop's absolute 2-ms 100K ECS integration budget still has
its own gate. Hosted CPU tests do not measure display latency or GPU time.

`Stage.tick()` returns an independently owned frame; if a renderer consumes
one frame at a time it can reuse the output buffers instead:

```carrot
let mut output = Frame.empty()
stage.tick_into(seconds, controls, &mut output)?
for change in output.moved.iter() {
    // Update the rendered object identified by change.id before the next tick.
}
```

The same `finish_frame_into(&mut output)` works after `advance_systems` for
hosts that perform save/load operations between the two phases. Flat pictures
retain a byte of scratch per entity and only copy changed names/meshes. New
bodies, hierarchy recomposition, arbitrary game allocations and optional
profiler/IO output are not claimed to be allocation-free.

### Measured game Stage costs

[Raw samples, source Git objects and compiler identity](../benches/baselines/game-stage-linux-diagnostic.json)
from a shared Linux x86-64 CPU, pinned Carrot 0.13.1 (LLVM 23.1.9). Three fresh
Release processes per size, nine measured moving frames per process; a separate
native allocator-instrumented process checked nine frames per size. Each cell
below is p50 / p99 in milliseconds. **These numbers are diagnostic**, not a
fixed threshold for unrelated GitHub runners or a device rendering claim.

| Real entities | Idle frame | Iterate all moving rows | Compare and write all moved IDs |
| ---: | ---: | ---: | ---: |
| 1,000 | 0.045 / 0.052 | 0.015 / 0.060 | 0.051 / 0.082 |
| 10,000 | 0.440 / 0.516 | 0.139 / 0.170 | 0.520 / 10.642 |
| 100,000 | 4.528 / 15.025 | 1.363 / 4.814 | 5.038 / 19.553 |

No warm idle, moving iteration or moving comparison sample made a heap
request at any size. At 100K the one-off deferred spawn and remove medians
were 33.376 and 32.017 ms; creating/destructing objects **does** allocate.
Event timings in the receipt are for one bounded burst, not 100K events
delivered in one frame. CI reruns a matching base on the same host rather
than comparing different machine types against this diagnostic sample.

### Ordinary resource systems on native workers

When two ordinary resource systems have substantial independent calculations,
opt them in with their usual resource parameter signature:

```carrot
priv use sprout_game.{Res, ResMut, resource, system, parallel_resources}

#[resource]
struct Stock : Clone { rows: List<i32> }
#[resource]
struct Market : Clone { price: i32 }

#[system, parallel_resources]
fn value_inventory(stock: ResMut<Stock>, market: Res<Market>) {
    let mut stock = stock
    for value in stock.write().rows.iter_mut() {
        *value += market.value.price
    }
}
```

The two named resource types must be distinct, Clone + Send, and have
value-semantic clones (not hidden shared mutable state). The scheduler still
checks the declared access metadata. Independent systems in the same phase
enter persistent workers with owned snapshots, never a shared Stage, Cell
or World. Changed flags describe the original call window; a worker only
publishes a mutable resource if its normal `write()` accessor was used.
Publish order is independent of completion order. The rules above say which
systems run together, and browser builds run them all on one thread. The same
handler directly accesses the live world on a serial fallback.

This lane copies inputs once per parallel dispatch, so reserve it for systems
whose calculation outweighs their snapshot cost; it is not an allocation-free
replacement for an ordinary lightweight serial resource handler.

```sh
carrot run packages/game --example ordinary_resources --locked --release -j1
```

This example alternates 31 same-process samples of two expensive ordinary
list-resource systems with 0 and 2 workers, verifies exact saved-world
parity and reports the worker mask, actual wait duration, median and p99.
It is an engine Stage measurement, not a physical reference-PC gate.

Native acceptance receipt, Linux x86-64, Carrot dev `46770beb526b` /
LLVM 23.1.9:

```sh
CARROT_NO_VERDICT_CACHE=1 carrot test packages/game --offline -j1 --filter "ordinary resource systems"
```

All three focused tests passed: 24 byte-identical complete Stage snapshots
over list-valued resource systems with 0 and 2 workers (including saved
change-reader cutoffs), an actual two-worker rendezvous and a serial dependent
read, and refusal of a conflicting mutable/shared resource before starting the
stage. The same game package source-checks for `wasm32-browser`; the new
annotation's pure interpreter test was skipped because the interpreter does
not execute a mutable iterator. Native generated-glue, runtime browser and
thread-sanitizer receipts for this expanded resource path remain pending.
