# Pong in a browser

This is a platform adapter, not a second version of Pong. The browser links the
same Carrot `Match`, ECS, 100 Hz clock and recorded game as the native app.
JavaScript owns only the canvas, host events, optional Web Audio and browser
lifecycle. No OS thread, dynamically loaded gameplay code, CDN or cross-origin
isolation header is needed.

From the engine checkout with its pinned compiler and a Wasm linker:

```sh
sprout export web --project-root games/pong/web --output pong-web.zip --file host.mjs
mkdir pong-site && unzip games/pong/web/pong-web.zip -d pong-site
python3 -m http.server 8000 --bind 127.0.0.1 --directory pong-site
```

Open <http://localhost:8000/>. Give the court keyboard focus. W/S controls the
left paddle; ↑/↓ controls the right. Space serves, R restarts; both people can
use the on-screen buttons at once. The short click starts after a gesture.
No audio device? The game still plays and says sound is unavailable. Hiding
the tab clears held buttons and doesn't spend the hidden time catching up.
On a canvas loss, simulation pauses; when the canvas returns, the current game
continues without stale input. If Canvas 2D itself is missing, the page says so.

**Show recorded match** evaluates the native golden recording inside Wasm:
487 ticks, score 3:1. Select **New match** to play. The game has no downloaded
art and neither needs nor requests microphone access.

**Coverage.** From the repository root, `python3 cli/tests/check_export.py
/path/to/sprout --chromium /path/to/chrome-headless-shell` builds fresh native
and browser archives, extracts them, checks exact file hashes and licenses,
runs the native game and a separate real-browser WebGPU sprite oracle, then
drives independent pointer controls, quick keyboard taps, missing audio and
standard canvas loss/restore events against the packaged Pong. It also checks
the actual rendered ball coordinates and a real offline audio buffer (not
physical speaker output). It reports bytes and time from starting the Wasm
loader to the first drawn frame, not general network latency.

## One measured Linux export

Pinned Carrot 0.13.1 (9a1bbdf), Chromium 159.0.8154.112, x86-64 Linux, Canvas 2D
and localhost HTTP. The production ZIP (no verifier) was **144,227 bytes**:
Wasm **101,202 bytes**, compiler-generated ES module **29,447 bytes**. Five
independent temporary Chrome profiles reached the first drawn frame in
5.2, 6.8, 7.5, 6.4, 25.4 ms (median **6.8 ms**). The
timer starts inside the imported host, immediately before Wasm loading; this is
not page navigation or internet download time. Every run passed the exact
native replay and independent pixel/audio checks. The injected canvas loss and
missing-audio cases test fallback behavior, not physical hardware removal.
