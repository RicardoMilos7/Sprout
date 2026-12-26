# Studio scene composition

The native Studio renders Radish chrome and Sprout's reusable GPU scene
attachments on one device. The ordinary frame samples a single clipped scene
texture using its original UVs. No CPU readback is used during presentation.
The 3D orientation badge shares the same clipped composite, and does not
intercept pointer events.

Menus, popups and tooltips paint above the scene. After drawing the chrome, the
compositor asks Radish for the floating surfaces of that exact frame
(`Renderer.painted_overlays`) and samples only the scene regions they leave
uncovered. Opening, moving or closing one never changes the scene's UV mapping.
Soft shadows are cut at the surface's edge. A blocking dialog, or a frame that
Radish cannot describe, leaves the complete Radish frame visible. An excessively
fragmented scene also fails closed rather than overpainting a menu.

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

The GPU smoke test also hovers a tool button until its tooltip falls on the scene,
and requires those pixels to match a Radish-only rendering.

For native visual verification, open the Asset Library's folder, type or
sort dropdown near the bottom of the window. Ensure the dropdown has
enough choices to flip upward into the scene, using an in-memory fixture if
needed. The popup must remain readable and clickable above the actual 2D
or 3D GPU scene; the obscured scene must reappear in place when the popup
closes. An independent GPU pixel check should compare the popup/scene
intersection interior to a fresh Radish-only rendering of the same mounted
tree, and check unchanged scene pixels outside the covered area. This is
separate from physical display/device testing.
