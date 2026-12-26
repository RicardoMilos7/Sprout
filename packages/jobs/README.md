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

Engine rule: no steady-state game-loop heap allocations. Single-thread
dispatch has an allocation-free hot path when using a reused handler and
pre-reserved batch buffers; the allocator counter probe guards this directly.

```sh
# BLOCKED(carrot#2126): force a monolithic compiler build until multi-unit
# test metrics emit valid counters. Null counters must never count as zero.
CARROT_CODEGEN_UNITS=1 CARROT_DIRECT_ARCHIVES=0 carrot test . 'serial allocation probe'     --max-heap-allocs 3 --max-heap-bytes 4097 --format json

CARROT_CODEGEN_UNITS=1 CARROT_DIRECT_ARCHIVES=0 carrot test . 'parallel allocation probe'     --metrics --format json
```

Measured with Carrot 0.12.1 dev on Linux x86-64, a batch of 128 usize
inputs/results: 1 and 100 serial frames both made exactly **3 heap requests,
4097 bytes**, including initial buffers and a single reusable handler. The
warm loop made no further allocations. Native allocation-free dispatch remains
**blocked by [Carrot #2125](https://github.com/RicardoMilos7/carrot/issues/2125)**:
the std lock/condition APIs allocate erased callback records and may allocate
contention waiters. Batching up to eight jobs reduced observed 100-frame
heap requests from 27,419 to 3,511–4,431 (contention varies), but that is not zero. Scheduler buffers
are already bounded and reused; do not lower or remove a zero-allocation
game-loop gate. [Carrot #2126](https://github.com/RicardoMilos7/carrot/issues/2126)
tracks the separate multi-codegen-unit missing-counter issue.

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
