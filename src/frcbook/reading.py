"""Fails on a student page whose prose reads above grade 8.

Scored paragraph by paragraph, since a whole page's score hides the paragraph that is wrong. A
paragraph under 20 words is skipped: the formulas are unreliable on one clause.
"""

import re
import sys
from collections.abc import Iterator
from pathlib import Path

import textstat

from frcbook.paths import relative, tracked

THRESHOLD = 8.0
MIN_WORDS = 20

# Code, emphasis and link targets.
MARKUP = re.compile(r"(``?[^`]*``?|\*\*?|__?|\[|\]\([^)]*\))")
DIRECTIVE = re.compile(r"^\s*(:{3,}|`{3,}|:[a-z_]+:|\{[a-z]+\}|#|\||-{3,})")


def paragraphs(text: str) -> Iterator[tuple[int, str]]:
    """Each (first line number, text) of a prose paragraph."""
    buf: list[str] = []
    start = 1
    in_fence = False
    for n, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith(("```", ":::")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if not line.strip():
            if buf:
                yield start, " ".join(buf)
                buf = []
            continue
        if DIRECTIVE.match(line):
            continue
        if not buf:
            start = n
        buf.append(line.strip())
    if buf:
        yield start, " ".join(buf)


def grade(paragraph: str) -> float | None:
    """The paragraph's grade, or None when it is too short to score."""
    plain = MARKUP.sub(" ", paragraph).strip()
    if len(plain.split()) < MIN_WORDS:
        return None
    return float(textstat.text_standard(plain, float_output=True))


def check(paths: list[Path]) -> list[str]:
    problems = []
    for path in paths:
        for n, paragraph in paragraphs(path.read_text(encoding="utf-8")):
            g = grade(paragraph)
            if g is not None and g > THRESHOLD:
                problems.append(f"{relative(path)}:{n}: grade {g:.1f}: {paragraph[:80]}")
    return problems


def main() -> int:
    problems = check(tracked("book/source/*.md", "book/source/**/*.md"))
    for problem in problems:
        print(problem)  # noqa: T201 - the check's report is its output
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
