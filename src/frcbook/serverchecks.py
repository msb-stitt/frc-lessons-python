"""What each lesson's answer is checked for on mujocobiobuzz's server.

A check names the server's robot and script, the robot's environment, and a function of the
server's record and the robot's PyKit log that returns what is wrong, or nothing.

The server's `drive` script, in teleop: 1 s disabled, 2 s enabled at rest, 3 s with the left stick
half forward, 2 s with it half left, 3 s with the right stick half left, 2 s at rest, 1 s disabled.
Its `auto` script is 15 s of autonomous.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from wpilog import DataLogReader

Problems = list[str]


@dataclass(frozen=True)
class Record:
    """The server's record: each step's time, s, and each field's value."""

    t: np.ndarray
    fields: dict[str, np.ndarray]

    def at(self, name: str, t: float) -> float:
        return float(self.fields[name][int(np.searchsorted(self.t, t))])

    def yaw(self, prefix: str) -> np.ndarray:
        """The chassis's heading, rad, unwrapped."""
        qw, qz = self.fields[f"{prefix}qw"], self.fields[f"{prefix}qz"]
        return np.unwrap(2 * np.arctan2(qz, qw))


def read_record(path: Path) -> Record:
    z = np.load(path)
    names = [str(n) for n in z["fields"]]
    rows = z["rows"]
    return Record(rows[:, 0], {n: rows[:, i] for i, n in enumerate(names)})


def read_log(path: Path) -> dict[str, list[tuple[float, object]]]:
    """Each entry of a WPILOG: its records' times, s, and values, by the entry's name. A value
    of a type the checks do not read is None."""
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
            out[name].append((rec.get_timestamp() / 1e6, value))
    return out


def values(log: dict[str, list[tuple[float, object]]], name: str) -> list[float]:
    return [float(v) for _, v in log.get(name, []) if isinstance(v, int | float)]


@dataclass(frozen=True)
class Check:
    robot: str
    script: str
    test: Callable[[Record, dict[str, list[tuple[float, object]]]], Problems]
    env: dict[str, str] = field(default_factory=dict)

    def run(self, record: Path, log: Path | None) -> Problems:
        if not record.exists():
            return ["the server wrote no record"]
        if log is None:
            return ["the robot wrote no log"]
        return self.test(read_record(record), read_log(log))


def l020(r: Record, log: dict[str, list[tuple[float, object]]]) -> Problems:
    # The server pushes each stick half way; 2027's XboxController takes a 0.1 dead zone off.
    problems = []
    for name in ("LeftX", "LeftY", "RightX"):
        got = values(log, f"/RealOutputs/Sticks/{name}")
        if not got or min(got) > -0.4:
            problems.append(f"Sticks/{name} never read the stick pushed half way: {got[:5]}")
    if "/RealOutputs/Sticks/RightY" not in log:
        problems.append("Sticks/RightY was not logged")
    return problems


def l030(r: Record, log: dict[str, list[tuple[float, object]]]) -> Problems:
    # Forward from 3 s to 6 s, then the right stick left from 8 s to 11 s.
    problems = []
    forward = r.at("romi_x", 6.0) - r.at("romi_x", 3.0)
    if forward < 0.3:
        problems.append(f"the Romi went {forward:.3f} m forward on the left stick, not 0.3 m")
    yaw = r.yaw("romi_")
    turned = float(yaw[np.searchsorted(r.t, 11.0)] - yaw[np.searchsorted(r.t, 8.0)])
    if turned < 1.0:
        problems.append(f"the Romi turned {turned:.3f} rad left on the right stick, not 1 rad")
    return problems


def l040(r: Record, log: dict[str, list[tuple[float, object]]]) -> Problems:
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


CHECKS: dict[str, Check] = {
    "l020": Check("romi", "drive", l020),
    "l030": Check("romi", "drive", l030),
    "l040": Check("romi", "auto", l040),
    # The real Romi's lesson, run on the server in the Romi's place.
    "l050": Check("romi", "drive", l030),
}
