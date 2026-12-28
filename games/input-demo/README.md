# Input event trace

Run from the root workspace with `carrot run games/input-demo`: a real
physical-key event moves left, while a press followed by release in the
same frame still reports the serve action. Expected output:

```
move=-1; serve edge=true
```

The same deterministic harness runs under `carrot run games/input-demo
--target wasm32-browser` with the browser Wasm runner. No OS hardware
events, window, GPU or JavaScript callback are needed to replay this trace.

Run the second public-API example with `carrot run games/input-demo --example remap --offline`
from the repository root. It saves and parses a named binding map, samples two
independent controller IDs, prints the new prompt and verifies unplug returns
to neutral. See the [Studio and game input guide](../../docs/game-input.md).

### Sampling cost

`carrot test games/input-demo "named four pad sampling" --release --metrics`
runs the same four-controller workload once and 128 times, checking the level
and action prompt for every controller on every frame. Subtract the one-frame
counter from the 128-frame counter and divide by 127 to exclude setup.

On Linux x64 and the pinned Carrot 9a1bbdf compiler, grouping the bindings at
compile time reduced the owned sample's heap bytes from **19,200 to 7,744 per
four-player frame**, and buffer copies from **416 to 264**. Both versions make
four result allocations per frame. These are control-sampling counters, not a
claim about total frame time or hardware latency. The separate named-edge probe
in `packages/input` checks that another 999 press/release ticks cost zero
additional heap allocations or bytes after the profile is installed.
