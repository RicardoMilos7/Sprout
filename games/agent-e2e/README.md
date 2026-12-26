# Sprout Headless Agent & Newcomer E2E Suite (`sprout_agent_e2e`)

End-to-end verification suite for **M19 / `ENGINE.md` §12** (issue #95:
*"Verify newcomer and headless-agent workflows before calling 1.0"*).

Zero `unsafe` code. Runs entirely headless with no GPU or window required.

## Workflows Verified

1. **Headless 2D + Remote MCP (`sprout_remote`, `sprout_level2d`)**
   - Rejects unauthenticated calls (`-32001`).
   - Discovers tools via MCP `initialize` and `tools/list`.
   - Builds and inspects a scene via MCP `tools/call` (`scene.dispatch`, `scene.entity`).
   - Enters Play mode (`play.start`), injects input (`input.inject`), mutates entities, steps frames (`play.step`), and captures a `screenshot.capture` receipt.
   - Stops Play mode (`play.stop`) and confirms edit-scene isolation.
   - Authors a 2D tile level via `LevelSession` (`DefineTile`, `Brush`, `Flood`, `Stamp`), exercises `undo`/`redo`, and verifies canonical JSON round-trip without persisted history.

2. **Headless 3D Authoring & Playthrough (`sprout_editor3d`)**
   - Constructs the courtyard via `ThirdPersonDemo.build_courtyard_session()`.
   - Round-trips through canonical JSON and asserts byte-for-byte equality.
   - Executes two deterministic third-person playthroughs, verifying platform arrival and bit-exact FNV-1a checksum agreement.

3. **Planted Bug Detection & Fix Cycle (`sprout_playtest`)**
   - Runs `run_bot_scenario` against targets with planted **stuck-state** and **crash** bugs.
   - Captures and JSON round-trips each `FailureArtifact`.
   - Replays the artifact via `replay_failure` and verifies `reproduces_exact_failure`.
   - Applies the fix and verifies the scenario passes cleanly.

4. **Signed Delta Patch + Spanish DLC Pack (`sprout_patching`, `sprout_l10n`)**
   - Generates an ephemeral Ed25519 keypair in memory (`crypto.ed25519_generate`).
   - Builds and signs a chunked delta (`build_chunked_delta` + `sign_manifest`).
   - Interrupts download mid-transfer, checkpoints & resumes via JSON, deduplicates re-sent chunks, stages without mutating the active build, commits, and verifies SHA-256 integrity and double-commit rejection.
   - Signs and mounts a Spanish (`es-ES`) `DlcPackManifest` via `DlcManager`, rejecting tampered packs, verifying direct `es-ES` strings/plurals and voice cues, verifying `en-US` fallback for missing strings/voices, and verifying clean unmount.

## Running

```powershell
$env:PATH = "C:\Users\Usuario\llvm23\bin;F:\projects\carrot\target\ci;$env:PATH"
$env:CARROT_PACKAGES = "F:\projects\carrot\packages"

carrot fmt games/agent-e2e
carrot check games/agent-e2e
carrot lint games/agent-e2e --deny-warnings
carrot test games/agent-e2e
carrot run games/agent-e2e
```

Expected executable tail output:

```text
agent-e2e: all workflows verified
```
