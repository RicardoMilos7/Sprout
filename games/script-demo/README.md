# Seed run

A small game written with [`sprout_script`](../../packages/script): collect every
seed, avoid the beetle and reach the gate. It has no picture yet; the CLI plays
the scene and prints what happens.

```sh
sprout script list games/script-demo
sprout script run games/script-demo --stick 1,0 --frames 120
carrot test games/script-demo
```

To edit it while it runs, start `sprout script run games/script-demo --watch`
and change a number or a rule in [scripts.ct](src/scripts.ct). `scene.json` says
which entity uses which script.
