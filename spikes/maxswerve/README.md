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

- `constants.py`, `configs.py` and `subsystems/maxswervemodule.py`: with `FRCPY_ROBOT` set to
  `spires2026`, team 9106's 2026 robot's sizes and gearing, as `frcserver --robot spires2026`
  takes them: a NEO Vortex on a SPARK Flex driving each module through a 12 T pinion, a NEO
  turning it, a wheel base of 22.5 in by 24.5 in, and Spires' top speed. The example's
  `test_drive_feedforward_is_nominal_voltage_over_free_speed` names the NEO's free speed, so it
  fails for this robot.

- `robotcontainer.py` and the drive: with `FRCPY_SYSID` naming a folder, teleop runs SysId's
  quasistatic and dynamic tests on the drive once, each module held straight ahead, and
  `DataLogManager` writes their log there.
- `robot.py`, `robotcontainer.py` and the drive: with `FRCPY_PYKIT` naming a folder as well,
  the robot is PyKit's `LoggedRobot` and PyKit writes the log there instead: SysId's test state
  through `record_state`, and each driving motor's volts, position and velocity as the drive's
  outputs. Its dynamic tests reach SysId with few voltage samples, since PyKit writes a value
  only when it changes.

- `robotcontainer.py` and the drive: with `FRCPY_PATH` naming a folder, teleop follows
  PathPlanner's example paths `Pickup` and then `Score` once, through PathPlanner's `AutoBuilder`,
  from `Pickup`'s start, and `DataLogManager` logs there, with PathPlanner's target and current
  poses. The robot's `RobotConfig` is the server's REV robot's, its moment of inertia assumed.
  The default command then follows the paths after autonomous too, so the example's
  `test_autonomous_follows_trajectory_then_stops` fails with it set.
- `vision.py` and the drive: with `FRCPY_TAGS` naming a folder, a simulated PhotonVision camera
  on the front of the robot sees 36h11 tags on a wall 8 m ahead of its start, from the chassis's
  place on the server's floor, which the `SwerveBridge` carries. `DataLogManager` logs there the
  true place, the odometry and each pose the tags give. The camera's simulation is given the
  tags' layout: it solves a multi-tag pose on its own layout, the default field's unless given.
- `deploy/pathplanner/paths/`: `Pickup.path` and `Score.path`, copied from PathPlanner's
  `examples/java/src/main/deploy/pathplanner/paths/` at the `2027` branch's `7fbd798`, MIT.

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

For the 2026 robot, give the server `--robot spires2026` and the robot
`FRCPY_ROBOT=spires2026`. For the server's fast mode, add `--fast` to the server, and start the
robot with `HALSIM_EXTENSIONS` naming `simableFrcRobots`' `build/lockstep/liblockstep.dylib`.

PathPlanner's library is not a dependency of the project either. With `FRCPY_PATH`, run the
robot with `uv run --with-editable ../../../pathplanner/pathplannerlib-python robotpy sim
--ws-client --nogui`, from a checkout of `msb-stitt/pathplanner`'s `python-2027` beside this
repository.

PhotonVision's library is not a dependency of the project either. With `FRCPY_TAGS`, run the
robot with `uv run --with "photonlibpy @
git+https://github.com/PhotonVision/photonvision@1e1d2e5#subdirectory=photon-lib/py" robotpy sim
--ws-client --nogui`: PhotonVision's `main` of 2026-12-05, which asks for RobotPy 2027.0.0a8. Its
PyPI release, 2027.0.0a2, fails on import there. The server is `mujocobiobuzz`'s `frcpy-swerve`
from `17a8d16`, which sends the chassis's place.

PyKit is not a dependency of the project. With `FRCPY_PYKIT`, run the robot with
`uv run --with-editable ../../../PyKit robotpy sim --ws-client --nogui`, from a checkout of
`msb-stitt/PyKit`'s `wpilib-2027` beside this repository.
