# Sprout Studio

![Actual Radish studio showing a selected Sapling, reflected properties and the project asset catalog](studio.png)

This 1180×760 PNG was captured from the native Linux executable with Radish’s
software renderer using the command below; it is not a mockup or a window-system test.

Launch the native Radish editor from the repository root:

```sh
carrot run editor/desktop -- --project editor/demo
```

Open your own directory by changing `--project`. Its canonical edit scene is
`scene.sprout.json`. If that file does not exist the studio shows an editable
Garden starter; nothing is written until you explicitly **Save**. Invalid scene
files report their error instead of being silently replaced by the demo.

- Use the **Hierarchy** to select an object. **Multi: on** adds to the
  selection; arrow buttons in **Inspector** nudge every selected object as a
  single undoable change. Object names and reflected components use the same
  typed commands as the headless editor.
- Click a reflected property such as **health**, enter a JSON value, and choose
  **Apply to selection**. A rejected edit leaves all selected objects as they
  were. **Undo** and **Redo** travel through the shared command journal.
- Drag Radish tabs to dock them, drag dividers to resize, and reopen closed
  panes from **View**. **File → Save layout** persists `.sprout-dock` separately
  from the scene. The **Commands** palette searches actions by name.
- **2D Scene** projects real authored coordinates; **3D Scene** orbits the
  same objects using the editor camera. Blue markers represent authored objects,
  green markers are roots, and the amber ring identifies the selection. These
  authoring markers are not a claim that arbitrary game meshes or scripts run.
- **Assets** reads actual metadata in the project's `assets/` directory.
  Select a row for its stable UUID, source, and license. No game code or import
  scripts run when browsing. **Refresh** and file writes run off the UI thread.
- **Profiler** shows the last user edit's elapsed wall time, not an estimated
  framerate. Errors from imports and editing appear in **Console**.

For a reproducible PNG of the actual Radish widget tree (no display required):

```sh
carrot run editor/desktop -- --project editor/demo --capture studio.png
carrot test editor/desktop
```

The `editor` library remains window-independent, with `EditorModel`, the shared
command palette, prefab overrides, task queue and recovery model. Shipped game
packages do not depend on the editor.

**Play** launches an isolated copy of the current executable and passes it the
canonical scene over private pipes. It materializes the ECS snapshot and
advances a fixed-step sample simulation. **Pause**, **Step**, **Resume** and
**Stop** operate on that child, not on the edit scene. This preview does not
execute arbitrary project scripts or a shell.
