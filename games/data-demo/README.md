# Island Farm

A game made of data files. Open this folder in Sprout Studio and press **Play**.

- [data/grounds.data.json](data/grounds.data.json) and [data/crops.data.json](data/crops.data.json)
  hold the entries of `Ground` and `Crop`, two structs with `#[data]` in
  [island.ct](src/island.ct). Change a price or a colour in the **Data** panel, or in the
  file, while the game runs. A mistake is told with its line, and the game keeps what it had.
- [data/island.png](data/island.png) is the map. The game reads its pixels.
- [data/colours.csv](data/colours.csv) says which ground a colour is.

```sh
carrot test games/data-demo
```

See [the guide](../../docs/game-data.md).
