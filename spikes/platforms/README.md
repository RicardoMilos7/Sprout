# M0 · Triangle, touch and sound

This spike separates a shared Carrot scene from the minimum platform-owned
surface/input/audio glue. There is one WGSL triangle and one synthesized
feedback cue, no downloaded art/audio assets.

- [Browser demo and real WebGPU test](web/README.md): actual
  `wasm32-browser` app; press and release changes its color and triggers
  Web Audio. Headless Chrome 159.0.8154.112 rendered the presented canvas
  with SwiftShader in Debug and Release. A second canvas was recreated; a
  trusted browser press resumed realtime Web Audio and delivered 2,860 nonzero
  frames at 48 kHz. A separate offline reference checked the 960-frame cue.
- [Native host/ABI and platform status](mobile/README.md): actual Android 15 x86-64
  emulator and iOS 26.2 Apple Silicon Simulator screens, green/orange/green
  touch transitions, 960-frame audio-device receipts, rotate and return from
  background. Commands, job links and limitations are below. No physical
  handset, speaker audibility or hardware-GPU timing is claimed.
- [Shared scene](scene/src/lib.ct): Carrot official `gpu` pipelines and
  official `audio` oscillator/PCM. `carrot test spikes/platforms/scene`
  checks bounds, amplitude, signal length and envelope endpoints.
  On a desktop with the official native wgpu provider, run
  `carrot run spikes/platforms/scene --example native_golden --release`.
  It strictly checks the triangle against analytic geometry independent
  of the shader; the verification readback is never on a presentation path.
  Linux SwiftShader/Vulkan verified 7,236 of 7,680 pixel centers per frame
  in each of the idle/pressed/released states. Only near-edge pixels are
  excluded to allow rasterization rules. This was software Vulkan, not a
  physical mobile GPU or a performance measurement.

To verify this spike, record target, compiler pin, device/driver or software
adapter, and whether a surface was actually presented. Cross-compiled
objects, an APK signature or an offline audio render are not hardware tests.
