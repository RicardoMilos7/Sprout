# `sprout_acoustics`

Deterministic, zero-`unsafe` adaptive audio, acoustic zone blending,
occlusion/obstruction filtering, priority voice pooling, and synchronized
localized dialogue/subtitles for Sprout (`ENGINE.md` §5.3, issue #83).

Depends only on `sprout_math` (`Vec3f`).

## Modules

- **`music`** — Interactive music state graph (`MusicState`, `MusicStem`,
  `MusicTransition`, `QuantizeGrid`), `equal_power_crossfade` (`cos`/`sin`
  constant-power curves), and `AdaptiveMusicDirector` with beat/bar-quantized
  transitions, intensity-driven vertical stem layering, and deterministic mix
  snapshots & telemetry (`MusicTelemetry`, `MusicMixSnapshot`).
- **`zones`** — `ReverbPreset` (`Outdoor`, `SmallRoom`, `Hall`, `Cave`,
  `MetalCorridor`, `Underwater`), `ReverbParams`, spherical `ReverbZone` with
  smoothstep inner-to-outer falloff, priority-tiered `AcousticEnvironment`, and
  `compute_occlusion(occlusion, obstruction)` producing `OcclusionResult`
  (`direct_gain`, `lowpass_hz`, `reverb_send`).
- **`voices`** — `VoicePriority` (`Ambient`, `Sfx`, `Dialogue`, `Music`,
  `Critical`), fixed-capacity `VoicePriorityPool` with lowest-priority quietest
  stealing (protecting higher-priority and `Critical` voices), streaming byte
  budget enforcement, `VoicePoolMetrics`, and `DialogueDirector` with
  deterministic locale fallback and frame-synchronized `ActiveSubtitle` timing.
- **`errors`** — `AcousticError`.

## Verification

```powershell
carrot fmt packages/acoustics
carrot check packages/acoustics
carrot lint packages/acoustics --deny-warnings
carrot test packages/acoustics
python scripts/unsafe_inventory.py
```

`sample_reverb` computes coefficients without heap allocation: it combines
zone weights into a fixed set of priority tiers, retaining authoring order
within each tier, and skips owned diagnostic names. `evaluate` returns the
same coefficients plus the owned dominant zone ID. A single-zone environment
uses no tier table, and `add_zone` validates directly authored radius/center
values as well as zones built through the constructor. See [CPU blending
measurements and limitations](bench/README.md).
