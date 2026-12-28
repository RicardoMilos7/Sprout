# Crate Room: build a third-person 3D puzzle

**Goal:** move a character, understand why a door opens, and ship the room as a standalone desktop game. Follow [tool setup](README.md#install-the-tools), including native physics and the GPU provider.

1. In the Project Hub choose **New project → Crate Room · third-person 3D**. Name it `my_room`, choose a projects directory, then **Create & Open**. Or run `sprout game new my_room --starter third-person --engine "/path/to/Sprout"` from your projects directory.
2. Press **Play**. Walk with the arrow keys, jump with Space and kick with Enter. Push a crate onto the plate. The door lifts while a crate touches the plate; walk through the exit. Look for **out of the room** in the log.
3. Stop Play. In the Scene tree find **Door**. Its rigid body is kinematic: the game sets a velocity rather than teleporting it. In its **Door** component increase the opening speed slightly, save, then play the puzzle again. Restore the original value before the baseline route below.
4. Open `src/room.ct`. The `weigh` system listens for `ContactStarted` and `ContactEnded` and counts crates against a sensor. The `open` system runs **after** it and changes the door velocity. The `follow` system moves the separate camera relative to the walker. Try changing its view offset; no collider needs to change.
5. The crate and lamps use GLB files in the copied `art/` directory, and the walls use texture maps from the same directory. Keep these files with the scene when moving the project. Restoring the default `src/room.ct` does **not** reset any scene edits.
6. Export with **File → Export…**, or from the parent directory:

```sh
sprout export desktop --project-root my_room --output my-room.zip --json
```

Unpack the complete archive and launch the game on the same supported OS. The project is yours to edit; the exported ZIP is what you share with a player.

## Make a live change

Start Play and move the walker away from its starting point. In `src/room.ct`, find `steer` and change `push.scaled(walker.speed)` to `push.scaled(walker.speed * 0.5)`. Save the source while the window is open. After the rebuild, the same character should move at half speed from its present position, not restart the room. Restore the expression and save before trying the original route. Changing a system’s behavior takes effect on its next invocation; changing a component’s default does not replace values in a running world.

## Verify the unmodified puzzle

From the engine checkout, with Jolt on the link path:

```sh
carrot run packages/script_host --example play_physics --locked -- "/path/to/my_room"
```

The runner uses the actual scene, character controller and Jolt world. It kicks the nearer crate, checks that a wall blocks movement, pushes another crate onto the plate, checks that the door opens, and verifies that the **Room** resource reports an escape. It swaps in a second build during play. This is a headless gameplay test, not a claim about a physical display.

[Back to the guide](README.md) · [2D tutorial](cliff-hop.md)
