"""The Markdown files: every local link and heading exists, and the numbers they quote are the stored ones."""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCS = sorted(str(p.relative_to(ROOT)) for p in [*ROOT.glob("*.md"), *(q for d in ("animations", "artifact", "docs", "hls", "matlab", "models", "rtl", "vectors")
                                                                       for q in (ROOT / d).glob("*.md"))])
AREA = json.loads((ROOT / "artifact" / "data" / "yosys_xc7.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("doc", DOCS)
def test_local_links_exist(doc):
    base, text = (ROOT / doc).parent, (ROOT / doc).read_text(encoding="utf-8")
    for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text) + re.findall(r'(?:src|href)="([^"#]+)"', text):
        if "://" not in target:
            assert (base / target).exists(), f"{doc}: {target}"


def anchors(path: Path) -> set:
    """The anchors that GitHub gives to the headings of a Markdown file."""
    text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
    heads = [re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", h).replace("`", "").replace("*", "") for h in re.findall(r"^#+ (.+)$", text, flags=re.M)]
    return {re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-") for h in heads}


@pytest.mark.parametrize("doc", DOCS)
def test_links_to_headings_exist(doc):
    base = (ROOT / doc).parent
    for target, anchor in re.findall(r"\]\(([^)#\s]*)#([^)]+)\)", (ROOT / doc).read_text(encoding="utf-8")):
        file = ROOT / doc if not target else base / target
        if "://" not in target and file.suffix == ".md":
            assert anchor in anchors(file), f"{doc}: {target}#{anchor}"


def test_every_netlist_was_simulated():
    rows = {(r["design"], r["w"]): r for r in AREA["rows"]}
    assert len(rows) == len(AREA["rows"]) == 30 and all(r["netlist_simulation"] for r in rows.values())
    assert {n for r in AREA["rows"] for n in [r["n"]]} == {8, 16, 32, 64, 128}
    assert all(r["dsp"] == 0 and r["bram"] == 0 for r in rows.values())


def test_cell_counts_in_the_readme():
    """The table of cell counts quotes artifact/data/yosys_xc7.json."""
    lines = [ln for ln in (ROOT / "README.md").read_text(encoding="utf-8").splitlines() if ln.startswith("|") and "Yosys" in ln]
    rows = {(r["n"], r["mode"], r["w"]): r for r in AREA["rows"]}
    want = [rows[n, "paper", 8] for n in (16, 32, 64, 128)]
    assert any(all(f"{q['lut'] + q['lut_ram']:,}" in ln for q in want) for ln in lines)
    assert any(all(f"{q['ff']:,}" in ln for q in want) for ln in lines)
