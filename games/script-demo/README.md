# Seed run

A small game written with [`sprout_script`](../../packages/script): collect every
seed, avoid the beetle and reach the gate. Open this folder in Sprout Studio and press
**Play**, or let the CLI play it and print what happens.

```sh
sprout script list games/script-demo
sprout script run games/script-demo --stick 1,0 --frames 120
carrot test games/script-demo
```

To edit it while it runs, start `sprout script run games/script-demo --watch`
and change a number or a rule in [scripts.ct](src/scripts.ct). `scene.sprout.json` says
which entity uses which script.
