# Contributing to Sprout

Read [ENGINE.md](ENGINE.md), [development setup](docs/development.md),
[the roadmap](docs/roadmap.md) and [blocked work](docs/blocked.md) first.
Sprout is an edition-2027 Carrot workspace. Use the exact compiler receipt
in `toolchain/carrot.json`, not an arbitrary matching version string.

1. Search the [issue tracker](https://github.com/RicardoMilos7/Sprout/issues)
   and describe a testable change or reproducible problem. Compiler bugs go
   to Carrot with a small standalone reproduction; link them in the Sprout
   blocker list.
2. Make a small focused branch. Preserve existing behavior and use public
   engine/Carrot APIs. Put examples and tests beside the code, document every
   `unsafe` invariant, and keep new assets' provenance and licenses.
3. Run `carrot fmt`, `carrot check`, `carrot lint --deny-warnings`, and
   `carrot test` for the modified packages using the pinned compiler. The
   repository's `scripts/check.py` runs the full supported desktop matrix
   entry point; run relevant native samples too. Never weaken a failed gate.
4. Record exact commands, test results, platform and benchmark conditions.
   Distinguish source checks, native execution, emulators, software GPU and
   physical displays. Update [the changelog](CHANGELOG.md) for user-facing
   changes and [progress](docs/progress.md) for measurable results.
5. Open a pull request with the issue numbers and describe limitations still
   outstanding. Do not commit keys, local paths, private crash data, build
   outputs or unaudited third-party binaries.

The repository currently has no engine-wide license grant. Do not assume that
public visibility licenses redistribution, or submit third-party code or
assets without their required permissions and notices. See
[third-party notices](docs/third-party-notices.md).
