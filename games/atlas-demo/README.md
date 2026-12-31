# Atlas

A map that no picture file holds. Open this folder in Sprout Studio, press **Play** and
switch between the 2D and the 3D view.

![2D](../../docs/images/atlas-flat.png)

| Part | What it shows |
| --- | --- |
| [atlas.ct](src/atlas.ct) `draw_up` | A `Whole` texture with the number of the land at each place, a buffer of colours by land, a mesh with hills, a painted flag |
| [atlas.ct](src/atlas.ct) `conquer` | A land goes to another realm: four numbers of the buffer change, nothing else |
| [atlas.ct](src/atlas.ct) `point_out`, `land` | The land under the pointer has a tooltip, in 2D and in 3D, which changes with a conquest |
| [atlas.ct](src/atlas.ct) `map_keys`, `land_actions` | Select a land without a pointer and use the same tooltip, menu and drop targets |
| [atlas.ct](src/atlas.ct) `tray`, `deal` | Banners are dragged onto lands, lands onto the tray, and a right click on a land opens its menu |
| [map.wgsl](shaders/map.wgsl) | Looks up the land, then its colour; borders are where the number beside is another |
| [glow.wgsl](shaders/glow.wgsl) | Moving rings, with values that differ on the cube and the ball |

Without a mouse, use **Previous land** and **Next land** to choose a land. Focus **Selected land**,
press **T** (controller North) for its tooltip or **Shift+F10** (controller West) for its menu.
Pick up a banner with **F2** (left bumper), move to **Selected land**, and press **Enter** (South)
to plant it. The same controls let you pick up a selected land and drop it in the tray.

Change a colour of the `Map` object in the Inspector, or a line of a shader while it plays.

```sh
carrot test games/atlas-demo
```

See [the guide](../../docs/game-drawing.md).
