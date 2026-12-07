"""What each lesson's answer is checked for on mujocobiobuzz's server.

A check names the server's robot and script, the robot's environment, and a function of the
server's record and the robot's PyKit log that returns what is wrong, or nothing.

The server's `drive` script, in teleop: 1 s disabled, 2 s enabled at rest, 3 s with the left stick
half forward, 2 s with it half left, 3 s with the right stick half left, 2 s at rest, 1 s disabled.
Its `auto` script is 15 s of autonomous.
"""

import struct
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from wpilog import DataLogReader

Problems = list[str]
SCRIPT_ENABLED_S = 1.0  # s into each of the server's scripts that the robot is enabled


@dataclass(frozen=True)
class Record:
    """The server's record: each step's time, s, and each field's value."""

    t: np.ndarray
    fields: dict[str, np.ndarray]

    def at(self, name: str, t: float) -> float:
        """A field's value at t s, or at the record's end if it ended sooner."""
        return float(self.fields[name][min(int(np.searchsorted(self.t, t)), len(self.t) - 1)])

    def yaw(self, prefix: str) -> np.ndarray:
        """The chassis's heading, rad, unwrapped."""
        qw, qz = self.fields[f"{prefix}qw"], self.fields[f"{prefix}qz"]
        return np.unwrap(2 * np.arctan2(qz, qw))


def read_record(path: Path) -> Record:
    z = np.load(path)
    names = [str(n) for n in z["fields"]]
    rows = z["rows"]
    return Record(rows[:, 0], {n: rows[:, i] for i, n in enumerate(names)})


Log = dict[str, list[tuple[float, object]]]


def read_log(path: Path) -> Log:
    """Each entry of a WPILOG: its records' times, s, and values, by the entry's name. A value
    of a type the checks do not read is None. RobotPy 2027's records carry nanoseconds."""
    names: dict[int, tuple[str, str]] = {}
    out: dict[str, list[tuple[float, object]]] = {}
    for rec in DataLogReader(str(path)):
        if rec.is_start():
            d = rec.get_start_data()
            names[d.entry] = (d.name, d.type)
            out.setdefault(d.name, [])
        elif not rec.is_control() and rec.get_entry() in names:
            name, kind = names[rec.get_entry()]
            value: object = None
            if kind == "double":
                value = rec.get_double()
            elif kind == "boolean":
                value = rec.get_boolean()
            elif kind == "int64":
                value = rec.get_integer()
            elif kind == "double[]":
                value = list(rec.get_double_array())
            elif kind == "string":
                value = rec.get_string()
            elif kind == "struct:Pose2d":
                # x m, y m and the rotation's rad, as WPILib's Pose2d struct packs them.
                value = list(struct.unpack("<3d", bytes(rec.get_raw())))
            out[name].append((rec.get_timestamp() / 1e9, value))
    return out


def values(log: Log, name: str) -> list[float]:
    return [float(v) for _, v in log.get(name, []) if isinstance(v, int | float)]


@dataclass(frozen=True)
class Run:
    """A lesson's run on the server: the server's record, the robot's log, and the log its
    replay wrote, empty unless the check replays."""

    record: Record
    log: Log
    replay: Log


@dataclass(frozen=True)
class Check:
    """The server's robot and script, the test of a run, the robot's environment, and whether
    the run's log is replayed."""

    robot: str
    script: str
    test: Callable[[Run], Problems]
    env: dict[str, str] = field(default_factory=dict)
    replay: bool = False
    server_args: tuple[str, ...] = ()

    def run(self, record: Path, log: Path | None, replay: Path | None) -> Problems:
        if not record.exists():
            return ["the server wrote no record"]
        if log is None:
            return ["the robot wrote no log"]
        if self.replay and replay is None:
            return ["the replay wrote no log"]
        return self.test(
            Run(read_record(record), read_log(log), read_log(replay) if replay else {})
        )


def l020(run: Run) -> Problems:
    log = run.log
    # The server pushes each stick half way; 2027's XboxController takes a 0.1 dead zone off.
    problems = []
    for name in ("LeftX", "LeftY", "RightX"):
        got = values(log, f"/RealOutputs/Sticks/{name}")
        if not got or min(got) > -0.4:
            problems.append(f"Sticks/{name} never read the stick pushed half way: {got[:5]}")
    if "/RealOutputs/Sticks/RightY" not in log:
        problems.append("Sticks/RightY was not logged")
    return problems


