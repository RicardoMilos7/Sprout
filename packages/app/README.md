# sprout_app

Build a headless app from a model, recorded or live inputs, and a typed state.
`App<Model, Input, State>.new(model, initial, fixed_ns, catch_up_cap, variable_cap_ns)`
does not create threads or open a window. A driver advances it by explicitly
passing elapsed nanoseconds and one input value.

## Hooks, ordering and failure semantics

- A plugin registers named hooks with `on(name, phase, state_filter, hook)`.
  `None` selects every state. Plugins run in **installation order**, hooks within
  them in **registration order** for the selected phase unless you explicitly add
  a dependency with `app.before("read input", "move")`. Ordering constraints
  work across plugin boundaries. All callbacks receive
  the same input for a given frame. A callback owns no implied state.
- Register before `app.prepare()` (or the first frame, which calls it for you). Empty names, duplicate plugin names or
  duplicate system names are errors. Installation is atomic with respect to
  name validation: nothing from a rejected plugin is registered.
- First frame: enter the initial state, run zero or more fixed updates, then
  one variable update. A fixed callback gets the fixed duration every time;
  the variable callback receives the clipped real duration. The report
  distinguishes executed steps, dropped steps, discarded variable time and stop.
- Update hooks return `Keep`, `Change(next)` or `Stop`. Agreeing requests
  coalesce; disagreements are errors. Changes commit at the end of that
  phase: exit old, enter new. Requesting the current state does not re-enter.
  Stop exits the active state once, skips later phases and rejects later frames.
  Enter/exit hooks may not request another transition. On a dispatch error the
  app stops; arbitrary side effects already made by hooks are not rolled back.
- All four phases use **one** immutable [ECS schedule](../schedule/src/planner.ct).
  `app.prepare()` validates the dependency graph without calling game code.
  An unknown system or a cycle is a typed `AppError.Schedule(ScheduleError)`;
  the cycle includes its system names. A good plan is reused without rebuilding
  the graph. Use `app.plan()` to inspect names, phases and conflicts. Names
  refer to system registrations, not plugin names; a dependency orders two
  matching hooks, it does not move a hook into another lifecycle phase.
- A hook receives `&mut Model`, so its access is exclusive; the scheduler
  will never run those arbitrary writes concurrently. For independent owned
  worker jobs, use the lower-level scheduler, not a whole-model callback.
  To instrument or replace the dispatcher, install it with `set_dispatcher`
  before preparation. Its first parameter is the same `&Plan` the app uses;
  call `dispatch_ordered(plan, systems, model, input, frame)` to retain the
  standard traversal and transition checks.

Run the [headless replay](../../games/replay/src/demo.ct), which injects a seed,
changes lobby → play and asserts two recordings reach the same complete state:

```sh
carrot run games/replay --locked
carrot test games/replay --lib --locked
```

The native CI allocation gate runs the real app and its two gameplay plugins
for 10,000 fixed/variable frames, against an identical initialized app that
runs none. It fails on new allocations or bytes or on a missing counter.
This measures the engine and these particular hooks, not arbitrary game code.
Run it with `python3 scripts/frame_allocations.py` from the workspace.
