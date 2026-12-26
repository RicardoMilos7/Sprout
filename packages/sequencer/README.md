# `sprout_sequencer`

Deterministic cutscene timeline, nested sub-sequence playback, scrubbing, skipping, undoable authoring, and headless frame export for Sprout (`ENGINE.md` §13.2, issue #64). Zero `unsafe`.

## Modules

- **`timeline`** (`src/timeline.ct`):
  - Schema version `SEQUENCER_SCHEMA_VERSION = 1` and explicit safety bounds:
    - `MAX_TRACKS = 64`
    - `MAX_CLIPS_PER_TRACK = 512`
    - `MAX_NESTING_DEPTH = 8`
    - `MAX_EXPORT_FRAMES = 360000`
  - `TrackKind` and typed clip payloads: `CameraCutClip`, `AnimClipRef`, `SubtitleClip`, `AudioCueClip`, `EffectClip`, `GameEventClip`, and `SubSequenceClip`.
  - `SequenceAsset` with strict validation, canonical deterministic JSON serialization (`to_json` / `from_json`) using official `json` with duplicate-key rejection and unknown-field rejection.
  - `SequenceLibrary` with recursive hierarchy validation (`validate_asset_hierarchy`, `validate_hierarchy`) enforcing acyclicity and `MAX_NESTING_DEPTH`.
- **`player`** (`src/player.ct`):
  - `SequencerPlayer` flattens validated nested sub-sequences with exact affine time-scale mapping and deterministic tie-breaking.
  - `advance(dt)` fires every event in exact chronological order with no skips and no double fires regardless of step size.
  - `scrub(target_time)` jumps forward or backward and recomputes active camera, animations, subtitles, audio cues, and effects without firing skipped transient events.
  - `skip_to_end()` fires all remaining `essential_on_skip == true` events in chronological order and settles on the exact final frame state.
  - `plan_frame_export` and `evaluate_export_frames` validate export bounds and produce exact deterministic frame timestamps and evaluated frames headlessly.
- **`edit`** (`src/edit.ct`):
  - `SequencerCommand`: `AddTrack`, `RemoveTrack`, `AddClip`, `MoveClip`, `ResizeClip`, `RemoveClip`.
  - `SequencerEditor` provides atomic execution, full undo/redo with exact byte-for-byte JSON restoration, and monotonic revision tracking.

## Verification

```powershell
carrot fmt packages/sequencer
carrot check packages/sequencer
carrot lint packages/sequencer --deny-warnings
carrot test packages/sequencer
python scripts/unsafe_inventory.py
```