def l030(run: Run) -> Problems:
    r = run.record
    # Forward from 3 s to 6 s, then the right stick left from 8 s to 11 s.
    problems = []
    forward = r.at("romi_x", 6.0) - r.at("romi_x", 3.0)
    if forward < 0.3:
        problems.append(f"the Romi went {forward:.3f} m forward on the left stick, not 0.3 m")
    yaw = r.yaw("romi_")
    turned = float(
        yaw[min(int(np.searchsorted(r.t, 11.0)), len(r.t) - 1)]
        - yaw[min(int(np.searchsorted(r.t, 8.0)), len(r.t) - 1)]
    )
    if turned < 1.0:
        problems.append(f"the Romi turned {turned:.3f} rad left on the right stick, not 1 rad")
    return problems


def l040(run: Run) -> Problems:
    r, log = run.record, run.log
    # Autonomous from 1 s to 16 s: 0.5 m forward on the encoders, then stopped.
    problems = []
    x = r.at("romi_x", 16.0)
    if not 0.5 <= x <= 0.6:
        problems.append(f"the Romi stopped {x:.3f} m ahead, not 0.5 m to 0.6 m")
    if abs(r.at("romi_vx", 16.0)) > 0.01:
        problems.append("the Romi had not stopped by the end of autonomous")
    left = values(log, "/RealOutputs/Drive/LeftDistance")
    if not left or abs(max(left) - x) > 0.03:
        problems.append(
            f"Drive/LeftDistance reached {max(left, default=0):.3f} m, the Romi {x:.3f} m"
        )
    return problems


def l060(run: Run) -> Problems:
    problems = l030(run)
    forward = run.record.at("romi_x", 6.0) - run.record.at("romi_x", 0.0)
    left = values(run.log, "/Drive/left_position_m")
    if not left or abs(max(left) - forward) > 0.05:
        problems.append(
            f"Drive's left_position_m reached {max(left, default=0):.3f} m, "
            f"not about {forward:.3f} m"
        )
    if not values(run.log, "/Drive/heading_rad"):
        problems.append("Drive's heading_rad was not logged")
    return problems


def replay_problems(run: Run, name: str) -> Problems:
    """An output the replay must give again, record for record, and where the two first part."""
    real = run.log.get(f"/RealOutputs/{name}", [])
    again = run.replay.get(f"/ReplayOutputs/{name}", [])
    if len(real) >= 3 and real == again:
        return []
    first = next((i for i, (a, b) in enumerate(zip(real, again, strict=False)) if a != b), None)
    where = (
        "" if first is None else f", first at record {first}: {real[first]} against {again[first]}"
    )
    return [f"{name}: {len(real)} records, and the replay's {len(again)} differ{where}"]


def l070(run: Run) -> Problems:
    # The replay reads the same inputs, so it computes the same outputs at the same times: the
    # throttles from the sticks, and the distance from the drive's inputs.
    problems = l060(run)
    for name in ("Drive/LeftThrottle", "Drive/RightThrottle", "Drive/DistanceM"):
        problems += replay_problems(run, name)
    return problems


def poses(log: Log, name: str) -> list[tuple[float, list[float]]]:
    return [(t, v) for t, v in log.get(name, []) if isinstance(v, list)]


def pose_problems(run: Run, name: str, at: float, within_m: float, within_rad: float) -> Problems:
    """What is wrong with a logged pose against the server's place for the Romi at `at` s from
    the script's start. The log's clock starts elsewhere, so the two are lined up where the
    robot is first enabled, 1 s into each of the server's scripts."""
    logged = poses(run.log, name)
    if not logged:
        return [f"{name} was not logged"]
    r = run.record
    enabled = next((t for t, v in run.log.get("/DriverStation/Enabled", []) if v is True), None)
    if enabled is None:
        return ["the robot was never enabled"]
    t = enabled + (at - SCRIPT_ENABLED_S)
    x, y, heading = next(v for tt, v in reversed(logged) if tt <= t)
    true_x, true_y = r.at("romi_x", at), r.at("romi_y", at)
    true_heading = float(r.yaw("romi_")[min(int(np.searchsorted(r.t, at)), len(r.t) - 1)])
    off_m = float(np.hypot(x - true_x, y - true_y))
    off_rad = abs(float(np.angle(np.exp(1j * (heading - true_heading)))))
    problems = []
    if off_m > within_m:
        problems.append(
            f"{name} was {off_m:.3f} m from the Romi at {at} s, not within {within_m} m"
        )
    if off_rad > within_rad:
        problems.append(f"{name} was {off_rad:.3f} rad off the Romi's heading at {at} s")
    return problems


