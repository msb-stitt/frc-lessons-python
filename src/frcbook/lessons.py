"""Applies the lessons' answers in order, and runs each lesson alone and on mujocobiobuzz's server.

`robot/` is the project a student starts from. `solutions/order` names the lessons in the order a
student meets them, and `solutions/LESSON.patch` is what that lesson changes in the project, as
`git diff` prints it from the project's root. A lesson's answer is the starter with each patch up
to and including its own applied.

- `apply LESSON DIR` writes that answer to DIR.
- `test [LESSON ...]` runs `robotpy test` on each answer, every lesson when none is named.
- `serve [LESSON ...]` runs each answer on mujocobiobuzz's `frcserver`, by its fixed script, and
  checks what the server recorded and what the robot logged; `frcbook.serverchecks` holds what
  each lesson is checked for. `MUJOCOBIOBUZZ` names a checkout of mujocobiobuzz's `frcpy-swerve`.
- `export REPO` writes the patches from a git repository whose tag for each lesson holds its
  answer, and whose tag `starter` holds `robot/`.

The answers run on `robot/.venv`'s Python, which `uv sync --project robot` makes.
"""

import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from frcbook import serverchecks
from frcbook.paths import repo_root

STARTER_FILES = ("robot.py", "tests", "pyproject.toml", ".python-version", ".gitignore")
SERVER_PORT = 3300
SERVER_WAIT_S = 30.0  # s for the server to listen
RUN_LIMIT_S = 120.0  # s a run on the server may take
REPLAY_LIMIT_S = 60.0  # s a replay of a run may take


def robot_dir() -> Path:
    return repo_root() / "robot"


def solutions_dir() -> Path:
    return repo_root() / "solutions"


def order() -> list[str]:
    """The lessons in the order a student meets them."""
    text = (solutions_dir() / "order").read_text(encoding="utf-8")
    return [line.strip() for line in text.splitlines() if line.strip()]


def robot_python() -> Path:
    return robot_dir() / ".venv" / "bin" / "python"


