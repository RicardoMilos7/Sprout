# Cliff Hop: build a 2D platformer

**Goal:** change a character, beat a level made of tiles and export it. Complete [tool setup](README.md#install-the-tools) first.

1. In the Project Hub select **New project → Cliff Hop · 2D platformer**. Name it `my_hop`, choose a projects directory, and click **Create & Open**. For the identical CLI path, run `sprout game new my_hop --starter platformer --engine "/path/to/Sprout"` from that directory.
2. Press **Play**. Walk with Left/Right and jump with Space. Knock a brick from below, jump through one-way planks, collect the coins, ride the lift and reach the flag. The sign should read **Home with 6 coins**. Stop Play before editing.
3. Select **Hopper** in the Scene panel. In its **Hopper** component change the jump speed (`spring`) from its default 6.5 to 8. Save the scene and play again. The hop is taller, but the lift still behaves the same: its system reads `Lift`, not `Hopper`. Restore the value before running the baseline route below.
4. Open `src/hop.ct`. Find `steer`: it reads the input stick and assigns the desired velocity to the character controller. Change the *scene* value in step 3 to tune this instance; change the *default* in `Hopper.default` to tune new instances. Edit `collect` if you want to change what an `Entered` event at a coin or flag means. Do not edit `src/lib.ct`; Sprout regenerates it.
5. The level is `level.sprout.json`; its tile sheet is `tiles.png`. Use the **Tile map** pane to try painting a ledge. Save, play, then undo and save if you want the original routing test to remain valid.
6. Export on the same OS as your player: **File → Export…** or, from your projects directory:

```sh
sprout export desktop --project-root my_hop --output my-hop.zip --json
```

The output argument resolves against the project; use an absolute output path to choose a different directory. Unpack the whole archive, not just its executable. On Linux launch the executable; on Windows open the EXE; on macOS open the app. A successful export checks bytes, not whether a keyboard or GPU works on another machine.

## Change code without restarting the game

Press Play and collect a coin. Keep the game running. In `src/hop.ct` find the assignment beginning `body.wish = Vec3.new(input.value.stick().x * hopper.speed, 0.0)`. For a slow-motion walk, multiply that x value by `0.5` and save the **source file**. Let the rebuild finish, then move again. Walking should slow down while the collected coin stays collected. Restore the original expression and save. If compilation fails, read the first file/line diagnostic and correct the edit; no restart or edits to generated glue should be necessary. The route below tests preserving game state through a rebuild; it does not pretend to type the change into a physical keyboard.

## Reproduce the original game ending

From the engine checkout with Jolt on the link path, give the runner the absolute path of your newly created, **unchanged** game:

```sh
carrot run packages/script_host --example play_physics --locked -- "/path/to/my_hop"
```

It plays fixed ticks using game inputs, checks the brick, planks, coins, lift, crate and final sign, and reloads the code in mid-jump. A zero exit is the success condition. If you changed the level or spring, a failure is useful: the recorded route may no longer fit your game. It does not silently skip a jump or switch off physics.

[Back to the guide](README.md) · [3D tutorial](crate-room.md)
