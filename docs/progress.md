# Sprout development progress

The roadmap and acceptance gates are in [ENGINE.md](../ENGINE.md). Start each session by checking [blocked work](blocked.md) and the [friction log](friction-log.md). Only tested features count as implemented; a closed issue is not a substitute for its gate.

## M0 — bootstrap (in progress)

- **Done:** Separate public repository and ENGINE.md established. Work is committed directly to `main` by the owner's explicit instruction; no force pushes.
- **In progress:** Toolchain/workspace and CI; roadmap issues; Jolt falling-boxes spike; 1,000-cycle script reload spike; zero-copy Radish GPU viewport spike; browser/mobile triangle, input and sound spike; build-time baseline.
- **Carrot pin:** `831b822ad5d169dc7203901125bfe1020b076fd0` (source build in progress; compiler version and platform to be recorded when verified).
- **Blocked:** See [blocked.md](blocked.md). A spike can close only when it passes or has a concrete upstream issue and a documented plan as specified by the M0 gate. Hosted/device checks must be distinguished from local results.
- **Next:** Complete the M0 gate, then M1 (math, jobs, ECS, reflection, command layer and CLI). Do not advertise a playable engine until the corresponding gates pass.

## Evidence conventions

Report the precise commands, compiler identity and target, debug/release profile, test totals, and any unverified platforms. Keep measurements separate from performance goals.
