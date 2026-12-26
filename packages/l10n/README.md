# sprout_l10n

Localization, RTL/CJK script and font fallback, translator export/import,
pre-ship readiness auditing, per-language voice banks, and Ed25519-signed
versioned multilingual DLC packs for Sprout (`ENGINE.md` §§13.10–13.11,
issues #92 and #94).

The package contains zero `unsafe` code and uses only the Carrot standard
library plus the official `i18n`, `json`, and `crypto` packages. Tests generate
ephemeral Ed25519 key pairs in memory; no signing keys are committed.

## Modules

- `locale.ct` — `L10nError`, `TextDirection`, `ScriptKind`, `LocaleInfo`,
  `parse_canonical_locale`, `direction_for_locale`, `detect_script`, and
  `default_font_chain_for`.
  - Canonicalizes BCP 47 tags via `i18n.Locale` (including legacy aliases such
    as `iw-IL` → `he-IL` and `zh-cn` → `zh-Hans-CN`).
  - Resolves writing direction (`Ltr`/`Rtl`), script family (`Latin`, `Arabic`,
    `Hebrew`, `Cjk`, `Cyrillic`), CLDR parent fallback chains, and ordered font
    fallback chains terminating in universal Latin fallbacks.
- `catalog.ct` — `PluralCategory`, `StringEntry`, `ResolveResult`,
  `TranslatorDocument`, `PlaceholderMismatch`, `LengthOverflow`, `AuditReport`,
  `LocaleCatalog`, `TRANSLATOR_SCHEMA_VERSION`, `extract_placeholders`, and
  `interpolate_template`.
  - Delegates CLDR cardinal plural selection (`Zero`, `One`, `Two`, `Few`,
    `Many`, `Other`) to `i18n.plural_category`.
  - Resolves keys through requested locale → CLDR parents → `default_locale` →
    explicit `[[missing:<key>]]` marker while reporting fallback usage.
  - Supports deterministic translator JSON export/import round-trips with full
    pre-apply validation so malformed inputs never mutate the catalog.
  - Bridges to official `i18n.Bundle` and `i18n.Catalog` via `export_ftl`,
    `to_i18n_bundle`, and `to_i18n_catalog`.
  - `audit_ship_readiness(base_locale, target_locale)` catches missing keys,
    extra/unused keys, `{placeholder}` mismatches, and UI string-length
    overflows using Unicode scalar counts (`chars().count()`).
- `dlc.ct` — `VoiceEntry`, `VoiceBank`, `VoiceResolveResult`,
  `MountedPackInfo`, `DlcPackManifest`, `DlcManager`, `compare_semver`,
  `lookup_voice_with_fallback`, `sign_dlc_pack`, and `verify_dlc_pack`.
  - Canonical, domain-separated (`"sprout.l10n.dlc.v1\0"`), length-prefixed
    SHA-256 content digests and Ed25519 signatures verified in constant time.
  - `DlcManager` overlays verified packs on top of immutable base content,
    rejecting unsigned, tampered, untrusted, version-incompatible,
    locale-mismatched, or malformed packs without mutating base state, and
    supporting clean `reload_pack` and `unmount_pack`.

## Verification

```sh
carrot fmt packages/l10n
carrot check packages/l10n
carrot lint packages/l10n --deny-warnings
carrot test packages/l10n
python scripts/unsafe_inventory.py
```
