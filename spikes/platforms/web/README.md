# WebGPU, input, and sound spike

Using the pinned Carrot toolchain and a browser-capable `wasm-ld`:

```sh
python3 spikes/platforms/web/check.py --out /tmp/sprout-web
python3 -m http.server 8000 --bind 127.0.0.1 --directory /tmp/sprout-web
```

Open <http://localhost:8000/> in a WebGPU browser. Hold/cancel a pointer or
focus the canvas and hold Space/Enter: the triangle changes from green to
orange, and the same Carrot-generated 60 ms PCM cue plays once for each
new press. On failure, the page reports it; it never substitutes Canvas 2D
for GPU drawing. Use HTTPS or localhost (a secure context).

The guest calls the official `gpu` package to get an adapter and device,
draw three vertices to an RGBA target, and present to a named canvas.
`javascript.request_browser_bytes` transfers a bounded WAVE clip from
Carrot's official `audio` oscillator/encoder; Web Audio only plays it.
The real-time callback does not allocate or call back into Wasm. Physical
speaker audibility still requires a listener.

To compile and exercise the real browser on a disposable test profile:

```sh
python3 spikes/platforms/web/check.py --chromium /path/to/chrome-headless-shell
python3 spikes/platforms/web/check.py --release --chromium /path/to/chrome-headless-shell
```

The check requires WebGPU and uses SwiftShader, an actual software WebGPU
adapter. It snapshots the *presented canvas* after synthetic DOM input and
compares inside and outside pixels with a two-level per-channel tolerance.
It checks that overlapping pointer/key presses and keyboard repeats do not
retrigger the cue, a different pointer cannot release capture, cancel
does not release a still-held key, and blur resets the state.
Two different checks cover audio. A deterministic `OfflineAudioContext`
checks all 960 PCM frames and the envelope. Then the page disposes the first
app, mounts a fresh canvas, checks its triangle pixel and suspends a real
48 kHz `AudioContext`. A Node 22+ test driver taps that canvas through
Chrome’s input dispatcher using only the ephemeral loopback debugging port
of its disposable profile. The DOM must see a trusted event and autoplay
policy is **not** overridden. A pass-through AudioWorklet on the real
destination graph checks peak, nonzero count and signal duration; an offline
result or a scheduled-but-unplayed buffer cannot pass. The worklet and
debugging driver are test inputs, not part of the shipped page.

Pinned Chrome 159.0.8154.112 / SwiftShader, Debug and Release: 2,860 nonzero
frames above 0.0001, a 2,875-frame span (2,880 nominal), peak 0.22954.
This confirms realtime output at the browser sink, not sound heard through a
speaker. No adapter, timed-out
request, missing sound or failed GPU render is a failure, never a skip.
Only if running these local fixtures in a disposable container that prevents
nested user namespaces, add `--isolated-container`. Do not use those test
browser flags to configure your normal profile.

`carrot check spikes/platforms/web --target wasm32-browser` checks the
actual JS exports. Lint it the same way: `carrot lint spikes/platforms/web --target wasm32-browser`.

**GitHub's Ubuntu 24.04 runner:** The pinned Chrome test binary is downloaded outside a distro-approved path. AppArmor can otherwise refuse its user-namespace sandbox with “No usable sandbox” before any WebGPU test runs. The job uses Ubuntu runner image's installed, root-owned Chrome sandbox helper (`CHROME_DEVEL_SANDBOX`), as [recommended by Chromium](https://chromium.googlesource.com/chromium/src/+/main/docs/security/apparmor-userns-restrictions.md). It does not switch off AppArmor, change a global kernel setting or run browser CI with `--no-sandbox`. A missing helper or browser startup failure fails the job.
