"""Writes each lesson's code for the pages to include, from `solutions/`.

For each lesson, `book/source/answers/LESSON/` holds each file the lesson adds, whole, and for
each file it changes, `FILE.diff`: that file's part of the lesson's patch, its hunks headed by the
line they start at in the changed file. A page includes them with `literalinclude`, so the book
always shows what `frcbook.lessons` checks. The folder is made by the build and not tracked.
"""

import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from frcbook import lessons
from frcbook.paths import book_root

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(?P<line>\d+)(?:,\d+)? @@ ?(?P<where>.*)$")


@dataclass(frozen=True)
class Change:
    """A file a lesson changes: its path in the project, whether the lesson adds it, and its
    hunks."""

    path: str
    added: bool
    hunks: str


def split(patch: str) -> list[Change]:
    """Each file's part of a patch as `git diff` prints it."""
    changes = []
    for block in re.split(r"^diff --git ", patch, flags=re.M)[1:]:
        lines = block.splitlines()
        # The header is "a/PATH b/PATH", its two paths the same length.
        path = lines[0][2 : (len(lines[0]) - 3) // 2 + 1]
        added = any(line.startswith("new file mode") for line in lines)
        first = next((i for i, line in enumerate(lines) if line.startswith("@@")), len(lines))
        out = []
        for line in lines[first:]:
            m = HUNK.match(line)
            if m is None:
                out.append(line)
            else:
                where = m["where"].rstrip(":")
                out.append(f"@@ line {m['line']}" + (f": {where}" if where else ""))
        changes.append(Change(path, added, "".join(f"{line}\n" for line in out)))
    return changes


def write(out: Path) -> None:
    """Writes each lesson's added files and changes under `out`."""
    if out.exists():
        shutil.rmtree(out)
    with tempfile.TemporaryDirectory() as tmp:
        for lesson in lessons.order():
            patch = (lessons.solutions_dir() / f"{lesson}.patch").read_text(encoding="utf-8")
            project = Path(tmp) / lesson
            lessons.apply(lesson, project)
            for change in split(patch):
                if change.added:
                    target = out / lesson / change.path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(project / change.path, target)
                else:
                    target = out / lesson / f"{change.path}.diff"
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(change.hunks, encoding="utf-8")


def main() -> None:
    write(book_root() / "source" / "answers")


if __name__ == "__main__":
    main()
