# Cliff hop

A 2D platformer without a line about collision. Its ground is a [tile map](../../packages/game/README.md#tile-maps),
and its lift, crate and player are [physics components](../../packages/game/README.md#physics)
of the scene. Open
this folder in Sprout Studio, press **Play**, walk with the arrow keys and jump with
Space: knock out the bricks from below, hop up through the planks, collect the coins, ride
the lift, push the crate and reach the flag.

| Object | Components | What [hop.ct](src/hop.ct) does with it |
| --- | --- | --- |
| Hopper | `CharacterController` | Says where it wants to go and when it jumps |
| Meadow | `TileMap` | Takes a brick away when the hopper bumps into it, with `Tiles` |
| Lift | `RigidBody` (kinematic), `Collider` | Gives it a velocity up or down |
| Crate | `RigidBody` (dynamic), `Collider` | Nothing: the hopper pushes it |
| Coin, flag | `Area` | Hears `Entered` |

The ground is [level.sprout.json](level.sprout.json), cut from [tiles.png](tiles.png): turn on
the **Tile map** pane to paint on it. The slope, the half-high step and the one-way planks
are tiles with a shape of their own, and the hills are a layer that goes half as fast.

**Picture and window → Colliders** in the game window shows what is solid. This plays the
scene to its end without a window, and swaps in a second build of the code in mid-jump:

```sh
carrot run packages/script_host --example play_physics --locked -- games/hop-demo
```
