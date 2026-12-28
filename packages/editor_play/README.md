# Playing from the editor

## Game window

`GameHost` starts the current executable again with `GAME_WINDOW_ARG` and one
`GameLaunch`; the child calls `GameLink.open()` and shows the game in its own window.
Neither side waits for the other. The editor sends `GameOrder`s (`pause`, `resume`,
`step`, `restart`, `focus`, `stop`) and the game sends a `GameReport` about ten times
a second. `poll()` never blocks and tells whether the game is building, running,
paused, failed, silent or gone; `last_words()` is what it printed when it crashed. A
game that does not leave within a second of `stop()` is ended.

`GameRun` is the game without a window: it builds the scripts in the background,
keeps a fixed 60 Hz step, and handles speed, pause, restart and live edits. After a
build fails it tries again when a source changes. Lines that a script prints arrive as
log lines.

    sprout-preview-probe --games

plays against real processes that print, crash and hang.

## Preview child

The editor links `sprout_editor_play`; shipped games do not. This package
uses only the trusted current executable, private pipes, native threads and
the real shared scene→ECS materializer. The native editor must dispatch
`PREVIEW_CHILD_ARG` before initializing Radish, GPU or any desktop services:

```carrot
use sprout_editor_play.{PlayHost, PlayMode, PREVIEW_CHILD_ARG, preview_child}

fn main() {
    let argv = env.args()
    if argv.len() == 2 && argv[1].as_str() == PREVIEW_CHILD_ARG {
        process.exit(preview_child())
    }
    // Real editor startup follows.
}
```

On an explicit local Play action, call
`PlayHost.start(env.current_exe().unwrap().as_str(), snapshot.as_str())`.
The original canonical edit scene is copied through stdin (not a filename
or argv), validated and materialized independently in the child. No arbitrary
executable is accepted.

Pass a script package as the third argument to play the scene with the project's
own scripts, as described [below](#scripted-games).

Call `poll()` in the UI update loop. It checks a bounded reply queue and
nonblocking OS process status; a dedicated worker handles all pipe IO.
Once materialized, the reply reports the real child PID, entity count,
mode, elapsed fixed-step count and current preview position. The host
schedules bounded 60 Hz preview ticks while Playing. `pause()`, `resume()`,
`step(count)`, and `input(x,y)` become actual child commands. `pause()` waits for
a step in flight; the others may return `Busy` until the prior reply arrives. `stop()` remains available even
during startup, and uses graceful exit when idle or terminates an in-flight
child. A ten-second deadline terminates an unresponsive child. Teardown
reaps the child, then joins the pipe worker up to a bounded timeout.

Without a script package this is a **sample preview**, not project gameplay:
its small fixed-step system moves the first enabled authored Actor (or
the first authored entity) at two units per second in response to bounded
move axes. No edit-scene mutation, renderer, game scripts or arbitrary
process integration is claimed. Restarting from the same snapshot resets
the preview.

Build and run the real subprocess acceptance probe:

    carrot run packages/editor_play --locked --bin sprout-preview-probe

Native Linux validates real scene materialization, pause, input, 60 exact
steps, resumed ticks, graceful shutdown, restart isolation, cancellation
during startup and rejection of an arbitrary executable. Windows/macOS
execution remains a hosted/native check.

### Actual profiler and isolated-child failure diagnostics

The child returns the actual measured step profile in each bounded reply;
`PlayHost.status().profiler` exposes accepted/rejected commands, stepped
frames, last/total/max step nanoseconds, and dropped journal events. These
are runtime measurements, not inferred frame timings or deterministic
replay data.

A parsed invalid scene/request produces a typed child failure code; the
host distinguishes it from malformed transport, an unexpected process
exit, timeout, or launch failure. `PlayHost.failure()` exposes the
failure, and `PlayHost.child_exit()` gives the real OS exit code/signal,
success flag and whether the host requested termination. The host drains
the pipe-worker reply before substituting a generic exit error, so an
immediate child exit does not hide a precise scene validation failure.
Without scripts, no child traceback, file path or secret is forwarded.

### Closed child pipes

Every editor-to-child input path (preview commands, game-window orders, game
description, the debugger, and Studio's code server) goes through `write_input`
and returns a transport error rather than terminating the
editor if the child has already closed stdin. On Linux, the writer scopes
SIGPIPE blocking to the calling thread, consumes only a newly pending signal
caused by the failed write, and restores the previous mask. macOS sends that
signal to the whole process, so another thread took it and
[ended the probe](https://github.com/RicardoMilos7/Sprout/actions/runs/52211667060)
all the same. There the first write gives the process a handler that does
nothing, unless it has one. Neither changes the disposition a game inherits.
Windows retains the existing OS error return.

On pinned Carrot `9a1bbdf13357`, a standalone unguarded write after
`Child.wait()` reproduced exit 141 (SIGPIPE) on Linux.
The native `check_child.py` acceptance probe kills and reaps 32 of its own
children before attempting a real pipe write, with a second thread running, then checks the probe process
survived and observed every error. A separate unit test closes 16 actual
child pipes naturally, and the existing process-isolation probe checks a
crashed preview's precise OS failure status. `python scripts/check_crash.py`
runs Studio itself, without a window: it kills the running game four times while
orders are on their way to it, and checks that the unsaved scene and code are
still there. The **Desktop** workflow runs it on Linux, macOS and Windows.

Native CI recorded both “24 preview probes passed, eight at a time” and
“Four crashes of the game left Studio open, with its unsaved scene and code” on
[Linux x64](https://github.com/RicardoMilos7/Sprout/actions/runs/52372533464/job/162010727718),
[Apple Silicon macOS](https://github.com/RicardoMilos7/Sprout/actions/runs/52319465058/job/161848299438)
and [Windows x64](https://github.com/RicardoMilos7/Sprout/actions/runs/52372533464/job/162010728470).
These jobs ran the real Studio executable and real child processes, without
an interactive display. Their results qualify child-crash isolation, not
all tests in the Desktop workflow.

### Scripted games

`PlayHost.start(exe, scene, Option.Some(folder))` makes the child build the
package at `folder` and play the scene with it through
[`sprout_script_host`](../script_host). `script_folder(root)` finds a project's
package. `control(x, y, held)` sets the controls for the coming frames, and
`take_news()` returns what scripts moved, spawned, removed and logged. Compiler
output and script errors arrive as log lines. Source changes are swapped in while
the game plays.

`describe_scripts(folder)` lists a package's scripts and settings, also through a
child process. Both run the project's code with the user's rights, so call them
only when the user asks.

In this protocol scripts should use `game.log`, not `println`: standard output
carries the replies, and printed text could corrupt one. The game window has no such
limit.

    sprout-preview-probe --scripts games/script-demo

plays the sample game to a win in a real child.

The native `check_child.py` regression additionally terminates the
controlled preview child of the probe executable and verifies that the
parent detects its unsuccessful OS termination. This is separate from
graceful stop, startup cancellation and an invalid-scene response.