def script_time(run: Run) -> Callable[[float], float] | None:
    """Turns a time on the log's clock into s from the start of the server's script."""
    enabled = next((t for t, v in run.log.get("/DriverStation/Enabled", []) if v is True), None)
    if enabled is None:
        return None
    return lambda t: t - enabled + SCRIPT_ENABLED_S


def offsets_m(run: Run, name: str, robot: str = "romi_") -> list[float]:
    """How far each logged pose was from where the server had the robot when it was logged."""
    to_script = script_time(run)
    if to_script is None:
        return []
    r = run.record
    out = []
    for t, (x, y, _) in poses(run.log, name):
        i = min(int(np.searchsorted(r.t, to_script(t))), len(r.t) - 1)
        out.append(float(np.hypot(x - r.fields[f"{robot}x"][i], y - r.fields[f"{robot}y"][i])))
    return out


def l080(run: Run) -> Problems:
    # After the forward drive, and again after the turn.
    return (
        l060(run)
        + pose_problems(run, "/RealOutputs/Drive/Pose", 7.0, 0.03, 0.02)
        + pose_problems(run, "/RealOutputs/Drive/Pose", 12.0, 0.03, 0.02)
    )


def l090(run: Run) -> Problems:
    # The tags are seen while the Romi faces the wall, before and through the start of its turn.
    problems = l080(run)
    offs = offsets_m(run, "/RealOutputs/Vision/Pose")
    if len(offs) < 50:
        problems.append(f"the tags gave {len(offs)} poses, not 50 or more")
    elif float(np.median(offs)) > 0.03 or max(offs) > 0.2:
        problems.append(
            f"the tags' poses were {np.median(offs):.3f} m from the Romi at the median and "
            f"{max(offs):.3f} m at most, not within 0.03 m and 0.2 m"
        )
    return problems


def late_problems(run: Run, name: str, robot: str, within_m: float) -> Problems:
    """A robot started 0.36 m from where its code thinks: the tags it sees while it stands still
    for its first 2 s pull the estimate to it, which then stays within `within_m` from 4 s to
    13 s; the wheels alone would stay 0.36 m off."""
    to_script = script_time(run)
    logged = poses(run.log, f"/RealOutputs/{name}")
    if to_script is None or not logged:
        return [f"{name} was not logged, or the robot was never enabled"]
    r = run.record
    late = []
    for t, (x, y, _) in logged:
        st = to_script(t)
        if 4.0 <= st <= 13.0:
            i = min(int(np.searchsorted(r.t, st)), len(r.t) - 1)
            late.append(float(np.hypot(x - r.fields[f"{robot}x"][i], y - r.fields[f"{robot}y"][i])))
    if not late or max(late) > within_m:
        return [
            f"from 4 s on, {name} was {max(late, default=0):.3f} m from the robot at most, "
            f"not within {within_m} m"
        ]
    return []


def l100(run: Run) -> Problems:
    return l060(run) + late_problems(run, "Drive/Pose", "romi_", 0.05)


RPM = 2 * np.pi / 60  # rad/s


def l110(run: Run, rpm_key: str = "/RealOutputs/Motor/Rpm") -> Problems:
    # From 3 s to 6 s the left stick asks 0.444 of 3000 rpm, after XboxController's dead zone.
    problems = []
    asked = values(run.log, "/RealOutputs/Motor/AskedRpm")
    if not asked or max(asked) < 1000:
        return [f"Motor/AskedRpm reached {max(asked, default=0):.0f} rpm, not about 1333 rpm"]
    want = max(asked)
    got = run.record.at("motor_motor_speed", 5.5) / RPM
    if abs(got - want) > 0.03 * want:
        problems.append(
            f"the flywheel turned at {got:.0f} rpm at 5.5 s, not within 3 % of {want:.0f}"
        )
    logged = values(run.log, rpm_key)
    if not logged or abs(max(logged) - got) > 0.05 * want:
        problems.append(
            f"{rpm_key} reached {max(logged, default=0):.0f} rpm, the flywheel {got:.0f}"
        )
    return problems


def l115(run: Run) -> Problems:
    # The motor's speed is an input now, and a replay gives the same shortfall from it.
    problems = l110(run, "/Motor/velocity_rpm")
    if not run.replay:
        return problems + ["the replay wrote no log"]
    for name in ("Motor/AskedRpm", "Motor/ShortRpm"):
        problems += replay_problems(run, name)
    return problems


