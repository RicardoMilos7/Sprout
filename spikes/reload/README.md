# Swap live Carrot code without restarting the game

The [M0 scripting spike](../../ENGINE.md#7-scripting-in-carrot-with-hot-reload)
builds **two different game modules and one game process**. There is no C/C++ glue,
network dependency, or Python in the game. Python builds/stages real shared libraries,
drives frame boundaries, and measures the game from outside it.

## Try it

Use the [repository's pinned Carrot toolchain](../../toolchain/carrot.json) and Python 3.10+.
From the repository root on Linux, Windows (MSVC), or Apple Silicon macOS:

```sh
python spikes/reload/soak.py --json reload-debug.json
python spikes/reload/soak.py --release --json reload-release.json
```

Set `CARROT` or pass `--carrot <path-to-carrot>` to select an installed compiler. For
a quick smoke, add `--warmup 2 --cycles 10`; that is **not** a passing 1,000-cycle gate.
`--cycles 10000` makes the soak longer. Temporary artifacts, including retired DLLs,
are removed. The JSON is written before the memory check, so a failed trend
check still leaves evidence. These desktop commands do not apply to web/mobile.

## What changes during the test?

- **v1:** `score=10, lives=7`; each tick adds one to the score.
- **v2:** `lives=99, power=42, score=-900`; each tick adds three to the score and
  one to power. Existing names override even radically different defaults. On the first
  v2 tick the host sees the preserved lives and score, and the newly introduced power=43.
- The next v1 load removes power. If v2 returns later it gets 42 again, not a stale value.
  Both game implementations are ordinary safe Carrot ([v1](v1/src/game.ct),
  [v2](v2/src/game.ct)); neither one handles raw pointers.

The runtime is [module.ct](host/src/module.ct). Each candidate has a **fresh absolute file
name** and its own copy of the image. Keep the old artifact until commit. At a frame boundary,
the host probes the candidate's version, exports, and schema while the old image is live.
A rejected preflight drops only the probe. For a valid candidate the host:

1. Drops the probe and snapshots the old fields by **name**, never by offset or slot number.
2. Drops the old module and its sole callback owner. This particular spike submits no jobs:
   calls are synchronous on one frame thread. Nothing outside the owner retains a function pointer.
3. Opens the new image and restores matching fields. Unknown old fields disappear; new fields
   keep the candidate's defaults. Only then is the new image published.
4. If restoration fails, reloads the untouched old file and restores its snapshot. If even rollback
   fails, the host stops rather than trying to run a pointer into an unloaded library.

### ABI v1 (trusted local game code, not a sandbox)

| Export | Signature | Contract |
|---|---|---|
| `sprout_abi_version` | `() -> i32` | Must return 1 before any other export is looked up. |
| `sprout_field_count` | `() -> i32` | 0–32 fields. |
| `sprout_name_byte` | `(slot: i32, offset: i32) -> i32` | A byte of a unique ASCII identifier, maximum 64 bytes; 0 terminates it. |
| `sprout_read` | `(slot: i32) -> i32` | Serialize this slot of the old image. |
| `sprout_write` | `(slot: i32, value: i32) -> i32` | Restore this slot of the new image; return 1 for success. |
| `sprout_tick` | `() -> i32` | Call the new game code; the demo returns its current score. |

Only signed 32-bit scalars cross this spike's ABI. All names and snapshots are copied into
host-owned storage. The module owns a single pointer-free state value. There is no shared layout,
allocator, closure, string, or interface to accidentally keep alive. Trusted binaries must
honor these signatures and the single-frame-thread contract; a loader cannot make arbitrary
machine code safe. This spike does **not** implement M4's threaded job draining, callback
registries, arbitrary component schemas, or editor file watcher.

## What counts as evidence?

The harness first forces a real failed Carrot compilation while the game is live. It then
tries the current path, a missing path, an incompatible ABI, a missing symbol, a duplicate
field name, and a module that rejects state after the old image was unloaded. Every rejection
must have its diagnostic **and** the old code must still advance the score correctly.
A working run next performs 64 warmups and 1,000 measured swaps in **one host PID**. Those
are genuine reloads of independently copied binaries, not 1,000 compilations or processes.

- **Linux:** samples current RSS and private clean+dirty pages from the child's `smaps_rollup`.
  After each swap the child's maps must contain **exactly one** staged library: the active image.
- **Windows:** samples working set and private bytes through `GetProcessMemoryInfo`. Removing the
  retired DLL after each swap must succeed (a mapped Windows image normally prevents deletion).
- **macOS:** samples current RSS via `ps`. Since unlink alone proves nothing on Darwin, the
  paused host enumerates dyld's image list after each switch: the old path must be absent and
  the new one present. dyld may keep something for every path it ever loaded, so the same number
  of swaps is then made by [`control.c`](control.c), a bare C program, with the same images. The
  limit below is for the growth of the Carrot host beyond that of the control. Both curves are
  in the report.
  First [measured](https://github.com/RicardoMilos7/Sprout/actions/runs/52204985024) on 2026-12-28:
  the control grew by 48 KiB in both profiles, the host by 64 KiB in debug and 80 KiB in release.
  Pages are 16 KiB there, so release is **at** the limit: one page more fails. Whether those last
  two pages are a leak needs a longer run on a Mac.

The Darwin image-name observer compares the borrowed NUL-terminated bytes from
dyld in place; it does not allocate a `String` per loaded image. Run
`carrot test spikes/reload/host 'dyld image name observer' --release --metrics --max-heap-allocs 0`
with `CARROT_NO_VERDICT_CACHE=1`. At Carrot `9a1bbdf13357`, 1,000 exact
comparisons of a 71-byte staged path dropped from 1,000 heap requests / 71,000
bytes to zero on Linux. That measures the portable comparison, **not macOS
RSS**: the Apple Silicon [baseline job](https://github.com/RicardoMilos7/Sprout/actions/runs/52174054449/job/161335702485)
observed a +48 KiB quarter-to-quarter RSS increase, which the C control later
showed too. The RSS limit and both per-swap mapping checks remain in force.

Each JSON records the raw memory samples (every tenth swap), timing quantiles, actual compiler,
and observed results. A rise of more than 32 KiB between the first and last quarter's median
fails a full-length run. **A tolerance is not a leak detector:** check the raw trend as well.
Swap timing includes preflight, serialization, unload/load and restoration, but excludes compilation,
file copying, stdin/stdout coordination and external measurements.

### Native Linux result (2026-12-26)

Carrot 0.12.1 dev `831b822ad5d1`, LLVM 23.1.8, x86-64 Linux, glibc 2.41. CPU load varied;
these are measured examples, not latency guarantees or inter-profile speedup claims.

| Game profile | Measured swaps | RSS min–max (KiB) | Private min–max (KiB) | Swap p50 / p99 | Worst |
|---|---:|---:|---:|---:|---:|
| [Debug run](evidence/linux-x64-debug.json) | 1,000 | 1,220–1,220 | 408–408 | 104 / 249 µs | 1.18 ms |
| [Release run](evidence/linux-x64-release.json) | 1,000 | 1,056–1,056 | 248–248 | 139 µs / 3.65 ms | 15.17 ms |

Both reports include all 101 memory observations, seven rejection probes and exactly one
live staged mapping after every swap. Native Windows and macOS results must come from their
respective runs: Linux cross-type-checks and host COFF/Mach-O objects are **not** those results.

A separate [10,000-cycle native Release soak](evidence/linux-x64-release-10000.json) kept
all 1,001 samples at 1,052 KiB RSS / 244 KiB private and cleared every retired mapping. Its
identical samples are stored as a single lossless run from cycle 0 through cycle 10,000.

### Why use plain module state here?

An initial version used `static SCORE: AtomicI32 = AtomicI32.new(10)`. Carrot's
[GL5](https://github.com/RicardoMilos7/carrot/blob/831b822ad5d169dc7203901125bfe1020b076fd0/spec/globals.md#gl5-nothing-is-dropped)
intentionally never drops a static, including the heap cell owned by an atomic.
The initial design's private memory rose **156 KiB per 1,000 Linux swaps**. A minimal
`dlopen`/`dlclose` loop on the two-atomic module, with no symbol calls at all, reproduced
the growth. Repeated ticks without a swap stayed flat. Do not put heap-owning atomics
in unloadable module statics. Future threaded scripts must own their jobs and state in an
explicit instance with a quiesce/drop lifecycle, rather than assuming process-exit rules apply.

## Why the hosted gate makes 10,000 swaps

With 1,000 swaps after 64 of warmup, the same code passed one run and failed the next: a hosted
Windows run ended 36 KiB up in resident and 8 KiB up in private memory, and a macOS run 112 KiB up
against 16 KiB for the C control. The curves were flattening, not climbing. On a Windows machine
10,000 swaps moved private memory from 1,628 KiB at swap 990 to 1,628 KiB at the end. The hosted
gate therefore makes 10,000 swaps after 1,000 of warmup with the limit still at 32 KiB, which
finds a leak a tenth as large and does not count settling allocators.

The first such [macOS run](https://github.com/RicardoMilos7/Sprout/actions/runs/52211667096) failed:
the host grew by 720 KiB and the control by 336 KiB, both in a straight line. The host loads an image
twice per swap, once to try it and once to keep it, and the control loaded it only once. dyld keeps
about 45 bytes for every load, so the control now makes the same two loads in the same order.

## The three-OS gate

A green Linux soak, a cross-compiled object, or an artifact uploaded from a cancelled job is **not** the three-native-OS result required before M4. For one successful [M0 Actions run](https://github.com/RicardoMilos7/Sprout/actions/workflows/spikes.yml), download and unzip its three `reload-*` artifacts preserving their directory names:

```sh
gh run download RUN_ID --repo RicardoMilos7/Sprout --pattern 'reload-*' --dir target/reload-evidence
python spikes/reload/check_evidence.py target/reload-evidence
```

The audit requires both Debug/Release runs on native Linux x64, Windows x64 MSVC, and macOS ARM64, compiled with the pinned compiler. All six reports must carry the same Actions run ID, attempt and Git commit; retrieve them from that run, not untrusted files. It recomputes memory trends from the native samples, verifies failure probes and final state, checks timing order and platform-specific unload observations, and rejects missing profiles, short smoke runs, or a superficially valid summary with different raw data.

To inspect a **single locally produced pair** without claiming a whole-matrix result, run `python spikes/reload/check_evidence.py DIRECTORY --platform linux-x64` (or `windows-x64-msvc` / `macos-arm64`); name the files `reload-debug.json` and `reload-release.json`. These checks verify reported evidence, not the authenticity of arbitrary JSON.
