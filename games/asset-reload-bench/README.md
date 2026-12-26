# File save to live handles

```sh
carrot run games/asset-reload-bench --release --locked
```

The benchmark changes an original 64×64 RGBA8 texture and small WGSL file
together. The clock starts **before either filesystem write** and stops
only after a background worker has read both files and their sidecars,
cooked them, atomically written two new records to disk cache, published a
revision, and the original retained handles return the exact new pixel and
shader contents. Every measured pair is distinct; the program fails on a
cache hit, stale bytes or stalled worker. Ten warmups precede 101 samples.

| Measured output | Local Release run |
|---|---:|
| Cold artifacts written | 202 |
| Median | 2.462 ms |
| p95 | 7.556 ms |
| p99 | 10.832 ms |
| Maximum | 13.225 ms |

[Linux reference machine](../../docs/reference-hardware.md): AMD EPYC 9V74
x86-64 VM, nine logical CPUs, pinned Carrot 831b822ad5d1. This was one
concurrent-development run, not a graphics hardware benchmark. The result is
CPU-side write-to-published-handle latency for this fixture. It excludes
platform-file-notification debounce (the benchmark submits immediately after
the save), shader compilation, GPU transfer, rendering and scanout. It does
not establish end-to-screen latency or universal performance for large assets.
Rerun the same command on the target machine before setting hardware budgets.
