# Studio scene composition

The native Studio renders Radish chrome and Sprout's reusable GPU scene
attachments on one device. The ordinary frame samples a single clipped scene
texture using its original UVs. No CPU readback is used during presentation.
The 3D orientation badge shares the same clipped composite, and does not
intercept pointer events.

Interactive Radish portals (including combobox menus which flip upward from
the bottom Asset Library) paint above the scene. The native compositor
subtracts their current mounted physical bounds, rounded outward with a
conservative shadow/focus-ring margin; it samples only the uncovered scene
regions. Closing, moving or scrolling a portal never changes the scene's UV
mapping. A regular blocking modal conservatively leaves the complete Radish
frame visible. An excessively fragmented scene also fails closed rather than
overpainting a menu. This is bounded occlusion, not a general alpha-composited
overlay layer: the margin may preserve some Radish background alongside the
popup shadow.

## Tooltip interoperability limit

`// BLOCKED(carrot#2133)`: [expose painted tooltip geometry to custom
compositors](https://github.com/RicardoMilos7/carrot/issues/2133). This narrowly
tracks the missing public geometry/invalidation API, not a separately
executed GPU tooltip reproduction.

Unlike interactive popovers, delayed free-floating tooltip rectangles are
not exposed by the pinned Radish's public `Tree` API. Its
`tooltip_target()` returns the **anchor widget index**, not the painted
tooltip rectangle. Radish records the actual rectangle internally in
`packages/radish/src/tooltip_hover.ct` (`record_tooltip`, private
`tooltip_box`) when `widget_paint.ct` paints the overlay. A tooltip extending
over a custom GPU scene can therefore be overwritten by the later scene
composite. The current mask protects mounted interactive portals, not these
ephemeral hints. Ordinary Radish-only tooltips and input semantics are
unchanged.

To reproduce the interoperability gap, mount a Radish button with a hint
beside a custom scene spacer, let its tooltip appear over that spacer,
render with `Renderer.draw_gpu` to a caller-owned target, and then append a
scene texture over the spacer. Observe that the scene can cover the hint;
`tree.tooltip_target()` identifies only the button, so the caller cannot
subtract the exact painted rectangle using the public API. The relevant
upstream issue [carrot#1799](https://github.com/RicardoMilos7/carrot/issues/1799)
covers hover retention/dismissal, not compositor geometry;
[carrot#1927](https://github.com/RicardoMilos7/carrot/issues/1927) concerns the
broader caller-owned offscreen presentation contract.

A narrow upstream solution is to expose the current painted tooltip's
physical/logical bounds and invalidation (including when it disappears or
has insufficient room), with a test that places a caller-owned scene beneath
a visible tooltip. A proper painter-ordered external GPU image API would
instead handle portals, tooltips and transparent shadows without rectangular
occlusion margins.

## Verification

Run the native editor test suite and the original real-GPU smoke oracle:

```sh
carrot test editor/desktop --locked
carrot run editor/desktop --locked -- --project editor/demo --gpu-smoke
```

The rectangle-subtraction unit oracle checks each of 616 physical pixels
against the union of three overlapping and partially clipped occluders.
It requires every uncovered pixel to belong to exactly one emitted region.
Additional tests cover fractional density rounding, an actual Radish portal
flipped above its low anchor, and the focus change from an accepted scene
pointer capture (ignored presses must leave field focus unchanged).

For native visual verification, open the Asset Library's folder, type or
sort dropdown near the bottom of the window. Ensure the dropdown has
enough choices to flip upward into the scene, using an in-memory fixture if
needed. The popup must remain readable and clickable above the actual 2D
or 3D GPU scene; the obscured scene must reappear in place when the popup
closes. An independent GPU pixel check should compare the popup/scene
intersection interior to a fresh Radish-only rendering of the same mounted
tree, and check unchanged scene pixels outside the covered area. This is
separate from physical display/device testing.
