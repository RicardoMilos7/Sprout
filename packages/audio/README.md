# Sprout game audio

Use `sprout_audio` to play short assets or stream stereo PCM without tying game state to a particular output device. Mixing always produces a two-channel `audio.RtBuffer`. The **same mixer** can drive a native device, an offline test, or a browser host. The game loop never has to decode a clip on the audio thread.

```carrot
use audio.{AudioBuffer, RtBuffer}
use sprout_audio.{Bus, GameMixer, VoiceSettings}

fn main(): Result<()> {
    let (mut mix, mut game) = GameMixer.new(48000, 16, 64)?
    // Prepare samples (or load an AudioBuffer with the official audio package)
    // before handing the mixer to the device.
    let hit = AudioBuffer.from_samples(48000, 1, List.from([0.5, -0.25, 0.0]))?
    let clip = mix.add_clip(&hit)?
    let at = VoiceSettings.spatial(1.0, 0.0, 0.0, 1.0, 0.5)?
    let _ = game.play_clip(clip, Bus.Effects, at)?

    // Inspect an exact block without opening a device. A source at +X pans right.
    let mut block = RtBuffer.new(48000, 2, 8)
    mix.mix(&mut block)
    assert_eq(block.get_frame(0, 0), 0.0)?
    assert_eq(block.get_frame(0, 1), 0.25)?
    Result.Ok(())
}
```

## Control and routing

- `GameMixer.new(sample_rate, voices, commands)` supports 8–192 kHz, 1–128 active voices and a command capacity of 2–4,096 (rounded up to a power of two). Prepare up to 32 stream lanes before moving the mixer into `GameAudioDevice.open`. For continuously changing streams, use `mix.reserve_streams(&mut game, count, frames)?` before opening the device; then `game.checkout_stream()?` obtains a new generation of a preallocated lane. `game.retire_stream(id)` cancels a lane; its writer must finish before the audio callback can clear and reuse it. Stale handles cannot address the new generation. A mixer holds up to 1,024 clips: add them with `mix.add_clip` before that, or while it plays with `PreparedClip.new(&pcm, rate)?` on a loading thread and `game.add_clip(clip)?`. PCM must be finite and normalized; the loader converts channel count and sample rate once, off the mixing thread.
- `VoiceSettings.pitch` runs a clip 0.05 to 8 times as fast, with straight lines between its samples. `game.update` changes a voice at once, `game.glide(voice, settings, seconds)?` evenly and without a click, and `stop: true` ends it there. `game.hold(voice, true)?` keeps a voice where it is until it is let go.
- Each sound belongs to `Effects`, `Music`, `Dialogue`, or `Ui`. Set `BusSettings.normal()` fields `gain`, `muted`, `low_pass`, and `high_pass`, then submit with `game.set_bus(bus, settings)?`. These are normalized one-pole coefficients, **not hertz**. Each channel has separate history. Muting keeps time and filter history advancing; the summed master output is clamped to [-1, 1].
- `VoiceSettings.normal()` has unity gain, centered balance and no loop. Clip loops repeat on sample boundaries. `VoiceSettings.spatial(right, up, forward, reference_distance, gain)` computes listener-relative stereo balance and inverse-distance attenuation beyond the reference distance (not binaural/HRTF audio).
- `play_clip` and `play_stream` return mixer-specific voice tokens. `update` and `stop` affect only that voice, never a new sound that reused its slot. An accepted command is queued, **not a promise that a voice slot was free**: `stats().rejected_plays` reports full banks or an already-playing stream. A full command queue returns `ControlFull`; coalesce or retry from game code instead of spinning in audio code.
- One controller mutably owns the command writer, one mixer mutably owns the reader. Each block consumes at most 32 commands in FIFO order. Set the block size to bound control latency. The callback never logs, sleeps, joins threads, decodes, resamples, locks, or grows a collection. The SPSC command mailbox uses two published cursors and fixed typed slots. Wrong output rate/channel count (or a block over 65,536 frames) yields silence and increments `invalid_blocks`.

## Streaming, shutdown and device loss

```carrot
let (mut mix, mut ctl) = GameMixer.new(48000, 8, 32)?
let mut feed = mix.add_stream(4096)?
let _ = ctl.play_stream(feed.id(), Bus.Dialogue, VoiceSettings.normal())?
// On the game/decoder thread; samples are already stereo at the mixer rate.
let accepted = feed.push(sprout_audio.Stereo { left: 0.25, right: -0.25 })
assert(accepted)?
feed.finish()  // queued frames drain before EOF
```

