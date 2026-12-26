# `sprout_playtest`

Automated playtesting bots, anomaly detectors, reproducible failure artifact preservation, exact deterministic replay, and nightly suite reporting for Sprout (ENGINE.md §13.9, issue #90). Zero `unsafe`.

## Modules

- `bot.ct`: `BotInputStep`, `BotPolicy` (`Scripted`, `SeededExplorer`, `Replay`), `BotConfig`, and deterministic `SplitMix64` PRNG.
- `detector.ct`: `AnomalyKind` (`Crash`, `StuckState`, `FrameSpike`, `MemoryGrowth`), `FrameTelemetry`, `AnomalyDetector`, `PlaytestTarget` interface, and `RemoteBotTarget` backed by `sprout_remote.RemoteServer`.
- `runner.ct`: `FailureArtifact` (canonical JSON `to_json` / `from_json`), `ScenarioResult`, `run_bot_scenario`, `replay_failure`, `reproduces_exact_failure`, and `NightlyReport`.

## Usage

```carrot
use sprout_playtest.{BotConfig, BotPolicy, RemoteBotTarget, replay_failure, run_bot_scenario}
use sprout_remote.{RemoteConfig, RemoteServer}

let mut target = RemoteBotTarget.new(server, token).with_tracked_entity("0000000000000001")
let cfg = BotConfig.default("nightly_smoke")
let policy = BotPolicy.SeededExplorer {
    seed: 1337,
    actions: List.from(["move_right".to_string(), "move_forward".to_string(), "jump".to_string()]),
    hold_frames: 2,
}

let result = run_bot_scenario(&mut target, &cfg, &policy)
if let Option.Some(artifact) = &result.failure {
    let archived = artifact.to_json().unwrap()
    // Archive `archived` in CI, then later replay deterministically:
    let restored = sprout_playtest.FailureArtifact.from_json(archived.as_str()).unwrap()
    let replayed = replay_failure(&mut target, &restored, &cfg)
    assert(sprout_playtest.reproduces_exact_failure(&restored, &replayed))?
}
```
