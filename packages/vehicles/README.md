# sprout_vehicles

Deterministic wheeled vehicle dynamics (suspension, anti-roll bars, Ackermann
steering, Pacejka-inspired tires with friction-circle clamping, torque curve,
and automatic gearbox) plus boat and fixed-wing aircraft extensions for Sprout.

Zero `unsafe` code. Depends only on `sprout_math`.

## Coordinate contract

Matches `sprout_math`:
- Right-handed 3D: `+X` right, `+Y` up, `-Z` forward.
- Distances in metres, angles in radians, mass in kilograms, forces in newtons,
  torques in newton-metres.
- `yaw`: positive turns left (CCW looking down `+Y`).
- `pitch`: positive raises the nose (`-Z` toward `+Y`).
- `roll`: positive drops the right side (`+X` toward `-Y`).

## Modules

- `drivetrain`: `VehicleError`, `DriveType`, `SuspensionConfig`, `TireConfig`,
  `TireForceOutput`, `evaluate_tire_forces`, and `DrivetrainConfig`.
- `wheeled`: `TerrainSample`, `TerrainSurface`, `FlatTerrain`,
  `BumpedTerrain`, `VehicleInput`, `WheelMount`, `WheelRuntime`, and
  `WheeledVehicle` (`sedan_preset`, `offroad_preset`, `step`, `speed_mps`,
  `speed_kph`, `is_state_bounded`).
- `extensions`: `WaterSample`, `WaterSurface`, `FlatWater`, `BoatConfig`,
  `BoatInput`, `BuoyancyBoat`, `AircraftConfig`, `AircraftInput`,
  `AerodynamicSample`, and `FixedWingAircraft`.

## Extension patterns

### Integrating wheeled vehicles with physics or heightfields

Implement `TerrainSurface` on any physics raycast adapter or heightfield sampler
without coupling `sprout_vehicles` to editor state:

```carrot
use sprout_math.Vec3f
use sprout_vehicles.{TerrainSample, TerrainSurface, VehicleInput, WheeledVehicle}

struct PhysicsGround {
    height: f32,
}

PhysicsGround: TerrainSurface {
    fn sample(&self, _x: f32, _z: f32): TerrainSample {
        TerrainSample {
            height: self.height,
            normal: Vec3f.new(0.0, 1.0, 0.0),
            grip_multiplier: 1.0,
        }
    }
}

fn drive_once() {
    let mut car = WheeledVehicle.sedan_preset()
    let ground = PhysicsGround { height: 0.0 }
    car.step(&ground, VehicleInput { throttle: 1.0, brake: 0.0, steer: 0.0, handbrake: false, reverse: false }, 1.0 / 60.0)
        .unwrap()
}
```

### Extending to boats and wave surfaces

Implement `WaterSurface` for ocean wave spectra or river flow fields and pass it
to `BuoyancyBoat.step`. `WaterSample` supplies surface height, normal, flow
velocity, and fluid density (e.g., `1000.0` freshwater, `1025.0` seawater).

### Extending to aircraft and custom vehicle archetypes

`FixedWingAircraft` demonstrates the shared pattern for new archetypes:
1. Define validated `Copy` config and input structs returning `VehicleError`.
2. Reuse `sprout_math.Vec3f`, `GRAVITY`, `AIR_DENSITY`, and right-handed basis
   helpers so all vehicles share one coordinate contract.
3. Provide a deterministic fixed-step `step(&mut self, ..., dt: f32): Result<(), VehicleError>`
   method that rejects non-finite inputs and guarantees `is_state_bounded()`.

## Verification

```sh
carrot fmt packages/vehicles
carrot check packages/vehicles
carrot lint packages/vehicles --deny-warnings
carrot test packages/vehicles
python scripts/unsafe_inventory.py
```
