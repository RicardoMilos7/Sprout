# Seed run

A small game written with [`sprout_game`](../../packages/game): collect every
seed, avoid the beetle and reach the gate. Open this folder in Sprout Studio and press
**Play**, or let the CLI play it and print what happens.

```sh
sprout game list games/script-demo
sprout game run games/script-demo --stick 1,0 --frames 120
carrot test games/script-demo
```

| File | What is in it |
| --- | --- |
| [hero.ct](src/hero.ct) | `Player`, walking, and what a bite does |
| [beetle.ct](src/beetle.ct) | `Beetle` and how it hunts |
| [garden.ct](src/garden.ct) | `Seed`, `Gate`, `Sprinkler` and their systems |
| [score.ct](src/score.ct) | The resource `Score` |
| [sound.ct](src/sound.ct) | Music that fades out at the end, and a sound for what happens |
| `lib.ct` | Written by Sprout from the annotations |

To edit it while it runs, start `sprout game run games/script-demo --watch`
and change a number or a rule. `scene.sprout.json` says which object has which
components.

### Switch a game state while playing

In Studio's **World → States → Walking**, select **Disabled**. Only the player's
movement stops; beetles and the sprinkler continue to tick. Select **Enabled**
to move again. The selected state and any pending change survive a rebuild.
The automated native two-library check exercises this exact path without a
window from the workspace root:

```sh
carrot run packages/script_host --example state_reload --locked --offline -- games/script-demo
```

## Continue a saved run

The actual game declares `Player`, `Seed`, and `Score` as `#[saved]`. A separate
`#[setting]` resource holds volume. The `checkpoints` system responds to the
ordinary `save`, `load`, `save-settings`, and `load-settings` actions. Try the
headless smoke with **two fresh processes** from the workspace:

```sh
carrot build games/script-demo --locked --offline
carrot build packages/script_host --example continue_game --locked --offline
GAME="$PWD/target/carrot/debug/bin/libsprout_script_demo.so"
RUN="$PWD/target/carrot/debug/examples/continue_game"
# Optional on Linux: use temporary XDG_DATA_HOME and XDG_CONFIG_HOME to isolate demo saves.
"$RUN" "$GAME" write
"$RUN" "$GAME" resume
```

Use the built `.dylib` on macOS or `.dll` plus the example `.exe` on Windows.
The first process collects one seed, saves and quits. The second deliberately starts
with a different score, verifies restore to **1 seed and volume 31**, then plays
on to collect seed two. The printouts are backed by assertions in
[`continue_game.ct`](../../packages/script_host/examples/continue_game.ct).
