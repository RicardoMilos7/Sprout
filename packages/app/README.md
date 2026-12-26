# sprout_app

Build a headless app from a model, recorded or live inputs, and a typed state.
`App<Model, Input, State>.new(model, initial, fixed_ns, catch_up_cap, variable_cap_ns)`
does not create threads or open a window. A driver advances it by explicitly
passing elapsed nanoseconds and one input value.

## Hooks, ordering and failure semantics

- A plugin registers named hooks with `on(name, phase, state_filter, hook)`.
  `None` selects every state. Plugins run in **installation order**, hooks within
  them in **registration order** for the selected phase. All callbacks receive
  the same input for a given frame. A callback owns no implied state.
- Register before the first frame. Empty names, duplicate plugin names or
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
- `set_dispatcher` installs one executor before startup. Every phase, including
  state transitions, goes through that instance with the same stable registry.
  The ordered dispatcher accesses `&mut Model` exclusively: it never runs
  arbitrary whole-model writes concurrently. The dependency-aware ECS job
  planner is separate work; a dispatch callback is not evidence of parallelism.

Run the [headless replay](../../games/replay/src/demo.ct), which injects a seed,
changes lobby → play and asserts two recordings reach the same complete state:

```sh
carrot run games/replay --locked
carrot test games/replay --lib --locked
```
