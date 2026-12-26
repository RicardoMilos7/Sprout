# `sprout_accessibility`

Stdlib-only, deterministic, zero-`unsafe` accessibility primitives for Sprout
(`ENGINE.md` §13.6, issue #68).

## Modules

- **`presentation`** — Color vision deficiency simulation & Daltonization
  (`ColorblindMode`, `apply_colorblind_mode`, `simulate_colorblind`),
  IEC 61966-2-1 sRGB/linear conversion, WCAG 2.1 `relative_luminance`,
  `contrast_ratio`, `meets_wcag_aa`, `meets_wcag_aaa`, photosensitivity
  `FlashLimiter`, and validated `AccessibilityProfile` (`text_scale` in
  `0.75..=2.5`).
- **`input_assist`** — `ActivationMode` (`Hold`, `Toggle`, `StickyHold(f32)`),
  `AccessibleActionState`, `RemapConflict`, and `InputAssistController` with
  atomic conflict-checked key/button remapping, conflict-free binding swaps,
  and candidate table conflict detection.
- **`captions`** — `CaptionPriority` (`Ambient`, `Dialogue`, `Critical`),
  `AudioDirection` (`Center`, `Left`, `Right`, `Behind`), `CaptionEntry`,
  bounded `CaptionQueue` with lowest-priority eviction and deterministic expiry,
  and `layout_caption_lines` / `layout_caption_lines_scaled` proving large-text
  (2.0×) reflow stays within viewport bounds without clipping or losing action
  labels.
- **`semantics`** — `A11yRole`, `LivePoliteness`, `Announcement`, `A11yNode`,
  and validated acyclic `A11yTree` with nested keyboard-only Tab traversal,
  disabled subtree skipping, modal `Dialog` focus trapping, live-region
  announcement queue, and `verify_keyboard_reachability()` audits.
- **`errors`** — `AccessibilityError`.

## Verification

```powershell
carrot fmt packages/accessibility
carrot check packages/accessibility
carrot lint packages/accessibility --deny-warnings
carrot test packages/accessibility
```
