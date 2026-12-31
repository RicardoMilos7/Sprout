# Sprout Studio

<img src="icon/sprout.png" alt="Sprout Studio icon: two leaves on a dark green tile" width="96">

![The Project Hub first screen for creating, renaming, deleting and switching projects and engine versions](studio-hub.png)

![The demo garden in the 3D view with the house selected, move arrows, scene tree and inspector](studio-3d.png)

![The same garden in the 2D view](studio.png)

![Settings open from the top bar: theme, accent, lighting, shadows, grid and editing steps](studio-settings.png)

![The right-click menu that turns panels on and off](studio-panels.png)

![The Daylight theme with outdoor lighting](studio-light.png)

![Compact 720×600 workspace with every panel reachable through tabs](studio-compact.png)

![Compact Assets workspace with the real garden-plan texture and filtered catalog](studio-assets.png)

These are captures of the actual executable, not mock-ups. The first five are
GPU frames: Sprout's scene and Radish's widgets on one device. The compact and
tile captures use the software path. None of them is a performance claim.

Launch the native Radish editor from the repository root. Without `--project`,
Studio opens on the **Project Hub** where you can create, rename, duplicate,
favorite or delete projects, register and switch between Sprout engine versions,
and open any project directly into the editor (or return anytime via **File →
Projects…**):

```sh
carrot run editor/desktop --locked
# Or open a specific project directory directly:
carrot run editor/desktop --locked -- --project editor/demo
```

**Project Hub → New project** offers Cliff Hop (2D platformer), Seed Run (top-down), Crate Room (third-person 3D), and an empty coded game. Each creates an editable scene and a real Carrot package, not just a preview. [Make, change and export a starter](../docs/guide/README.md).

Open your own directory by changing `--project`. Its canonical edit scene is
`scene.sprout.json`. If that file does not exist the studio shows an editable
Garden starter. Only **Save** writes `scene.sprout.json`; ordinary scene edits
get a separate, local recovery copy after 1.5 seconds of inactivity. Reading
or navigating a project does not create recovery files. An invalid saved scene
opens read-only with its error instead of silently substituting the demo.

**Game menus and HUDs.** Use **Add → Game UI** to place a screen-space button, slider, text, image, bar, row or column. See [the authoring guide and working Seed Counter example](../docs/game-hud.md).

**Parented objects.** In the Inspector’s **Transform** card, choose **World**
to edit where an object appears in the scene, or **Local** to enter offsets
from its parent. Turn or resize a parent and its descendants follow in both
scene views and during play. Reparenting keeps the world pose; Undo restores
the exact previous records. For example, a child at local X=2 under a parent
turned 90° around Z and scaled to (3,1,1) appears six units along world Y.
Existing scene files still store world coordinates; no resave is needed.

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

- The **Scene** tree shows parents and children with an icon for each kind of
  object. Filter it by name, fold branches, and duplicate, group, frame or
  delete from its toolbar. The layers button keeps adding to the selection.
- Right-click an object in the tree, or press the Menu key, for everything that can
  be done with it: add a child, cut, copy, paste, duplicate, rename, change its type,
  add a component, open its code, group, move to the top level, frame, copy its path and
  delete. A right click on the empty part adds and pastes at the top level.
