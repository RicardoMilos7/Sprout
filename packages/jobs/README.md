# Sprout Jobs (M1)

Carrot-only bounded, typed, reusable batch jobs. Native workers are persistent
OS threads; queues are logical strided deques over preallocated job slots,
not a new heap allocation per job. One short lock guards claims and completion,
and a condition variable sleeps workers between batches. Jobs execute outside
that lock. Owner claims use the newest end; workers that empty that lane steal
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
  It dispatches FIFO on the caller, with no locks or worker threads. Native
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
```
