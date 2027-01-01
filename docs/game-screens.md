# Screens of a game

A menu, a shop, a ledger, a map legend: anything with lists, forms and text is a **screen**.
It lies over the 2D or 3D picture. For a few fixed controls, such as a health bar, the
[`Screen…` nodes of a scene](game-hud.md) are simpler. Both can be open at the same time.

Open `games/screens-demo` in Studio and press **Play** to see both kinds of screen below,
`games/menu-demo` for a menu, settings and a sortable ledger that are only files, and
`games/realm-demo` for tables with thousands of rows.

## Made by a function

```carrot
priv use sprout_game.{Input, Place, Query, Res, Screens, Ui, component, event, system, view}

#[component]
struct Ware {
    name: String,
    price: i32,
}
Ware : Default {
    fn default(): Ware {
        Ware { name: "Seeds".to_string(), price: 3 }
    }
}
#[event]
struct Buy {
    ware: String,
}

#[view]
fn market(wares: Query<&Ware>): Ui {
    let mut rows = List<Ui>.new()
    for ware in wares.iter() {
        rows.push(
            Ui
                .row([
                    Ui.text(ware.name.as_str()).grow(),
                    Ui.button(format("Buy for {}", ware.price).as_str()).sends(&Buy { ware: ware.name.clone() }),
                ])
                .key(ware.name.as_str()),
        )
    }
    Ui.column([Ui.text("Market").size(22.0), Ui.scroll(Ui.column_of(rows)).height(200.0)]).width(360.0).at(
        Place.Center,
        Place.Center,
    )
}

#[system]
fn open_market(input: Res<Input>, screens: Screens) {
    if input.value.pressed("market") {
        screens.toggle("market")
    }
}
```

- The screen has the name of its function. Its parameters are those of a system, but it can
  only read: a view that asks for `ResMut`, `Commands` or an event is refused before the game
  starts.
- It runs while the screen is open and only when something that it reads changed. An open
  screen that nothing touches costs nothing.
- `sends` names the event of a button. For an input, check or slider, `into:` names the field
  that gets the new value: `Ui.input("").sends(&Rename { name: String.new() }, into: "name")`.
  Any system hears it with `EventReader<Rename>`.
- Give each row of a list a `key`. Then a row that moves keeps its focus and what was typed
  in it.
- In a row, give the longest text `grow()`: it takes what the others leave, and wraps.

A system can also make a screen itself, with `screens.show("note", Ui.text("Saved"))`.

## Held in a file

`screens/NAME.screen.json` in the project is the screen `NAME`:

```json
{
  "version": 1,
  "root": {
    "kind": "Column",
    "set": [{ "At": ["Center", "Center"] }, { "Gap": 10 }],
    "items": [
      { "kind": "Text", "set": [{ "Text": "You have {Purse.coins} coins. Today: {wares}." }] },
      { "kind": "Button", "key": "begin", "set": [{ "Text": "Go" }, { "Sends": { "event": "Begin" } }] }
    ]
  }
}
```

Three kinds of names need no code, and the screen changes when what they name changes:

| Name | Is |
| --- | --- |
| `{Purse.coins}` | A field of a resource |
| `{Hero.Health.hp}` | A field of a component of the entity named `Hero` |
| `{Crop.wheat.price}` | A field of the [data entry](game-data.md) `wheat` of type `Crop` |

An element with `Each` is there once for each row of a list, and the fields of the row are its
values. A list named after a data type, such as `"Each": "Crop"`, has a row for every entry;
`{entry}` is the entry's name and makes a good `key`. Give an entity that a screen names a name
of its own: of several with one name, one is taken.

Everything else is given by a system: `screens.set("welcome", "wares", "Seeds, Pots")` a value,
and `screens.fill("ledger", "accounts", &rows)` a list. `ValueFrom`, `OnFrom`, `EnabledIf` and
`VisibleIf` take the name of a value. Open a screen with `screens.open("welcome")`; a value is
set after that.
Studio's **Repeat from example lists** creates the same `Each`/table `each`
settings from actual loaded sample rows. Choose a stable field that has a unique,
nonempty value in each example row. An authored table has only one template row:
the game fills and sorts the supplied list, with `NumberFrom` for numeric fields
and ordinary `{field}` captions for the others. Examples determine the authoring
schema; the running game's rows must still provide these fields.

