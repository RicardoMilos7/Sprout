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
It also renders the preloaded clip with a real `OfflineAudioContext` and
checks its length, peak and silence at each endpoint. No adapter, timed-out
request, missing sound or failed GPU render is a failure, never a skip.
Only if running these local fixtures in a disposable container that prevents
nested user namespaces, add `--isolated-container`. Do not use those test
browser flags to configure your normal profile.

`carrot check spikes/platforms/web --target wasm32-browser` checks the
actual JS exports. [Carrot #2119](https://github.com/RicardoMilos7/carrot/issues/2119)
tracks target-aware linting (`BLOCKED(carrot#2119)`). At the pin, `carrot lint` has no target
argument: it defaults to native, where `js fn` is correctly rejected
(E0162). Lint the portable `scene` library natively; use the browser checks
above for the host, rather than pretending a native lint covered it.

**GitHub's Ubuntu 24.04 runner:** The pinned Chrome test binary is downloaded outside a distro-approved path. AppArmor can otherwise refuse its user-namespace sandbox with “No usable sandbox” before any WebGPU test runs. The job uses Ubuntu runner image's installed, root-owned Chrome sandbox helper (`CHROME_DEVEL_SANDBOX`), as [recommended by Chromium](https://chromium.googlesource.com/chromium/src/+/main/docs/security/apparmor-userns-restrictions.md). It does not switch off AppArmor, change a global kernel setting or run browser CI with `--no-sandbox`. A missing helper or browser startup failure fails the job.
