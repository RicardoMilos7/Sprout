# Sprout input persistence

Optional native host adapter: project defaults and per-user changes for
[`sprout_input`](../input). The portable game package never needs filesystem
access. Studio and standalone native game hosts use the same public store.

```carrot
use sprout_input_io.Bindings

// root contains input.sprout.json; game_package contains carrot.toml.
let mut files = Bindings.open(root, Option.Some(game_package.to_string()))
let mut resolved = files.active().compile().unwrap()
match files.rebind("jump", "key.Space", "key.KeyE") {
    Result.Ok(active) => resolved = active.compile().unwrap(),
    Result.Err(why) => println("Controls unchanged: {}", why),
}
```

Choose explicit paths with `Bindings.paths(project_path, user_path)` when
the OS or embedding app chooses storage. Begin with `files.warnings` to report
any read errors. `files.base` holds the project's authored map, not the
player's overrides. `save_project` is an explicit authoring operation;
`rebind` changes the user's private settings only.

`kept(name)` and `keep(name, text)` read and write a small file of the player beside those settings.
The hosts keep the places of a game's windows there, in `windows.json`.

Read the [game input guide](../../docs/game-input.md). Run `carrot test
packages/input_io --offline` to exercise real disk restart, independent
namespaces, merging new project defaults and corruption/invalid input.
