# Changelog

This records user-visible changes to Sprout, not changes to Carrot itself.
The current development version is 0.1.0; this is not a published release.
See [release policy](docs/release-policy.md) for compatibility and migration
rules and [verified progress](docs/progress.md) for measurements and platform
qualification.

## Unreleased — 0.1.0 development

### Changed

- Sprout builds with a Carrot `main` build after 0.15.0 (`840bea164698`); project manifests name `0.14.0-dev`, which is what that build calls itself.
- Chinese and Japanese punctuation and Thai and Hindi marks are now placed correctly in screens of games on Windows.
- Small edits of a numeric texture made by a game no longer create a second, full-size copy of it on the graphics card.

### Added

- Systems of one phase that share no data now run on several threads by themselves, with the same saves and logs as on one thread. By default there is a thread for each processor, up to 8 (`App.set_workers`). Systems that run together have no order for effects outside the game's data, such as `println`; state one with `after` or `before` where that matters (#157).
- Independent ordinary list-resource systems can opt in to persistent native workers with `#[system, parallel_resources]` and the regular `ResMut<W>, Res<R>` signature. Workers own their inputs, publish changes in serial schedule order, and use the same direct serial handler in the browser or at barriers (#157).

- Game screens can show made textures, embed 2D and 3D cameras, and draw a named custom element from simple marks. Unchanged captures and drawing geometry are retained; pointer presses report the original drawing coordinates (#196). See [game drawing](docs/game-drawing.md#textures-in-game-screens).

- Game input profiles support modifier-key shortcuts, one-shot rebinding of navigation keys, and native clipboard shortcuts in game text fields (#174).
- Editing part of a made mesh updates only the affected triangles in its existing 2D or 3D GPU buffer. Shared corners keep their adjoining flat normals and bounds correct (#186). A WGSL `// sprout: cutout` header makes its holes match the sun and lamp shadows and contact depth. Whole-number and floating-point textures that receive only complete updates keep a single GPU image; the sparse-write backing is created only on demand.
- Studio can edit several tile levels at once, with separate undo and recovery. Double-click a TileMap in the hierarchy to open its file. The Tile map pane can open, create, copy, rename and delete levels, and Play offers to save first (#190).
- Desktop scene exports can preview unreferenced media with `--list-media` and leave it out with `--omit-unreferenced-media`. Files used at runtime by name can be kept with `--file`; the default still ships all media (#192).
- Context menus can open submenus or choice lists, stay in the picture at its edges, and restore focus one level at a time with the keyboard or controller (#175).
- ResMut.read() and unused parameters skip resource comparisons; take a mutable loan only where needed with write(). TrackedRows compares rows touched by an edit; Studio World shows comparison cost (#198).
- Packaged Studio SDKs can ship checked and native engine libraries for the SDK's own dev and release builds. Fresh Mover games reuse them offline, compile only game code, and fall back to engine source when the engine commit, compiler binary, target, profile or build flags differ; browser/mobile and cross-target exports never reuse host artifacts (#170). See [installed engine archives](docs/development.md#installed-engine-archives).
- Worlds can hold 300,000 transformless simulation entities that stay out of the render frame delta until they gain a transform. Scenes, prefabs and saves share one documented content limit, while `App.set_entity_capacity` raises the small default live capacity for large simulations; bench receipts cover tick, memory per entity and reverse relations with thousands of sources (#156).
- Game-time pitch and bounded WAV streaming are opt-in (#179).
- Bounded fixed-point simulation and seeded random streams can be checked with deterministic replay receipts (#158).
- Exclusive.give(entity, component) applies required game components immediately without changing the behavior of direct, raw ECS access. Camera smoothing in Studio Play keeps presentation time during a pause, like the exported player (#200).

- Games can have windows that the player moves, resizes, stacks and closes with Escape in order, and
  that are where they were the next time. Dialogs that must be answered, menus on a right click,
  choices and tabs work with pointer, keyboard and controller. Things are dragged between lists,
  windows and the world, and a place that does not take them says why. Buttons have shortcuts that
  the player can change, and a key that does two things is reported. `games/realm-demo` commands
  armies this way, and `games/atlas-demo` gives lands away.
  See [the guide](docs/game-screens.md#windows-and-dialogs).
- Everything in a screen can have a tooltip: elements, words of a text, cells and titles of a table,
  and places in the world. Views or files make them, only when the player looks, and their values
  change while they are open. A tooltip is pinned after a second or with T, and its words can have
  tooltips too. Keyboard and controller reach them, and `TipRules` lets the player choose the delay.
  `games/realm-demo` explains its books this way, and `games/atlas-demo` its map.
  See [the guide](docs/game-screens.md#tooltips).
- Texts of a game can have colours, bold and larger words, icons and links, from markup or from
  code. They wrap, end with "…", and run from right to left where the language does. Names of
  players are never read as markup, and a mistake is told in the log. Rows of a table can be as tall
  as their text, and a log stays at its end. `Language` writes numbers, money and dates as the
  player's language does. `games/realm-demo` has a chronicle of 5,000 such lines. Letters of
  Chinese, Japanese and Arabic are still missing on Windows.
  See [the guide](docs/game-screens.md#text-with-colours-icons-and-links).
- Screens of a game can have tables, lists and trees with thousands of rows. The player sorts by
  several columns, searches, makes columns wider or hides them, selects rows and folds branches,
  with the pointer or the keyboard. Cells hold numbers, bars, pictures and buttons. Selection and
  place stay when the data changes. `games/realm-demo` has 10,000 provinces in twelve columns.
  See [the guide](docs/game-screens.md#tables-lists-and-trees).
- A resource with thousands of values costs far less in each frame: what changed is found out
  without writing it as text (130 ms became 1.5 ms for 10,000 provinces).
- Games can keep items, units, prices and the like in data files. A struct marked `#[data]` has its
  entries in `data/**/*.data.json`, and systems get them with `Data<Item>` by a typed `DataId<Item>`.
  Every mistake is told at once with its file and line, and a changed file is taken over while the
  game runs. Studio's new **Data** panel lists, searches, makes and changes entries, several at once,
  and shows where one is used. `Files` reads text, tables and pictures for formats of a game's own.
  `games/data-demo` is made this way. See [the guide](docs/game-data.md).
- Games can draw what the engine did not foresee. Systems make textures, buffers and meshes
  with `Graphics`, change parts of them and use them on objects in 2D and 3D, and the component
  `ShaderMaterial` draws an object with a WGSL file of the project. The Inspector shows the values
  that the file declares. A mistake is told with its file and line and keeps the shader that worked,
  and everything stays through a live reload and in exported games.
  `games/atlas-demo` shows a map this way. See [the guide](docs/game-drawing.md).
- Games can have whole screens: lists, tables, forms and menus with text, pictures, buttons,
  inputs, checks, sliders and scroll areas. A function marked `#[view]` makes one from the
  game's data, or a file `screens/NAME.screen.json` holds it, and systems open, close and fill
  it with `Screens`. A screen is made again only when something it shows changed, and what the
  player typed, focused and scrolled to stays, also when the code is swapped.
  `games/screens-demo` has both kinds. See [the guide](docs/game-screens.md).
- Exported 3D games and Studio's game window have smooth edges that stay steady while
  things move, for less time than before. Under **File → Project settings… → Picture** a project
  can choose another way (`supersampled`, `msaa`, `smaa`, `fxaa`, `off`), draw 3D smaller than the
  window, and draw smaller only while the graphics card is too slow for 60 frames a second.
- 3D games can have soft shadows, bounced light and reflections that are followed by rays:
  **File → Project settings… → Picture → Traced light** with low, medium or high. No ray
  tracing hardware is needed.
- Bounced light also comes without rays from every pixel, for slower cards: `Probes` and
  `Screen` in the same place. A card that cannot do one way gets the next cheaper one.
- `sprout_clusters` draws meshes of hundreds of thousands of triangles: the graphics card chooses the
  detail of every part of them, without gaps, and only what is needed is read from the disk.
  `games/clusters-demo` shows 96 rocks with 50 million triangles.
- **View → Reference picture** shows the 3D view with all light followed, to compare with.
- `CrispSprites` draws turned and scaled pixel art with smooth outlines and sharp texels.
- Games for several players over the network: `sprout_net` has a server that decides
  everything and a client that shows a player's own steps at once (`NetServer`,
  `NetClient`), and `sprout_net_link` connects them over encrypted UDP or secure
  WebSockets. A lost player can return to the same place. `games/net-demo` is a game of
  tag to start from.
- Large worlds can read meshes, pictures, animation and sound from disk while the game
  runs (`DiskSource`, `StreamSink`). Files are read and checked on other threads, and
  memory stays under the budget of each platform. What nobody sees goes first.
- Bulbs and torches (`OmniLight3D`, `SpotLight3D`) can cast shadows: turn on their
  Shadows setting. Up to eight lights of a scene do, the sun included. The shadows of
  a light are drawn again only when it or something near it changes.
- 3D scenes with many lamps are drawn faster: each pixel looks only at those near it.
  Scenes with thousands of objects need less of the processor.
- Without a graphics card, 3D is drawn at half the size and scaled up, so games run
  more than twice as fast there. Text and menus keep their full size.
- Systems go through many entities more than twice as fast, and scenes with very many
  objects spend about a third less time on each frame outside the systems.
- `Model3D` plays the animations of a GLB file: skeletons, skins and morph targets,
  fading from one to the next. Studio lists the animations of the chosen file, and the
  third-person starter has a plant that sways, waves and hops.
- Screen readers can read and use the menus of a game in Studio's window and in an
  exported Windows game. The export also puts the library for it into macOS and
  Linux games, where no screen reader has been tried yet.
- An exported game started with `--software` draws without the graphics card, to check
  what such a computer shows.
- Sprout is now licensed under MIT; bundled third-party notices remain separate.
- Exported games carry Carrot's MIT notice, and the notices page says what a game
  has to include.
- Native Studio with a dark, tabbed workspace, scene hierarchy, Inspector,
  tile editing, code editor, project recovery and isolated Play window.
- Annotated Carrot components, systems, resources and events, typed queries,
  relations, named input actions, scene catalogs, game saves and settings.
- Native Jolt physics components, runtime rendering, audio and game UI.
- Transactional desktop game-code reload and a runtime inspection model.
- Desktop game export and a second-machine export/play CI gate for supported
  desktop platforms. The browser and mobile targets have separate gates.

- The level pane edits more than cells: outlines by dragging their corners, pivots,
  animation, neighbour rules, layers, guides, lights and walls, on square, diamond and
  hexagonal levels. The lights of a level shine in the game, and its walls stop them.
- `sprout remote --allow-game` plays the project's real game for a tool: exact
  steps with input, the world and its systems, logs, times and pictures.
- `sprout remote --allow-write` saves scenes, levels and other files of the
  project for a tool; a level built this way is the same file Studio saves.
- A system can pause a game, slow it down or run it up to 1000 times as fast (`GameTime`),
  and choose whether physics, animations, particles, timers and sounds follow. The rate of
  `Phase.Fixed` can change while playing, within a time limit for each frame, and a game
  that the computer cannot keep up with can run slower instead of leaving steps out.
  `RealTime` goes on during a pause. A game can no longer name a resource of its own
  `GameTime` or `RealTime`.

### Changed

- Fern Terrace, Pea Steps and Pong no longer sleep after a frame they showed: on a
  165 Hz display Fern Terrace went from about 64 frames a second to 165. It also
  blends between ticks, has sharper shadows and measures its own frame times.

- `sprout remote` refuses a parameter that a method does not have, and names those
  it has; it used to leave a misspelt one out.

- An edit of a game's code reaches a game played from Studio about three times as
  fast: builds carry debug information only for a breakpoint, an attached debugger
  or the game after a crash.
- The original per-object scripting API has become the ECS game API. Write
  `#[component]` structs and `#[system]` functions; the generator produces
  the glue. Use [the game API](packages/game/README.md).
- Old scene script attachments migrate to components of the same name when
  opened. Custom script behavior/source may need manual porting; save a copy
  as described in the [upgrade guide](docs/release-policy.md).

### Fixed

- `LinkServer.open` with port 0 finds a port that is free for both TCP and UDP. On Windows it
  could fail, because the system reserves blocks of UDP ports.
- Buttons, sliders and bars of a game no longer take the colours of Studio's theme.
- Studio's update check reads a release list of real size. It refused more than 1 MB, which some 20
  releases with installers reach, and a list of more than eight pages (#136).
- The first Play of a project no longer builds its code twice: the lock file that the
  build writes was taken for an edit.
- A 3D game no longer loses its device on a Windows computer without a graphics card:
  it draws a lighter picture there, about 3.5 times faster.
- Text that game code prints with `println` shows up at once, also before a crash.

### Known limits

- No signed stable installer or established prior release migration fixture.
- Physical-device rendering, screen-reader support, native debugging,
  advanced graphics and mobile packaging retain explicit open gates. Consult
  [blocked work](docs/blocked.md) and [the roadmap](docs/roadmap.md) before
  relying on a feature.
