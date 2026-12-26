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

Each invocation runs two independent fresh projects: direct submission after
the save, and native OS file notifications with 12 ms coalescing. The latter
has no manual submit or synthetic notification.

| Measured output | Direct submission | Native watcher |
|---|---:|---:|
| Cold artifacts written | 202 | 202 |
| Median | 5.593 ms | 24.102 ms |
| p95 | 18.416 ms | 30.220 ms |
| p99 | 24.902 ms | 48.581 ms |
| Maximum | 27.617 ms | 51.251 ms |

[Linux reference machine](../../docs/reference-hardware.md): AMD EPYC 9V74
x86-64 VM, nine logical CPUs, pinned Carrot 831b822ad5d1. This was one
concurrent-development run, not a graphics hardware benchmark. The result is
CPU-side write-to-published-handle latency for this fixture. Only the native-watcher column includes
platform-file-notification/debounce overhead. Neither includes shader compilation,
GPU transfer, rendering or scanout. It does
not establish end-to-screen latency or universal performance for large assets.
Rerun the same command on the target machine before setting hardware budgets.