# The server's bench: its NEO, 2.6 N m and 105 A at stall, 1.8 A free at 5676 rpm on 12 V, and a
# flywheel of 0.5 × 1 lb × (2 in)², from mujocobiobuzz's frcserver.NEO and frc.BENCH.
NEO_OHMS = 12.0 / 105.0
NEO_NM_PER_A = 2.6 / 105.0
NEO_V_PER_RADPS = (12.0 - NEO_OHMS * 1.8) / (5676 * RPM)
FLYWHEEL_KG_M2 = 0.5 * 0.45359237 * 0.0508**2
MODEL_KV = NEO_V_PER_RADPS * RPM  # V/rpm
MODEL_KA = FLYWHEEL_KG_M2 * NEO_OHMS / NEO_NM_PER_A * RPM  # V/(rpm/s)
SYSID_TESTS = ("quasistatic-forward", "quasistatic-reverse", "dynamic-forward", "dynamic-reverse")


def held(records: list[tuple[float, object]], at: np.ndarray) -> np.ndarray:
    """A logged value at each time, the last one written: PyKit writes a value when it changes."""
    t = np.array([r[0] for r in records])
    v = np.array([float(r[1]) for r in records])  # type: ignore[arg-type]
    return v[np.clip(np.searchsorted(t, at, side="right") - 1, 0, len(v) - 1)]


def fit_motor(
    log: Log,
    speed_key: str = "/Motor/velocity_rpm",
    volts_key: str = "/Motor/applied_volts",
    state_key: str = "/RealOutputs/Motor/SysIdState",
    least_speed: float = 50.0,
) -> tuple[float, float, float]:
    """kS, kV and kA fitted to the logged volts and speed while SysId ran a test, as SysId fits a
    simple motor: v[k+1] = α v[k] + β V[k] + γ sgn(v[k]) by least squares, from which
    dv/dt = A v + B V + C sgn(v) with A = ln(α)/dt and B = β A/(α − 1); then kV = −A/B,
    kA = 1/B and kS = −γ/β. A difference of speeds for acceleration put kA 9 % to 17 % low."""
    speed = log.get(speed_key, [])
    t = np.array([r[0] for r in speed])
    v = np.array([float(r[1]) for r in speed])  # type: ignore[arg-type]
    volts = held(log[volts_key], t)
    states = log.get(state_key, [])
    t_states = np.array([r[0] for r in states])
    state = [states[max(i - 1, 0)][1] for i in np.searchsorted(t_states, t, side="right")]
    testing = np.array([s in SYSID_TESTS for s in state])
    use = testing[:-1] & testing[1:] & (np.abs(v[:-1]) > least_speed)
    dt = float(np.median(np.diff(t)[use]))
    x = np.column_stack([v[:-1][use], volts[:-1][use], np.sign(v[:-1][use])])
    alpha, beta, gamma = np.linalg.lstsq(x, v[1:][use], rcond=None)[0]
    a = np.log(alpha) / dt
    b = beta * a / (alpha - 1)
    return float(-gamma / beta), float(-a / b), float(1 / b)


def l117(run: Run) -> Problems:
    # The auto script's 15 s run SysId's four tests, and the volts and speed they log give back
    # the bench's motor and flywheel.
    states = {v for _, v in run.log.get("/RealOutputs/Motor/SysIdState", [])}
    missing = [s for s in SYSID_TESTS if s not in states]
    if missing:
        return [f"Motor/SysIdState never showed {', '.join(missing)}"]
    ks, kv, ka = fit_motor(run.log)
    problems = []
    if abs(kv - MODEL_KV) > 0.05 * MODEL_KV:
        problems.append(f"kV fitted {kv:.6f} V/rpm, not within 5 % of the model's {MODEL_KV:.6f}")
    if abs(ka - MODEL_KA) > 0.10 * MODEL_KA:
        problems.append(f"kA fitted {ka:.3e} V/(rpm/s), not within 10 % of {MODEL_KA:.3e}")
    return problems


def angle_off(a: float, b: float) -> float:
    """How far apart two module angles are, rad, a module pointed backwards driving the same."""
    d = (a - b) % np.pi
    return float(min(d, np.pi - d))


