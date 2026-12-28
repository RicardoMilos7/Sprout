# sprout_ui

Retained game UI, separate from the Radish editor. It consumes Sprout's
public input action state rather than binding to hard-coded device codes.

```carrot
use sprout_ui.{ActionMap, Flow, Font, NodeSpec, UiTree, Viewport}

fn main() {
    let mut ui = UiTree.new(16, Font.fallback(16.0)).unwrap()
    let root = ui.root()
    let mut spec = NodeSpec.panel(Flow.Column)
    spec.width = .Pixels(200.0)
    spec.height = .Content
    spec.anchor_x = 0.5
    spec.anchor_y = 0.5
    spec.gap = 8.0
    let panel = ui.add(root, spec, "").unwrap()
    let _ = ui.add(panel, NodeSpec.label(), "Lives 3").unwrap()
    let restart = ui.add(panel, NodeSpec.button(1), "Restart").unwrap()
    ui.layout(Viewport.new(640, 480, 1.0)).unwrap()
    let b = ui.bounds(restart).unwrap()
    println("Restart bounds {}×{} at {},{}", b.width, b.height, b.x, b.y)
}
```

A tree owns a font and up to 4,096 nodes, including its root. IDs are checked
against the tree's domain. Nodes are retained and append-only within a tree;
rebuild the menu to change its hierarchy, and old IDs cannot select it. Labels
are owned UTF-8 shaped by the official `fonts` package; `set_localized`
receives application-translated text and paragraph direction. Single-line
labels are clipped rather than splitting bytes, wrapping or ellipsizing.
A label may have at most 4 KiB UTF-8, and a tree has total limits of 256 KiB
text and 65,536 shaped glyphs. Labels are reshaped only when changed.

**Layout:** fixed logical dimensions, content sizing, or stretch. Row and
column stretch children equally share remaining main-axis space after fixed
and intrinsic sizes and gaps. Anchors are fractions of spare cross-axis or
overlay space. Insets/padding and ancestor scissors constrain overflow;
physical safe-area insets convert to logical pixels with the viewport scale.
A tree layout is recomputed after changing sizes, labels, visibility or style.

**Actions:** bind the `ActionMap` indices to the chosen input controls.
`interact` uses that public `InputState`; focus order follows painter order,
spatial navigation uses visible centers, and hidden/disabled/fully clipped
nodes cannot receive focus. A mouse/touch press captures its button;
only release over the same clipped hit activates. Touch uses contact identity
and accumulated movement even in one-frame taps. Cancel and focus loss release
capture. A coalesced mouse down/up with no starting coordinate is deliberately
not interpreted as a click. No pointer is necessary for navigation/activation.

Layout/focus/hit/action polling uses preallocated buffers: the unit suite
checks zero heap allocations over 100 steady-state frames. Reshaping text
or rebuilding a tree is setup/change work, not steady-state frame work.

See `carrot test packages/ui` for nested layout, safe-area scaling, localized
overflow, keyboard/gamepad actions, pointer/touch capture and allocation tests.
## Rendering

A `UiRenderer` uses the public GPU-backed `sprout_render2d` sprite and glyph
atlas APIs. Prepare once, then append the UI over an existing game scene:

```carrot fragment
let mut renderer = UiRenderer.new(&device, &ui, 512, 2048)?
// On text changes (outside steady frame work):
renderer.prepare(&device, &ui)?
// After game rendering into target (viewport physical size must match target):
let stats = renderer.append(&mut device, &target, &ui)?
```

`draw` instead of `append` clears the target first. The retained batch uses
nested clipped background geometry and exact cropped glyph UVs. The glyph
atlas is rebuilt only for new text or an independently created tree; stale
text and inadequate quad capacity reject before a GPU pass. Palette colors
are straight RGBA8. Focused, captured and disabled colors are separate.
The logical font size is scaled with the viewport; dedicated physical-DPI
font atlas rasterization, multiline wrapping and full text editing are
future refinements, not claimed here.

Run the real GPU oracle:

```sh
carrot run games/ui-demo --release --locked
# PASS 13824 RGBA pixels over two keyboard menu frames, 640 ink samples,
# preserved underlay and failure-before-draw
```

Native Linux Vulkan llvmpipe (software adapter) passed every channel of
13,824 pixels over two frames with a tolerance of 1 against independently
computed rectangle and official-font glyph coverage. The menu takes Tab and
Enter exclusively via the public input action layer; the second frame has
the second button focused. The oracle also checks failed-capacity rendering
leaves the previous target unchanged and stale atlas rejection. This is
actual GPU pipeline output; it is not a physical GPU/display or native
mobile verification.

## Authored game screens

Use the retained `HudTree` and `HudSpec` for named, screen-space controls. The [game HUD guide](../../docs/game-hud.md) shows anchors, safe areas, input and events with an executable game.
