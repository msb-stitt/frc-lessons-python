"""Fails on a page not named and titled for its type and number, or listed out of number order.

A page's id is a letter, L, H, R, E or B, and three digits; its file under book/source/tasks/ is
the id in lower case. The order is read from the files and the front page, not kept by hand.
"""

import re
import sys
from pathlib import Path

from frcbook.paths import book_root, relative, tracked

ID = re.compile(r"^(?P<letter>[lhreb])(?P<number>\d{3})$")
WORDS = {"l": "lesson: ", "h": "how-to: ", "r": "reference: ", "e": "what's happening: "}
FRONT_PAGE = "source/index.md"


def title(text: str) -> str:
    """A Markdown page's title, its first `# ` line."""
    return next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), "")


def title_problem(page_id: str, text: str) -> str:
    """What is wrong with a title for this id, or an empty string."""
    letter, number = page_id[0], page_id[1:]
    expected = f"{number} " if letter == "b" else f"{number} {WORDS[letter]}"
    if not text.startswith(expected) or len(text) == len(expected):
        return f"the title starts `{expected}` and has words after it"
    return ""


def file_problems(paths: list[Path]) -> list[str]:
    problems = []
    for path in paths:
        if not ID.match(path.stem):
            problems.append(f"{relative(path)}: not named for an id, such as l020 or h017")
            continue
        found = title(path.read_text(encoding="utf-8"))
        problem = title_problem(path.stem, found)
        if problem:
            problems.append(f"{relative(path)}: `{found}`: {problem}")
    return problems


def contents(text: str) -> list[str]:
    """The entries of the toctrees on a front page, in order."""
    entries, inside = [], False
    for line in text.splitlines():
        if line.startswith("```{toctree}"):
            inside = True
        elif inside and line.startswith("```"):
            inside = False
        elif inside and line.strip() and not line.startswith(":"):
            entries.append(line.strip())
    return entries


def order_problems(text: str) -> list[str]:
    """Each entry that is not a page id, or that comes out of number order."""
    problems, last = [], -1
    for entry in contents(text):
        match = ID.match(entry.split("/")[-1])
        if not match:
            problems.append(f"{FRONT_PAGE}: `{entry}` is not a page id")
            continue
        number = int(match["number"])
        if number <= last:
            problems.append(f"{FRONT_PAGE}: `{entry}` comes after a page numbered {last:03d}")
        last = number
    return problems


def main() -> int:
    problems = file_problems(tracked("book/source/tasks/*.md"))
    problems += order_problems((book_root() / FRONT_PAGE).read_text(encoding="utf-8"))
    for problem in problems:
        print(problem)  # noqa: T201 - the check's report is its output
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
