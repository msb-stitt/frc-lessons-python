"""Puts one version of the book into a checkout of coding-stitt-cc's branch site.

    uv run python -m frcbook.publish --site SITE --built book/build/html --version V --commit SHA

V is a tag, vX.Y.Z or vX.Y.Z-rc.N; SHA is the commit it was built from. In SITE it writes:

- frc-lessons-python/ver/V/, the built book without Sphinx's hidden files, in place of what was
  there, and `built-from.txt` there naming SHA;
- frc-lessons-python/versions.html, each version in ver/, newest first;
- frc-lessons-python/_redirects: /frc-lessons-python/ 302 to the newest release, or the newest
  pre-release while there is none. coding-stitt-cc's combine.py puts it at the site's root.
"""

import argparse
import re
import shutil
import sys
from pathlib import Path

BOOK = "frc-lessons-python"
TITLE = "Corbels FRC Programming Lessons in Python"
REPO = "https://github.com/msb-stitt/frc-lessons-python"
TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)(?:-(.+))?")
BUILT_FROM = "built-from.txt"


def key(version: str) -> tuple[int, int, int, bool, str]:
    """Sorts tags oldest first: v0.1.3-rc.1 before v0.1.3, both after v0.1.2."""
    tag = TAG.fullmatch(version)
    if tag is None:
        raise ValueError(f"{version} is not a tag vX.Y.Z or vX.Y.Z-rc.N")
    major, minor, patch = (int(n) for n in tag.groups()[:3])
    return major, minor, patch, tag[4] is None, tag[4] or ""


def newest(versions: list[str]) -> str:
    """The newest release, or the newest pre-release while there is none."""
    tags = sorted(versions, key=key)
    releases = [v for v in tags if "-" not in v]
    return (releases or tags)[-1]


def redirects(landing: str) -> str:
    to = f"/{BOOK}/ver/{landing}/"
    return f"/{BOOK} {to} 302\n/{BOOK}/ {to} 302\n"


def versions_page(versions: list[str], landing: str) -> str:
    items = []
    for v in sorted(versions, key=key, reverse=True):
        kind = "pre-release" if "-" in v else "release"
        name = f"<b>{v}</b>" + (f", the most recent {kind}" if v == landing else "")
        items.append(
            f'  <li>{name}: <a href="ver/{v}/">the book</a>; its '
            f'<a href="{REPO}/releases/tag/{v}">GitHub Release</a> and '
            f'<a href="{REPO}/tree/{v}">code</a>.</li>'
        )
    return f"""<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{TITLE}: versions</title>
<style>body{{font:16px system-ui;margin:3rem auto;max-width:42rem;padding:0 1rem}}
li{{margin:.5rem 0}}</style>
<h1>{TITLE}</h1>
<p>The versions here, newest first.</p>
<ul>
{chr(10).join(items)}
</ul>
"""


def publish(site: Path, built: Path, version: str, commit: str) -> str:
    """Writes the version and what lies around it, as the module says; gives the landing."""
    key(version)
    dest = site / BOOK / "ver" / version
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(built, dest, ignore=shutil.ignore_patterns(".*"))
    (dest / BUILT_FROM).write_text(f"{commit}\n", encoding="utf-8")
    versions = [p.name for p in (site / BOOK / "ver").iterdir() if p.is_dir()]
    landing = newest(versions)
    (site / BOOK / "versions.html").write_text(versions_page(versions, landing), encoding="utf-8")
    (site / BOOK / "_redirects").write_text(redirects(landing), encoding="utf-8")
    return landing


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--site", type=Path, required=True)
    ap.add_argument("--built", type=Path, required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--commit", required=True)
    args = ap.parse_args()
    try:
        landing = publish(args.site.resolve(), args.built.resolve(), args.version, args.commit)
    except ValueError as e:
        print(f"FAILED: {e}", file=sys.stderr)  # noqa: T201 why it failed
        return 1
    print(f"{args.version} placed; landing {landing}")  # noqa: T201 the result is the data
    return 0


if __name__ == "__main__":
    sys.exit(main())
