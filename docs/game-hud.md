# Put a menu or HUD in the game window

Open `games/hud-demo` as a project and press **Play**. Choose **Start
garden**, harvest three seeds, then pause and resume. The score stays
visible through the pause screen. These controls belong to the game, not
the editor toolbar. Switching the play camera between 2D and 3D does not
move them.

## Author the view

1. In the scene workspace, choose **Add** and find the **Game UI** group.
   Add a **ScreenColumn** named `title`. In its Inspector, set **Key** to
   `title`, set the anchor to **center**, and size it to fit its children.
2. Add **ScreenText** and **ScreenButton** children. Set the button's
   key to `start`, text to **Start garden**, and accessible name to
   **Start seed garden**. Keys must be unique within the screen. A node
   with an empty key uses its scene object's name.
3. Add a top-left **ScreenText** outside that column with key `score`.
   A system can now hide the entire title without hiding the score.

| Node | What it does |
| --- | --- |
| ScreenText | Displays short text that a system can change. |
| ScreenImage | Fits a project image without distorting its aspect ratio; its accessible name describes the image. |
| ScreenButton | Emits a pressed event addressed to its key. |
| ScreenSlider | Emits a changed event, normalized to 0–1 with the authored step. |
| ScreenBar | Displays a read-only 0–1 value, e.g. health or progress. |
| ScreenRow, ScreenColumn | Arrange their children in order, honoring size, spacing and padding. |

Root controls use one of nine anchors against the intersection of the game
picture and the window's safe rectangle. Offsets and sizes are **logical
pixels**; letterboxes, the editor toolbar and the camera are not part of
the game layout. Rows and columns clip overflow. A hidden container hides
all its children, and a disabled container disables their input. The public
`sprout_ui.HudTree.layout(picture, safe_window)` also lets another host
provide device-specific safe insets; the ordinary desktop client has none.

## Handle an action in Carrot

A button press and a slider adjustment are user events. Commands change the
view without sending another user event back into the game:

```carrot
use sprout_game.{Commands, EventReader, HudEvent, system}

#[system]
fn menu(events: EventReader<HudEvent>, commands: Commands) {
    for event in events.read() {
        if event.target.as_str() == "start" && !event.changed {
            let _ = commands.hud_visible("title", false)
            let _ = commands.hud_text("score", "Seeds: 0")
            let _ = commands.hud_enabled("harvest", true)
        } else if event.target.as_str() == "level" && event.changed {
            let _ = commands.hud_value("meter", event.value)
        }
    }
}
```

A control is also a component of its entity, so a system can query it instead:

```carrot
#[system]
fn show(texts: Query<&mut ScreenText>, score: Res<Score>) {
    for text in texts.iter() {
        if text.key.as_str() == "score" {
            text.text = format("Seeds: {}", score.value.points)
        }
    }
}
```

Both ways change the same control. When a player moves a slider, its component has the
new value too. Restarting the game puts every control back as the scene has it.

Use a game resource for play/pause state, rather than pausing the entire
simulation: the system that handles **Resume** must still run. Use the
[complete garden system](../games/hud-demo/src/garden.ct) and [authored
scene](../games/hud-demo/scene.sprout.json) to see the titles, permanent
score, pause slider and progress bar together.

## Input and accessibility

Mouse or primary touch activates a control. Tab/Shift-Tab or controller
D-pad down/up visits enabled game controls; Enter, Space or the controller
South button activates a focused button. Left/Right changes a focused
slider. Supply useful accessible names on controls and images; leave a
button's explicit name empty to use its visible caption. Hidden or clipped
controls are not focus stops. The game-window host uses the same clipped
geometry for rendering and hit testing. A press goes to the HUD **or** the
game, not both. Holding a controller button or the Enter/Space activation
key does not activate the next menu. Releasing outside the window or
cancelling a touch must not activate its button. A new primary finger can
use the HUD after the window regains focus.

The widget tree exposes named buttons and sliders, text, progress, images
and groups. A client of that **in-process tree** can activate a button or
adjust a slider; a hidden, disabled or stale control must not accept an
action. This is not yet a claim about a system screen reader in Play or an
exported game. Sprout's pinned Radish does not publish an application-owned
window to the OS. [Carrot #2158](https://github.com/RicardoMilos7/carrot/issues/2158)
adds `NativeAccess` after Carrot 0.13.2; [Sprout #135](https://github.com/RicardoMilos7/Sprout/issues/135)
tracks adopting a release that contains it. That adapter must be opened on
the main thread **before the first show**, updated with the real window's
focus, metrics and scale, and closed **before window destruction**. The
editor and exported-game hosts both need the integration. No private native
symbols or unsupported compiler overrides are needed by projects.

**Device check.** With the HUD demo open, use two connected controllers to
navigate independently. Press and hold South on Start, then release: it must
start once, not immediately harvest. Unplug a controller while held and
reconnect it. On a touchscreen, hold Start, switch focus, and lift outside;
a fresh tap must start the game once. Repeat in an exported build. When
the public adapter is adopted, verify the same sample with Narrator, VoiceOver
or Orca: read the seedling image, activate Start, read the changed score,
change the pause slider, and verify that hidden menu items disappear.
Synthetic window events and the in-process semantic tree do not substitute
for these checks.

`sprout-editor --project games/hud-demo --game-capture game.png --run hud:start`
draws the game after pressing the control with the key `start`. Repeat `--run`
for more presses.

To test the game logic, run `carrot test games/hud-demo --locked --offline`.
To test the portable layout rules, run
`carrot test packages/ui --locked --offline`.
For native controller edge ownership run `carrot test packages/player 'HUD input' --locked --offline`.
For the mounted widgets run `carrot test editor/desktop --locked --offline`.
