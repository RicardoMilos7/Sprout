# Contact click

Run `carrot run games/audio-demo --locked -- --play` for one short original contact sound through your system’s audio device. Use `--offline contact.wav` to write the same 48 kHz stereo samples without a device, or `--null` to test paced callbacks without making sound. There are no imported sound assets. [Mixer API, bounds, shutdown and tests](../../packages/audio).

## Web Audio

```sh
python3 games/audio-demo/browser/check.py --release --out target/contact-web
python3 -m http.server 8000 --bind 127.0.0.1 --directory target/contact-web
```

Open `http://127.0.0.1:8000`. **Play click** opens audio inside the user gesture. **Check samples (silent)** renders through a real browser `OfflineAudioContext`; it compares both channels at the impulse and rebound and checks the silent tail. Both reuse [contact.ct](src/contact.ct), not a JavaScript reimplementation. If the device rate differs, the browser resamples for playback; the oracle deliberately uses 48 kHz.

The [separate browser entry point](browser/src/main.ct) is a standalone locked package: Carrot permits `js fn` exports only on `wasm32-browser`. To verify without a UI:

```sh
python3 games/audio-demo/browser/check.py --release --chromium /path/to/chrome-headless-shell
```

The test is not a hardware-listening test, nor does it request microphone or network capabilities. The browser decodes a bounded short buffer on the control thread. Longer live streaming through an AudioWorklet isn't provided by this example.
