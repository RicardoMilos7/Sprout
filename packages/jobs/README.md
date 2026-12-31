# Sprout Jobs (M1)

Carrot-only bounded, typed, reusable batch jobs. Native workers are persistent
OS threads; queues are logical strided deques over preallocated job slots,
not a new heap allocation per job. One short lock guards claims and completion,
and a condition variable sleeps workers between batches. Jobs execute outside
that lock; a fixed stack packet claims/completes up to eight jobs at once.
Owner claims use the newest end; workers that empty that lane steal
the oldest unclaimed job from another lane. This first implementation is not
a lock-free deque scheduler or an automatic ECS dependency graph.

```carrot
use sprout_jobs.{Batch, JobPool}

fn main() {
    let mut pool = JobPool<i32, i32>.new(4, |n| n * n).unwrap()
    let mut batch = Batch<i32, i32>.new(128)
    for frame in 0..10 {
        batch.reset()
        for n in 0..128 {
            batch.submit(n).unwrap()
        }
        batch = pool.run(batch)
        println("frame {frame}: {batch.take_result(3).unwrap()}")
    }
}
```

- **Bounded admission:** submit fails by returning the owned input if full
  or already dispatched. No implicit growth. Result slots preserve submission
  order, may be consumed once, and are frame-local indices.
- **Ownership:** a native handler must own all captures and be Send + Sync.
  It cannot hold a borrowed frame resource or a reference to the pool. Jobs
  and results are moved into/out of a batch. There are no raw pointers or
  unsafe blocks in this package.
- **Cancellation:** call reset before dispatch to discard staged inputs.
  After dispatch the owner blocks until all admitted jobs have completed.
  Running jobs cannot be asynchronously killed; opt into cooperative
  cancellation via your own shared atomic token in the operation.
- **Errors & panic:** make the result a Result<T,E> for recoverable job
  failures. A Carrot panic on a worker is process-fatal; there is no
  unwinding/catch-panic contract. Do not assume a returned frame after panic.
- **Shutdown:** releasing the pool signals workers, joins all threads, then
  releases scheduler state. Do not run indefinitely blocking jobs on this pool
  (no progress guarantee if handler itself never returns).
- **Browser/single-thread:** use the same Batch with run_serial(handler).
  It dispatches FIFO on the caller, with no locks or worker threads. For allocation-free steady state, construct the handler before the frame and pass `&mut handler` to `run_serial_reusing`. Native
  execution order is deliberately nondeterministic; deterministic output
  is the handler's responsibility (e.g. side-effect-free map plus ordered merge).

Build and test from the package or workspace. From this package directory:

```sh
carrot fmt --check .
carrot check . --tests
carrot lint .
carrot test .
carrot test . --release
carrot run . --example serial
carrot run . --example parallel
carrot run . --example benchmark --release
```


## Allocation gate and measurements

Engine rule: no steady-state game-loop heap allocations. Both dispatch paths
meet it once the pool, batch and handler exist. From the repository root:

```sh
python3 scripts/frame_allocations.py
```

| Path | 1 frame | 100 frames |
| --- | --- | --- |
| `run_serial_reusing` | 2 allocations, 4,096 bytes | 2 allocations, 4,096 bytes |
| `JobPool.run`, 4 workers | 50 allocations, 11,784 bytes | 50 allocations, 11,784 bytes |

Each frame runs 128 jobs. Measured on Windows 11 x64, Release, Carrot
`548149280f38`; the counts include setup. The gate compares the two columns and
fails on a missing counter. Workers build their lock callbacks once and lend
them, and results cross the lock through preallocated one-slot queues: a
callback that captured a value would allocate on every call.

The benchmark example reports median enqueue + execute + ordered-collect
time for 128 jobs, after two warmup frames, with matching checksums. It excludes
worker creation and initial buffer reservation. Very small jobs should use
serial/coarser granularity; heavy uneven jobs are a better pool workload.


On the measured Linux host (15 samples, release; same checksum):

| Work | Serial median | Four-worker median |
| --- | ---: | ---: |
| 128 extremely short uneven jobs (1–8 rounds) | 5.388 µs | 127.403 µs |
| 128 heavier uneven jobs (5,000–40,000 rounds) | 14.024 ms | 8.285 ms |

The heavy sample executes 1.69× faster in parallel. This is a repeatable
workload, not a universal speedup or a benchmark of Windows/macOS/mobile.
12/12 native debug (with operation counters) and 12/12 release tests passed,
including 100-frame reuse, actual stealing, exact destructor counts, a failing
job result, and a handler owning shared captured context. The same 12 test
dispatcher entries passed ASan + UBSan directly using the real sanitizer
linker. The sandbox disallows LSan's process inspection and the test runner
clears ASAN_OPTIONS; the direct run disabled LeakSanitizer **only** for that
host (no leak-sanitizer pass claimed). Keep the full sanitizer CI enabled.

The browser serial example printed `completed=4 sum=30` from the generated
Wasm under Node; this is not desktop/native-thread execution in a browser.

## Keep the last drawing while a simulation runs

`FrameLane<Input, Output>` keeps one actor on its owner thread. Give it a
factory that creates the actor inside that thread. Inputs and outputs are
owned and satisfy `Send`; the actor itself does not have to. The lane accepts
one request until its reply is polled, returns rejected input unchanged, and
never makes the window wait when you use `poll`. A serial replay or WebAssembly
uses the same factory and handlers inline. `wait` is for initialization or
a named simulation deadline, not input or drawing.

```carrot
use sprout_jobs.{FrameLane, FrameSource}

struct Counter { total: i32 }
Counter : FrameSource<i32, i32> {
    fn step(&mut self, n: i32): i32 {
        self.total += n
        self.total
    }
}

fn main() {
    let mut lane = FrameLane<i32, i32>.open(|| Counter { total: 0 }, false)
    let id = lane.try_submit(5).unwrap()
    let reply = lane.poll().unwrap().unwrap()
    assert(id == reply.sequence && reply.result == 5)
}
```

Receipts include monotonic queue and working times. Dropping the native lane
closes both directions and joins the actor; it cannot cancel code already
inside a handler. Keep shutdown-aware long calculations bounded.

Use `TickWork` to schedule a calculation for a specific future fixed tick.
`start(now, due, snapshot)` moves the input in; earlier ticks see
`TickWait.Later(due)` regardless of whether the answer is already ready.
At `due`, observe `TickWait.Ready` exactly once. If it is `Pending`, keep
the simulation at that tick or explicitly fail the match, rather than choosing
different fallback data on a slower machine. A late request reports
`TickWait.Missed`. The presentation thread need not wait for any of these.

## Parallel work inside one game system

`OrderedWork` reserves a batch and its worker pool once. Project query
rows and the read-only resource values the calculation needs into owned
inputs. Call `run` on the simulation owner, then `take` by submission
index. Publish changes, events, commands and reductions in that order.
The pool never gets mutable access to the game world. Worker counts 0
and 1, Browser and WASI take the same inline path.

See [the Stage example](../game/examples/ordered_query.ct) for a query,
resource, reduction, event writer and deferred despawn in one normal
system. The example verifies the first-tick ledger with an independent sum
and checks identical saved states across the four worker counts.
