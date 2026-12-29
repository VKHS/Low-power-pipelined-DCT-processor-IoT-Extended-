"""The folder animations/: complete, in order, made from the present scenes, and ready for a web page."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import make_animations as m  # noqa: E402

NOTES = json.loads((ROOT / "animations" / "films.json").read_text(encoding="utf-8"))


def test_every_film_has_its_files_and_nothing_else_lies_there():
    want = {"README.md", "LICENSE.md", "films.json"} | {f"{n}.{e}" for n, *_ in m.INDEX for e in ("mp4", "gif")}
    assert {p.name for p in (ROOT / "animations").iterdir()} == want
    assert [n for n, *_ in m.INDEX] == [f[0] for f in m.FILMS.values()] and set(NOTES) == {n for n, *_ in m.INDEX}
    assert [n[:3] for n, *_ in m.INDEX] == [f"{i:02d}_" for i in range(1, len(m.INDEX) + 1)]


@pytest.mark.parametrize("which", list(m.FILMS))
def test_films_show_the_present_scenes(which):
    name = m.FILMS[which][0]
    assert NOTES[name]["source_sha256"] == m.digest(which), f"run: python3 scripts/make_animations.py {which}"
    image = pytest.importorskip("PIL.Image")
    with image.open(ROOT / "animations" / f"{name}.gif") as im:
        assert im.size[0] == 1200 and im.info["loop"] == 0                    # wide enough for its text, and it never stops
        first = im.convert("L")
    page = first.crop((0, round(.14 * first.height), first.width, first.height)).histogram()                  # below the title
    assert sum(page[:225]) > .02 * sum(page)                                  # the film begins at a full picture, not at an empty page


def test_the_index_is_up_to_date():
    assert (ROOT / "animations" / "README.md").read_text(encoding="utf-8") == m.index(), "run: python3 scripts/make_animations.py --index"


def test_readme_shows_every_film():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert all(f"](animations/{n}.gif)" in text for n, *_ in m.INDEX)