def apply(lesson: str, out: Path) -> None:
    """Writes the starter with each lesson's patch up to `lesson`'s applied to `out`."""
    lessons = order()
    if lesson not in lessons:
        raise SystemExit(f"{lesson} is not in solutions/order")
    out.mkdir(parents=True, exist_ok=True)
    for name in STARTER_FILES:
        src = robot_dir() / name
        if src.is_dir():
            shutil.copytree(src, out / name, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(src, out / name)
    for name in lessons[: lessons.index(lesson) + 1]:
        patch = solutions_dir() / f"{name}.patch"
        if not patch.read_text(encoding="utf-8").strip():
            continue  # a lesson that changes no code, such as running it on the real Romi
        subprocess.run(["git", "apply", "--whitespace=nowarn", str(patch)], cwd=out, check=True)


def run_tests(lesson: str) -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        apply(lesson, work)
        result = subprocess.run(
            [str(robot_python()), "-m", "robotpy", "test", "--", "-q", "-p", "no:cacheprovider"],
            cwd=work,
            capture_output=True,
            text=True,
        )
    tail = result.stdout.strip().splitlines()[-1:] or [result.stderr.strip()]
    print(f"{lesson}: robotpy test {'passed' if result.returncode == 0 else 'FAILED'}: {tail[0]}")  # noqa: T201 the result is the data
    if result.returncode != 0:
        print(result.stdout[-4000:], result.stderr[-4000:], file=sys.stderr)  # noqa: T201 why it failed
    return result.returncode == 0


def wait_for_port(port: int, limit_s: float) -> bool:
    end = time.monotonic() + limit_s
    while time.monotonic() < end:
        with socket.socket() as s:
            if s.connect_ex(("localhost", port)) == 0:
                return True
        time.sleep(0.2)
    return False


def serve(lesson: str, mujocobiobuzz: Path, keep: Path | None = None) -> bool:
    """Runs a lesson's answer on the server by the check's script, and checks the run."""
    check = serverchecks.CHECKS[lesson]
    with tempfile.TemporaryDirectory() as tmp:
        work = keep if keep is not None else Path(tmp)
        apply(lesson, work / "robot")
        record = work / "server.npz"
        server_log = (work / "server.log").open("w")
        server = subprocess.Popen(
            [
                "uv",
                "run",
                "--project",
                str(mujocobiobuzz),
                "python",
                "-m",
                "mujocobiobuzz.frcserver",
                "--robot",
                check.robot,
                "--script",
                check.script,
                "--record",
                str(record),
                *check.server_args,
            ],
            stdout=server_log,
            stderr=subprocess.STDOUT,
        )
        robot = None
        try:
            if not wait_for_port(SERVER_PORT, SERVER_WAIT_S):
                print(f"{lesson}: the server did not listen", file=sys.stderr)  # noqa: T201 why it failed
                return False
            env = os.environ | check.env
            with (work / "robot.log").open("w") as robot_log:
                robot = subprocess.Popen(
                    [str(robot_python()), "-m", "robotpy", "sim", "--ws-client", "--nogui"],
                    cwd=work / "robot",
                    env=env,
                    stdout=robot_log,
                    stderr=subprocess.STDOUT,
                )
                server.wait(timeout=RUN_LIMIT_S)
        finally:
            if robot is not None:
                robot.send_signal(signal.SIGTERM)
                robot.wait(timeout=10)
            if server.poll() is None:
                server.kill()
            server_log.close()
        logs = sorted((work / "robot" / "pyLogs").glob("*.wpilog"))
        log = logs[-1] if logs else None
        replay = None
        if check.replay and log is not None:
            replay = run_replay(work / "robot", log, check.env)
        problems = check.run(record, log, replay)
    for p in problems:
        print(f"{lesson}: {p}", file=sys.stderr)  # noqa: T201 why it failed
    print(f"{lesson}: on the server {'FAILED' if problems else 'passed'}")  # noqa: T201 the result is the data
    return not problems


def run_replay(project: Path, log: Path, env: dict[str, str]) -> Path | None:
    """Runs the robot again on its log, as fast as the log is read, and gives the log the replay
    wrote. RobotPy calls a robot whose loop ends at the log's end an unexpected return, and exits
    1, so the exit code says nothing here. `env` is the run's, such as which robot it was."""
    env = os.environ | env | {"FRCPY_MODE": "replay", "FRCPY_REPLAY": str(log)}
    with (project.parent / "replay.log").open("w") as out:
        try:
            subprocess.run(
                [str(robot_python()), "-m", "robotpy", "sim", "--nogui"],
                cwd=project,
                env=env,
                stdout=out,
                stderr=subprocess.STDOUT,
                timeout=REPLAY_LIMIT_S,
            )
        except subprocess.TimeoutExpired:
            # A replay with no log to read never ends; it is no replay.
            return None
    replayed = log.with_name(log.stem + "_replay.wpilog")
    return replayed if replayed.exists() else None


def export(repo: Path) -> None:
    """Writes each lesson's patch from the tags of a repository of the answers."""
    previous = "starter"
    for lesson in order():
        diff = subprocess.run(
            ["git", "diff", "--binary", previous, lesson],
            cwd=repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        (solutions_dir() / f"{lesson}.patch").write_text(diff, encoding="utf-8")
        previous = lesson


def main() -> None:
    args = sys.argv[1:]
    if not args:
        raise SystemExit(__doc__)
    command, rest = args[0], args[1:]
    if command == "apply" and len(rest) == 2:
        apply(rest[0], Path(rest[1]))
    elif command == "test":
        ok = all([run_tests(lesson) for lesson in rest or order()])
        raise SystemExit(0 if ok else 1)
    elif command == "serve":
        home = os.environ.get("MUJOCOBIOBUZZ")
        if not home:
            raise SystemExit("MUJOCOBIOBUZZ names no checkout of mujocobiobuzz's frcpy-swerve")
        lessons = rest or [n for n in order() if n in serverchecks.CHECKS]
        ok = all([serve(lesson, Path(home)) for lesson in lessons])
        raise SystemExit(0 if ok else 1)
    elif command == "export" and len(rest) == 1:
        export(Path(rest[0]))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
