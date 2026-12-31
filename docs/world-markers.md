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
scene on a reference machine. The complete 5,000-label plus 5,000-icon
rendering target is separate from this occupancy measurement. See
[Curved world labels](game-drawing.md#curved-world-labels) for the circular
arc path.

## Outlines and shadows for map text

```carrot,ignore
use sprout_game.Label

let name = Label.new("Northern valley", 0.8)
    .curved(90.0, 0.15)
    .styled(0.06, 0.09)
```

`Label.outline` sets a dark stroke width (0–0.2 em), and `Label.shadow`
sets an offset down and right (0–0.3 em). The shadow uses a fixed soft-opacity
black; the outline remains black and entity color tints the original white
letters. Both are inspector fields and ordinary typed game fields. Defaults
are zero, so existing scenes do not change. The effect works for flat and
curved text, retaining the original world glyph size by expanding the card
symmetrically with its coverage. A `WorldMarker.pixels` fixed screen-height
setting describes the whole marker envelope, including its style padding.

The cached RGBA mask includes arc, tracking, text, outline and shadow in its
identity. The outline uses a bounded separable sliding maximum over alpha;
sharing the same RGBA texture/coverage for native 2D and 3D avoids separate
shader opinions of what a styled label is. Sharpness throughout every zoom
level still needs an adaptive atlas or distance-field renderer. This is a
bounded raster path, not a claim that arbitrary zoom and reference-PC 10k
labels/icons run at 60 FPS.

```sh
carrot test packages/player --locked --release 'label max filter'
carrot test packages/player --locked --release 'label styling'
carrot run packages/player --example curved_world --locked -O0 -j1
```

The exact-pin native isolated world-text module passed 4/4 tests, including
brute-force agreement of the sliding alpha maximum over five radii and a
pixel-exact black outline/shadow oracle. Player all-target source check and
strict lint passed. The actual native Stage example ran on Linux x86_64 Vulkan/llvmpipe with
the real camera feeds. An outline/shadow-only edit after the preceding
circular arc edit changed **2,091 pixels in 2D and 574 pixels in 3D**;
both unchanged subsequent pictures reused their existing Shared images.
The preceding arc edit changed 860 and 233 pixels. This is native software
GPU evidence, not physical hardware throughput.
