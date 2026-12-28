# Thorn Path

A walk past thorns, to show how a game uses [plugins](../../packages/game/README.md#plugins).
Its health comes from [`sprout_health`](../../packages/plugins/health) and what it collects from
[`sprout_pickups`](../../packages/plugins/pickups), which uses `sprout_health` itself. All three
have a resource named `Rules`.

```sh
sprout game run games/plugin-demo --stick 1,0 --frames 320
carrot test games/plugin-demo --locked
carrot run editor/desktop --locked -- --project games/plugin-demo
```

In [thorns.ct](src/thorns.ct):

| System | What it shows |
| --- | --- |
| `soften` | Changes a setting of a plugin from code |
| `walk`, `prick`, `tell` | Order around one system of a plugin, or around all of them |
| `rest` | Switches a whole plugin off in the shelter, and on again |

The scene gives `sprout_health.Rules` a mercy of 0.8 seconds and one pickup two points of
healing.