def l120(run: Run) -> Problems:
    # The left stick points the front left module: ahead from 3 s to 6 s, then left, where it
    # stays once the stick rests at 8 s.
    r = run.record
    problems = []
    for at, want, name in ((5.5, 0.0, "ahead"), (10.5, np.pi / 2, "left")):
        off = angle_off(r.at("spires2026_fl_azimuth", at), want)
        if off > np.radians(5):
            problems.append(
                f"the front left module was {np.degrees(off):.1f}° from {name} at {at} s"
            )
    rolled = (r.at("spires2026_fl_wheel", 6.0) - r.at("spires2026_fl_wheel", 3.0)) * 0.0381
    if abs(rolled) < 1.0:
        problems.append(f"the front left wheel rolled {rolled:.2f} m from 3 s to 6 s, not 1 m")
    return problems


def swerve_moves(r: Record) -> Problems:
    # Half a stick forward from 3 s to 6 s, left to 8 s, and turning counterclockwise to 11 s.
    problems = []
    forward = r.at("spires2026_x", 6.0) - r.at("spires2026_x", 3.0)
    if forward < 4.0:
        problems.append(f"the robot went {forward:.2f} m forward from 3 s to 6 s, not 4 m")
    left = r.at("spires2026_y", 8.0) - r.at("spires2026_y", 6.0)
    if left < 2.5:
        problems.append(f"the robot went {left:.2f} m left from 6 s to 8 s, not 2.5 m")
    yaw = r.yaw("spires2026_")
    i, j = (min(int(np.searchsorted(r.t, t)), len(r.t) - 1) for t in (8.0, 11.0))
    if yaw[j] - yaw[i] < 4.0:
        problems.append(f"the robot turned {yaw[j] - yaw[i]:.2f} rad from 8 s to 11 s, not 4 rad")
    return problems


def l130(run: Run) -> Problems:
    # The four modules drive the robot robot-relative, and the odometry keeps up with it.
    problems = swerve_moves(run.record)
    offs = offsets_m(run, "/RealOutputs/Swerve/Pose", "spires2026_")
    if not offs or max(offs) > 0.2:
        problems.append(f"Swerve/Pose strayed {max(offs, default=0):.3f} m from the robot")
    return problems


SWERVE_MODULES = ("fl", "fr", "bl", "br")


def l140(run: Run) -> Problems:
    # The SPARKs' own loops turn each module to the left within 1 s of the stick asking at 6 s;
    # L130's loops on the robot left them 11° to 14° short. The current limits are not checked:
    # the simulated SPARK lets a step's first cycle through, 140 A to 225 A on the driving motor,
    # and then holds the current about the limit rather than under it.
    problems = l130(run)
    for name in SWERVE_MODULES:
        off = angle_off(run.record.at(f"spires2026_{name}_azimuth", 7.0), np.pi / 2)
        if off > np.radians(3):
            problems.append(f"module {name} was {np.degrees(off):.1f}° from left at 7.0 s")
    return problems


# The server's 2026 robot: a NEO Vortex, 3.6 N m and 211 A at stall, 3.615 A free at 6784 rpm on
# 12 V, through 5.5:1 to a 1.5 in wheel, on 45.36 kg; each driving motor's armature, 0.01 kg m²,
# and each wheel's spin, 0.000363 kg m², add 28.56 kg at the wheels. From mujocobiobuzz's
# frcserver.NEO_VORTEX and REV_GEARING and frc.SPIRES_2026, as frcpy.spike.sysid counted them.
VORTEX_OHMS = 12.0 / 211.0
VORTEX_NM_PER_A = 3.6 / 211.0
VORTEX_V_PER_RADPS = (12.0 - VORTEX_OHMS * 3.615) / (6784 * RPM)
SPIRES_REDUCTION = 5.5
SPIRES_WHEEL_M = 0.0381
SPIRES_KG = 45.359237 + 4 * (0.01 + 0.000363) / SPIRES_WHEEL_M**2
MODEL_DRIVE_KV = VORTEX_V_PER_RADPS * SPIRES_REDUCTION / SPIRES_WHEEL_M  # V/(m/s)
MODEL_DRIVE_KA = (  # V/(m/s²)
    SPIRES_KG * VORTEX_OHMS * SPIRES_WHEEL_M / (4 * VORTEX_NM_PER_A * SPIRES_REDUCTION)
)


