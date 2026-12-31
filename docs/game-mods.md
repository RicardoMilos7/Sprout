# Prepare data-only content overlays

`sprout_mods` is the project content planner. Call `open_mods(project)` to
build a checked overlay, or pass a different `ModConfig` to `mount` and keep
the current plan until the new selection is ready. This version does not
automatically replace the assets of existing player or Studio sessions.

The game author chooses which content players can override in
`sprout.mods.json`:

```json
{"allowed":["Data","Picture"],"enabled":["autumn"]}
```

In `mods/autumn/mod.sprout.json`, name the package and each file it provides:

```json
{
  "id":"autumn",
  "name":"Autumn market",
  "version":"1.0.0",
  "requires":[],
  "files":["data/produce.data.json","art/autumn.png"]
}
```

Put those files under `mods/autumn/content/`, using the project-relative
paths they replace. Dependencies name an `id` and exact `version`. Dependencies
mount first; the last valid provider wins a conflict. The overlay records
both providers. Broken selections do not discard independent working mods.

A mod can instead be `mods/autumn.zip`. Put `mod.sprout.json` and the
`content/` folder at the root of the archive. Sprout validates the directory,
declared paths, sizes and checksums, and does not extract files to the project.
Install either the folder or the ZIP, not both.

Native code, scripts, links, escaping paths and oversized files are
ineligible. A host can retain `ModPlan.mounted` in a save and call
`differences` before loading the save. That compares actual byte receipts
as well as versions and order.
