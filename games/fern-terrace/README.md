# Fern Terrace

An original pocket garden platform-adventure, written against Sprout's
native public APIs. Cross the little stone terraces, collect three seed pods,
and reach the final gate. The first step is walkable; the next terrace is too
high to walk onto and requires a real jump.

The 60 Hz simulation uses `World3D` with genuine Jolt indexed mesh terrain,
primitive static terraces, a dynamic sphere, and the native virtual capsule
character. It is not the portable editor preview. Input traces contain only
logical tick actions. The headless tests verify the original scripted route,
that walking without a jump cannot pass the high terrace, deterministic state
replay, camera-relative motion, falling and restarting.

```sh
# Stage the checksum-pinned Jolt native archives with packages/physics/verify.py
# (and set LIBRARY_PATH or LIB as described there), then:
carrot test games/fern-terrace --locked
carrot run games/fern-terrace --locked --release
```

This checkpoint is the native simulation; the actual GPU scene and desktop
controls are the next independently verifiable pieces.
