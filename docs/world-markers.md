# World labels and icons that stay readable

Add the built-in **WorldMarker** game component beside a **Label**, **Sprite2D**,
**AnimatedSprite2D**, or **Sprite3D**. The ordinary label/sprite still provides
the text or image, color, and anchor. A marker adds a logical screen height,
a distance limit and priority-based overlap suppression. These rules apply
in the desktop game window and in Studio Play, including when a display uses
scaling or the game renders to a supersampled canvas.

```carrot
priv use sprout_game.{Commands, Entity, WorldMarker}

fn nameplate(cmd: Commands, who: Entity) {
    let _ = cmd.entity(who).with(WorldMarker {
        pixels: 24.0,
        max_distance: 100.0,
        priority: 20,
        ..WorldMarker.default()
    })
}
```

A zero height keeps the original world size. A zero distance limit shows
the marker at any distance; in a flat game, distance is measured on the
world's XY plane from the camera center. Markers can face a spatial camera,
or set `face_camera: false` on a label that should stay attached to a wall.
Ordinary sprites keep their usual authored billboarding behavior.

When two opted-in markers compete, the higher priority wins. Ties use the
stable entity ID, not frame traversal order. The overlap test uses bounds
rounded to a quarter of a logical pixel with a small gap. That keeps the
result steady across paint scale and small projection noise; a marker
becomes visible again as it moves away from its neighbors. Disable
`avoid_overlap` when a marker must always be kept. Unmarked art does not
participate. The picker's visible geometry uses the same rules.

## Check the layout

```sh
carrot test packages/player --locked --lib 'world marker'
carrot test packages/player --locked --release --ignored -v 'world marker 5000'
```

The layout's pure tests match a reference priority scan and check deterministic
ties. On exact-pin Linux x86-64, a release build of the layout module accepted
all 10,000 non-overlapping candidate rectangles in **1.121 ms median /
1.483 ms worst** over eleven runs. That measures screen occupancy only. It
does not measure text shaping, texture preparation, rendering or a full 60 FPS
scene on a reference machine. Curved text, styled outline/shadow glyphs and
the complete 5,000-label plus 5,000-icon rendering target are separate work.
