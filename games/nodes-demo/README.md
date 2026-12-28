# Lamplighter

Walk to a lamp to light it. Everything on the screen is a node of the scene that the
game's code changes through its [component](../../packages/game/README.md#nodes-from-code),
or one that it adds and removes. Open this folder in Sprout Studio, press **Play** and
walk with the arrow keys, or test it without a window:

```sh
carrot test games/nodes-demo --locked --offline
```

| Node | What [lamps.ct](src/lamps.ct) does with it |
| --- | --- |
| `Label` | Counts the lit lamps |
| `PointLight2D` | Burns up when its lamp is lit, then flickers |
| `AnimatedSprite2D` | Steps while walking and waves once at a lamp; `AnimationEnded` lets it walk on |
| `Particles2D` | Sparks that are spawned at the lamp and despawned a second later |
| `Camera2D` | Follows the walker and comes closer while it waves |

Select a lamp in Studio while the game plays: its card shows the light as it is now.
