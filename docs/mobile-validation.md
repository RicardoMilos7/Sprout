# Mobile acceptance: packaging and play are separate checks

The [CLI guide](../cli/README.md) lists the SDKs and reproducible export
commands. The export only writes unsigned artifacts. To test those artifacts,
the hosted workflow signs temporary copies with disposable emulator/Simulator
identities and runs `scripts/play_mobile_game.py`:

```sh
python3 scripts/play_mobile_game.py android --game pong --package pong.apk \
  --device emulator-5554 --out receipt/android-pong
python3 scripts/play_mobile_game.py ios --game pong --package pong-sim.zip \
  --device "$SIMULATOR_UUID" --out receipt/ios-pong
```

Run the same two commands with `--game platformer` and that game's package
paths. The screenshot judge requires actual touch movement, a larger
landscape picture, preserved state after turning and returning from Home, and
fresh state on a new process. It rejects a Pong start that already reached
seven points. The commands do not change the original packages or approve a
publisher signature, signing identity, store release, or physical-device run.

[Hosted run for commit `21fcb5d8`](https://github.com/RicardoMilos7/Sprout/actions/runs/52849156048)
built and inspected the two-ABI unsigned Pong and Pea Steps APKs, and both
games' unsigned device/simulator Apple packages. The Android emulator's
separate GPU/touch/audio probe passed. The exported-game play checks did not
pass: Pong's right paddle did not move on Android and the iOS test reused a
match that had reached seven points between calibrating coordinates and
starting XCTest. The separate iOS Metal probe also failed during device
opening, before presenting a frame.

The corrected play fixture launches a fresh process for the measured run,
uses interior on-court touch points, and gives both Android holds several
frames without a host command round trip between them. The iOS probe now
reports the actual provider error and whether UIKit sees a Metal device. A
successful hosted rerun is still needed; a build, screenshot-oracle unit test,
or improved diagnostic does not establish phone hardware support.
