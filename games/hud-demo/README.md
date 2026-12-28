# Seed Counter

Open this folder in Sprout Studio and press **Play**. Choose **Start garden**,
harvest seeds, then open **Pause**. Move the level slider and resume. The
readout and progress bar in the upper-left stay visible throughout; hidden
panels do not receive input. The level is a slider example, not audio output.

The seven screen node types live in the scene file and can be authored with
Studio’s **Add → Game UI**. They never move with the camera.
Use Tab/Shift-Tab or controller D-pad up/down to focus a control, Enter/Space
or the controller South button to activate it, and Left/Right for a slider.
The same native controls accept pointer and touch.

See [game menus and HUDs](../../docs/game-hud.md) for keys, safe areas,
containers, accessibility labels and the public game-system API.
Run `carrot test games/hud-demo --locked --offline` to exercise the full
title → play → pause → resume → harvest sequence without a window.
