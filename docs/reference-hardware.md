# Reference hardware

Recorded before collecting the M0 build-time sample.

| Property | M0 compile reference |
| --- | --- |
| CPU | AMD EPYC 9V74, x86-64 VM, 9 logical CPUs available |
| RAM visible to process | 10,206,448 KiB (9.73 GiB) |
| OS | Debian GNU/Linux 13 (trixie), Linux 6.18.64 |
| Carrot | 0.12.1 dev, commit `831b822ad5d169dc7203901125bfe1020b076fd0`, debug-built driver, LLVM 23.1.8 |
| Workload | Release build of the synthetic fixed-clock example in `sprout_core` |

This is a compiler-workload reference, not a graphics, device, game or real-time
reference. Do not compare its numbers against a hosted CI runner or use them
as evidence of GPU or editor performance. A future benchmark on another host
must establish its own baseline there.

## Initial build-time measurement

21 release builds, each followed by a no-change rebuild on the same host;
one compiler job, using the debug-built pinned driver. Every pair starts with
an empty project target directory; one unmeasured pair first primes the shared
library/source caches and filesystem cache. Each output binary is run and
checked, **outside** the timed interval. No OS disk caches were flushed.

| Build class | Median | p99 (nearest rank) |
| --- | ---: | ---: |
| Empty project target, warmed dependency caches | 497.88 ms | 1,053.43 ms |
| Unchanged project, same target directory | 52.11 ms | 80.42 ms |

[All 21 pairs and compiler receipt](../benches/baselines/m0-build-linux.json).
At this sample size p99 is the slowest sample, not a tail-latency guarantee. The
host is virtualized and shared. This is neither a fresh compiler install nor
an edit-to-running-code hot-reload result. For those budgets the workload must
include compilation, transfer, state migration and the next running frame.

From the root (Python 3.11+):

```sh
python3 benches/build_time.py --machine-id YOUR-MACHINE-ID --out .sprout/build.json
python3 benches/build_time.py --machine-id YOUR-MACHINE-ID --out .sprout/next.json --baseline .sprout/build.json
```

Choose a **unique, nonsecret machine identifier**, not just an OS or CPU model.
The second command rejects changes of identity, OS/kernel, compiler, workload
or sample count. It fails on more than a 10% regression in either median or
p99. A hosted runner cannot be compared to `sprout-m0-linux-01`; hosted CI
instead compares the before and after workload on the same job instance.