def l150(run: Run) -> Problems:
    # The auto script's 15 s run SysId's four tests on the drive, and each driving motor's volts
    # and speed give back the server's robot.
    states = {v for _, v in run.log.get("/RealOutputs/Swerve/SysIdState", [])}
    missing = [s for s in SYSID_TESTS if s not in states]
    if missing:
        return [f"Swerve/SysIdState never showed {', '.join(missing)}"]
    problems = []
    for i in range(4):
        _, kv, ka = fit_motor(
            run.log,
            f"/Swerve/Module{i}/drive_velocity_mps",
            f"/Swerve/Module{i}/drive_volts",
            "/RealOutputs/Swerve/SysIdState",
            0.05,
        )
        if abs(kv - MODEL_DRIVE_KV) > 0.03 * MODEL_DRIVE_KV:
            problems.append(f"Module{i}'s kV fitted {kv:.3f} V/(m/s), not {MODEL_DRIVE_KV:.3f}")
        if abs(ka - MODEL_DRIVE_KA) > 0.05 * MODEL_DRIVE_KA:
            problems.append(f"Module{i}'s kA fitted {ka:.3f} V/(m/s²), not {MODEL_DRIVE_KA:.3f}")
    return problems


def l170(run: Run) -> Problems:
    # The swerve robot's estimate stays further off than the Romi's as it stops from 2 m/s.
    return swerve_moves(run.record) + late_problems(run, "Swerve/Pose", "spires2026_", 0.15)


# Where PathPlanner's example Score path ends, m, from its file.
SCORE_END = (2.0729, 2.8343)


def follow_offsets_m(run: Run) -> list[float]:
    """How far the robot's estimate was from PathPlanner's target, each cycle it had one."""
    estimate = dict(poses(run.log, "/RealOutputs/Swerve/Pose"))
    return [
        float(np.hypot(x - estimate[t][0], y - estimate[t][1]))
        for t, (x, y, _) in poses(run.log, "/RealOutputs/Auto/Target")
        if t in estimate
    ]


def l180(run: Run) -> Problems:
    # The example auto, chosen by default: Pickup, then Score, from Pickup's start. The robot
    # follows its own estimate, and the estimate drifts through Score's turn with no tag in view.
    problems = []
    follow = follow_offsets_m(run)
    if len(follow) < 200 or max(follow) > 0.25:
        problems.append(
            f"{len(follow)} targets, the estimate {max(follow, default=0):.3f} m from them at "
            "most, not within 0.25 m"
        )
    end = run.record.at("spires2026_x", 16.5), run.record.at("spires2026_y", 16.5)
    off = float(np.hypot(end[0] - SCORE_END[0], end[1] - SCORE_END[1]))
    if off > 0.35:
        problems.append(f"the robot ended {off:.3f} m from Score's end, not within 0.35 m")
    return problems


SERVER = {"FRCPY_MODE": "server"}
MOTOR = {"FRCPY_MODE": "server", "FRCPY_ROBOT": "motor"}
SWERVE = {"FRCPY_MODE": "server", "FRCPY_ROBOT": "spires2026"}

CHECKS: dict[str, Check] = {
    "l020": Check("romi", "drive", l020),
    "l030": Check("romi", "drive", l030),
    "l040": Check("romi", "auto", l040),
    # The real Romi's lesson, run on the server in the Romi's place.
    "l050": Check("romi", "drive", l030),
    "l060": Check("romi", "drive", l060),
    "l070": Check("romi", "drive", l070, replay=True),
    "l080": Check("romi", "drive", l080),
    "l090": Check("romi", "drive", l090, SERVER),
    "l100": Check("romi", "drive", l100, SERVER, server_args=("--at", "0.3,-0.2,0")),
    "l110": Check("motor", "drive", l110, MOTOR),
    "l115": Check("motor", "drive", l115, MOTOR, replay=True),
    "l117": Check("motor", "auto", l117, MOTOR),
    "l120": Check("spires2026", "drive", l120, SWERVE),
    "l130": Check("spires2026", "drive", l130, SWERVE),
    "l140": Check("spires2026", "drive", l140, SWERVE),
    "l150": Check("spires2026", "auto", l150, SWERVE),
    # The robot starts facing left: forward on the stick is still away from the driver.
    "l160": Check("spires2026", "drive", l130, SWERVE, server_args=("--at", "0,0,1.5708")),
    "l170": Check("spires2026", "drive", l170, SWERVE, server_args=("--at", "0.3,-0.2,0")),
    # The robot starts where PathPlanner's Pickup path does.
    "l180": Check("spires2026", "auto", l180, SWERVE, server_args=("--at", "1.4267,1.8798,0")),
    # L190 sends the code to a Systemcore; on the server, it runs L180's auto as before.
    "l190": Check("spires2026", "auto", l180, SWERVE, server_args=("--at", "1.4267,1.8798,0")),
}
