# `sprout_devtools`

M11 creator tooling for semantic 3-way VCS merge, cooperative asset locking, and authenticated live debugging built over `sprout_commands` (ENGINE.md §§13.1 & 13.5, issues #63 & #66).

## Modules

- **`vcs_merge.ct` (#63)**:
  - `three_way_merge_json(base, ours, theirs)`: recursive object/property-level semantic 3-way merge for scenes, prefabs, and materials (plus unique-keyed `id`/`entity` arrays such as canonical `sprout_commands.Session` snapshots). Non-overlapping edits and identical edits on both sides auto-merge cleanly; divergent edits emit structured `MergeConflict` entries with RFC 6901 paths.
  - `resolve_merge(base, ours, theirs, resolutions)`: applies explicit `ConflictChoice` (`TakeOurs`, `TakeTheirs`, `TakeBase`, `CustomJson`) resolutions and returns canonical sorted JSON, failing with `MergeError.UnresolvedConflicts` if any conflict remains.
  - `AssetLockTable`: exclusive cooperative asset locks with slash normalization (`lock`, `unlock`, `is_locked_by_other`, `owner_of`).
  - `guard_discard_work(has_uncommitted, confirmed)`: rejects discarding uncommitted work without explicit confirmation (`MergeError.DiscardUnconfirmed`).
- **`live_debug.ct` (#66)**:
  - `LiveDebugSession`: refuses attachment in release/shipping builds (`DebugError.DisabledInRelease`) and verifies tokens in constant time via official `crypto.constant_time_eq` (`DebugError.Unauthorized`).
  - Live entity and component inspection/editing over `sprout_commands.Session`, `pause`, `resume`, `step_frame`, and `execute_command`.
  - Watchpoints (`WatchCondition.OnAnyChange`, `Equals`, `NotEquals`) emitting deterministic `DebugBreakEvent` records and auto-pausing on match.
  - `FrameRewindBuffer`: bounded ring buffer storing `FrameSnapshot` entries for `rewind_to(frame)`.
  - `capture_gpu_frame_receipt(label)`: deterministic FNV-1a/64 scene receipt for GPU frame capture.

## Security & Safety

- Pure safe Carrot with zero `unsafe`.
- Debug attach is disabled when `allow_debug_attach == false` (`LiveDebugSession.release_disabled`).
- Token comparison uses `crypto.constant_time_eq`.