Each stream has one noncloneable writer and at most one active reader. Ring capacity is 2–1,048,576 frames (rounded up). An empty live stream contributes silence, increments `stream_underrun_frames` and can recover after refill. Full or closed rings and nonfinite/out-of-range samples reject the write without publishing half a frame. Finish or drop the writer to signal EOF. Streams aren't seekable; looping requests return an error.

`RefillWorker.start(feed, owned_decoder_state, next_frame)` runs a producer on a native OS thread. (Use Carrot closure syntax as shown in [the runnable refill test](src/device_tests.ct).) It waits off the callback when full and finishes on `None`. `stop()` cancels and joins; provide deadlines for your own blocking decoder/I/O. The browser does not need or run that native worker: feed frames from the browser game loop or a host callback.

For native playback, pass a prepared mixer to `GameAudioDevice.open(mix, audio.StreamConfig.new(48000, 2, 128))?`; keep `ctl` in your game loop. `poll_removed()` handles the official backend's loss notification by stopping/joining the stream. Reopen using a **new mixer and newly registered handles**. Shutdown can also be requested with `ctl.shutdown()` (new commands rejected, next block silent), followed by `device.close()` on the control thread. A Null endpoint is allowed only when explicitly selected; it is useful for paced callback tests, not evidence of audible hardware.

## Run and verify

From the repository root with its pinned compiler:

```sh
carrot run games/audio-demo --locked -- --offline                  # no file or device
carrot run games/audio-demo --locked -- --offline contact.wav      # optional PCM16/WAVE
carrot run games/audio-demo --locked -- --null                     # real thread, no sound
carrot run games/audio-demo --locked -- --play                     # your audible system device
carrot test packages/audio --lib --locked
carrot test packages/audio --lib --release --locked
carrot test packages/audio --lib --target wasm32-browser --locked
python3 scripts/frame_allocations.py
```

The [contact-click demo](../../games/audio-demo) generates original nonmusical PCM; no recordings or third-party assets are distributed. The reference render is 1,024 stereo frames at 48 kHz: impulse L/R = 0.25/0.5, rebound at frame 96 = -0.125/-0.25, then silence from frame 192. The browser example in that directory uses the same prepared Carrot mixer.

On the pinned Linux x64 build, Release one-block and 1,000-block probes both took **30 heap allocations / 15,240 bytes including identical setup**: zero additional heap events or bytes for 16,000 frames. The gate submits controls, writes the stream, and mixes four filtered/routed clip voices and one 2×-pitch stream, now using a double-capacity ring and bounded interpolation state. These are allocation metrics, not all-platform timing guarantees. Three tests explicitly require native threads (refill/cancel, concurrent FIFO, paced Null/simulated removal); browser Wasm passes the portable PCM tests and does not claim to run those three.

The test suite does not prove a physical speaker worked or a real device was unplugged. The pinned Carrot now has AAudio and iOS backends, so `GameAudioDevice.open` can select them, but Sprout has **not run them on a device**. Until it has, keep the explicit OS sinks and the physical-device checklist in the [platform spike](../../spikes/platforms).

### What was actually exercised on this pin

| Target | Observed |
| --- | --- |
| Linux x64 | All 13 tests passed in Debug and Release. The 13 entries also ran in real Clang-instrumented ASan+UBSan and TSan binaries, including the 4,096-command cross-thread FIFO. LSan was disabled only for the local ASan dispatcher because this host disallows process inspection; this is not a leak-sanitizer pass. |
| Browser | 10 portable tests passed in both profiles in actual browser-target Wasm/Node (3 native-only skips). Pinned headless Chrome 159 additionally rendered the release example's 1,024 stereo frames through Web Audio and confirmed the independent channel/rebound/silence oracle. |
| Windows x64/ARM64; macOS ARM64 | The complete native example emitted x64/ARM64 COFF or ARM64 Mach-O objects respectively. SDK linking, physical speaker playback and real device removal were not exercised on this Linux host. |
| Linux system sink | The explicit official Null backend ran real callback threads. A separate local PulseAudio monitor attempt stopped at an OS denial creating the isolated UNIX socket, before playback; it is **not** counted as a device pass. |

For sparse voice occupancy, the mixer snapshots ascending occupied slots once
per block into a fixed stack array rather than scanning dormant slots for each
sample. It preserves exact summation order, processes finishing voices and
stateful bus tails, and fully overwrites valid stereo buffers. See the [matched
CPU measurements and full-occupancy caveat](bench/README.md).

### Long seekable audio streams

