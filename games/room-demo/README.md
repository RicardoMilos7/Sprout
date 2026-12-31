# The room

A 3D room of things to walk on, push and kick, made of
[physics components](../../packages/game/README.md#physics) and without a line about
collision. Open this folder in Sprout Studio, press **Play**, walk with the arrow keys,
jump with Space and kick with Enter. Push a crate onto the plate: the door opens while
something lies on it.

| Object | Components | What [room.ct](src/room.ct) does with it |
| --- | --- | --- |
| Walker | `CharacterController` | Says where it wants to go; stairs and the ramp need nothing more |
| Crates, ball | `RigidBody` (dynamic), `Collider` | A ray from the chest finds the one that is kicked |
| Plate sensor | `RigidBody` (static), `Collider` with `sensor` | Counts crates with `ContactStarted` and `ContactEnded` |
| Door | `RigidBody` (kinematic), `Collider` | Gives it a velocity |
| Pendulum | `RigidBody` (dynamic), `Collider`, `PhysicsJoint` | Nothing |
| Drone, scout | `Tour`: a list of stops with a place, a wait and a colour | `fly` takes them from stop to stop; add, move and change stops in the Inspector, also while the game plays |
| Way out | `Area` | Hears `Entered` |
| Crates | `Model3D` with [crate.glb](art/crate.glb) | Nothing |
| North walls | `Material` with colour, surface and normal maps | Nothing |
| Sapling | `Model3D` with [sapling.glb](art/sapling.glb): joints, a morph target and three animations | `greet` plays "Sway", layers "Wave" on the Top bone and aims toward the walker in world space, then plays "Hop" beside it |
| Lamps, prize | `Model3D`, and a `Material` for the prize | `furnish` spawns them |

Everything in [art](art) is original and drawn by [make_sample_models.py](../../scripts/make_sample_models.py),
the sapling by [sapling.py](../../packages/asset_import/src/fixtures/sapling.py).

**Picture and window → Colliders** in the game window shows what is solid. This plays the
scene to its end without a window, and swaps in a second build of the code while the ball
falls and the pendulum swings:

```sh
carrot run packages/script_host --example play_physics --locked -- games/room-demo
```

The floor is an original GLB mesh with an authored `Collider.shape = Model`.
Its static Jolt collider is produced from the model's triangles, not a
separate hand-authored box. The size and walkable height are unchanged.
