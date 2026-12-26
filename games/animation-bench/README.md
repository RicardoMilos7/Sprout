# Skinning palette benchmark

```sh
carrot run games/animation-bench --locked --release
```

Alternates the owning and reusable animation APIs every frame for a 192-bone
rig, compares every matrix, and prints 201 raw timing pairs after 24 warmups.
See the [animation package](../../packages/animation/README.md) for the recorded
comparison and memory gate. This measures CPU pose/palette evaluation only,
not vertex shaders or display frames.
