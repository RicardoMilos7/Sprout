# Keep items, units and levels in data files

What many things share, such as the kinds of items, crops or enemies, does not belong in code or
in every scene. Mark a struct with `#[data]`, and its entries are files of the project: change them
in Studio's **Data** panel or by hand, while the game runs.

Open `games/data-demo` in Studio and press **Play**. Its grounds and crops are data files, and the
island itself is a picture.

![An island made of data files](images/data-island.png)

## Say what an entry is

```carrot
priv use sprout_game.{Data, DataId, Log, Pick, Query, component, data, edit, system}

/// Something that grows and is sold.
#[data]
struct Crop {
    title: String,
    #[edit(pick: Pick.Color)] tint: u32,
    #[edit(min: 0.5, unit: "s")] seconds: f32,
    price: i32,
    /// What it turns into when nobody picks it.
    becomes: DataId<Crop>,
}

#[component]
struct Field {
    crop: DataId<Crop>,
}

#[system]
fn count(fields: Query<&Field>, crops: Data<Crop>, log: Log) {
    let mut worth = 0
    for field in fields.iter() {
        if let Option.Some(crop) = crops.get(field.crop) {
            worth += crop.price
        }
    }
    if crops.changed() {
        log.info(format("{} kinds of crops, {} coins on the fields", crops.len(), worth).as_str())
    }
}
```

| Of `Data<Crop>` | Gives |
| --- | --- |
| `get(id)` | The entry, or nothing for the empty id |
| `find("wheat")` | The id of a name |
| `all()`, `ids()`, `len()` | Every entry and every id, in the order of files and lines |
| `changed()` | True in the first frame and after a file changed |

- A `DataId<Crop>` is as cheap to copy as a number. Scenes, saves and data files hold it as the
  entry's name.
- Fields can be numbers, text, `bool`, `Vec3`, enums, structs, `Option`, `List` and ids of any data
  type. `#[edit(…)]` means the same as in the [Inspector](../packages/game/README.md).
- Views get `Data<Crop>` as well, and are made again when it changed.

## Write entries

Any file below `data/` that ends in `.data.json` holds entries of one type. A type can have many files.

```json
{
  "type": "Crop",
  "entries": {
    "wheat": { "title": "Wheat", "tint": "0xe8c65a", "seconds": 4, "price": 3 },
    "weeds": { "title": "Weeds" }
  }
}
```

A field that is left out has the value of the struct's `Default`, or else zero, `false` or nothing.

**All mistakes are told at once**, each with its file and line: fields that do not exist, values of
another type, names used twice, and ids of entries that are missing, also those in components and
resources of a scene:

```text
data/crops.data.json:8: Crop wheat: there is no field prize; it has: title, tint, seconds, price
```

A game starts with what is right. While it runs, a changed file is taken over within a second; if
anything is wrong with it, the game keeps the data it had. An export with a mistake is refused.

## The Data panel

![The Data panel](../editor/studio-data.png)

**View → Data** (Ctrl+5) lists the entries of each type.

- **Search** looks in names and values. The field below it names a new entry.
- Turn on **Pick several entries** to change them together. A field where they differ says so.
- Long lists in the Data panel and Inspector show 20 items per page. Search by an item's value
  or exact index, or use the arrow buttons to reach every row. Edits still target the original index.
- `Map<String, T>` fields have separately editable keys and values. Renaming a key
  keeps its value, and duplicate keys are refused. Top-level `Set<T>` fields support
  adding and removing members without an order or duplicates. Sprout serializes
  those sets as arrays, even on a compiler whose standard Set has no JSON serializer.
- Standard Carrot enums with payloads show typed fields for the chosen variant in both panels.
  Switching back restores the current session’s draft for each selected object or row. Custom
  serialization (such as `#[tag]`) uses an authored JSON field instead of guessed controls.
- While a game plays, these controls change its live values through the runtime poke path without
  changing the edited scene or its Undo history. A live Set keeps the game’s sorted member order
  when shown before the next inspection report.
- `#[edit(min: ..., max: ...)]` bounds what Studio writes. Game code can set other values.
- Every change is written at once, so a playing game shows it. **Undo** takes it back, unless
  another program changed the file since.
- **Used by** lists what names the entry: other entries, objects and resources of every scene and
  prefab, typed event payloads in screens and widget pieces, and text in the code that is exactly
  its name. Renaming an entry updates typed `DataId` references in data, scenes, prefabs, screens
  and widget event payloads, including unsaved edits in the current scene. Plain text, screen
  bindings and code strings are unchanged. Check the Console for code literals to review by hand.
- Mistakes are listed without building the game. Click one to open its line.
- Select an entry, give its sheet a new `data/*.data.json` path and choose **Move file**.
  The original folder or an existing destination folder may be used, but the destination
  must not already contain a file. Entry identities do not change, and **Undo** moves
  the exact same file back if neither path has been changed. Code literals that name the
  old file path are listed with file and line for review; they are not rewritten.

## Review a rename from the terminal

From the project's parent directory, review the files and code mentions before changing them:

