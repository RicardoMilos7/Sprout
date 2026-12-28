# Sprout versions and releases

Sprout is currently a development engine (0.1.0); no signed 1.0 release has
been published. The engine version and Carrot toolchain version are different:
`toolchain/carrot.json` is the exact compiler receipt, while Sprout packages
use the engine's semantic version. A game has its own independent release
version in `game.sprout.json`.

## Compatibility

- Before 1.0, a minor engine version may break existing source, scene or
  plugin compatibility; explain each break and give a migration path.
- From 1.0, a major version may introduce breaking changes, a minor version
  adds backwards-compatible behavior, and a patch fixes bugs without changing
  a documented contract. A changed native guest ABI, serialized scene/save
  schema, or script annotation contract counts as a compatibility change even
  when the source compiles.
- Stable releases carry a `vMAJOR.MINOR.PATCH` tag, immutable checksums and
  release notes. Nightly builds are prereleases tied to an exact main commit;
  they are not recommended for a project that must ship unchanged.
- Support the latest stable minor and its immediate predecessor with applicable
  critical fixes for at least six months after the newer minor is released.
  Until 1.0, support is best effort; do not promise long-term support for
  nightly builds.

## Upgrading an existing project

The Project Hub records an engine version in `sprout.project.json`. This is a
local project file, not just a preference in Studio. A version recorded in
that file is not proof that the project's Carrot dependencies or scene files
have been migrated. Keep the old version and working copy until the new engine
has actually opened and played the game.

Before upgrading:

1. Commit or copy the **whole** project, including scenes, prefabs, assets,
   source, `carrot.toml`, `carrot.lock` and `sprout.project.json`. Keep the copy
   outside the project root and do not overwrite an existing backup.
2. Read the changes under [Unreleased](../CHANGELOG.md) or the target release's
   notes. Update the engine dependency paths and toolchain pin deliberately.
3. Open and test a separate copy. Run `carrot check . --locked`,
   `carrot test . --locked`, and play the game in Studio. Test loading existing
   saves separately from editing scenes; an export producing a ZIP is not
   evidence that the game runs on a clean machine.
4. Commit successful migrations. On failure, return to the intact old project
   and report the first failing step. Never overwrite an unknown future
   format or silently downgrade it.

The automatic whole-project migration, prior-release replay gate and signed
installers are tracked in [#133](https://github.com/RicardoMilos7/Sprout/issues/133)
and [#131](https://github.com/RicardoMilos7/Sprout/issues/131). This document
is the release contract, not evidence that these gates already pass.
