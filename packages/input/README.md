# Sprout input

Bounded, reusable input state for one window or player focus domain. Uses the
official Carrot `window` event types as the physical-control vocabulary, not
string key names tied to a keyboard layout. Pure Carrot; no OS calls from the
input state. The window runner owns native event collection, and headless,
mobile and browser hosts can inject normalized input.

```carrot
use sprout_input.{ActionBinding, Control, InputConfig, InputState}
use window.KeyCode

fn main() {
    let mut input = InputState.new(InputConfig.standard()).unwrap()
    let mut negative = ActionBinding.digital(0, Control.Key(KeyCode.KeyA))
    negative.scale = -1.0
    input.bind(negative).unwrap()
    input.bind(ActionBinding.digital(0, Control.Key(KeyCode.KeyD))).unwrap()
    input.bind(ActionBinding.digital(1, Control.Key(KeyCode.Space))).unwrap()

    input.begin_frame()
    // Native hosts forward their original WindowEvent with input.ingest(&event).
    // For automated play/replay, inject the same normalized physical control.
    input.set_control(Control.Key(KeyCode.KeyD), 1.0).unwrap()
    let movement = input.action(0).unwrap().value
    println("horizontal movement: {movement}")
}
```

- **Frame boundaries:** call `begin_frame()` once before processing all events
  for a logical input sample. Values/held buttons persist; pressed/released
  flags and pointer motion/wheel deltas clear. A press and release in the same
  sample are both observable. On multiple fixed updates for a single render
  frame, consume transient edges once rather than replaying them each tick.
- **Bindings:** action indices are application-defined (e.g. enum mapping).
  Signed contributions are summed and clamped to [-1,1], so opposite controls
  cancel. Optional held modifiers form chords. Axis dead zones rescale the
  remaining magnitude; configurable per-action thresholds control down/edge
  state independently of the continuous value. Bind/rebind/unbind validate
  before changing state and never synthesize physical edges.
- **Keyboard/mouse:** physical keys, held mouse buttons, absolute physical
  pixels, separate fractional relative and absolute movement, distinct scroll
  line and pixel units. Cursor leave does not release a captured drag.
- **Touch:** multi-contact IDs, pressure (optional), movement and lifecycle;
  ended/cancelled samples survive the frame. `AnyTouch` stays held until the
  last contact ends. Focus loss clears keyboard/mouse/controller input and
  cancels contacts, so no stuck controls. Text composition/IME remains the
  separate text-input layer, not a physical gameplay key.
- **Gamepad:** per-device connected state, standard controls, normalized
  [-1,1] axis samples, and disconnect release. Digital buttons are binary;
  analog trigger values belong to axis events. Unknown disconnected-device
  samples are refused rather than implicitly recreating the controller.
- **Bounds:** configure max actions, bindings, distinct controls seen in a
  frame, touch samples and connected pads at creation. All buffers are reserved
  then. Full capacity and malformed values return typed errors; the caller
  must handle rather than silently drop them. No per-event queue nodes or
  input text clones.
- **Coordinate contract:** pointer and contact positions use physical pixels.
  A high-DPI host converts to logical units if its game/UI layout requires it.
  The input package does not assume a universal platform's raw device codes.

From this package directory:

```sh
carrot fmt --check .
carrot check . --tests
carrot lint .
carrot test .
carrot test . --release
carrot run ../../games/input-demo
```

This package deliberately separates deterministic event processing from OS
device capture. Tests simulate the real official event records; a passing
synthetic test is not a claim that physical touch/gamepad hardware was used.

## Verification and allocation budget

At the pinned Carrot 0.12.1 development revision `831b822ad5d1`, Linux
tests replayed physical key edges (including stale repeat after focus loss),
chord ordering, opposite axes, rebinding, captured pointer leave, separate
wheel units, device disconnect, multiple touch lifecycle and 5,000
deterministic mixed events against an independent digital-state oracle.

The allocation gate measures complete 1-frame and 1,000-frame traces, including
initial storage and binding construction:

```sh
carrot test . 'input allocation probe' \
    --max-heap-allocs 5 --max-heap-bytes 25504 --format json
```

Both traces recorded exactly **5 requests, 25,504 bytes and 2 buffer copies**
on Linux x86-64. No additional Carrot heap requests in the 999 further frames.
The standalone `games/input-demo` workspace consumer also ran the generated
browser Wasm under Node, printing `move=-1; serve edge=true`. No physical
keyboard, controller or touchscreen tests are claimed by those replays.

Final checks: 11/11 native debug (with operation counters), 11/11 native
release and 11/11 `wasm32-browser` test blocks under Node. The actual ASan +
UBSan test dispatcher also ran all 11 entries successfully on Linux; host
LeakSanitizer's process-inspection restriction required
`ASAN_OPTIONS=detect_leaks=0` for direct execution. No LSan pass is claimed,
and the regular sanitizer CI remains enabled.

## Named gameplay actions

The Studio/game host additionally uses `ActionProfile`, an editable portable
map. Unlike a numeric `InputState` slot, a named action is shared between
game code, the project, controller prompts and personal settings. The default
comes from `standard_profile()`. A project can instead ship
[`input.sprout.json`](../../docs/game-input.md#project-file), and Studio
can edit it directly. See the [authoring and rebinding guide](../../docs/game-input.md).

### Keyboard combinations

Use a modifier before the physical key, for example `key.Ctrl+KeyS`,
`key.Ctrl+Shift+KeyS`, `key.Alt+F1`, or `key.Cmd+KeyS` (the Command key on
macOS, Super on other systems). Use `key.KeyS` for the bare key. The modifier
order does not change the combination. Duplicate modifiers and a modifier
alone at the end of a combination are invalid. The binding text remains
portable and the displayed label follows the host (e.g. Ctrl+Shift+S or ⌃⇧S).

Keys with configured combinations match the complete modifier state, so
Ctrl+S cannot also trigger S, and ending the chord cannot start the bare
key while S is still down. A key with no combination keeps its old behavior;
e.g. W still moves while Shift is held to run. Caps Lock and Num Lock are
not chord modifiers. The low-level host calls `InputState.set_modifiers`
before a keyboard packet and reconciles the named actions on a modifier
change, then updates the physical key. `InputState.ingest` reads the same
snapshot from a native window keyboard packet.
