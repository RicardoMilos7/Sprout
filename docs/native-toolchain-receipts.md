# What ran on the pinned desktop toolchain

[M0 #4](https://github.com/RicardoMilos7/Sprout/issues/4) is a qualification
of the native build and test *procedure*. It is not a permanent green status
for a changing branch. The current [Desktop jobs](https://github.com/RicardoMilos7/Sprout/actions/workflows/desktop.yml)
and [release gate #101](https://github.com/RicardoMilos7/Sprout/issues/101)
are where to check a particular commit.

## One clean-checkout matrix

All six **Native debug/release** steps below succeeded in the same [run at
`1683ffb`](https://github.com/RicardoMilos7/Sprout/actions/runs/52295477325).
Each job checked out its own tree, reported **Carrot 0.13.1 at `9a1bbdf13357`**,
validated all 84 then-declared workspace members and disabled test-verdict
replay. A green native step does not turn a failing job or workflow green.

| Host | Debug | Release | Native sanitizer in that run |
| --- | --- | --- | --- |
| Linux x86-64, LLVM 23.1.8 | [passed](https://github.com/RicardoMilos7/Sprout/actions/runs/52295477325/job/161729101110) | [passed](https://github.com/RicardoMilos7/Sprout/actions/runs/52295477325/job/161729100610) | [ASan/UBSan failed, including LeakSanitizer](https://github.com/RicardoMilos7/Sprout/actions/runs/52295477325/job/161729101054) |
| Windows x64 MSVC, LLVM 23.1.7 | [passed](https://github.com/RicardoMilos7/Sprout/actions/runs/52295477325/job/161729101132) | [passed](https://github.com/RicardoMilos7/Sprout/actions/runs/52295477325/job/161729101217) | [UBSan passed](https://github.com/RicardoMilos7/Sprout/actions/runs/52295477325/job/161729101131); no ASan support on this toolchain |
| Apple Silicon macOS, LLVM 23.1.7 | [passed](https://github.com/RicardoMilos7/Sprout/actions/runs/52295477325/job/161729101307) | [native step passed; later CLI walkthrough failed](https://github.com/RicardoMilos7/Sprout/actions/runs/52295477325/job/161729101069) | [UBSan passed](https://github.com/RicardoMilos7/Sprout/actions/runs/52295477325/job/161729101006); no ASan support on this toolchain |

Later, the narrower [Linux core ASan/UBSan and ThreadSanitizer
run at `f9074e5`](https://github.com/RicardoMilos7/Sprout/actions/runs/52402012557)
passed for jobs, scheduler, ECS, and the seeded contention scenario. That
is not a full-workspace sanitizer result. The subsequent [desktop run at
`34bbcb1`](https://github.com/RicardoMilos7/Sprout/actions/runs/52372533464)
recorded nested Inspector value failures; the later pinned-compiler
ownership workaround is tracked in [blocked.md](blocked.md). Do not use
older results to assert that the current head passed. Intel macOS is not
a supported target.

The subsequent [full Linux ASan/UBSan result at
`4cceb45`](https://github.com/RicardoMilos7/Sprout/actions/runs/52391999808/job/162065228882)
was green: all 93 workspace packages passed, including 178 native Studio
and 32 script-host tests. That commit contains the ownership correction
`cc0c6fc`. On this same revision [Apple Silicon Debug](https://github.com/RicardoMilos7/Sprout/actions/runs/52391999808/job/162065228788)
and [Windows Debug](https://github.com/RicardoMilos7/Sprout/actions/runs/52391999808/job/162065229167)
also passed. The [Linux Release native step passed but the later CLI
hot-reload walkthrough failed](https://github.com/RicardoMilos7/Sprout/actions/runs/52391999808/job/162065228406),
so this is **not** a green full Desktop run. Native Linux checks at
`7a79c7d` passed the exact nested-schema default in Debug and Release,
UBSan, and address/undefined instrumentation without leak collection
(this local VM denies the leak checker's ptrace). Four Inspector UI
regressions for nested, multi-object, picker and live values all passed in
a native Debug build. The hosted full sanitizer result above includes the
normal leak gate; the separate local address/undefined diagnostic
must not be treated as a leak test.

## Repeat from a checkout

Set up the exact compiler, official packages and native Jolt dependency per
[development.md](development.md) and the [Desktop workflow](../.github/workflows/desktop.yml).
Use Python 3.11+:

```sh
python3 scripts/check.py --profile debug
python3 scripts/check.py --profile release
python3 scripts/unsafe_inventory.py
```

The driver runs `carrot fmt --workspace --check`, then, for **every** declared
member `PKG`, `carrot check PKG --all-targets --locked`,
`carrot lint PKG --deny-warnings`, and `carrot test PKG --locked`.
Release adds `--release` to check and test, not to the shared lint pass.
Compare the actual command line in the linked jobs, not just a colored badge.
The unsafe inventory reports a count per Carrot file and rejects a block
without an adjacent invariant comment; that is an audit aid, not a proof of
safety. Native sanitizer invocation is `python3 scripts/check.py --tests-only
--sanitize undefined` (Windows/macOS); Linux uses `--sanitize
address,undefined` with `CARROT_CC=$PWD/scripts/clang-lsan`. The wrapper and
its known exclusions are documented in the development guide.

For performance comparisons, use the [same-host protocol](reference-hardware.md)
and raw paired results. Times from the different hosted machines above are
not a comparative benchmark, and cross-compilation is not native execution.
