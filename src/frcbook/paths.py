"""Where the repository's files are, for the checks.

Everything resolves from the repository's root, so a check never depends on the directory it
was started from.
"""

import subprocess
from pathlib import Path


def repo_root() -> Path:
    """The repository's root, whatever directory a check was started from."""
    return Path(__file__).resolve().parents[2]


def book_root() -> Path:
    """The book's folder."""
    return repo_root() / "book"


def tracked(*globs: str) -> list[Path]:
    """Tracked files matching the globs, relative to the repository's root, as absolute paths.

    Tracked, not on disk: an untracked draft is nobody's gate yet, and a build folder of HTML is
    not prose to check.
    """
    root = repo_root()
    out = subprocess.run(
        ["git", "ls-files", "--", *globs],
        capture_output=True,
        text=True,
        check=True,
        cwd=root,
    ).stdout
    return [root / line for line in out.splitlines()]


def relative(path: Path) -> str:
    """A path as the checks print it: from the repository's root, with forward slashes."""
    return path.resolve().relative_to(repo_root()).as_posix()
