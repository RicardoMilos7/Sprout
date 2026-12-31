# Make your first Sprout game

Make a playable project of your own, change a rule, and give someone a desktop build. Start with [Cliff Hop (2D)](cliff-hop.md) or [Crate Room (3D)](crate-room.md). To learn how game code is built, write [Firefly Night](firefly-night.md) from an empty file. Both use the same scene, components and systems in Studio, the headless game runner and the exported application.

## Install the tools

Sprout is currently built from source. There is no signed public Studio installer at this revision. Use a supported development desktop: Windows x64, Linux x64, or Apple Silicon macOS. A player of your exported ZIP does **not** need the development tools.

1. Clone the [Sprout repository](https://github.com/RicardoMilos7/Sprout), then follow [Developing Sprout](../development.md#get-the-right-compiler). Check `carrot --version` against the commit in `toolchain/carrot.json`; the version number alone isn't enough.
2. Build the [native physics libraries](../../packages/physics/README.md#native-setup); keep their `stage/lib` directory in `LIBRARY_PATH` (Linux/macOS) or `LIB` (Windows). Both tutorials use real collision.
3. For a window and for export, set `CARROT_WGPU_LIBRARY` to the [pinned GPU provider](../../spikes/viewport/README.md). Linux/macOS also need the OpenSSL headers/libraries described in the development guide.
4. From the Sprout checkout run `carrot install --path cli --locked --no-modify-path`. Put your Carrot home’s `bin` on PATH and check `sprout --help`. To start Studio, run `carrot run editor/desktop --locked` from the checkout. The first screen is the Project Hub.

## Choose a starter

In **New project**, choose the name and parent directory, select a starter, and click **Create & Open**. Pick a **new** folder, not a clone of the engine. Each starter has its own editable source: changing a game does not edit the installed example.

| Hub choice | CLI ID | What you can do immediately |
| --- | --- | --- |
| Cliff Hop | `platformer` | Jump and ride a lift to carry six coins to the flag. |
| Seed Run | `top-down` | Steer around a beetle, collect two seeds, and escape. |
| Crate Room | `third-person` | Walk in 3D, put a crate on a plate, and go through the open door. |
| Empty game | `empty` | Press Play: a startup system logs once, with no objects in the scene. Add an object and attach its example `Marker` component. |

Your new folder includes `Sprout-LICENSE.txt`, copied from the version of Sprout that supplied the starter. That notice covers the supplied Sprout code, not any original code you add. Seed Run’s audio has its own notice in `sound/LICENSE.txt`; keep it with those assets. [What your game has to include](../third-party-notices.md#what-your-game-has-to-include) says which notices go along with a finished game.

The Garden Starter and 2D Tile Map choices are also available as authoring scenes. They are not these component-based starter games.

To create the same game without the Hub, open a terminal in your own projects directory. Replace the engine argument with the actual Sprout checkout. Use a lowercase identifier for the CLI’s new folder, e.g.:

```sh
sprout game new my_game --starter top-down --engine "/path/to/Sprout"
sprout game list my_game
sprout game run my_game --stick 1,0 --frames 120 --json
```

Look for the `escaped after` log and `Score.seeds = 2` in the final values. The empty starter should instead log `The empty game is ready.` once. The CLI with **no** `--starter` still creates the original single-object Mover example.

## What to open next

- [Build Cliff Hop](cliff-hop.md) · [Build Crate Room](crate-room.md)
- [Firefly Night](firefly-night.md): components, systems, a resource, an event, order, a state and a test, one file at a time.
- [How the game fits together](gameplay.md): data, schedules, tests, and a glossary for Bevy, Godot or Unity developers.
- [Deterministic simulation](deterministic-games.md): fixed-point arithmetic, seeded streams, and cross-machine replay checks.
- [Coming from Bevy, Godot or Unity](other-engines.md) · [First-use release checklist](first-play.md)
- [Game API with real code](../../packages/game/README.md) · [Play and persistence tests](../game-testing.md) · [Studio guide](../../editor/README.md)
- The [versioned website build](../guide-site.md) bundles the searchable API and both tutorials at the same release.
- Generate the searchable reference from *your* source revision: `carrot doc packages/game --serve` from the engine root, or use `carrot doc packages/game -o game-api` to keep static HTML offline. Open the search field and try `Query`, `Commands`, or `Transform`.
