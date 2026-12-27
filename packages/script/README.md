# `sprout_script`

Write game code in Carrot, attach it to scene entities, and edit it while the
game runs. It has no `unsafe` in game code and no window, GPU or file access.

A script is a struct. Its fields are the settings a scene can change, and the
state that survives a reload.

```carrot
priv use sprout_script.{Game, Message, Script, Scripts}

fn scripts(): Scripts {
    let mut all = Scripts.new()
    all.add("torch", || Torch { fuel: 10.0, radius: 2.0 })
    all
}

struct Torch : Serialize, Deserialize {
    fuel: f32,
    radius: f32,
}

Torch : Script {
    fn start(&mut self, game: &Game): Result<()> {
        game.every(1.0, "burn")
        Result.Ok(())
    }
    fn message(&mut self, game: &Game, message: &Message): Result<()> {
        if message.name.as_str() == "burn" {
            self.fuel -= 1.0
            if self.fuel <= 0.0 {
                game.remove_me()
            }
        }
        Result.Ok(())
    }
}
```

`start`, `update`, `message` and `stop` are all optional. Returning an error,
for example `return fail("no player to follow")`, stops that one script and
reports its entity and frame. A panic is a bug and ends the process running the
scripts.

## What `Game` offers

| Need | Methods |
| --- | --- |
| Time | `dt`, `time`, `frame` |
| This entity | `me`, `name`, `position`, `set_position`, `shift`, `rotation`, `set_rotation`, `turn`, `scale`, `set_scale`, `set_color`, `set_visible`, `remove_me` |
| Other entities | `find`, `tagged`, `nearest`, `parent`, `children`, `exists`, `has_tag`, `name_of`, `position_of`, `distance_to`, `move_entity`, `spawn`, `remove` |
| Controls | `stick`, `held`, `pressed`, `released` |
| Messages and timers | `send`, `broadcast`, `after`, `every`, `cancel` |
| Shared numbers (score, lives) | `value`, `set_value`, `add_value` |
| Chance and output | `random`, `random_between`, `log`, `warn` |

An `Area` node sends `entered` and `left` to its own script and to its parent's, with
the other entity in `message.from`. It notices Actors or, once its tag is set,
objects with that tag. A `Timer` node sends its message the same way.

Each frame runs `start` for new scripts, then messages and timers, then
`update`, then removals. Scripts run in entity order. The same seed, input and
frame times give the same result.

`stick` follows the arrows, WASD and a controller's left stick in Studio's
[game window](../../editor/README.md#the-game-window), which also lists the names of
the keys and buttons. Prefer `game.log` to `println`: it says which entity spoke.

## Testing without an engine

`Stage` runs scripts headlessly: build a list of `Placement`s, call `tick`, and
look at `bodies()` and `value()`. The [sample](../../games/script-demo) tests its
rules this way.

## Reloading

`Stage.save` and `restore` move a running game into new code. A field that
changed while playing keeps its value. An untouched field takes the new code's
default, so tuning a number in the source takes effect. Fields that were removed
or changed type are reported as warnings.

`guest_open`, `guest_call` and `guest_close` are the C boundary used by
[`sprout_script_host`](../script_host). `sprout script new` generates the glue.
