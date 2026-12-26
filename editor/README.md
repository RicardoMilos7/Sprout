# Sprout Studio

![Actual Radish studio showing a selected Sapling, reflected properties and the project asset catalog](studio.png)

Studio starts with a neutral near-black palette, restrained mint selection
and proportional embedded Carrot Sans typography. No OS theme or downloaded
font is required. These are actual 1180×760 frames from the Linux executable
using Vulkan's llvmpipe software adapter. The editor composites Sprout’s attachments and
Radish’s widgets on one GPU device. They are offscreen captures, not a physical
GPU benchmark or a window-system test.

![The 3D tab renders three lit authoring meshes through Sprout's depth-tested PBR renderer](studio-3d.png)

![Compact 720×600 workspace with all nine panels reachable through tabs](studio-compact.png)

![Compact Assets workspace with the real garden-plan texture and filtered catalog](studio-assets.png)

The 720×600 and 860×740 views above use the actual native-compiled Radish
software capture path, not a responsive mock. The two 1180×760 scene captures
above use the native GPU composition path.

Launch the native Radish editor from the repository root:

```sh
carrot run editor/desktop --locked -- --project editor/demo
```

Open your own directory by changing `--project`. Its canonical edit scene is
`scene.sprout.json`. If that file does not exist the studio shows an editable
Garden starter. Only **Save** writes `scene.sprout.json`; ordinary scene edits
get a separate, local recovery copy after 1.5 seconds of inactivity. Reading
or navigating a project does not create recovery files. An invalid saved scene
opens read-only with its error instead of silently substituting the demo.

**Recovering an interrupted session.** On restart, **Restore copy** opens the
recovered scene as modified without overwriting the saved file. **Keep disk
version** dismisses only the displayed recovery copy. If the saved file has
changed, Studio says so before you choose. It blocks new authoring operations
until you resolve the offer; you can still inspect the saved scene. If the
saved file is corrupt, restoration is still explicit and **Save** is a
separate action. **Close, keep recovery copy** flushes even a just-made edit
without publishing it to the project. Undoing all the way back to the clean
scene retires the superseded recovery copy. See the [journal format and
failure behavior](RECOVERY.md), including limits on power-loss durability.

- Use the **Hierarchy** to select an object. **Multi: on** adds to the
  selection; arrow buttons in **Inspector** nudge every selected object as a
  single undoable change. Object names and reflected components use the same
  typed commands as the headless editor. Ctrl/Cmd-Z and Shift-Z undo/redo
  scene changes outside a text field; while editing text they act on the
  field’s own history. Ctrl/Cmd-S saves, Ctrl/Cmd-P opens the command palette.
  Native text editing uses the focused field’s IME caret, system clipboard
  on explicit copy/paste, and Radish’s accessibility actions when an OS
  provider is listening.
- Click a reflected property such as **health**, enter a JSON value, and choose
  **Apply to selection**. A rejected edit leaves all selected objects as they
  were. **Undo** and **Redo** travel through the shared command journal.
- The project header separates File/View/Commands from Play, Pause, Step,
  history and document Save controls. Drag Radish tabs to dock them, resize
  dividers, and reopen closed panes from **View**. The wider workspace keeps
  Hierarchy, scene tabs, Inspector and bottom tools visible; smaller windows
  switch to compact panel tabs without resetting the desktop dock layout.
  **File → Save layout** persists `.sprout-dock` separately from the scene and
  restores the active document view; selecting another compact tool pane is
  navigation state. **Commands** searches actions by name.
- **2D Scene** uses Sprout’s instanced 2D renderer; **3D Scene** uses its
  depth-tested mesh renderer. Click or drag a marquee to select; Shift extends,
  Ctrl/Command toggles. Scroll to zoom, middle-drag to pan, and right-drag to
  orbit in perspective. Click **Perspective** to cycle top, front, right and
  perspective views without losing the previous orbit. **Frame selected**
  fits all selected objects to the dock pane; the optional unit grid and
  colored world axes never enter the scene or catch picks. A green marker is
  a root, blue is a child, and amber marks selection. These are authoring meshes, not arbitrary game geometry.
  Viewport attachments remain on the device; normal presentation never reads
  pixels back through the CPU.
- **Assets** reads actual metadata in the project's `assets/` directory.
  Search by name, path or metadata, narrow by folder or kind, and sort by path,
  name or type. Select a row for its stable UUID, source and license. No game
  code or import scripts run when browsing. **Refresh** and file writes run off
  the UI thread.
  The list mounts at most 12 asset rows per page and keeps the selected UUID
  when a refresh reorders the catalog. Select **garden-plan.png** in the sample
  project and choose **Preview** to see its real pixels. Text and shader
  previews show a bounded UTF-8 excerpt; binary assets show a hex prefix.
  PNG and supported textures use the runtime importer with a charcoal alpha
  checker, PCM audio shows its signed waveform without playback, and static
  GLB shows a bounded wireframe projection of real mesh triangles and count.
  Preview reads one selected local asset, never runs project code or follows a
  dependency graph, and refuses stale identities. See [asset browsing](desktop/ASSETS.md).
- **Profiler** separates the last authoring command's wall time from live
  measurements received from the isolated preview child: fixed steps, counted
  commands and dropped events, and last/mean/max nanoseconds per advance. Its
  last report and the OS exit code/signal remain visible after Stop. These
  are not GPU frame times. Typed preview failures and editing errors also
  appear in **Console**.

### Paint a tile level

![Actual Studio tile canvas showing an 18-by-11 garden, its four palette IDs and paint controls](studio-tiles.png)

This 1180×760 reference is the native binary’s Radish software capture. The
garden's swatches, layer name, dimensions and cursor value all come from the
same level document the painting controls edit.

Open **View → Tile map**, then **Open level**. The sample project includes an
original garden in `editor/demo/level.sprout.json`. In an empty project,
**New level** creates a 24×16 document with four tile IDs; nothing is written
until **Save level**. It never replaces a project file that already exists.

Choose an actual tile swatch, layer, tool and brush radius from the grouped
tool rows. **Fit** recenters the whole finite level; zoom changes progressively
around the relevant view anchor. The canvas previews the pending brush footprint
without publishing it to the saved level. A primary drag paints a continuous
stroke as **one undo step**, Escape cancels it, the wheel zooms around the
pointer, and middle-drag pans. **Fill**, **Erase** and **Pick** operate on the
active layer. The cell arrows and **Apply** provide the same edits without a
pointing device. After interacting with this pane, Ctrl/Cmd+S and
Ctrl/Cmd+Z/Shift+Z apply to the level rather than the entity scene.

The grid shows editable tile IDs as swatches and uses the level's actual
rectangular, diamond or hex geometry and layer parallax. It is not a textured
or animated atlas preview. Scene and level files have separate edit histories.
**Save and close** waits for both dirty documents; a failed level write or an
external file change leaves the editor open with its edits intact. Only entity
scenes currently have a crash-recovery journal. See [Tile authoring](LEVELS.md)
for the shared commands, file format and limits.

From the repo root, these diagnostics exercise distinct paths:

```sh
# Real engine viewports + Radish chrome, no window required; fails if GPU is unavailable.
carrot run editor/desktop --locked -- --project editor/demo --gpu-capture studio-2d.png
carrot run editor/desktop --locked -- --project editor/demo --gpu-capture-3d studio-3d.png
carrot run editor/desktop --locked -- --project editor/demo --gpu-smoke

# Software Radish-only reference. It does NOT prove GPU scene submission.
carrot run editor/desktop --locked -- --project editor/demo --capture studio-cpu.png
# Project-local tile document loaded into the actual Radish pane; fails if absent or malformed.
carrot run editor/desktop --locked -- --project editor/demo --tile-capture studio-tiles.png
# Compact workspace and real filtered asset preview.
carrot run editor/desktop --locked -- --project editor/demo --compact-capture studio-compact.png
carrot run editor/desktop --locked -- --project editor/demo --asset-capture studio-assets.png

# Spawn and control the actual isolated preview, then verify the edit scene stayed unchanged.
carrot run editor/desktop --locked -- --project editor/demo --play-smoke
carrot test editor/desktop --locked

# Requires a real window system (or a CI display). Succeeds only after both tabs present.
carrot run editor/desktop --locked -- --project editor/demo --window-smoke
```

The GPU smoke test verifies the visible colors of all three starter objects
at independently projected screen coordinates (including the selected 2D
rim). Eight chrome-only repaints per tab must produce **zero** changed scene
pixels and no scene resubmissions. Moving the 2D or 3D camera must change
both the submission count and the actual pixels in the clipped pane. On the
Linux llvmpipe reference run on the black workspace, 19,298 pixels changed
for a 2D pan and 17,689 for a 3D orbit with the grid enabled. Hiding the grid
changed 8,685 pixels. An actual asset dropdown overlapping the viewport
matches separately rendered Radish chrome exactly; dismissing restores the
cached scene without resubmitting its GPU pass. See [viewport composition](VIEWPORT-COMPOSITION.md).
The threshold tolerates different GPU rasterizers. These are not
FPS or hardware performance claims. Desktop presentation and native input still need a working
display (for example Xvfb on CI) or an actual desktop session.

The redesigned Studio passed **49/49 native tests**, strict lint and the isolated
Play process smoke. The [profiling guide](desktop/bench/README.md) records real
10,000-entity interaction and idle receipts (including observed budget misses),
not hardware presentation claims.

The `editor` library remains window-independent, with `EditorModel`, the shared
command palette, prefab overrides, task queue and recovery model. Shipped game
packages do not depend on the editor.

**Play** launches an isolated copy of the current executable and passes it the
canonical scene over private pipes. It materializes the ECS snapshot and
advances a fixed-step sample simulation. **Pause**, **Step**, **Resume** and
**Stop** operate on that child, not on the edit scene. This preview does not
execute arbitrary project scripts or a shell.

Native host services route text caret positioning to IME, user-initiated
clipboard copy/paste, system cursor changes and AccessKit actions when the
provider is active. Ctrl/Cmd undo and redo respect focused text fields; otherwise
they edit the scene journal. Focus loss clears pending pointer capture.
Headless regressions cover accessible names and activation of a hierarchy row;
physical OS screen-reader and clipboard interaction still needs desktop testing.
