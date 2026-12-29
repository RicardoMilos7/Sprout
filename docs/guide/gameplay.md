# Read a Sprout game

This page helps you read a game that exists. To write one from nothing, follow [Firefly Night](firefly-night.md).

Start with `my_game/src/`, not the generated `lib.ct`. The scene records which objects exist and what components they start with. Carrot files define what those components mean during Play.

| In a game | Where to see it |
| --- | --- |
| **Entity:** an object ID. A name is a label, not a unique identifier. | The two objects named **Seed** in the Seed Run scene. |
| **Component:** typed data attached to one object. Mark a struct `#[component]`. | `Hopper.spring` changes the jump of one character. |
| **System:** a function whose parameters declare what it reads and writes. Mark it `#[system]`. | Cliff Hop’s `steer` queries characters with both a controller and Hopper and reads input. |
| **Resource:** a value for the whole game. Use `Res<T>` to read, `ResMut<T>` to change it. | `Score` counts all collected coins; there is not a score component on every coin. |
| **Event:** a message about something that happened. Readers handle observations; commands change the world. | An `Entered` at a coin lets `collect` increase the score and request removal of that coin. |
| **Schedule:** use a phase for when to run, or an explicit dependency such as `#[system, after("weigh")]`. Do not rely on filename order. | In Crate Room, `weigh` updates the plate before `open` asks whether a crate is on it. |

**Coming from another engine?** See the [Bevy, Godot and Unity guide](other-engines.md) for a step-by-step comparison using Crate Room and Cliff Hop.

## Test at the right level

1. **Rules:** use `carrot test <game-folder>`. Seed Run’s `src/play_tests.ct` constructs a small Stage and checks the winning, losing and cleanup cases.
2. **Authored scene and generated bindings:** run `sprout game list <game-folder>` and `sprout game run <game-folder> --frames 120 --stick 1,0 --json`. A catalog entry is not proof that the entity in your scene actually has the component. Inspect the final body/resource values and the game's own logs.
3. **Physics and code replacement:** run the route in the [2D](cliff-hop.md) or [3D](crate-room.md) tutorial from the engine checkout. These use the actual native game library rather than a hand-built test stage.
4. **Player experience:** export, move the ZIP to a clean machine, unpack and play. Keep device/window, accessibility and performance observations separate from a headless test.

## Troubleshooting

- **No game code is found:** select the folder containing `carrot.toml`, `src/` and `scene.sprout.json`. Check the first compiler diagnostic. Do not hand-write replacement glue.
- **Physics fails to link:** check the [native setup](../../packages/physics/README.md#native-setup). Keeping only a compiler on PATH does not install Jolt. Build for the host architecture and set the library path in the environment that starts Studio.
- **A project moved between computers:** the generated manifest points at your local engine’s `packages/game` and, for physics, `packages/game_physics`. Update **both** dependency paths for the new checkout. Building an exported ZIP does not make the *source* package independent of its SDK.
- **Output already exists:** export under a different name. Use `--replace` only if you intend to overwrite the previous ZIP.

[Game API examples](../../packages/game/README.md) · [Project Hub](../../editor/README.md) · [Guide home](README.md)
