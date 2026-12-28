# Studio asset browsing and previews

The project browser treats `.sproutmeta` sidecars as the asset catalog. The
bounded scan reads sidecars only, rejects duplicate IDs, and validates every
folder/sidecar's canonical path within the opened assets directory. It never
runs an importer, script or game merely to populate the catalog. A lost or
malformed source is an explicit error on preview, not a fictional thumbnail.

`AssetCatalog.new(rows)` indexes one completed `Project.assets()` scan. Search
uses case-insensitive, whitespace-separated AND terms over the relative path,
real kind label, human-facing kind name, creator, license and stable asset ID.
Folder facets count all descendants with exact segment boundaries (`assets/art`
never includes `assets/artifacts`). Type facets expose real sidecar kind labels
such as `rgba8`, `pcm16`, `mesh` and `wgsl`. `AssetSort.Path`, `.Name` and `.Type`
select deterministic ordering. Matching is an in-memory operation over the
scan; it returns backing-row indices for the UI's bounded pagination, and
`resolve(id)` preserves a stable identity across a reordered scan.

GLB files of the project without a sidecar are listed too, by their path. They have
no stable ID and no preview here, but they can be put into a scene like the others.

Selecting an asset does not decode it. An explicit preview launches one owned
worker; the selected ID and kind are rechecked before and after the source
read. Stale selections cannot publish a previous worker's image into the new
selection. The runtime importers decode actual PNG/image, WAV and GLB/static
mesh data using the existing source and cooked-byte limits. This does not
execute project scripts, play sound, request external textures, or rewrite
source assets.

- Texture preview preserves the original RGBA and uses area/box resampling
  for large thumbnails. The neutral charcoal checker is UI-only, visible
  behind real transparency.
- Audio preview displays a signed envelope from the real decoded PCM min/max
  across every channel in each horizontal bin, not a fake mirrored waveform.
- Static mesh preview fits actual projected vertices, reports full geometry
  bounds and displays at most 2,048 evenly sampled triangle outlines. This
  is a static geometry inspection, not a material or animated game render.
- Text/shader/scene/prefab previews use a bounded UTF-8 excerpt, binary shows
  its initial bytes. Metadata and failure details remain visible.

The preview data and thumbnail renderer are separate from the Radish widget;
unit tests exercise the real runtime-import path, signed waveform polarity,
transparent RGBA source, the wireframe budget and extreme finite mesh values.
The Radish tests render the actual card and the selected project asset on the
mounted canvas. Native OS-device or GPU driver behavior is not implied by the
CPU preview tests.
