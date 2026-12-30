# Screens of a game

A menu, a shop, a ledger, a map legend: anything with lists, forms and text is a **screen**.
It lies over the 2D or 3D picture. For a few fixed controls, such as a health bar, the
[`Screen…` nodes of a scene](game-hud.md) are simpler. Both can be open at the same time.

Open `games/screens-demo` in Studio and press **Play** to see both kinds of screen below.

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

`{Purse.coins}` is a field of a resource and needs no code. Everything else is given by a
system: `screens.set("welcome", "wares", "Seeds, Pots")` a value, and
`screens.fill("ledger", "accounts", &rows)` a list. An element with `Each` is there once for
each row of that list, and the fields of the row are its values. `ValueFrom`, `OnFrom`,
`EnabledIf` and `VisibleIf` take the name of a value. Open a screen with
`screens.open("welcome")`; a value is set after that.

The files are written by hand for now. A designer for them in Studio is
[#169](https://github.com/RicardoMilos7/Sprout/issues/169).

## Elements

`column`, `row`, `stack`, `grid`, `scroll`, `text`, `picture`, `button`, `input`, `check`,
`slider`, `bar` and `space`. Each can have a width, height, share of the room (`grow`), gap,
padding, alignment, letter size, colours, round corners, a text for screen readers (`spoken`)
and a hint. Sizes are in logical pixels. A screen has at most 10,000 elements, 32 screens can
be open, and one that was opened later is in front.

## Input

- **Pointer and touch:** a screen takes what is on it. Between its elements, and where it has
  no background, the game gets the pointer.
- **Keyboard:** Tab goes to the first control and on to the next. The arrow keys belong to
  the game until a control has the focus, and then move among the controls. Enter and Space
  press. Escape gives the keys back to the game. While an input has the focus, the game hears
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

Over [`sprout remote`](../packages/remote/README.md), `game.inspect` lists the open screens
with their keyed elements, `game.step` presses one with `"press": ["market/Rake"]`, and
`game.picture` shows it.

## Limits

- **Web:** a game with a scene cannot be exported to the web yet, so neither can its screens.
- In Studio's game window the box of a check, the frame of an input and the scroll bar have
  the colours of Studio ([carrot#2270](https://github.com/RicardoMilos7/carrot/issues/2270)).
- A game cannot draw an element of its own or use other widgets of Radish.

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