The [Screens workspace in Studio](../editor/README.md#author-game-screens-in-studio)
works directly on these files. Its development **Design** mode uses the actual
mounted Player widgets for selection and drag targets, and **Interact with
preview** restores the ordinary runtime widgets without starting game code.
Palette insertion, nested relocation and snapped resizing use the same
transaction and undo history as headless commands. Use the independent preview
scale and theme switches to exercise 75–200% UI scale, high contrast, and both
accessible palette alternatives without changing the project's theme file. The document remains
unchanged until **Save**. When Studio is running a native game, **Save** refreshes its authored screens
and pieces through the game's own retained screen renderer. The watcher runs
outside the drawing thread and compares complete bounded file contents, not
just timestamps. It validates the whole screen book (including shared pieces,
markup and already-open bound views) before publication. A changed open file
emits only a retained `Change`; unchanged files stay mounted, deleted file-backed
screens close, and malformed edits leave the previous accepted book running with
an error in Studio's console. This also works while paused, without a simulation
step, restart, or change to the frame counter. The separate unsaved designer
preview is not a running-game edit until Save publishes it.

**Link to game values** offers the fields of resources, of the components of named entities
in the saved scenes and prefabs, and of data entries, and shows only what fits the element.
The preview shows the values of the data files, and repeats over a data type without example
input. After a change to a scene, **Refresh files** reads it again.

The settings of the chosen element follow it: its tooltip; whether a window blocks the rest and
can be closed; the title, kind and series of a chart; and for a table its columns (title,
width, what the template row shows, whether the player sorts by it), search tools and wrapping;
and for a text its rich markup. The root of a screen can be anchored to any side, corner or the
middle. **Properties JSON** holds every other setting.

**Broken links** lists every linked field that the game no longer has, or that has a type the
element cannot show, with the element's place in the tree; choose one to go to it.
**Game theme** sets `data/ui/game-theme.json` (palette, font, high contrast, reduced motion,
scale and tokens). It is saved at once, and only when the game can load the result.

The development shared-library screen-refresh request uses Stage ABI **16**;
rebuild old game libraries. The ordinary packaged runtime does not watch developer
screens. The `live_screen_refresh` editor-play example exercises a real native
game library, paused update, bad-file refusal and recovery:

```sh
carrot run packages/editor_play --example live_screen_refresh --locked -- packages/game
```

This scanner refuses aliased or inaccessible project files, limits the complete
book to 384 files and 16 MiB including markup, and leaves the last accepted book
in use on an oversized or failed read.

### Open and close screens without game code

Select a button or editable control in Studio and use **Navigate on press or
change**. The target picker lists authored screen files and declared game views;
choose **Open**, **Close**, or **Close this screen**. A navigation action is a typed
alternative to a game event, not an event with a reserved magic name. It cannot
carry event payload fields or an OS path. The game validates the declared target
and existing screen limit; unknown targets are refused with a diagnostic. Opening
an already-open screen and closing an already-hidden declared screen are
idempotent. Explicit close hides the view like `screens.hide` (it does not
synthesize a separate window-close callback). The key, typed input and position
of unchanged screens remain retained. **Clear action** removes the selected action.

The same action can be authored in Carrot or a screen document:

```carrot
Ui.button("Details").navigate(ScreenNavigation.Open("details".to_string()))
Ui.button("Back").navigate(ScreenNavigation.CloseCurrent)
```

```json
{ "kind": "Button", "key": "details", "set": [
  { "Text": "Details" },
  { "Sends": { "event": "", "navigation": { "Open": "details" } } }
] }
```

Ordinary event notes omit `navigation` and retain their prior JSON representation.

### Reusable widget pieces

Select a group or widget in Studio and use **Save selection as piece** under
**Reusable widgets**. Enter a unique name first. The definition is saved as
`screens/pieces/<name>.piece.json` separately from the screen, without replacing
an existing definition. Insert a named piece into another screen; it stays a
reference, not a copied subtree. The inspector exposes its declared parameters,
accepts typed overrides on Enter, and can reset an override to the default.
The ordinary layout properties apply to the instance root. Screen Undo/Redo
changes the instance, not the shared file. Refresh files reloads definitions and
rebinds the draft preview; save the screen to ship changes. Invalid definitions
show a diagnostic rather than leaving an interactive stale preview.

For nested parameters, author a piece document such as `screens/pieces/stat.piece.json`:

```json
{
  "version": 1,
  "root": {
    "kind": "Column",
    "set": [{ "Pad": 8 }],
    "items": [{ "kind": "Text", "set": [{ "Text": "Balance" }] }]
  },
  "parameters": [{ "name": "caption", "at": [0], "setting": { "Text": "Balance" } }]
}
```

A screen can now refer to it in a child's slot, with a stable caller-owned key:

```json
{
  "kind": "Column", "key": "treasury",
  "set": [{ "Part": { "name": "stat", "values": [{ "name": "caption", "value": "{Purse.coins} coins" }] } }]
}
```

A parameter's setting declares its type/default and `at` is a zero-based child
address (`[]` means the root). String overrides preserve resource links and
localization keys; numbers are decimal (colors are `0xrrggbbaa` represented as
an unsigned decimal integer), and booleans accept only `true`/`false`. Studio
exposes existing root settings when it creates a piece; nested parameters can
be declared directly in the definition. Piece files are not openable screens.
Desktop and browser exports use the guest's same bounded resolver; expanded
picture assets are included automatically. Missing, duplicate, cyclic, oversized
or invalid overrides are rejected rather than evaluated as code. The library is
limited to 128 definitions, each up to 1 MiB (8 MiB library budget); expansions
retain the ordinary 10,000-element, 32-level, 4 MiB limits.

## Elements

`column`, `row`, `stack`, `grid`, `scroll`, `text`, `picture`, `button`, `input`, `check`,
`slider`, `bar`, `space`, `table`, [`choice`, `tabs`](#menus-choices-and-tabs) and
[`window`](#windows-and-dialogs). Each can have a [tooltip](#tooltips), a
[menu](#menus-choices-and-tabs), a width, height, share of the room (`grow`), gap, padding, alignment, letter size, colours, round corners, a text for screen readers (`spoken`)
and a hint. In a row, `Align(Fill)` makes all equally tall. Sizes are in logical pixels. A screen has at most 10,000 elements, 32 screens can
be open, and one that was opened later is in front.

## Tables, lists and trees

```carrot,ignore
#[view]
fn ledger(realm: Res<Realm>, kept: KeptRows): Ui {
    let mut table = Table.new([
        Column.new("Province", 150.0),
        Column.number("Gold", 80.0),
        Column.new("Unrest", 110.0),
        Column.new("Order", 100.0).fixed(),
    ]).many().tooled()
    for land in realm.value.lands.iter() {
        table.put(kept.row(land.name.as_str(), &land, || TableRow.new(land.name.as_str(), [
            TableCell.text(land.name.as_str()),
            TableCell.number(land.gold).color(if land.gold < 0.0 { 0xff8a7aff } else { 0x8fd694ff }),
            TableCell.bar(land.unrest),
            TableCell.button("Recruit", &Recruit { land: land.id }),
        ])))
    }
    Ui.table(table).key("lands").grow().sends(&Choose { lands: .new() }, into: "lands")
}
```

The game says what is in the table. The rest belongs to the player and happens without the game:

- **Sort** with a click on a title, and by more columns with Shift. `fixed()` columns cannot be
  sorted by. `sorted(column, down)` is the order at first. Text that looks like a number sorts as
  one with `sorted_by`.
- **Search, hidden columns:** `tooled()` puts a search field and a list of the columns above it.
  The edge of a title makes its column wider. The titles stay while the rows scroll.
- **Select** one row, or with `many()` several with Shift, Ctrl or Space. `sends` tells the game
  the key of the row, or a list of all keys. `opening(&event, "field")` is sent for a double click
  or Enter.
- **Trees:** `TableRow.new(…).under("key of the row above")`. `closed()` folds them at first. A
  search opens what it finds.
- `Table.list(width)` is one column without a title.

A cell has text, a number, a `bar` from 0 to 1, a `picture` with words, or a `button` that sends
an event, and can have a colour and other words for screen readers (`spoken`). `TableCell.number`
sorts by its value and is written with as many digits as you say.

Give every row a key that stays its own. Selection, focus, folded rows and the place in the table
follow the keys when rows come, go or change. Give the table a height or `grow()`: only the rows
that can be seen are laid out.

**Screen readers** get the rows that are laid out, with their columns and what is selected. A
table also says how many rows it has in all and which one each row is, and a tree its levels and
what is folded. A list and a tree of one column without a title say no number of rows.

**Keys:** the arrows, Home, End and Page Up and Down move a cell; Space selects, with Shift a
range; Enter opens, presses a button in the cell, or sorts by the title. Left and Right fold and
unfold a tree. Tab leaves the table.

**In a file**, a list that a system gives with `screens.fill` fills the rows:

```json
{ "kind": "Table", "key": "lands", "set": [{ "Height": 300 }], "table": [{
  "columns": [{ "title": "Province", "width": 150 }, { "title": "Gold", "width": 80, "side": "End" }],
  "each": "lands",
  "rows": [{ "key": "{id}", "cells": [{ "text": "{name}" }, { "looks": [{ "NumberFrom": "gold" }] }] }]
}] }
```

**Original reference-machine baseline**, before progressive opening and dirty-key merging,
with 10,000 rows and 12 columns (release build, Radeon RX 7800 XT, 1920×1080,
[table_speed](../packages/player/examples/table_speed.ct) and
[day_speed](../games/realm-demo/examples/day_speed.ct)):

| | |
| --- | --- |
| A frame that scrolls | 1.2 to 1.6 ms with the picture, 99 % below 2.6 ms |
| Sort, or a letter in the search | 3 to 5 ms |
| A frame of the game in which nothing changes | 1.4 ms |
| A day that changes 400 rows | 8 ms in the game |
| To open it | about 0.15 s, once |

`KeptRows` makes that day cheap: `kept.row(key, &value, || …)` only makes a row again when
`value` is another one. Without it, the same day costs 58 ms. The function may use nothing else
that changes, so put all of it into `value`: `&(land.gold, owner.clone())`. A view with two
tables takes a `KeptRows` for each. Below some thousand rows, `table.add(TableRow.new(…))` is
enough.

For a stable array of records that already maintains explicit revisions,
`kept.numbered(id, revision, |key| ...)` avoids serializing the value and
formatting its key on a cache hit. The number becomes the decimal row key.
Bump the revision when anything the view reads for that row changes. Use
`row` if you cannot account for every dependency. A reordered item falls
back to recreating its row rather than showing another item's data.

For a large, stable numbered data set, `KeptRows.numbered_rows` takes the
whole typed slice, a revision reader, a budget of **previously unseen** rows
per refresh, and one row factory. It returns the currently materialized
prefix; render a loading counter while it is shorter than the source.
The framework schedules subsequent refreshes even if no resource changed.
Already-present dirty rows update immediately; increase the record revision
whenever any cell dependency changes. The realm demo builds 256 new rows
per simulation frame, and its daily updates edit exactly 400 distinct rows.

```carrot,ignore
table.rows = kept.numbered_rows(
    lands,
    |land: &Land| land.revision,
    256,
    |i: usize, land: &Land, key: str| TableRow.new(key, [
        TableCell.text(land.name.as_str()),
        TableCell.number(land.gold as f64),
    ]),
)
```

On Linux x86-64 Release at exact Carrot `21d84931de7f`, the native
`carrot run games/realm-demo --example day_speed --locked --release -j1`
workload measured a **3.30 ms** first frame, 19 further opening frames
with median **2.27 ms** and longest **3.65 ms**, and 400-row daily updates
with median **1.80 ms** and longest **2.18 ms**. The pre-change run on the
same host reported first frame **30.59 ms** and daily median/worst
**5.97 / 8.69 ms**; that earlier workload made 400 random picks which could
repeat a record, so the new 400-distinct-row run is a stricter workload.
The current exact-pin command also passed in strict mode with a **2.82 ms**
first frame, **2.63 / 6.83 ms** follow-up median/worst and **1.73 / 2.04 ms**
day median/worst (20 days). This measures the game Stage, not host layout,
GPU completion, physical display or the reference PC.

The Player keeps lowercase text and numeric sort keys for stable rows. It
refreshes keys only for changed and newly appended rows, then merges those
into the existing sorted order, preserving selection and scroll anchors.
The upgraded Carrot pin lets each keyed row retain only its cell descendants
with Radish `lazy_content`; moving geometry, zebra paint and semantics reconcile
normally. Plain top-of-table cell deltas can retain unchanged cell revisions;
structural, focused, wrapped, filtered, scrolled or asset changes conservatively
invalidate the whole table. Focusable cells are independent of sequential Tab
order: keyboard and assistive-technology focus can reach a specific mounted
cell, and Tab enters or leaves the ledger once. An input from a directly
focused cell carries its actual row and column rather than an old roving
cursor. At pin `46770beb526b`, ten native `table_tests` Driver regressions
passed including sorted movement, scroll overlap with unchanged cell IDs,
stripe changes, direct focus, Enter, and Tab/Shift-Tab out. This is a behavior
receipt, not evidence that every measured frame meets the reference budget.

`table_speed` opens a mounted 10,000 × 12 ledger in 40 bounded slices and
checks that only visible rows are laid out. Every slice includes validation,
packed JSON transport, retained layout, rendering submission and GPU queue
completion; it reports CPU submission and GPU-complete timings separately.
It also sends exactly 400 changed rows through the mounted Player in both
unsorted and edited-sort-column order. `day_speed` times the real Stage
while opening the ledger and during warm days. Both commands fail if an
opening frame exceeds 16 ms, or the warm day median exceeds 5 ms or longest
exceeds 16 ms. Use `-- --measure` to print results without enforcing these
reference-machine budgets. The mounted test's `--measure --quick` also
shortens the unrelated scrolling demonstration without reducing the 40
opening frames or the 35 warm-day iterations in either sort mode.

**On the reference card** (2027-01-01, Windows, Radeon RX 7800 XT, Direct3D 12,
1920×1080, OBS open), both commands passed in strict mode three times in a row:

| | |
| --- | --- |
| A frame while the table opens | 9 to 11 ms in the middle, at most 15.7 ms |
| A day that changes 400 rows, drawn | 3.3 to 3.5 ms unsorted, 4.4 to 4.5 ms sorted, at most 7.5 ms |
| The same day in the game alone | 1.8 to 1.9 ms, at most 2.5 ms |

Two things keep it there. A player draws a small table once before its first
picture (about 35 ms at the start), because the first draw of each kind of cell
builds what the card needs. And changed cells cross from the game to the player
in the same short form as whole rows.

```sh
carrot run packages/player --example table_speed --locked --release -j1
carrot run games/realm-demo --example day_speed --locked --release -j1
```

An earlier actual 1920 × 1080 native run, before the final moving-row wrapper,
on the cloud's **llvmpipe software GPU**
(Release, the earlier compiler pin, `-- --measure --quick`) transferred
4,754,725 bytes across all 20 opening frames and mounted at most 1,363
retained elements. Its opening CPU median/worst was 14.17/18.27 ms;
GPU-fenced median/worst was 14.21/38.83 ms. The 400-cell day results were
4.53/9.66 ms CPU and 4.96/15.03 ms fenced without sorting, and
5.29/9.02 ms CPU and 10.72/13.70 ms fenced while sorted on that changed
column. Three immediate repeats showed substantial timing variation while
other native builds were running (including fenced opening peaks 35–99 ms
and sorted daily medians 13–15 ms). This is a real mounted, linked and
rendered path, but **not a passing reference-PC timing receipt**. The
reference hardware was unavailable; run the strict command above there.

The final corrected wrapper was also linked and run against the same
software GPU: 20 slices, at most **35 mounted rows / 1,398 elements**, and
an explicit scroll-to-end assertion found the last appended row, `p9999`.
The final target was readable after rendering. In one report-only run, CPU
daily median/worst was **3.27 / 9.08 ms** without sorting and
**4.02 / 6.78 ms** with the changing sort column; GPU-complete median/worst
was **5.08 / 12.85 ms** and **8.60 / 31.04 ms** respectively. Opening
GPU-complete median/worst was **19.02 / 51.66 ms**. The CPU medians are
lower than the earlier sample, but shared-host variation prevents a
controlled speedup claim. A subsequent real strict run (no `--measure`)
correctly failed with exit **134** and `table budget exceeded`; its CPU
medians were 3.18/3.72 ms, GPU-complete medians 3.50/9.53 ms, and opening
worst 53.88 ms. The strict *gate* functions; reference-PC timing acceptance
is not established by these software-rendering runs.

## Text with colours, icons and links

```carrot,ignore
let marks = Markup.new()
    .icon("gold", "art/gold.png")
    .style("good", Piece.text("").color(0x8fd694ff))
Ui.rich(marks.read_with("[good]+{{n}}[/] [gold] from [link=land/7]**{{who}}**[/]", |name| {
    match name {
        "n" => language.value.short(12400.0),
        _ => player.name.clone(),
    }
}))
```

| Markup | |
| --- | --- |
| `[gold]` | an icon with this name, as tall as the line |
| `[good]…[/]` | a style with this name |
| `**…**`, `[b]`, `[u]`, `[s]`, `[big]`, `[small]`, `[#ff8a7a]` | bold, underlined, struck, larger, smaller, a colour |
| `[link=NAME]…[/]` | a link |
| `\[`, `\*` | the sign itself |

- **Icons and styles** of the project are in `screens/text.markup.json`. A game has them as the
  resource `Markup`, so take `marks: Res<Markup>` and `marks.value.read_with(…)`. In a screen file,
  `{ "Markup": "[good]+{Purse.coins}[/]" }` takes the place of `Text`.
- **Names of players are safe.** What fills a `{name}` is never read as markup. `Ui.text` and
  `Rich.words` read none at all.
- **A mistake** stays in the text as it was written, and the log says once what is wrong and in
  which screen.
- **From code** without markup: `Rich.new().add(Piece.text("Trade").bold().link("trade")).words(" …")`.
- **A link** is heard by every system with `EventReader<LinkPressed>`, and `Piece.sends(&event)`
  sends an event of your own. The player presses it, or reaches it with Tab and presses Enter.
- **Lines** wrap by the rules of Unicode. `.lines(2)` shows two at most and ends with `…`, and
  `.side(Place.End)` moves the text to the other side. Hebrew starts at the right by itself.
  Weighted System fallback uses the same native weight for measuring and painting;
  the native provider retains script coverage where it can supply the glyphs. A
  machine without native font providers still requires Carrot's provider-free
  multilingual fallback ([#2283](https://github.com/RicardoMilos7/carrot/issues/2283)).
- **In a table:** `TableCell.rich(…)`, or `{ "Markup": "…" }` among the `looks` in a file.
  `wrapping()` makes each row as tall as its text, and `following()` keeps a log at its end until
  the player scrolls up. Enter in a cell follows its first link.

```json
{
  "icons": { "gold": "art/gold.png" },
  "styles": { "good": [{ "Color": 2413204735 }], "bad": [{ "Color": 4287265535 }, "Bold"] }
}
```

A colour in a file is the number `0xrrggbbaa` written in decimal.

**Numbers, money and dates** are written for the language of the player with the resource
`Language`, which starts as that of the computer (on macOS and Linux that of `LANG`):
`number(1234.5, 1)`, `short(12400.0)` (12.4K), `percent`, `money(12.5, "EUR")` and
`date(1444, 11, 11)`. Set `language.value.tag = "de"` for another one. For thousands of values,
take `let writer = language.value.writer()` once.

[games/realm-demo](../games/realm-demo/README.md) has a chronicle of 5,000 such lines. In a release
build at 1920×1080 on a Radeon RX 7800 XT, a frame that scrolls through it takes 1.0 to 1.2 ms with
the picture, 99 % below 2.3 ms ([text_speed](../packages/player/examples/text_speed.ct)). A line
more takes 26 ms if the view makes all of them again. `KeptRows` avoids that.

## Tooltips

```carrot,ignore
#[view]
fn income(topic: Topic, realm: Res<Realm>): Ui {
    let land = realm.value.land(topic.part(0).as_str())
    Ui.column([
        Ui.text(land.name.as_str()),
        Ui.text(format("{} from taxes", land.taxes).as_str()).tip("taxes"),
    ])
}
```

`Ui.text("Income").tip("income/7")` opens it. The topic up to the first `/` names a view or a
screen file, and `Topic` has the rest: `topic.text` is `7`. A tooltip is made when the player looks
at it, not before, and is made again while it is open when something it reads changes. What is in it
can have tooltips of its own, up to 16 inside each other. For plain words write `.explain("…")`.

| Where | |
| --- | --- |
| An element | `Ui.tip`, `Ui.explain`, `{ "Tip": "taxes" }` in a file, or `{ "Tip": "=Plain words" }` |
| Words of a text | `[tip=taxes]…[/]` in markup, `Piece.tip` |
| A cell or the title of a column | `TableCell.tip`, `Column.tip` |
| A place in the world | `screens.point_at("land/7")` for what is under the pointer now, and `point_at("")` for nothing |

**For the player:**

- It opens after 0.35 s, and at once when the pointer goes from one to the next. After a second it
  is pinned and gets a blue edge: now the pointer can go into it. Before that the pointer goes
  through it.
- Away from a pinned tooltip and the ones it opened, they close after 0.35 s. Escape closes the
  innermost first.
- **T** pins one at once, and T again goes into it. For what has the keyboard's focus, T opens its
  tooltip. Tab stays among the words of the tooltip, and Escape goes back to where the focus was.
- **Controller:** the upper button does what T does, and the right one closes.
- **Touch:** pressing words that have a tooltip and no link opens it. Other elements have none yet.

Delay, pinning and the key are the resource `TipRules`. Let the player change them in your settings,
like *Who rules whom* in [games/realm-demo](../games/realm-demo/README.md) does:
`rules.value.pin_after = 0.0` leaves pinning to the key. A game's save has them like other resources.

A test looks at topics with `Controls.none().looking("income/7")`, and then the first of them is
`stage.screen("tip:1")`. A menu is looked at in the same way.

## Windows and dialogs

```carrot,ignore
#[view]
fn armies(war: Res<War>): Ui {
    Ui.window("Armies", Ui.table(roll(&*war.value)).height(230.0)).at(Place.Start, Place.Center)
}
#[view]
fn disband(): Ui {
    Ui.dialog(
        "Disband a regiment",
        Ui.row([
            Ui.button("Keep them").sends(&Disband { yes: false }),
            Ui.button("Disband").sends(&Disband { yes: true }),
        ]),
    )
}
```

A window is a whole screen, opened and hidden like any other. Without `width` and `height` it is
as large as what is in it.

- The player moves a **window** by its title, resizes it at its edges and closes it with the cross.
  A press on one brings it to the front. Where it was and how large is remembered for this player,
  under the name of the screen, also after the game was closed. It is kept inside the picture.
  Tab or a directional pad reaches a window's **Move** and **Size** controls. Activate one and
  use arrows or the directional pad. Shift+arrow moves in finer steps. Enter, Space or the
  controller's South button keeps the new place; Escape or East restores the old place.
  Focusing a control within a window brings that window to the front.
- **Escape**, or the right button of a controller, closes one thing at a time: what is dragged, a
  menu, a pinned tooltip, then the windows from the front to the back. After that it goes to the game.
- When the player closed one, systems hear `ScreenClosed { screen }`. `Ui.closes(false)` makes a
  window that only the game closes.
- While a **dialog** is open, nothing behind it gets the pointer or the keys, and `Input` of the
  game is empty, except for shortcuts of the dialog itself. It has no cross, so give it buttons.
  Time does not stop: [pause it](../packages/game/README.md#pause-and-speed) if it should.

## Menus, choices and tabs

```carrot,ignore
Ui.text("Oakton").menu("deeds/7")                  // a right click makes the view `deeds`
Table.new(columns).menu("deeds")                   // the topic is the key of the row
Ui.choice(war.pace.as_str(), [("road", "On the roads"), ("night", "By night")])
    .sends(&Pace { pace: String.new() }, into: "pace")
Ui.tabs([("Regiments", lists), ("Orders", orders)]).key("pages")
```

- A **menu** is a view with a `Topic`, like a [tooltip](#tooltips), and any elements can be in it.
  Shift+F10, the menu key and the left button of a controller open the menu of what has the focus.
  Put `.menu("deeds/history")` on a button in that view to open another menu. A submenu is built on
  demand, opens beside its button and flips at the edge of the game picture. Open with a press,
  Right or the controller's Right button on its directional pad. Left, Escape or the controller's
  East button goes back one level and restores focus. A regular action closes the whole menu.
- A **choice** shows the chosen text and opens the list. The event gets the key of the answer.
  `choice_of` takes a list, of up to 1,000 answers. Choices work inside menus and only close their
  own list. There can be up to eight open menus and choices together.
- **Tabs** are turned without the game. With `sends`, the event gets the number of the page, and
  `open:` is the page the game wants.

## Drag and drop

```carrot,ignore
Ui.table(roll(war, true)).key("army")
    .drags("regiment")
    .takes("regiment", &Move { regiment: String.new(), marches: true }, into: "regiment")
    .refuses(if full { "The army has room for 8 regiments" } else { "" })
```

- `drags(kind, what)` lets the player take an element away. In a table, the rows are dragged, all
  selected ones together, and `what` is the key of each.
- `takes(kind, event, into:)` sends the event with what was dropped, once for each. `row:` names a
  field that gets the row of a table it was dropped on. Call it again for another kind.
- While something is dragged, it hangs at the pointer, and the place that would take it is green.
  `refuses("Why")` says in red why a place does not take it now. A view can ask `Res<Dragged>` what
  is dragged, and a system can mark places in the world with it.
- A table scrolls when something is held near its end. Escape and a right click let go of it.
- Without a pointer, focus the source and use **F2** or the controller's left bumper. Tab, the
  arrows or the directional pad cycle compatible visible destinations, including table rows.
  Enter, Space or South drops; Escape or East puts it back. Focus returns to the source.
  A refusal is shown and announced, and pressing Drop on it does not send an event.

**The world** takes part through `screens.spot(ui)`: call it in every frame with what is under the
pointer. Only `tip`, `menu`, `drags`, `takes` and `refuses` of that element count.

```carrot,ignore
screens.spot(
    Ui.space().tip("land/7").menu("deal/7").drags("land", "7").takes(
        "banner", &Plant { land: 7, realm: String.new() }, into: "realm",
    ),
)
```

[games/atlas-demo](../games/atlas-demo/README.md) gives lands away with it, in 2D and in 3D.
To let players work without a pointer, have the game track a selected world place and render
a focusable screen element for it. In Atlas, Previous/Next updates that selection and Selected
land carries the same tooltip, menu and drag/drop actions as the map. A real screen element
also gives the place a stable focus target and name for assistive technology.

## Game skins

The native game hosts look for `data/ui/game-theme.json`. Edits apply while the game
runs. Invalid edits are logged and leave the previous skin active. Studio's own
editor theme does not change.

```json
{
  "version": 1,
  "scale": 1.25,
  "font": "sans",
  "palette": "blue-orange",
  "reduced_motion": true,
  "tokens": "surface = 0x242530ff\nbody = 17\nspacing = 10\n"
}
```

Set `scale` from 0.75 to 2, choose `sans`, `system` or `mono`, or enable
`high_contrast` to replace the palette while keeping the typography. `extends`
loads another project-relative theme before applying overrides. A skin may declare
an `atlas` with an `image` path and named `regions` containing integer `x`, `y`,
`width` and `height`. Put `icon:flag` in a picture or rich-text icon to use a
region named `flag`. Missing icons show a checkerboard and are logged.

A window's normal-state frame can use the atlas via
`"states":[{"control":"window","state":"normal","frame":{"region":"frame","borders":[8,8,8,8]}}]`.
The borders are left, top, right and bottom; the corners keep their proportion when
the window is resized or scaled. Buttons (including submenu entries), checkboxes, and
choice controls use the same records with `button`, `check`, and `choice`. Provide `normal`, `hover`, `pressed`, `disabled` and `focus` as desired;
missing artwork falls back to the normal skin. An optional `sound` on a pressed state
is a project-relative audio file played on the UI bus on activation, including by keyboard.

`carrot run packages/player --example screen_skin --locked -O0 -j1` mounts an
inherited skin at 1280×720 and 3840×2160, at both 75% and 200% scale. It checks
that themed controls fit and keep their accessibility roles, sends a real
keyboard activation, and checks that a missing icon uses the checkerboard and
is reported once. The test records the Radish frame without opening a monitor
window or requiring a GPU. It also checks a selected content mod carrying the
entry theme and atlas, live re-reading its project parent, and refusing to mount
when the project denies the required data permission.

A selected mod with `Data` permission may supply or override `data/ui/game-theme.json`
or one of its `extends` files. Its atlas should be a normal `art/...` picture with
`Picture` permission, and UI cues can come from the approved sound overlay. Inherited
paths stay project-relative; a theme never enables mods itself. Apply a changed mod
selection through the player's normal mod switch so files and saved receipts agree.

## Touchscreen

A short tap presses a button or selects a table row. Hold for half a second to open the
context menu of a button, table row or world place, or the tooltip of an element that has
no menu. If there are both, keep holding for about another three quarters of a second to
switch from the menu to the tooltip. Lifting after a hold does not click, select or drag the
original widget. Sliding vertically scrolls a table; begin a table row drag sideways, then
move toward its destination and lift. Touch can move a window at its title and resize it at
a wider, 14-logical-pixel edge. A vertical scroll gesture does not open a menu or tooltip.
## Charts

```carrot,ignore
use sprout_game.{Plot, PlotKind, PlotSeries, Ui}

let income = Plot.new(PlotKind.Line, "Treasury", "Month", "Coins")
    .with_series(PlotSeries.new("Duties", 0x52d99bff, [120.0, 118.0, 150.0].to_list()))
    .with_series(PlotSeries.new("Rents", 0xf2ba73ff, [83.0, 89.0, 90.0].to_list()))
Ui.chart(income).key("income")
```

A chart can be a line, area, bar, stacked bar or pie. Give each pie series one nonnegative
weight. Other series share an evenly spaced axis. Up to 20 series of 4,800 samples can
be drawn with a bounded set of points that preserves peaks. Move over the chart or
focus it and use Left and Right to read the original values: a tooltip beside the value
and a line under the chart show them. Home and End go to the
ends; Page Up and Page Down go 12 samples at a time. Values are both written and
exposed to accessibility tools, not only drawn in color: the mounted chart reader is a
slider named by the chart title with the exact unthinned readout as its value, and the
status line is a live region. Legend names are text beside the colour swatch.

For the chart data and geometry check, run
`carrot run packages/screens --example plot_speed --release --locked`. On Linux x86-64
with Carrot `21d84931de7f`, the 20-series, 4,800-month fixture kept both extrema:
96,000 original points became 38,900 at 720 columns. Geometry alone took 1.193 ms median
and 1.373 ms p98 versus 1.762 ms and 2.062 ms in the full-detail lane (50 samples per
lane after five warmups). This does not measure renderer, display or reference-PC frame time.


## Diagrams

Place up to 500 ordinary views in world-coordinate boxes with `Ui.diagram`. A link names
the source and destination by zero-based child index; each child can still have keys,
actions, accessibility labels and tooltips.

```carrot,ignore
Ui.diagram(
    Diagram.new(
        [DiagramNode.new(40.0, 80.0), DiagramNode.new(220.0, 80.0)].to_list(),
        [DiagramLink.new(0, 1)].to_list(),
    ),
    [Ui.button("Irrigation").key("irrigation"), Ui.button("Fertilizer").key("fertilizer")].to_list(),
).key("research").spoken("Fields technology")
```

Drag on empty space to pan and use the wheel there to zoom around the pointer. Focus the
diagram to pan with arrows, zoom with Page Up/Down, or press Home to reset. Tab reaches the
ordinary view nodes. The diagram canvas is a named focusable Canvas with a keyboard-control
description for assistive tools.

## Shortcuts

`Ui.button("Armies").shortcut("armies")` is pressed by the action `armies` of
[`input.sprout.json`](game-input.md), and shows its key: **Armies (R)**. A check is turned by it. The
screen in front hears an action alone, and none while the player types. When the player
[changes the key](game-input.md#implement-a-rebinding-screen), the button shows the new one. That
page also has how to tell the player that two actions share a key.

## Input

- **Pointer and touch:** a screen takes what is on it. Between its elements, and where it has
  no background, the game gets the pointer.
- **Keyboard:** Tab goes to the first control and on to the next. The arrow keys belong to
  the game until a control has the focus, and then move among the controls. Enter and Space
  press. Escape gives the keys back to the game when no window is left to close. While an input has the focus, the game hears
  no letters.
- **Controller:** the directional pad goes to and among the controls, and the lower button
  presses.
- What is typed shows at once. The game can answer later or with something else: a new value
  from the game replaces what was typed, unless it only repeats an earlier letter.

## Test it without a window

```carrot,ignore
let mut input = Controls.none()
input.screen_events.push(ScreenEvent.named("market", "Rake"))
let _ = stage.tick(0.016, input).unwrap()
assert_eq(stage.screen("market").unwrap().find("coins").unwrap().words(), "11 coins")?
```

`"lands/p7"` selects the row `p7` of the table `lands`, and `"lands/p7/3"` presses the button in
its column 3, counted from 0. `"news/link:trade"` and `"log/n1/0/link:trade"` follow a link in a text and
in a cell.

`ScreenEvent.close("armies")` closes a window as its cross does. `ScreenEvent.dropped(screen, take, what, row)`
drops something, with a `take` from `takings()` of the element, and an empty `screen` for the world.
`Controls.none().dragging("regiment", "3")` is the moment before, and `.holding("armies")` a shortcut.

Over [`sprout remote`](../packages/remote/README.md), `game.inspect` lists the open screens
with their keyed elements, `game.step` presses one with `"press": ["market/Rake"]`, and
`game.picture` shows it.

## Limits

- **Web:** a game with a scene cannot be exported to the web yet, so neither can its screens.
- A game cannot draw an element of its own or use other widgets of Radish.
- A spot passed only to `screens.spot` has a tooltip or menu for the pointer. To let the
  keyboard or a controller reach a world place, mirror it in a focusable screen element as
  [Atlas](games/atlas-demo/README.md) does with its selected land.
- Native touch gestures have packet tests; physical touchscreen behavior still needs a device run.
- A text that is exactly as wide as its box can wrap one word too early
  ([carrot#2286](https://github.com/RicardoMilos7/carrot/issues/2286)). A `width` with some room
  avoids it.
- A table has at most 100,000 rows and 64 columns. A text has at most 2,000 pieces.
- **Chinese, Japanese, Korean, Arabic, Hindi and Thai** come from the fonts of the system. On
  Windows, Chinese and Japanese commas and full stops sit at the top of the line, and vowel and
  tone marks of Thai and Hindi can stand over the wrong letter
  ([carrot#2350](https://github.com/RicardoMilos7/carrot/issues/2350)). Thai has no spaces
  between words, and a line can break inside one. Hebrew letters are spaced like those of code.
- Screen files and `screens/text.markup.json` are read when the game starts.

## How screens cross to the host

**Decision (2026-12-30, [#140](https://github.com/RicardoMilos7/Sprout/issues/140)):** a
game describes its screens as plain data. Only changes cross the boundary of its
library. The host (Studio's game window or the exported player) owns the Radish tree.

Measured in [spikes/game-screens](../spikes/game-screens/README.md) with 2,001 elements,
against Radish running inside the game's library:

- A changed row costs 1.8 ms in all instead of 3.5 ms, and 27 bytes instead of 68,043.
- Focus, scroll position and typed text stay through a live reload, because the tree
  that has them is not in the library that is swapped.
- A live edit of a tiny game is ready in 4.0 s instead of 6.2 s, because Radish is not
  built into the game again.
- Screen readers, keyboard, controller and `Screen…` nodes stay in one tree with one focus.

What it costs: a game can use only the elements that Sprout has a plain form of, not
every widget or drawing function of Radish. And a view that is made again in every
frame costs about 0.1 ms for 2,000 elements even when nothing changed, so a view
only runs when something it reads has changed.

### Shortcut combinations and rebinding

In `input.sprout.json`, use `key.KeyS` for S, `key.Ctrl+KeyS`,
`key.Ctrl+Shift+KeyS` or `key.Ctrl+Alt+KeyP` for distinct combinations,
and `key.Cmd+KeyS` for Command on macOS (Super elsewhere). Modifier order
is irrelevant when matching or comparing bindings. A modified shortcut
never fires the bare action for the same key. Legacy profiles with no
combination for a key keep their original behavior. A control made with
`.shortcut(action)` shows the complete binding, for example Ctrl+Shift+S
or ⌃⇧S, and Studio's **Input** panel likewise tells a bare S from Ctrl+S
and ignores usual shared controls such as `left` beside `move_x`.

A rebinding view calls `commands.record_key()` in its update system. The
next non-modifier key reaches `player.captured` without activating a game
action or moving screen focus; combinations with Ctrl/Shift/Alt and Tab,
Enter, and Escape are all learnable. Offer a Cancel button calling
`commands.record_key(false)`. Use the recorded code and the previous code
in `commands.rebind` to persist a personal override, without changing the
project's authored input map. The Keys window of
[Ledger of the Realm](../games/realm-demo) is a working example. A focused
text field keeps normal editing and clipboard shortcuts and never triggers
a game shortcut while typing.
## Authoring screen files from tools

`ScreenDraft` in `sprout_screens` edits the same document the game loads.
Insert controls, move them between rows and columns, set their properties, or
replace a subtree. A batch that would make an invalid screen leaves the file
and its undo history unchanged. A successful batch returns the matching small
runtime changes for a preview. Call `write()` for the canonical screen file.

```carrot
priv use sprout_screens.{AuthorEdit, ScreenDraft, ScreenFile, Ui}

fn add_options(): Result<String, String> {
    let document = ScreenFile.new(Ui.column([Ui.button("Play").key("play")]))
    let mut draft = ScreenDraft.open(document.write().as_str())?
    let _ = draft.edit([AuthorEdit.Insert {
        parent: List<u32>.new(),
        at: 1,
        element: Ui.button("Options").key("options"),
    }].to_list())?
    Result.Ok(draft.write())
}
```

Give movable elements stable keys. Indices in an edit start at zero, from
the root; a move's destination is relative to the tree before the move.
`preview` takes any `Values` provider, such as a tool's example rows and
strings, and returns both the runtime view and unresolved binding names
without changing the original document. This API is headless.

The CLI can apply an array of serialized `AuthorEdit` commands to an existing
screen without building the game or opening Studio:

```sh
sprout game edit-screen ./my-game --screen front --screen-edits edits.json --json
sprout game edit-screen ./my-game --screen front --screen-edits edits.json --apply
```

The first command returns a preview without writing. Use `--apply` to replace
`screens/front.screen.json` only after the edits validate against the saved
file. To create the command input from Carrot, serialize a list of
`AuthorEdit`s with `json.to_string`.