- **Add**, above each scene view beside the select, move and snap tools, opens a
  window with every [kind of node](#nodes) and shape. Type to search, and press
  Enter to add the marked one. Shapes carry an optional *appearance* (mesh, colour,
  rotation, scale) saved in the scene. Scenes without one still load.
- **2D Scene** and **3D Scene** show the same objects. Click or drag a box to
  select; Shift extends and Ctrl/Command toggles. Drag an object, or one of the
  arrows on it, to move the whole selection as one undo step. Moves snap to the
  grid unless snapping is off. The wheel zooms, middle drag pans and right drag
  orbits. The grid, arrows and outlines are guides: they never enter the scene.
- The **Inspector** edits position, rotation, scale, mesh, colour and the
  [components](#make-a-game) of everything selected. Type a value and press Enter, or click
  elsewhere, to apply it. A rejected value changes nothing. Fields show a dash
  where the selected objects differ. To rename one object, edit its name at the top
  and press Enter or click the tick. The tick appears only for a different,
  non-empty name; submitting an unchanged name does not add an undo step.
- **Settings**, at the right end of the top bar, has the theme (Midnight, Graphite, Daylight), accent, scene
  lighting, shadows, edge smoothing, grid, snapping and step sizes, and lists
  the shortcuts. Changes apply at once. They are stored for your user account,
  not in the project. If that file cannot be read, Studio says so and starts
  with the defaults.
- **View → Reference picture**, or the star above the 3D view, follows whole paths of light
  through the scene, 1024 for each pixel, and starts again when something changes. Compare the
  usual picture and a game's traced light with it. The grid, characters that bend, and what is
  transparent are not in it. It needs a graphics card.
- On Windows the top bar replaces the system title bar. Drag its empty parts to
  move the window and double-click them to maximize. Save is lit while there are
  unsaved changes.
- Assets and Console are open below the scene at first. Close any tab with its
  **×** or a middle click. Right-click a tab, or the space beside the tabs, to
  turn panels on and off; a reopened panel returns to its place.
- Drag tabs to dock them, resize dividers, and reopen panes from **View**.
  Windows smaller than 900×550 switch to compact tabs without changing the
  saved docking. **File → Save layout** persists `.sprout-dock` separately from
  the scene.
- The **Console** groups repeated lines and filters warnings and errors.
- Text fields use the IME caret, the system clipboard on explicit copy and
  paste, and Radish's accessibility actions when an OS provider is listening.

| Shortcut | Action |
| --- | --- |
| Ctrl+S, Ctrl+Z, Ctrl+Y | Save, undo, redo |
| Ctrl+P | Search commands |
| Ctrl+Shift+A | Add a node |
| Ctrl+D, Delete | Duplicate, delete |
| Ctrl+C, Ctrl+X, Ctrl+V | Copy, cut, paste objects |
| F2, Ctrl+G | Rename, group in a new parent |
| Menu key, Shift+F10 | Menu of the selected object |
| Ctrl+A, Esc | Select all, deselect |
| Q, W, X | Select tool, move tool, snapping |
| Arrow keys | Nudge the selection |
| F, Home, G | Frame selection, frame everything, toggle grid |
| F5, F6, F7, F9 | Play or stop, pause, next frame, restart |
| Ctrl+1, Ctrl+2, Ctrl+3, Ctrl+4, Ctrl+, | 2D scene, 3D scene, code, World, settings |

Plain keys never act while you are typing in a field or in the code. The code
has [its own shortcuts](#write-code).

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
- **Profiler** separates the last authoring command's wall time from what the
  running game reports about itself: frame rate, frame time, and mean and slowest
  simulation step. The last report and the exit code stay visible after the game
  ends. Errors from the game and from editing appear in **Console**.

### Studio update checks

In the editor or Project Hub, open **Settings → Updates** (below About).
**Stable** looks for a newer published semantic version; **Nightly** also
considers tagged prereleases such as `v0.2.0-rc.3`. Drafts and unversioned
tags are never offered. The default is Stable, checked daily. Switch to
**On launch**, **Weekly** or **Never** without restarting. Never also disables
**Check now** and cancels any further pages of a check in progress.

Checks read only the [public Sprout release list](https://github.com/RicardoMilos7/Sprout/releases)
on a worker. Studio sends no account details, project path or telemetry. GitHub
receives a normal HTTPS request, which reveals the network's IP, with a fixed
user-agent and GitHub's cache validator. Checks use a short timeout and bounded
pages. **Check now** reports when a check is still within the selected
interval or rate-limited. If GitHub is unreachable or returns malformed data,
Studio keeps working and Settings explains what happened.

A non-modal banner shows the version and an excerpt of its notes. **Remind me
later** hides it for 24 hours; **Skip this version** suppresses that version
across restarts without suppressing a newer one. **Install manually…** opens
the official release page for that version. This is the current behavior of
both source builds and locally packaged SDKs: nothing is downloaded or run by
Studio, no checkout is replaced, and no restart is requested. If the desktop
cannot open a browser, the banner itself shows the official tag URL.

An in-app installer needs an **already trusted release identity**; a
`sprout-install.json` receipt or a checksum downloaded beside an installer
does not establish the publisher's identity. [The official packaging
contract](../packaging/studio/README.md#tag-and-signing-contract) requires
owner-reviewed redistribution notices, a trusted public signing key and its
independently published full fingerprint, native publisher verification and
a protected release build. Do not fetch a key from the candidate release or
enter a private signing key in Studio. Until a trusted prior installation and
a public signed successor exist, the manual route stays in place. The
remaining transactional replacement, rollback and opt-in restart checks are
tracked in [#136](https://github.com/RicardoMilos7/Sprout/issues/136);
producing the signed artifacts is [#131](https://github.com/RicardoMilos7/Sprout/issues/131).
Check history, channel, interval and dismissals live in the per-user settings file, not in games.
Tests, captures, smoke modes and exported games never check for Studio updates.

### Nodes

![The window that adds a node: search, 2D nodes, shapes and 3D nodes](studio-create.png)

![The menu of an object in the Scene tree](studio-object-menu.png)

An object can be a node: something with a job and its own card of settings in the
Inspector.

| Where | Kinds |
| --- | --- |
| 2D | `Node2D`, `Camera2D`, `Sprite2D`, `AnimatedSprite2D`, `Label`, `PointLight2D`, `Particles2D` |
| 3D | `Node3D`, `Camera3D`, `DirectionalLight3D`, `OmniLight3D`, `SpotLight3D`, `WorldEnvironment`, `Sprite3D`, `Particles3D`, `Model3D` |
| Both | `Area`, `Timer`, `AudioPlayer`, `AudioListener` |

The scene views and the game window draw them with the same code. A marker stands
for what the game does not show, such as a camera. The game opens in 2D or 3D after
the scene's camera, and looks through it. The game's code sees
every node as a [component](../packages/game/README.md#nodes-from-code) that it can change,
add and remove. While the game plays, the node's card shows the values the game has now, and
a change there goes to the game and not to the scene.

Pictures, sounds and models are files of the project; pick one in the node's card. While you
edit, animations and particles stand still, and sounds are played only in the game.
There are no animation tracks. Physics bodies are [components](#physics), not nodes. A child
follows the position of its parent, but not its rotation or scale.

### Models and materials

![The brick wall's Material in the Inspector, crates that are models, and the list of Assets](studio-models.png)

Put a GLB file anywhere in the project and choose **Refresh** in **Assets**. Drag it from
there into a scene view, where it stands on what is under the pointer, or select it and
choose **Add to scene**. It becomes a `Model3D` node; the folder button in the node's card
chooses another file. A click in the 3D view picks a model by its triangles. The 2D view
shows its outline only.

A file with animations lists them in the node's card, one click each. **Start at**, **Speed**
and **Repeat** say how it plays, and **Fade** how long it takes when code changes to another
one. The scene view shows one moment of it; press **Play** to see it move.

A model brings its own materials. For a shape, or to replace those of a model, choose
**Add component → Material**: colour, metal and roughness, normal and emissive maps, glow
and opacity. The colour itself is that of the object.

A file that another program saves again is read again within a second or two. When a file is missing or
cannot be used, the card and the **Console** say why. The 3D view shows a checkered cube,
or the last version that worked. [What a file may hold](../packages/game/README.md#models-and-materials).

### Scenes and prefabs

The **Project** panel lists the scenes of the project: create, open, rename and delete them, and choose the
one that starts. Below them are the prefabs, objects saved once to be used many times:

- Select objects under one parent and choose **Save as prefab**, in the panel or with a right click. A name
  typed above is used, or that of the object. The selection becomes the first copy.
- **Place** puts another copy in the middle of the view. Change it like any other objects.
- Click a prefab to edit it as a document of its own, save it, and open a scene again. The copies take over
  what changed, all in one step for Undo. What you changed in a copy stays, field by field and seen from the
  parent, so a copy that was moved or turned is still the same copy.
- In the Inspector, below Hierarchy, **Reset copy** drops the changes of the selected copy and leaves it
  where it stands, **Edit prefab** opens its prefab, and **Detach** makes it independent.

Copies follow when their scene is opened in Studio, so open and save the other scenes that use a prefab
before you run or ship the game without Studio. A prefab cannot be put in itself, and copies of a deleted
prefab stay as they are. In code, `commands.prefab("Moth")` spawns one by name
([more](../packages/game/README.md#scene-changes-and-named-prefabs)).

### Data files

Games with a struct marked `#[data]` keep its entries in files, and the **Data** panel (Ctrl+5) lists,
searches and changes them, several at once, and shows what uses an entry and what is wrong. Changes are
written at once, so a playing game shows them; **Undo** in the panel takes them back.
See [the guide](../docs/game-data.md#the-data-panel).

![The Data panel](studio-data.png)

### Inspect and refactor the running World

Open **World** beside the Scene tree. **List** is the source outline; **Order** shows
execution order left to right, with arrows only for declared or inherited dependencies.
Select a system to see incoming/outgoing edges and their reasons. **Connect to…**, then
a second system in the same phase, writes a real `after` (or `before`) annotation.
You can remove a game-owned explicit edge and **Undo order edit** restores the original
source. A cycle, read-only plugin or unsaved/conflicting source is not overwritten.
Search includes groups, and the graph shows at most 16 matching systems per page.

**Checks** distinguishes source-only observations from **Live** snapshots. It flags
unused components, events without a subscriber and conflicting writers without a
declared order; paths through groups and intermediate systems count as ordering.
A live row reports how many of a system’s actual typed query parameters currently
find no entity. This includes optional, disjunctive and change filters; a quiet
`Changed<T>` window may simply mean nothing changed. **Cost** ranks the mean
microseconds per observed frame over the last three wall-clock seconds. Hover a row
for its sample count. It measures data the player actually sent, not unobserved frames.

**Rename** uses `carrot lsp`. Save open edits, stop Play, select a game-owned component,
field or system, then enter the new identifier. Studio checks the semantic edits against
the source it opened and updates reflected addresses in **every catalog scene and prefab**,
including prefab baselines. It preserves unrelated identifiers, labels and string values;
recognized system-order annotations and scene system toggles follow renamed systems.
**Undo project rename** restores the original bytes, provided no affected file has since
changed. The operation has bounded source/history storage (32 MiB); oversized jobs or
unsupported references are refused rather than partly applied. Replacements are atomic
per file with rollback on write errors, not a filesystem-wide transaction on power loss.

### Make a game

![The World panel beside the Scene tree, with one component open and the systems that use it lit](studio-world.png)

A game is an entity component system written in Carrot, much like Bevy. An object of
the scene is an *entity*. A *component* is data you give to objects, a *system* is a
function that runs every frame over the objects that have certain components, a
*resource* is one value for the whole game, and an *event* tells other systems that
something happened. You mark them in the code:

```carrot
#[component]
struct Seed {
    /// Degrees a second.
    spin: f32,
}

#[system]
fn spin(seeds: Query<(&mut Transform, &Seed)>, time: Res<Time>) {
    for (at, seed) in seeds.iter() {
        at.rotation.y += seed.spin * time.value.delta
    }
}
```

That is all the wiring there is. Studio reads the marks, writes the code that joins
everything, and builds it when you press **Play**. The [game API](../packages/game/README.md)
lists what a system can ask for.

**World**, a tab beside **Scene** on the left, shows how the game fits together, read
from the source as you type. Every system, component, resource and event is one line.
Click a line to open it in place: the others that have to do with it light up and say
how, such as `changes` or `sends`. The names inside are links to those lines, and
**Code** goes to the source. Grey names belong to the engine.

- Systems are in the order they run. The switch in an open one turns it off for this
  scene, also in a game that is running.
- Components have the number of objects that use them. **Select** picks those objects,
  and **Add to selection** gives the component to the selected ones.
- Resources open on the values they start with, which you can change here.
- Events open on who sends and who hears them.
- Marks that do not work, such as `#[component]` on a function, with a way to the line.

While the game plays, the same lines show the live numbers: what each system costs,
how many objects have a component, the values of resources and how many events were
sent.

![The Inspector with a component of the game and the list of others to add](studio-components.png)

In the **Inspector**, every component of the selected objects is a card with its
fields: numbers, switches, choices for an enum, X, Y and Z, and a picker for a field
that names another object, a file, a scene, a prefab or a colour. A grey value is the one in the code; the arrow beside a
changed one goes back to it. The comment above a field is its tooltip. While the game
plays, the fields show and change the running object, and that lasts until you stop.

![A drone's route in the Inspector: a list of stops, one of them open with its place, wait and colour](studio-lists.png)

A list has **+** to add an item, and each item has arrows to move it and a bin to remove
it. Structs, and lists in lists, fold open. An `Option` of one is given a value with
**+** and none with **×**. The game's code can give a field a range, steps, a unit, a
group and a kind of picker, or hide it:
[How Studio edits a field](../packages/game/README.md#how-studio-edits-a-field).

You can also drag onto a field: a file from **Assets**, a scene or prefab from **Project**,
an object from the scene tree, or a colour from **Appearance**. The field lights up when
it takes what you hold. Dropped on a list, it becomes a new item.

With several objects selected, a change goes to all of them and each keeps the rest of
its value: the wait of stop 2 changes and its place stays. A name in orange says that the
values differ. An object without a stop 2 is left alone, and Studio says how many
changed. Everything here can be undone, and each change of a list is one step.

At the foot of the Inspector, after the object's cards, **Add component**
opens a picker below the **Add component** and **New** buttons. It lists
the components of the game and the built-in `Timer` and
`Area`. **New** writes one: give it a name, pick what it starts as and Studio makes the
file, opens it and gives the component to the selected objects. **World** does the same
for systems, resources and events. A project without game code gets a `game` folder at
the same time; Studio finds Sprout's library beside itself or in an engine version of
the Project Hub.

#### Physics

![A 2D game with its colliders drawn: green ground, a purple character and a blue area](studio-physics.png)

**Add component** also has `RigidBody`, `Collider`, `PhysicsJoint` and
`CharacterController`. A body brings its collider along. In a 2D scene it moves in the
plane of the screen; the choice `plane` in its card says which. The card shows only the
sizes that the chosen shape has. The first of them adds the physics engine to the game's
`carrot.toml`. Gravity and the layers that can touch are the resource `Physics` in
**World**.

Both scene views draw colliders as lines: green stands still, orange moves, blue only
notices, purple is a character and pink is a joint. In the game window, **Picture and
window → Colliders** does the same for the running game. The
[game API](../packages/game/README.md#physics) says what the code can do with them.

![The window for new game code, with templates in three columns and a row of kinds](studio-templates.png)

There are 20 templates, from an empty component to **Player**, **Platformer**,
**Spawner**, **Health** and **Camera follow**. To make your own, open a file,
right-click its text and choose **Save as template…** (also in the **File** menu of the
code's own window). It appears under **Mine** in every project, where you can also open
it to change it, or delete it. It is an ordinary Carrot file in the `game_templates`
folder beside Studio's settings:

```carrot
//! template: Fire fly
//! about: Glows at night
```

`PartName` in the code below stands for the name you give, and `part_name` for the same
name in the names of systems. Templates that a project keeps in its own
`game_templates` folder are offered too, so a team can share them.

A project has game code when it is a [game package](../packages/game/README.md) itself
or has one in a `game` folder. Studio builds and runs it only when you press **Play**,
always in a child process. What systems log appears in the console. Saving a source file
swaps the new code into the running game, which keeps its objects and values.

#### Plugins

![The World panel with the systems, components and resources of a game and of two plugins](studio-plugins.png)

Packages can bring components, systems, resources and events. The World panel shows what a
game has itself first, then the items of each package under its name. The list **Plugins** at
the end has a switch that keeps all systems of one from running in this scene, and says when
another plugin needs it.

**Add plugin** offers bundled plugins and takes the folder of any other. For a published Git
plugin, enter its public HTTPS repository and exact version tag. Studio verifies the tag and
checks any declared `sprout_game` dependency range before it writes a pinned revision to the
game's `carrot.toml`. The next **Play** builds the plugin with the game. Install only code you trust.
Tag, compatibility and installer failures are shown beside the Git form and in the console; a
missing tag reports the bounded Git reason there. The real Studio widget test uses an offline
local tagged repository, so a live public HTTPS server remains a separate qualification gate.

For shared recommendations, add a `plugins.sprout.json` file at the project root and click
**Read project plugin catalog**. Choosing an entry fills in the form without installing it:

```json
[
  {
    "name": "Farm Clock",
    "description": "A calendar for crops",
    "url": "https://example.test/games/farm-clock.git",
    "tag": "v1.2.0"
  }
]
```

**Check for Git updates** looks for a newer stable tag and verifies it against the engine in
this project. Review the old and new versions and the pinned Git commit, then click **Apply reviewed
update** to pin it. Checking and reviewing never change the dependency. The receipt belongs to the
exact game manifest and resolved installed checkout. A moved tag, changed dependency, different
project, or changed lock checkout invalidates it; check again. A new install cannot overwrite an
existing dependency or its local alias. Repository-subdirectory and aliased Git updates require
an intentional manifest edit. Stop Play before installing, updating or removing a plugin.
While the resolver is running, do not edit the manifest in another editor: Carrot currently
cannot protect a concurrent external save during `carrot add` ([Carrot #2345](https://github.com/RicardoMilos7/carrot/issues/2345)).

**Remove** lists the components, resource settings and disabled systems in the current scene.
Leave them for later, or remove them in one undoable scene edit. Select **Inspect all saved
scenes and prefabs** to plan a project-wide cleanup. Finish saving and stop Play before confirming.
**Undo project plugin cleanup** restores the exact previous documents and refuses to overwrite later
edits. Neither undo action reinstalls the package. The files of a plugin are never deleted.

Settings of a plugin are its resources: open one under **Resources** to give it first values
for this scene. [Plugins](../packages/game/README.md#plugins) says how to write one.

### Export a game

![The export window: the game's title and version, where its package goes, and the Export button](studio-export.png)

**File → Export…** makes a ZIP file that a player unpacks and starts, without
Sprout or Carrot. The code is compiled into a program of its own, and nothing of
Studio is in it. The window shows each step and can stop it; close the window
and the export goes on, with its progress in the status bar. **Show in folder**
opens the place of the finished package. Save your changes first: an export
takes what is stored.

**File → Project settings…** has the title, the version, the icon, the size of
the window, fullscreen, the start scene, and under **Picture** how edges are smoothed
how large 3D is drawn ([compared](../games/aa-demo/README.md)) and how far its light is
followed ([compared](../games/trace-demo/README.md)). They apply at once and are in
`game.sprout.json`, except the start scene, which the project's scenes name.

A package is for the system that Studio runs on. `sprout export desktop` makes
the same one; its [guide](../cli/README.md#export-a-game-made-in-studio) says what
is inside, and what an unsigned program means for players.

### Write code

![The Code tab: a tab for each open file and a Carrot file with completion](studio-code.png)

**Code** sits beside the 2D and 3D scenes. An object with components of the game has an
icon at the end of its row in the **Scene** tree; click it, or **Code** on a card, to go
to the source.

The tab keeps to the code itself: a tab for each open file, and buttons for something
new, another file and the full editor. Close the last file to come back to the list of
what the game is made of.

![The code's own window, with files and methods on the left, menus, play controls and a minimap](studio-code-window.png)

Press **F11**, or the button at the right of the file tabs, to open the full editor
in a window of its own. It adds menus, the open files and methods, a minimap and
the play controls. Both windows show the same project: code you open from the scene
appears there, new components show up in the Inspector, and unsaved text, problems
and the running game are the same in both. Close the window or press F11 again to
put the code back into Studio, with every file still open. On Windows this window has
Studio's own title bar with the menus in it; drag its empty parts to move it.

The editor talks to Carrot's own language server, `carrot lsp`, which it starts
when you open the first Carrot file and stops with the project. It provides
completion with documentation, argument help, descriptions under the pointer,
problems as you type, definitions, uses, renaming, quick fixes, inline hints and
formatting. If `carrot` is not on your `PATH`, the bottom bar says **No language
server**; colours, folding, the method list and completion of names in the file
still work.

- In the code's own window, the open files and the methods of the current one are
  on the left, each with a filter.
- Arrows in the margin mark functions that fill in an interface.
- Unsaved files are marked with a dot. **Play** saves them first, so the game runs
  what you see. Saving formats the file unless you turn that off. Closing Studio
  asks about unsaved code. If Studio stops unexpectedly, reopen the same project
  and choose **Review code drafts** in the status bar. Compare each draft with
  the saved file, then restore it into an unsaved tab or discard just that copy.
  See [code draft recovery](RECOVERY.md#unsaved-code-files) for timing and limits.
- If another program changes a file you have open, Studio loads the new text. If
  you also have changes, it asks which to keep and never overwrites silently.
- **Settings → Code editor** has twelve colour themes, the text size and switches
  for the window's minimap, guides, hints, suggestions and formatting.

| Shortcut | Action |
| --- | --- |
| F11 | Open the code in its own window, or put it back |
| Ctrl+S, Ctrl+Shift+S | Save, save all |
| Ctrl+O, Ctrl+N, Ctrl+W, Ctrl+Tab | Open file, new component, close, next file |
| Ctrl+Space, Ctrl+., Ctrl+I | Complete, quick fix, describe |
| F12 or Ctrl+click, Shift+F12, F2 | Definition, uses, rename |
| Alt+Left, Alt+Right | Back, forward |
| Ctrl+F, Ctrl+H, F3 | Find, replace, next match |
| Ctrl+G, Ctrl+Shift+O | Go to line, go to function |
| F8, Shift+F8 | Next and previous problem |
| Ctrl+D, Alt+click, Ctrl+Alt+Up/Down | More carets |
| Ctrl+/, Alt+Up/Down, Ctrl+Shift+K | Comment, move and delete lines |
| Shift+Alt+F, Ctrl+Shift+[ | Format, fold |
| Ctrl+wheel, Ctrl+0 | Text size, reset |

A saved dock layout from an earlier version opens without the newer tabs; press Ctrl+3
for the code and Ctrl+4 for World.

### Paint a tile level

![The Tile map pane below the 2D scene: the level of Cliff hop, its tiles, the shape of the chosen one and the paint tools](studio-tiles.png)

This 1180×760 picture is the native binary's software capture.

A level is shown in the scene, and in the game, by a **TileMap** node:

1. Add one with **Add → TileMap**, and choose the picture that holds the tiles.
2. Right-click the tabs below the scene and turn on **Tile map**. Choose the size of a tile
   and of the level, then **New level**. Its palette is every tile of the picture that has
   something in it.
3. Paint. The scene shows the level as it is being painted, before it is saved.
4. **Shape** says how the chosen tile is solid: not at all, all of it, only from above, or
   as a slope up to the right or left. The green outlines in the 2D scene show the result.
5. Save the level, then press **Play**. The game reads the saved file; Studio warns when the
   open level has changes that it will not see.

When tiles were added to the picture, the button beside **Shape** brings them into the
palette. Systems of the game change tiles with
[`Tiles`](../packages/game/README.md#tile-maps).

**Open level** opens `level.sprout.json`, the one file that this pane edits; a node can
show any other level file of the project. Nothing is written until **Save level**, and
**New level** never replaces a file that already exists.

Choose an actual tile swatch, layer, tool and brush radius from the grouped
tool rows. **Fit** recenters the whole finite level; zoom changes progressively
around the relevant view anchor. The canvas previews the pending brush footprint
without publishing it to the saved level. A primary drag paints a continuous
stroke as **one undo step**, Escape cancels it, the wheel zooms around the
pointer, and middle-drag pans. **Fill**, **Erase** and **Pick** operate on the
active layer. The cell arrows and **Apply** provide the same edits without a
pointing device. After interacting with this pane, Ctrl/Cmd+S and
Ctrl/Cmd+Z/Shift+Z apply to the level rather than the entity scene.

The pane shows the active layer with the picture of the first tile map that shows
the level, or of the selected one. Without a picture each tile is a colour. It uses the
level's actual rectangular, diamond or hex geometry and layer parallax. Scene and level files have separate edit histories.
**Save and close** waits for both dirty documents; a failed level write or an
external file change leaves the editor open with its edits intact. Each open
level also has its own crash-recovery draft after 1.5 seconds without an edit,
stored under `.sprout-level-drafts/`. Reopening that file offers **Recover edits**
(a dirty document with a fresh undo history) or **Use saved file** when the saved
base still matches; a successful save, undo back to the saved state, or an
explicit discard retires only that file's draft while other open levels keep
theirs. Recovery keeps the last idle snapshot, not its undo journal. See
[Tile authoring](LEVELS.md) for the shared commands, file format and limits.

From the repo root, these diagnostics exercise distinct paths:

```sh
# Real engine viewports + Radish chrome, no window required; fails if GPU is unavailable.
carrot run editor/desktop --locked -- --project editor/demo --gpu-capture studio-2d.png
carrot run editor/desktop --locked -- --project editor/demo --gpu-capture-3d studio-3d.png
carrot run editor/desktop --locked -- --project editor/demo --gpu-smoke
# GPU captures take a size, a scale and a few actions, applied in order.
carrot run editor/desktop --locked -- --project editor/demo --gpu-capture out.png --size 1440x900 --menu Settings --set theme=daylight
# The code editor with the real language server: go to a place, type, and wait for the answer.
carrot run editor/desktop --locked -- --project games/script-demo --gpu-capture code.png --open code --run code:at:26:1 --run "code:type:time."
# The World panel with one component open, or a new component being made.
carrot run editor/desktop --locked -- --project games/script-demo --gpu-capture world.png --open world --run world:Beetle
carrot run editor/desktop --locked -- --project games/script-demo --gpu-capture new.png --select 0000000000000004 --run part.new
# The same for the code's own window.
carrot run editor/desktop --locked -- --project games/script-demo --gpu-capture window.png --size 1240x820 --run view.code_window --run code:at:26:1
# Write the app icon as PNG, ICO and SVG.
carrot run editor/desktop --locked -- --export-icon editor/icon

# Software Radish-only reference. It does NOT prove GPU scene submission.
carrot run editor/desktop --locked -- --project editor/demo --capture studio-cpu.png
# Project-local tile document loaded into the actual Radish pane; fails if absent or malformed.
carrot run editor/desktop --locked -- --project games/hop-demo --tile-capture studio-tiles.png
# Compact workspace and real filtered asset preview.
carrot run editor/desktop --locked -- --project editor/demo --compact-capture studio-compact.png
carrot run editor/desktop --locked -- --project editor/demo --asset-capture studio-assets.png

# Play, pause, step, restart and stop a real game process, then verify the edit scene stayed unchanged.
carrot run editor/desktop --locked -- --project editor/demo --play-smoke
# Read the game's code, play the sample game to a win and save a picture of Studio beside it.
carrot run editor/desktop --locked -- --project games/script-demo --play-capture play.png
# Export the project from the File menu and save a picture of the finished window.
carrot run editor/desktop --locked -- --project games/hop-demo --export-capture export.png
# Draw the game window itself on the GPU, without opening it.
carrot run editor/desktop --locked -- --project games/script-demo --game-capture game.png --run stats
carrot test editor/desktop --locked

# Requires a real window system (or a CI display). Succeeds only after both tabs and the code's own window present.
carrot run editor/desktop --locked -- --project editor/demo --window-smoke
# Opens the game window from Studio, waits for its frames and closes it.
carrot run editor/desktop --locked -- --project editor/demo --game-smoke
```

The GPU smoke test verifies the visible colors of all three starter objects
at independently projected screen coordinates, and the selected one's amber
outline. Eight chrome-only repaints per tab must produce **zero** changed scene
pixels and no scene resubmissions. Moving the 2D or 3D camera must change
both the submission count and the actual pixels in the clipped pane. Hiding
the grid must remove rasterized lines, and the move arrows must appear without
redrawing the scene. An actual asset dropdown overlapping the viewport
matches separately rendered Radish chrome exactly; dismissing restores the
cached scene without resubmitting its GPU pass. See [viewport composition](VIEWPORT-COMPOSITION.md).
The threshold tolerates different GPU rasterizers. These are not
FPS or hardware performance claims. Desktop presentation and native input still need a working
display (for example Xvfb on CI) or an actual desktop session.

The desktop package has 178 native tests: `carrot test editor/desktop --locked`.
Its debug builds are lightly optimised, because Studio's largest views need more
than the 1 MB default stack of Windows without that. The optional language-server tests talk to a real
`carrot lsp` and run only with `SPROUT_LSP_TESTS=1`. One builds every template
and runs only with `SPROUT_SCRIPT_TESTS=1`. The [profiling guide](desktop/bench/README.md)
records real 10,000-entity interaction and idle receipts from an earlier
layout. The current inspector and tree mount about four times as many widgets
at that size. On a Ryzen 7 5800X3D and Radeon RX 7800 XT the median select, page, nudge
and undo take 2.9–7.9 ms including the GPU pass, and 99 of 100 less than 14 ms.

The `editor` library remains window-independent, with `EditorModel`, the shared
command palette, prefab overrides, task queue and recovery model. Shipped game
packages do not depend on the editor.

### Inspect a running game

While playing a scene with or without a game code package, open **Scene → Inspect running world** to see
entities as they exist in the game process, rather than its original editable scene.
Filter by exact component type (case-insensitive), page through 32 objects at a time,
then select an object and click a reflected field to watch its last 32 changed samples.
Spawned objects have their own durable runtime IDs. Samples are taken on editor polls,
not on every game instruction. Returning to the edited scene leaves its selection intact.

If a game system panics, Studio keeps the original panic site and its enclosing
registered system even when a long stack trace follows. The game's code is built
without debug information, which makes an edit arrive about three times as fast. A panic
names its place either way; a trace that names the lines of all callers needs a
debug build, which the game started after a crash gets by itself. It opens the source line and column when they are inside the current
game's source tree; the Console row can reopen it. Plain OS exits and stripped/external
frames do **not** invent a file or a system. Run the native guest smoke (including a
second invocation that is *supposed to fail* at `seed.ct:8:19`) with:

```sh
carrot build packages/script_host --example live_world --locked -o ./sprout-world-probe
./sprout-world-probe packages/game
./sprout-world-probe packages/game crash
```

#### Stop on a breakpoint and inspect variables

1. Install the Carrot toolchain and its LLDB DAP backend (`lldb-dap` on PATH,
   or use `CARROT_DAP_BACKEND` to name it). Start the project with **Play**.
2. In **Code**, save the source. Put the caret on an executable line, then press
   **F9** or choose **Debug → Toggle breakpoint at caret**. You can also click
   the left gutter beside any line without moving the caret. Click again to
   remove it. A hollow dot is pending; a filled dot is verified by the adapter.
   The Debugger panel shows the same status and the resolved line;
   the backend may move a breakpoint on a blank/comment line.
3. Choose **Debug → Attach debugger to running game**. Studio attaches only to
   the game process it launched. A breakpoint pauses that process (not Studio).
   The panel selects the first project frame and opens its file/line. Choose a
   different frame to see its scopes; select a scope or a variable with
   children to expand it. These are the debugger's actual locals, not editable
   scene properties. **F5** continues; **Detach** keeps the game running.
4. Production signing and OS debugging permissions still apply. If attachment
   is denied, Studio reports the backend error and leaves gameplay alone. It
   never changes system ptrace or code-signing settings. Optimized-away values
   may be unavailable.

A breakpoint or an attached debugger needs debug information in the game's code.
Studio builds with it while there is a breakpoint, while the debugger is attached,
and after a crash. If you set the first breakpoint while the game runs, Studio
builds the code again and swaps it in with the game's state; the Console says so,
and the breakpoint stays pending until then. Remove all breakpoints and detach to
get the faster builds back.

Run `python scripts/check-debugger.py` on a desktop that permits native debugger
attachment. It builds and starts its own fixture, binds a real source line,
and requires the debugger to read `sap = 41` from its stack before continuing.
Then it does the same in a system of a game library that is loaded like Studio's.
It passed on Windows 11 with `lldb-dap` 23.1.7 on 2026-12-28.
On POSIX, `--protocol-only` exercises the **real Carrot adapter transport** with
a scripted backend, including source resolution, variables and disconnect;
this is explicitly not a substitute for the native LLDB test. It runs in Linux CI.
The **Desktop** workflow requires both native breakpoint/stack-local probes on
Apple Silicon when debugger or host sources change. You can also request them
using the manual **native_debugger** option. A denied native attach fails the
check; a passing scripted peer is not substituted.

### The game window

![The game window with its toolbar, a running game and the full statistics panel](studio-game.png)

**Play** opens the game in a window and a process of its own, with its own frame
loop. The scene in Studio stays as it is and can be edited meanwhile; the game
keeps the copy it started with. The label beside Studio's play controls and the
game window's own title and toolbar say whether it is building, running, paused or
failed. Code that does not compile, crashes or never returns is reported in
the console, and cannot take Studio down.

| Control | Key | What it does |
| --- | --- | --- |
| Stop | F5 or F8 | Closes the window |
| Pause, next frame | F6, F7 | Hold F7 to run on slowly |
| Restart | F9 | Starts the scene again |
| Speed | | 0.1× to 8× |
| 2D, 3D | | Which view shows the game |
| Camera | F4 | Enable **Picture and window → Navigate camera** to drag or scroll the camera instead of sending pointer input to the game; F4 gives control back |
| Input | | Choose active devices, see pressed controls, and [edit project bindings](../docs/game-input.md) |
| Statistics | F3 | Frame rate and time; press again for the slowest frame, simulation time, a graph, objects, memory and resources |
| Picture and window | | Frame rate limit, aspect ratio, window size, grid, colliders, objects without a look, smooth edges, shadows, on top |
| Fullscreen | F11 | |

The arrows, WASD and a controller's left stick move the stick. Space and A are
`jump`, Enter and X are `use`, Shift, RB and RT are `run`, Escape and B are
`cancel`. Letters and digits are actions with their own names, and so are the
controller's buttons: `pad_a`, `pad_b`, `pad_x`, `pad_y`, `pad_lb`, `pad_rb`,
`pad_lt`, `pad_rt`, `pad_select`, `pad_start`, `pad_l3`, `pad_r3`.

A project without game code gets a sample simulation that moves the first enabled
Actor.

Native host services route text caret positioning to IME, user-initiated
clipboard copy/paste, system cursor changes and AccessKit actions when the
provider is active. Ctrl/Cmd undo and redo respect focused text fields; otherwise
they edit the scene journal. Focus loss clears pending pointer capture.
Headless regressions cover accessible names and activation of a hierarchy row;
physical OS screen-reader and clipboard interaction still needs desktop testing.

When a game declares a `#[relation]`, its source object's Inspector shows the
usual `target` picker. Select the destination to see **Incoming relations**:
jump to an owner, unlink it, or use **Link … from** to choose a source without
losing the selected target. Changes are undoable. Duplicating or pasting several
objects remaps links *within* the selection; links to objects outside it keep
their destinations. Fields on unrelated components are never guessed to be links.

### Author game screens in Studio

Open **View → Open Screen Workspace** (or find it in the command palette) to work on files in
`screens/`. Create a screen, select an element in the outline, then add a control, move it among
its siblings, or edit its label, size, spacing and alignment. The searchable binding picker lists
actual resource fields by compatible setting: caption text, numeric slider/bar, boolean check,
enabled and visibility. Missing or incompatible resource links show the authored element address;
plain example/system values can still be supplied separately. Button and editable-control event
pickers include declared events with payloads that can be initialized. Alternatively,
**Navigate on press or change** opens a declared screen, closes one, or closes the
current screen using an explicit typed action. Missing targets are reported, and
**Clear action** removes an action without altering the surrounding element. Set payload fields as JSON
(primitive types are checked before applying), or route a compatible input/check/slider/choice
value into a payload field. Custom event codecs retain runtime validation. Arbitrary component
and data-definition field links still require a game-provided value/list; this picker does not
pretend those are direct resource fields. Screen Undo and Redo only change the open draft. Save writes
the ordinary `*.screen.json` file atomically and refuses to overwrite a file another editor changed.

The palette includes tables, tabs, choices, charts, diagrams, drawing and scene
camera panes, as well as common form controls. A **Table** starts with sortable
sample rows; **Rich text and tooltip** starts with a styled caption and a real
tooltip. Use **Wrap as window** to make the entire screen a movable window.
Choose an anchor on a non-window root to position the screen over the game.

The preview uses the same native Radish controls and authored project theme
and markup styles as the running game. Switch its window dimensions, language,
interface scale (75–200%), or preview theme (project, stock dark, high contrast,
blue/orange or purple/gold). Scale and theme choices only affect this isolated
preview; they never overwrite the authored theme or a running game's settings.
Use Project scale / Project theme to restore the project's actual choices.
Supply example bindings such as
`{"values":{"treasury":"120"},"rows":{"cities":[{"id":"port","name":"Harbor","gold":"24"}]}}`.
Under **Repeat from example lists**, select a child widget or table and pick a
list plus a field that is unique and nonempty across its sample rows (`id`, for
example). The widget becomes an `Each` template; its key comes from that row.
A table's **Build table** creates a single bound row template, with sortable
columns for sample fields common to every row, numeric cells where every sample
value is a finite number, and the same stable row-key field. This replaces the
selected table's columns in one undoable edit; choose Undo to recover them.
The preview and game evaluate their real list values, not copies of sample data.
Systems can supply that list through `screens.fill`; arbitrary ECS definitions
are not inferred by this sample-driven picker.

The development **Design** mode selects the real mounted widget when you click
it. Drag a palette item, an outline row or a visible element into a container
to insert or nest it. Dropping near a sibling's edge reorders; the green guide
shows the landing area. Drag the selected element's lower-right handle to resize
on a four-logical-pixel grid. Release commits one undoable edit; Escape or an
invalid/self-descendant drop does not change the document. Click **Interact with
preview** to test actual widget events, typed values and tabs without starting
game code; **Design screen** returns to visual editing. Inspector fields remain
available for exact dimensions and properties in both modes. Actual physical
mouse/touch interaction on every supported desktop is not implied by the
retained-driver tests.

Use the existing settings syntax for richer details, including bindings and
payload fields. The headless `sprout game edit-screen` command uses the same
document and undoable edit model.

**Reusable widgets** saves a selection to a named `screens/pieces/*.piece.json`
file without overwriting an existing definition. Insert a piece by name, then
use the instance's typed parameter fields (Enter applies, Reset to default
removes an override). A piece is a reference in the screen, not an editable
copy of all its children; the property inspector controls its root. **Refresh
files** reloads shared definitions into the preview. Screen Undo/Redo and Save
remain independent of definition files. See [the piece format and nested
parameters](../docs/game-screens.md#reusable-widget-pieces). While playing a native project in Studio, saving a screen or piece updates
its file-backed retained view through the running game, including while paused.
The unsaved draft stays in the design preview; Save publishes it to the watched
project. Invalid edits keep the previous running UI and report the problem in
the Console. Old game libraries must rebuild for Stage ABI 16. The developer
watcher is bounded and does not run in packaged games.
