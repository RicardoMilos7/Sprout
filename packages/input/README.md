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
carrot run . --example actions
```

This package deliberately separates deterministic event processing from OS
device capture. Tests simulate the real official event records; a passing
synthetic test is not a claim that physical touch/gamepad hardware was used.
