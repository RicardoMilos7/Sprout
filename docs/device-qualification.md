# Physical-device qualification (#176 and #199)

These gates require a person with actual hardware. Source checks, automated
keyboard events, hosted CI, software Vulkan, and accessibility-tree snapshots do
not establish them. Record the exact Sprout commit, compiler pin, OS/build,
graphics adapter/driver/backend, display scale, controller/touchscreen and
screen-reader version, plus whether other programs were busy. Use a nonsecret
machine ID. Do not copy a previous machine's pass result.

## Graphics, windowing and exports

From the repository root with the pinned compiler:

```sh
python3 benches/budgets.py --machine-id YOUR-MACHINE --out budgets.json --table budgets.md
carrot run games/trace-demo --release --locked -- --check --size 320x180
carrot run games/aa-demo --release --locked -- --check --size 320x180
carrot run games/clusters-demo --release --locked -- --check --side 28 --rocks 48 --size 160x90
```

Record whether the programs actually used the physical adapter (not a virtual
or software device). Run the same suite on NVIDIA, Intel, an integrated GPU,
Apple Silicon/Metal, and a real Linux graphics card. On Linux, repeat the
window tests in independent X11 and Wayland sessions. Keep failing logs and
screenshots rather than changing the budgets. Move Studio and a game window
between displays at different DPI, resize and maximize; inspect the picture,
cursor position, clipped text, frame pacing and input hit locations.

Use the current CLI's documented export workflow to export a small project.
Copy only the exported standalone archive, not the SDK, to a computer with
no Sprout or Carrot installation. Extract and launch the game, change a setting,
close and restart; check the setting persisted. Record the binary/OS,
architecture, bundled notices and any missing native libraries.

## Game screens and access

Open `games/realm-demo` and `games/atlas-demo` in Studio Play and also their
exported versions. With an actual controller (not synthetic events):

- Navigate from the 10,000-row ledger to its tabs, select several entries,
  change sort/search/scroll position, enter nested menus and choices, invoke
  a tooltip and dismiss pinned tips and stacked windows one level at a time.
- Move and resize a nonmodal window without using the pointer, and bring a
  window to the front by moving focus into it. Grab selected rows, move focus
  to a valid and invalid destination, place, cancel, and verify the preview,
  green/bad drop edge, refusal text and restored focus, including live
  announcements and window move/resize status.
- On a Windows touchscreen, tap a row and sortable header, scroll a long table,
  and use a modal dialog. Long-press a button, table row, world place and a
  tooltip-only control; where both exist hold longer to switch from menu to
  tooltip. Verify scroll gestures don't dismiss/activate unrelated items, and
  drag or resize a window by its title and edge with a finger.
- With Windows Narrator or NVDA, macOS VoiceOver, and Linux Orca, listen to
  actual speech: headers, row/column, selection, tabs, menus, submenu
  expanded/open state, choice expanded state, button labels, dialog prompt and
  links. Confirm keyboard focus matches the announced control, and dismissal
  restores it. Record any missing names or states.
- With the game's `data/ui/game-theme.json`, inspect themes at 1280×720 and
  3840×2160 at 75% and 200% scale, check nine-slice window/button/check/choice
  frames and state sounds, missing-icon checkerboard logging, live reload, and
  mod-supplied theme override. Exercise colour-blind palettes, reduced motion
  and the OS high-contrast setting.
- On a physical keyboard, verify bare S versus Ctrl+S, Ctrl+Shift, Alt and Cmd
  combinations, and button shortcut labels. Open the Keys window, learn a
  combination and Tab/Enter/Escape, cancel with Cancel, close and reopen Play,
  and type/copy/paste in a focused game field without firing shortcuts.

## Audio and real input

Run the native `games/script-demo` through Studio Play or the CLI. Listen to
background music, effects, fades, spatial positions, and sound that follows
game time at speeds 0, 1 and 2. Change audio output while it is playing and
reconnect the device. Note glitches, silence, incorrect routing and whether
sound recovers. Do not infer this from an offline PCM test.

Run `carrot run games/pong-desktop --locked --release` with two people; score
a point, serve, pause and complete a match. Play `games/hop-demo` with a
physical controller in Studio or the exported game, including jumps, menus,
disconnect/reconnect and any vibration it actually supports.

## Receipt

Copy this table for each real test session into a local Markdown report. Attach
the raw benchmark JSON, logs and screenshots where meaningful; add verified
measurements to [performance](performance.md) and [progress](progress.md).
For every observed fault, file one reproducible issue. Mark an unavailable
device as **not run**, not passed.

| Gate | Device / platform / version | Result (pass, fail, not run) | Evidence / reproduction |
| --- | --- | --- | --- |
| Budget and graphics checks | | not run | |
| X11/Wayland/Metal window & DPI | | not run | |
| Standalone second-machine game | | not run | |
| Controller screens and hopping | | not run | |
| Windows touch | | not run | |
| Narrator / NVDA | | not run | |
| VoiceOver | | not run | |
| Orca | | not run | |
| Audio and device changes | | not run | |
| Two-person Pong | | not run | |

The issue trackers stay open until their corresponding real hardware criteria
have receipts. A CI pass is useful separately, but not a substitute.
