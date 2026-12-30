# Market Stall

A game that is all interface. Open this folder in Sprout Studio and press **Play**: the
welcome comes from [a screen file](screens/welcome.screen.json), and the stall from a
function in [market.ct](src/market.ct). Type a name, limit the price, hide what is sold out
and buy something. Edit `market.ct` while it runs: the stall changes, and the name being
typed, the focus and the place in the list stay.

```sh
carrot test games/screens-demo
```

See [the guide](../../docs/game-screens.md).