FileStream.open accepts native seekable WAV, FLAC, MP3 and Ogg Vorbis
files using Carrot's official bounded FileDecoder. The legacy WavStream
name forwards to the same implementation. Each source retains at most
32 KiB of raw PCM scratch and 32 KiB of stereo block storage, besides
one bounded codec block/history. The exact rational source phase survives
fractional resampling, a save/restore of decoder position and final-to-first
interpolation at a loop boundary. The adjacent block tail and first sample
are cached, so a fractional step across a boundary never rewinds compressed
history repeatedly. Unsupported containers and malformed/truncated files fail
rather than falling back to whole-file decoding.

For real-time playback, register a bounded ring before starting the mixer,
then start the refill worker. File open, seek and PCM reads happen on that
worker; the callback only consumes already-decoded samples:

```carrot
use sprout_audio.{Bus, GameMixer, RefillWorker, VoiceSettings}

fn open_music() {
    let (mut mixer, mut ctl) = GameMixer.new(48000, 8, 64).unwrap()
    let feed = mixer.add_stream(16384).unwrap()
    let id = feed.id()
    let mut worker = RefillWorker.start_file(feed, "music/theme.flac", 48000, repeat: true)
    let _ = ctl.play_stream(id, Bus.Music, VoiceSettings.normal()).unwrap()
    // Drive mixer.mix on a callback/device. Poll worker.take_error on the
    // owner thread and keep worker alive until playback finishes.
    worker.stop()
}
```

Streams now use the same live pitch setting as clips (0.05–8×), interpolating
with two cached stereo samples. A hold or refill shortage preserves the
fractional consumer position; the bounded callback advances at most eight
source frames per output sample. Two additional native PCM regressions check
hold, live pitch change, starvation, EOF and interpolation. The pinned full
Release audio suite includes reusable-lane cancellation, stale command refusal
and finite/held stream tests. A second allocation probe checks 1 versus 1,000
checkout/play/finish generations: both incurred exactly 30 heap requests and
12,176 bytes including initial mixer and ring allocation. Seeking/restoring a stopped decoder uses a fresh stream lane; a saved decoder position is not the
playback cursor because the worker buffers ahead. The native player selects this decoder for any supported source whose
decoded PCM or resampled stereo frame count exceeds the short-clip budget,
even if its compressed file is tiny on disk. Short clips are also decoded in
bounded blocks, and only then prepared for the mixer. Eight normal reusable
8,192-frame stereo rings and one spare replacement ring occupy 576 KiB in
total. The loader probes metadata
asynchronously; each active refill worker owns its decoder on its own thread.
Cancellation is propagated into compressed duration scans and history replay;
retiring a lease is not reported as a damaged audio source. Cancelled or
faulty reads never publish partial PCM. File I/O is still synchronous and a
blocked OS call cannot be forcibly interrupted. The normal control path
reports unreadable files and caps concurrent retiring workers. For an authored `AudioPlayer`, `seek(seconds)` requests a new start at the
nearest output-rate frame while preserving paused/stopped state. The same
offset reaches the worker using `RefillWorker.start_file_at`, which converts it
to exact source-rate phase off-thread, or a prepared clip through
`MixerControl.play_clip_at`. Looping files wrap; a non-looping start at or beyond
the end is refused. The old voice fades out and a fresh lane does not receive
its buffered samples. The requested start survives scene/component serialization;
it is **not** an exact save of the sample the listener last heard.
For a linked native player with campaign slots and an opted-in
`AudioPlayer` component, saves also carry optional checksum-covered live
cursor receipts. The device mixer publishes one whole block-boundary
snapshot of exact next-sample frames and fractional interpolation phases;
the host never stops the callback or saves decoder read-ahead. Stream
positions are relative to the worker start, converted to absolute
mixer-rate frames by the host. A starved or held voice does not advance.
The background snapshot worker attaches receipts only when the frozen
entity, sound, play/seek generation, authored offset and looping mode still
match. A successful load stops old voices and consumes matching receipts
when their sources are ready, restoring the exact phase rather than
rounding it to seconds; a naturally ended voice is not replayed.
Older saves omit this optional metadata, so their canonical checksums
and authored starts remain compatible. Missing/unavailable receipts omit
the cursor, rather than invent a device position. One-shot cues are not
persistent. The receipt is the last fully published mixer block, not
physical DAC position or a synchronized simulation/audio hardware clock.
Studio's dynamic game window uses the same receipt and save-worker semantics
through the versioned Stage ABI. Host audio metadata crosses the dynamic
library only on a save or load; the guest reads/validates its own large
campaign and returns only a bounded audio receipt after a successful load.
Old library versions are rejected before other exports are used. The
disposable native host/guest integration test is
`python scripts/check_dynamic_audio.py --carrot /absolute/pinned/carrot`.
An active seek within the same streamed file keeps the previous voice
playing while a distinct, bounded worker primes the spare ring. One atomic
callback command admits the new voice before a 20 ms crossfade; a rejected
or cancelled replacement does not stop its predecessor, and a paused
replacement retains its exact start until resumed. At most one replacement
lease per track is prepared, with a global ring/worker cap; a superseding
unsubmitted seek cancels the obsolete worker rather than increasing that
cap. A submitted transition is acknowledged before another can replace it.
If all replacement capacity is busy, the old voice continues. While a
seek is pending the old sample receipt is not mislabeled as the new
authored generation. A decoder error before admission keeps the old voice.
Logical seeks can replay codec history on the worker; slow history replay
delays the transition rather than forcing the audio thread to wait.
Producer starvation, natural EOF and physical device loss are not covered
by the no-gap admission guarantee. Physical device and slow-disk latency
need separate validation.

