# Changelog

This records user-visible changes to Sprout, not changes to Carrot itself.
The current development version is 0.1.0; this is not a published release.
See [release policy](docs/release-policy.md) for compatibility and migration
rules and [verified progress](docs/progress.md) for measurements and platform
qualification.

## Unreleased

- Game input profiles support modifier-key shortcuts, one-shot rebinding of navigation keys, and native clipboard shortcuts in game text fields (#174).


## Unreleased — 0.1.0 development

### Added

- Context menus can open submenus or choice lists, stay in the picture at its edges, and restore
  focus one level at a time with the keyboard or controller (#175).

- Editing part of a made mesh updates only the affected triangles in its existing 2D or 3D
  GPU buffer. Shared corners keep their adjoining flat normals and bounds correct (#186). A WGSL
  `// sprout: cutout` header makes its holes match the sun and lamp shadows and contact depth.

- `Exclusive.give(entity, component)` applies required game components immediately without
  changing the behavior of direct, raw ECS access. Camera smoothing in Studio Play keeps
  presentation time during a pause, like the exported player.
- Desktop scene exports can preview unreferenced media with `--list-media`
  and leave it out with `--omit-unreferenced-media`. Files used at runtime
  by name can be kept with `--file`; the default still ships all media (#192).

- Studio can edit several tile levels at once, with separate undo and recovery.
  Double-click a TileMap in the hierarchy to open its file. The Tile map pane can
  open, create, copy, rename and delete levels, and Play offers to save first.
  Headless level loading accepts the named project file. See [the guide](editor/LEVELS.md).
