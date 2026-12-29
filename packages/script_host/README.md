# `sprout_script_host`

Finds what a game package is made of, writes the code that joins it, builds it, plays
a scene with it, and swaps in new code when the sources change. Game code uses
[`sprout_game`](../game) instead.

| Item | Purpose |
| --- | --- |
| `scan` | The components, systems, resources and events of one file, with their fields, defaults and uses, and what is wrong with them |
| `write_glue`, `GameCode` | The same for a whole package, and its `src/lib.ct` |
| `ScriptProject` | A game package on disk: detects source changes, runs `carrot build` |
| `ScriptLibrary` | One loaded build |
| `Play` | A scene running on a library, with `swap` |
| `LiveScripts` | `Play` that watches, rebuilds on another thread and swaps between frames |

Sprout writes the glue from the annotations in the source text, so Studio can show a
component before the first build. `lib.ct` is only replaced when its text changes.

A swap saves the old game, starts the new library from that state, and only then
unloads the old one. If the build fails, or the new library refuses the state, the old
code keeps running and the reason is reported.

Builds carry no debug information, so an edit arrives sooner. `LiveScripts.debuggable`
asks for builds that a debugger can follow; the running code is then built again once
and swapped in like an edit.

Loading is for desktop development on Windows, Linux and macOS. `carrot` must be
on `PATH`. A loaded game is native code with the host's full rights: only run
games you trust.

## Checks

`python cli/tests/check_script.py PATH_TO_SPROUT` edits a package while the real
CLI plays it: a broken edit is refused, a good one keeps the state, and no frame
is lost. [`debug_switch`](examples/debug_switch.ct) asks for a debug build of a
running game. The check then swaps two builds 1,000 times with
[`reload_soak`](examples/reload_soak.ct) and fails if memory grows by more than
1 MiB. `scripts/check_cli.py` runs it.
