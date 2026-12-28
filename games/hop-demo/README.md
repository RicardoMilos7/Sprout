# Cliff hop

A 2D platformer without a line about collision. Its floor, step, slope, lift, crate and
player are [physics components](../../packages/game/README.md#physics) of the scene. Open
this folder in Sprout Studio, press **Play**, walk with the arrow keys and jump with
Space: collect the coins, ride the lift, push the crate and reach the flag.

| Object | Components | What [hop.ct](src/hop.ct) does with it |
| --- | --- | --- |
| Hopper | `CharacterController` | Says where it wants to go and when it jumps |
| Meadow, Step, Slope, Ledge, Cliff | `RigidBody` (static), `Collider` | Nothing |
| Lift | `RigidBody` (kinematic), `Collider` | Gives it a velocity up or down |
| Crate | `RigidBody` (dynamic), `Collider` | Nothing: the hopper pushes it |
| Coin, flag | `Area` | Hears `Entered` |

**Picture and window → Colliders** in the game window shows what is solid. This plays the
scene to its end without a window, and swaps in a second build of the code in mid-jump:

```sh
carrot run packages/script_host --example play_physics --locked -- games/hop-demo
```