### Long-file decoder measurement (#179)

The example `file_stream` and `bench/check_file_stream.py` generate and
measure 60-second and 3,600-second mono 8 kHz silence fixtures locally. On a
Linux x86-64 cloud host with the exact compiler pin 46770beb526b and Release
example, using a small isolated C wait4 launcher to avoid an inherited Python
RSS floor, each process read 8,192 interpolated output frames. All frame
counts, source rates, rational phase and zero PCM sums were exact:

| codec | 60 s RSS KiB | 1 h RSS KiB | 1 h open / first block ms |
| --- | ---: | ---: | ---: |
| WAV | 1320 | 1320 | 0 / 0 |
| FLAC | 1320 | 1320 | 1 / 0 |
| MP3 | 1320 | 1320 | 16 / 6 |
| Ogg Vorbis | 1576 | 1572 | 9 / 0 |

Single observations, not physical-device or worst-case disk benchmarks.
The actual native package suite passed 34/34 Release tests on that compiler,
including generated nonzero four-codec block/loop/restored-position and
worker/mixer PCM parity tests. Existing one-versus-1,000-block mixer
allocation probes both recorded 30 allocations / 15,240 requested bytes
including setup: zero additional allocation requests or bytes in the hot
path. This is separate from the producer's bounded codec allocations.

    carrot build packages/audio --example file_stream --release -j1 -o file-stream
    python packages/audio/bench/check_file_stream.py ./file-stream

The optional --tail gate performs an actual near-end seek then reads across
the final/first source boundary; compressed history replay can take much
longer. This measurement requires FFmpeg and a C compiler only for the
generated fixtures and isolated measurement launcher, not to play a file.

The same isolated 1-hour fixtures were also explicitly sought to their
tail and read across the loop boundary. Peak KiB / decode+seek milliseconds:
WAV 1372 / 0, FLAC 1320 / 142, MP3 1320 / 30626, Ogg Vorbis 1576 / 275.
All four produced the correct rational phase and zero PCM sum. The memory
bound is independent of duration here; random access to a compressed stream
that needs history replay is not necessarily fast. The slow MP3 replay
stays on the decoder worker rather than the audio callback.

The linked native Player gate passed all five selected Release tests on
Linux x86-64, exact Carrot 46770beb526b: native background campaign file
replay of the host receipt; exact fractional prepared-clip restore and
ended-voice behavior; actual long WAV active seek, supersession and held
start; plus the existing long WAV pause/restart and seek regressions.
The active seek test compares every sample of each transition block against
the nonzero PCM interval, rather than only testing that a new voice exists.
It also verifies that the latest requested generation becomes the persisted
cursor and that a paused replacement does not advance. These are software
mixer/decoder receipts, not physical DAC/driver validation.

The final native `sprout_audio` Release suite passed 41/41, including
four-codec seek/loop/refill tests, decoder cancellation, coherent playhead
publication, held/rejected/cancelled replacement and exact no-gap crossfade
PCM. Its existing allocation probes remain identical for one and 1,000
operations: 30 allocations / 15,240 bytes for mixer blocks and 30 /
12,176 bytes for reusable stream generations (setup included).
Two native game-package tests also passed: audio metadata round-trips both
compressed and readable campaign formats, checks duplicate/invalid/stale
receipt rejection, and attaches only matching immutable COW rows.

The separate ABI 15 native integration gate also passed on Linux x86-64:
the actual built shared game and native ScriptLibrary host preserved both
the integer and fractional cursor through the campaign disk writer and
load; a deliberately corrupted slot returned no audio-restore receipt.
A real older ABI 14 shared image, exporting only its version, was refused
at negotiation before another export was used. This is a DSO boundary
and persistence test, not a physical Studio audio-device test.
