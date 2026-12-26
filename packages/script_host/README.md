# `sprout_script_host`

Builds a script package, loads it, plays a scene with it, and swaps in new code
when the sources change. Game code uses [`sprout_script`](../script) instead.

| Type | Purpose |
| --- | --- |
| `ScriptProject` | A script package on disk: detects source changes, runs `carrot build` |
| `ScriptLibrary` | One loaded build |
| `Play` | A scene running on a library, with `swap` |
| `LiveScripts` | `Play` that watches, rebuilds on another thread and swaps between frames |

A swap saves the old stage, starts the new library from that state, and only
then unloads the old one. If the build fails, or the new library refuses the
state, the old scripts keep running and the reason is reported.

Loading is for desktop development on Windows, Linux and macOS. `carrot` must be
on `PATH`. Loaded scripts are native code with the host's full rights: only run
scripts you trust.

## Checks

`python cli/tests/check_script.py PATH_TO_SPROUT` edits a package while the real
CLI plays it: a broken edit is refused, a good one keeps the state, and no frame
is lost. It then swaps two builds 1,000 times with
[`reload_soak`](examples/reload_soak.ct) and fails if memory grows by more than
1 MiB. `scripts/check_cli.py` runs it.
