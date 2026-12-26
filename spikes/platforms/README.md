# M0 · Triangle, touch and sound

This spike separates a shared Carrot scene from the minimum platform-owned
surface/input/audio glue. There is one WGSL triangle and one synthesized
feedback cue, no downloaded art/audio assets.

- [Browser demo and real WebGPU test](web/README.md): actual
  `wasm32-browser` app; press and release changes its color and triggers
  Web Audio. Headless Chrome 159.0.8154.112 rendered the presented canvas
  with SwiftShader and checked 960 audio samples in Debug and Release.
- [Native host/ABI and platform status](mobile/README.md): real two-ABI
  Android APK build, iOS device/Simulator cross archives, native C tests
  and run instructions. Native device presentation is **not** claimed:
  [Carrot #2116](https://github.com/RicardoMilos7/carrot/issues/2116).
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
