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