```sh
sprout game rename-data ./my-game --data-type Crop --old-entry wheat --new-entry barley
sprout game rename-data ./my-game --data-type Crop --old-entry wheat --new-entry barley --apply
```

The first command never writes. Add `--json` for a script-readable report. The apply command
compares the files against their observed contents before writing and refuses a missing or
conflicting file. Only data entry names and typed references change, including typed `DataId`
fields of screen events; the command does not rewrite arbitrary screen bindings or code strings.
In Studio, undo the rename before undoing older scene or data edits that used it.

To rename a data file instead, use `--old-file` and `--new-file`:

```sh
sprout game rename-data ./my-game --old-file data/crops.data.json --new-file data/produce.data.json
sprout game rename-data ./my-game --old-file data/crops.data.json --new-file data/produce.data.json --apply
```

This is the same checked no-overwrite move as **Move file**. Code literals that name the old
path are listed with file and line, and are not rewritten.

A component with a `DataId` field offers the entries in the Inspector.

## Read other files

`Files` reads anything else below `data/`, for formats of your own:

```carrot
priv use sprout_game.{Files, Log, system}

struct Colour : Deserialize {
    colour: String,
    ground: String,
}

#[system]
fn read_map(files: Files, log: Log) {
    if !files.changed() {
        return
    }
    match (files.picture("data/island.png"), files.rows<Colour>("data/colours.csv")) {
        (Result.Ok(map), Result.Ok(colours)) => log.info(
            format("{} by {}, {:08x} in the corner, {} colours", map.width, map.height, map.at(0, 0), colours.len())
                .as_str(),
        ),
        (Result.Err(why), _) | (_, Result.Err(why)) => log.warn(why.as_str()),
    }
}
```

| Of `Files` | Gives |
| --- | --- |
| `text(file)`, `bytes(file)` | The whole file |
| `table(file)` | A CSV table with `get(row, column)` and `number(row, column)`; `split: ';'` for others |
| `rows<T>(file)` | Its rows as values of a struct |
| `picture(file)` | `width`, `height` and `at(x, y)` as `0xrrggbbaa`, from PNG, JPEG, WebP and others |
| `list("data/maps")` | The files in a folder |
| `changed()` | True in the first frame and after any file below `data/` changed |

Reading takes time: do it when `changed()` says so and keep what you made of it in a resource.

## Limits

- 10,000 entries in 20 files start in 85 ms on the reference PC in an optimised build, and in
  0.3 s in a debug build. A change in the Data panel then takes 0.1 s.
- An entry's name is at most 48 bytes: a to z, A to Z, digits, `_`, `-` and `.`.
- Files other than entries can be up to 256 MiB each.
- Games in a browser have no `data/` folder yet.
- The game cannot write to `data/`.

## Allow player content mods

A linked native player reads `sprout.mods.json` from the project's root. If it is absent, all
mod types are disabled. The project author chooses exactly which kinds are allowed, for example:

```json
{"allowed":["Data","Text","Picture","Model","Sound","Scene"],"enabled":["autumn"]}
```

A mod is `mods/autumn/` with `mod.sprout.json` and a `content/` folder, or `mods/autumn.zip`
with those entries. The manifest declares its name, exact version, requirements and every file:

```json
{
  "id":"autumn", "name":"Autumn Market", "version":"1.0.0",
  "requires":[{"id":"market-base","version":"1.0.0"}],
  "files":["data/items.data.json","data/locales/en.json","art/market.png"]
}
```

Dependencies mount before their dependents. For the same path the last valid provider wins.
Mod data is read from memory without writing the project or extracting ZIP files to disk.
The engine binds ordinary-file reads and ZIP size limits to the opened descriptor; a ZIP
reader cannot consume bytes appended beyond the originally admitted file size.
Use regular image assets, self-contained GLB models, and bounded mono/stereo PCM16 WAV clips.
The allowlist does not include scripts, executables, shaders, symlinks or paths outside the project.
Malformed plans are reported; the original project can still start. The native `Playing` host
can query `mounted_mods()` and queue a selection with `switch_mods()`. That selection restarts
play only if the new scene and typed data validate; it does not rewrite `sprout.mods.json`.

Ordinary progress and campaign saves remember the exact mod versions and content in mount order.
A missing or changed mod is reported before loading makes any changes to the game.
The native save menu understands the original mod-wrapped progress files as well as campaign
archives. It checks the bounded receipt line without parsing the saved world; actually loading
still verifies the installed mod identities/content, the saved checksum and game schema.

**Native allocation check.** The same loose-mod dependency/permissions/healthy-root
fixture, with byte-identical test code, passed before and after the descriptor read
change on Linux x86-64 at Carrot `46770beb526b`:

```sh
carrot test packages/mods "loose mods enforce permissions" --metrics -j1
```

Successful heap requests were 681 → 693 (including opened-file metadata checks);
requested heap bytes were **2,401,726 → 44,094** (98.16% less), and the buffer-copy
counter was 8,364 → 8,340. The reader reserves only the admitted file size plus one
growth-probe byte instead of reserving a full chunk before reaching EOF. These are
allocation counters for this actual fixture, not peak resident memory or a
wall-clock/hardware-performance claim.
