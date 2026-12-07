"""frcbook.publish on made-up builds."""

from pathlib import Path

import pytest

from frcbook.publish import BOOK, newest, publish


def built(root: Path, text: str) -> Path:
    (root / "tasks").mkdir(parents=True)
    (root / "index.html").write_text(text)
    (root / "tasks" / "l020.html").write_text(text)
    (root / ".buildinfo").write_text("sphinx's")
    (root / ".doctrees").mkdir()
    (root / ".doctrees" / "x.doctree").write_text("sphinx's")
    return root


def test_a_release_beats_a_newer_pre_release_as_the_landing() -> None:
    assert newest(["v0.1.0-rc.1", "v0.1.0", "v0.2.0-rc.1"]) == "v0.1.0"
    assert newest(["v0.1.0-rc.1", "v0.1.0-rc.2"]) == "v0.1.0-rc.2"
    assert newest(["v0.1.0-rc.10", "v0.1.0-rc.9", "v0.2.0-rc.1"]) == "v0.2.0-rc.1"


def test_a_version_is_placed_without_sphinxs_hidden_files(tmp_path: Path) -> None:
    site = tmp_path / "site"
    publish(site, built(tmp_path / "b", "one"), "v0.1.0-rc.1", "a" * 40)
    ver = site / BOOK / "ver" / "v0.1.0-rc.1"
    placed = sorted(p.relative_to(ver).as_posix() for p in ver.rglob("*") if p.is_file())
    assert placed == ["built-from.txt", "index.html", "tasks/l020.html"]
    assert (ver / "built-from.txt").read_text() == "a" * 40 + "\n"


def test_the_landing_and_the_versions_page_follow_each_publish(tmp_path: Path) -> None:
    site = tmp_path / "site"
    publish(site, built(tmp_path / "b1", "one"), "v0.1.0-rc.1", "a" * 40)
    assert (
        "<b>v0.1.0-rc.1</b>, the most recent pre-release"
        in (site / BOOK / "versions.html").read_text()
    )
    assert (site / BOOK / "_redirects").read_text() == (
        f"/{BOOK} /{BOOK}/ver/v0.1.0-rc.1/ 302\n/{BOOK}/ /{BOOK}/ver/v0.1.0-rc.1/ 302\n"
    )
    publish(site, built(tmp_path / "b2", "two"), "v0.1.0", "b" * 40)
    publish(site, built(tmp_path / "b3", "three"), "v0.2.0-rc.1", "c" * 40)
    assert f"/{BOOK}/ver/v0.1.0/ 302" in (site / BOOK / "_redirects").read_text()
    page = (site / BOOK / "versions.html").read_text()
    order = [page.index(f"<b>{v}</b>") for v in ("v0.2.0-rc.1", "v0.1.0", "v0.1.0-rc.1")]
    assert order == sorted(order)
    assert "<b>v0.1.0</b>, the most recent release" in page


def test_a_version_published_again_replaces_its_pages(tmp_path: Path) -> None:
    site = tmp_path / "site"
    publish(site, built(tmp_path / "b1", "one"), "v0.1.0-rc.1", "a" * 40)
    publish(site, built(tmp_path / "b2", "two"), "v0.1.0-rc.1", "b" * 40)
    assert (site / BOOK / "ver" / "v0.1.0-rc.1" / "index.html").read_text() == "two"


def test_a_version_that_is_not_a_tag_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        publish(tmp_path / "site", built(tmp_path / "b", "one"), "dev", "a" * 40)
