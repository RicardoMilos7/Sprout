# Game input: project controls, player overrides and feedback

In Studio press **Play → Input → Edit project bindings**. Choose **New** or
navigate with **Previous / Next**. Give a binding an action name, then type a
control or press **Capture** and actuate a key, mouse button, touch contact,
pad button or stick. Escape cancels capture (type `key.Escape` to bind it).
Set a signed scale and optionally a dead zone; explicitly **Save project
binding**. Nothing writes while you are typing. Add another row with the same
action for a different control. Removing a binding also requires the explicit
**Remove** action.

## Project file

Studio saves `input.sprout.json` in the project root, next to the scene.
This complete, versioned file is suitable for source control:

```json
{
  "version": 1,
  "bindings": [
    {"action":"jump","control":"key.Space","scale":1,"dead_zone":0},
    {"action":"jump","control":"pad.South","scale":1,"dead_zone":0},
    {"action":"move_x","control":"axis.LeftStickX","scale":1,"dead_zone":0.18},
    {"action":"look_y","control":"axis.RightStickY","scale":-1,"dead_zone":0.15},
    {"action":"interact","control":"touch","scale":1,"dead_zone":0}
  ]
}
```

It replaces the built-in profile. Controls reference Carrot's physical
`KeyCode`, `MouseButton`, `GamepadButton` or `GamepadAxis` names, prefixed
with `key.`, `mouse.`, `pad.` or `axis.`. Use `touch` for any active contact.
Numbered controls such as `mouse.Other(6)` or `pad.Unknown(19)` round-trip
from capture; they are specific to what the device/driver reports.
Scale is nonzero in [-1,1]. A dead zone in [0,1) rescales the remaining travel.
Multiple inputs sum and clamp to [-1,1]. The special actions `move_x` and
`move_y` feed the legacy `Input.stick()`; all other names are yours.
Invalid/duplicate rows are rejected rather than erasing working bindings.

## Using it from a game

A system asking for `input: Res<Input>` might do this:

```carrot
for player in input.value.players.iter() {
    let jumping = input.value.player_pressed(player.player, "jump")
    let prompt = player.label("jump") orelse "Unbound"
    // Show prompt in your own HUD; emit feedback only if supported.
    if jumping && player.can_vibrate {
        let _ = commands.vibrate(player.player, 12000, 6000, 90)
    }
}
```

Player 0 owns the keyboard, mouse and touches. Gamepad IDs are the device's
connection ID plus one, not indices into the list. An unplug creates a release
and removes that source, not a transfer to somebody else's pad. Raw `left`,
`right`, `left_trigger` and `right_trigger` report device values; use named
actions to apply dead zones or inversion. The low/high vibration strengths
are u16 values (0–65535); requests run for at most 2000 ms. Both strengths
zero means stop. The host checks the **specific connected controller's**
capability, not the OS name. No controller, no vibration.

`pointer.x/y` and each `touch.point.x/y` use logical **window** pixels. A
point inside the actual picture has a world-space ray and, in 2D, a
`scene` position on the XY plane. A 3D pixel alone has no depth: use the ray
against your scene. Toolbar and letterbox points have no scene hit. Wheel
lines and pixels are distinct and never mixed. The five `mouse_buttons` bits
are left, right, middle, back and forward. Touch IDs, optional pressure,
started/ended/cancelled and active flags survive through the final tick.
A tap that both starts and ends before a fixed step makes `player_pressed`
and `player_released` true on that step even though the action is no longer
held. Holding a second binding for the same action does not retrigger it.
Catch-up updates consume action, wheel and touch transitions only once.
Use **Picture and window → Navigate camera** when you want mouse input to
move the inspector camera instead of playing.

## Implement a rebinding screen

1. When the user selects an action, remember their player ID, action name and
   the current code from `player.binding("jump")`. Show the human-facing
   `player.label("jump")` rather than translating action names yourself.
2. On a **later** tick of the capture screen, listen to that same player's
   `captured: Option<String>`. A controller button or an axis crossing a
   65% threshold can be captured without accidentally selecting resting drift.
3. Call `commands.rebind("jump", old_code, captured.as_str())`. It returns
   whether the request was queued. The host validates the whole map and
   writes it atomically; observe the new label in subsequent input. Errors
   go to the game console. A stale/invalid code does not replace the old map.
4. The Studio host stores only the player's changed binding rows in the OS
   **Config** folder for `org.sprout.game.<package>`, file
   `input-overrides.json`; it never rewrites the project from inside a game.
   New project bindings remain available after an upgrade. For a scripted
   project the namespace comes from `[package].name` in the game library's
   `carrot.toml`, not its checkout path. Damaged files are reported and not
   silently overwritten. A game with no named package has no personal disk
   identity in this host.

For a standalone native host, import [`sprout_input_io.Bindings`](../packages/input_io/README.md).
`Bindings.open(project_root, package_folder)` uses the same namespaces as
Studio. A bundled game without a source tree can use `Bindings.paths()`
with an explicit project map and user configuration file. The portable
`sprout_game` and `sprout_input` packages never depend on filesystem access.

### Tell the player about a shared key

`player.shares("armies")` lists the other actions that one of its controls also does, and
`player.clashes()` all such controls with their labels. Two actions may share a key on purpose, so
Sprout reports it and refuses nothing. The usual names, such as `pad_a` or `left` beside `move_x`, do
not count. Studio's **Input** panel says the same while you edit a binding.

The window **Keys** of [games/realm-demo](../games/realm-demo/src/council.ct) does all of this.
While recording with `commands.record_key()`, the host captures combinations and Tab, Enter
or Escape before screen navigation, so those keys are learnable too. The **Cancel** button or
closing the window calls `commands.record_key(false)`. Outside recording, Tab, Enter and
Escape keep belonging to the screen.

## Verify

```sh
carrot test packages/input --offline
carrot test games/input-demo "named four pad sampling" --release --metrics --offline
carrot test packages/game "game systems request" --offline
carrot test packages/input_io --offline
carrot test editor/desktop "the real runner supplies" --offline
carrot test editor/desktop "world input subtracts" --offline
carrot test editor/desktop "Studio binding edits" --offline
carrot test editor/desktop "the real Studio Game window" --offline
carrot run games/input-demo --example remap --offline
```

To test actual hardware: edit Jump, close and reopen Play, connect two pads,
move both sticks and triggers independently, then unplug one while held. Try
the mouse in toolbar, letterbox and scene; use a high-DPI window and a
multi-touch display. Compare a 90 ms vibration on a supported controller with
a controller that reports no rumble. Synthetic event and disk tests do not
establish physical-device or driver behavior.
