# maxswerve, on mujocobiobuzz's server

**Status: illustrative.** A spike of the plan `frcpy.sim.swerve`, not lesson code.

`robotpy-rev`'s `examples/maxswerve` at its tag `2027.0.0a9`, with a bridge to
`mujocobiobuzz`'s `frcserver` added, as `simableFrcRobots`' C++ REV robot has one. Copied from
the tag unchanged, apart from these:

- `subsystems/drivesubsystem.py`: with `SFR_SERVER` set, a `SwerveBridge` SimDevice whose
  inputs the server fills with each module's state and the yaw; `simulation_periodic` hands them
  to the modules and to `OnboardIMUSim` each 20 ms.
- `subsystems/maxswervemodule.py`: `simulation_from_server`, which steps each SPARK's
  `SparkMaxSim` to the server's state. It holds each `DCMotor` on the module: `SparkMaxSim` keeps
  a pointer to its motor model and does not keep it alive, and from a temporary its motor
  current reads `nan` and its current limit cuts the output.

`pyproject.toml` and `uv.lock` pin RobotPy 2027.0.0a8 and `robotpy-rev` 2027.0.0a9 on
Python 3.15.

## Running it

The example's own tests:

```sh
uv run robotpy test
```

On the server, from a `mujocobiobuzz` checkout of `frc-swerve`, with the robot started once the
server listens on port 3300:

```sh
uv run python -m mujocobiobuzz.frcserver --robot rev-20ms --record OUT/server.npz
SFR_SERVER=1 uv run robotpy sim --ws-client --nogui
```

For the server's fast mode, add `--fast` to the server, and start the robot with
`HALSIM_EXTENSIONS` naming `simableFrcRobots`' `build/lockstep/liblockstep.dylib`.
