"""Fails on Markdown prose wider than 100 columns.

Tables, fenced code and a line holding one unbreakable token are exempt, because breaking those
changes what they say.
"""

import sys
from pathlib import Path

from frcbook.paths import relative, tracked

LIMIT = 100


def violations(text: str) -> list[tuple[int, int]]:
    """Each (line number, width) of a line over the limit."""
    found = []
    in_fence = False
    for n, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or line.startswith("|") or len(line.split()) == 1:
            continue
        if len(line) > LIMIT:
            found.append((n, len(line)))
    return found


def check(paths: list[Path]) -> list[str]:
    return [
        f"{relative(path)}:{n}: {width} columns"
        for path in paths
        for n, width in violations(path.read_text(encoding="utf-8"))
    ]


def main() -> int:
    problems = check(tracked("*.md"))
    for problem in problems:
        print(problem)  # noqa: T201 - the check's report is its output
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
