#!/usr/bin/env python3
"""The animations of the 16- to 128-point processors, drawn from their models: animations/*.gif and *.mp4.

    python3 scripts/make_animations.py              # every film and the index animations/README.md (about ten minutes)
    python3 scripts/make_animations.py life         # one of them
    python3 scripts/make_animations.py --index      # the index only
    python3 scripts/make_animations.py --check      # the films were made from the present scenes, the index is up to date

Each film is a module of scripts/cinema that draws the picture of any moment from the words, registers and
tables of the models in python/pdct.  Needs skia-python, numpy, pillow, ffmpeg and gifsicle; the check needs none
of them, because ``animations/films.json`` notes the digest of the sources from which each film was made.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "animations"
MAIN = "https://github.com/VKHS/Low-power-pipelined-DCT-processor-IoT"
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "scripts"))

#: name on the command line: file, module of scripts/cinema, settings of the renderer
FILMS = {
    "nested": ("01_one_inside_the_next", "nested", {"gif_fps": 20, "colours": 96}),
    "folding": ("02_four_folds", "folding", {"lossy": 0}),
    "foldmem": ("03_eight_seats", "foldmem", {"lossy": 0}),
    "needles": ("04_thirty_two_angles", "needles", {"colours": 160}),
    "zipper": ("05_two_units_one_pipeline", "zipper", {}),
    "life": ("06_every_register", "life", {"gif_fps": 25, "mp4_fps": 25, "lossy": 0}),        # one picture = one clock
    "blocks": ("07_larger_blocks", "blocks", {"lossy": 0}),
}

CHAPTER = "../docs/implementation.md"
#: the index: file, title, what it shows, the models behind it, chapter that explains it
INDEX = [
    ("01_one_inside_the_next", "One processor inside the next",
     "From 8 to 128 points without a cut. The 8-point processor of the paper is the core; every doubling puts a fold in front of it and a unit for the odd "
     "coefficients beside it. The 8-point core in the middle runs all the time, on the words of its cycle-accurate model.",
     "the sizes of every memory, delay line and rotation unit in `pdct.stream`, and the trace of the 8-point pipeline (`pdct_apps.trace`)",
     f"[implementation, section 11]({CHAPTER}#11-recursion-and-number-format)"),
    ("02_four_folds", "Four folds make 128 points out of eight",
     "A row of 128 pixels is folded in the middle. The difference of the two halves gives 64 coefficients, the sum is folded again: 64 + 32 + 16 + 8 + 8.",
     "the words of `pdct.scalable` for one row of a photograph; every bar is a coefficient of the 128-point processor",
     f"[implementation, section 11]({CHAPTER}#11-recursion-and-number-format)"),
    ("03_eight_seats", "Eight seats for sixteen samples",
     "The fold in hardware: a memory of half a frame with one port. In every clock the old word leaves its seat and the new one sits down.",
     "the memory `FoldMem` of `pdct.stream`, clock by clock, for the 16-point processor",
     f"[implementation, section 12]({CHAPTER}#12-stage-1-one-single-port-memory-of-m2-words)"),
    ("04_thirty_two_angles", "One unit, 32 angles, no multiplier",
     "Eight small rotations of fixed size, left or right, reach every angle of the table. The signs are the program: 256 bits for all 32 angles.",
     "the table of the unit for 64 points, `pdct.trot`",
     f"[implementation, section 14]({CHAPTER}#14-table-rotation-units)"),
    ("05_two_units_one_pipeline", "Two units, one pipeline",
     "A pair arrives in every second clock only, so two rotation units take turns in the same micro-rotations: eight stages instead of sixteen, all of them busy.",
     "the units A and P of the DCT-IV of 16 points, their angles from `pdct.trot`, their schedule from `pdct.stream`",
     f"[implementation, section 15]({CHAPTER}#15-shared-micro-rotation-pipelines)"),
    ("06_every_register", "128 points, every register, every clock",
     "Two frames of 128 samples inside the longest processor, one picture per clock. Yellow marks the branch whose clock enable is on; all other registers hold their word.",
     "the state of every register of `pdct.stream`, which is the state of the Verilog in `rtl/gen/`",
     f"[implementation, section 16]({CHAPTER}#16-leaves-and-clock-enables)"),
    ("07_larger_blocks", "The same 1,536 numbers, larger blocks",
     "One coefficient of 64 is kept in every block size, so every picture is made of the same amount of numbers. The longer transform makes more of them.",
     "the words of the bit-accurate processors of 8 to 128 points, W = 12, on a photograph of 384 × 256 pixels",
     "[results, zonal compression](../docs/results.md#zonal-compression)"),
]
KINDS = (("mp4", "MP4"), ("gif", "GIF"))


def digest(which: str) -> str:
    """Digest of the files that draw a film: its scene, what the scene imports from scripts/cinema, the colours."""
    base, seen, todo = ROOT / "scripts" / "cinema", {}, [FILMS[which][1], "kit"]
    while todo:
        m = todo.pop()
        if m not in seen:
            seen[m] = (base / f"{m}.py").read_text(encoding="utf-8")
            for line in re.findall(r"^from \.(\w*) import (.+)$", seen[m], flags=re.M):
                todo += [line[0]] if line[0] else [n.split(" as ")[0].strip() for n in line[1].split(",")]
    seen["colors"] = (ROOT / "scripts" / "figs" / "colors.py").read_text(encoding="utf-8")
    return hashlib.sha256("\0".join(f"{k}\0{seen[k]}" for k in sorted(seen)).encode()).hexdigest()


def notes() -> dict:
    p = OUT / "films.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def size(p: Path) -> str:
    b = p.stat().st_size
    return f"{b / 1e6:.1f} MB" if b >= 1e6 else f"{b / 1e3:.0f} kB"


def index() -> str:
    """animations/README.md: every film with its files, its source and its chapter."""
    films = notes()
    slug = lambda s: "".join(c for c in s.lower().replace(" ", "-") if c.isalnum() or c in "-_")
    files = lambda n: " · ".join(f"[{k}]({n}.{e}) ({size(OUT / f'{n}.{e}')})" for e, k in KINDS if (OUT / f"{n}.{e}").exists())
    s = ["# Animations", "", "Generated by `scripts/make_animations.py`. Every word and every register in these films comes from the models in "
         f"[`python/pdct`](../python/pdct). The 8-point processor has its own films in the [main repository]({MAIN}/tree/main/animations).", "",
         "| | Animation | Length | Files |", "|---|---|---:|---|"]
    for i, (n, title, *_) in enumerate(INDEX, 1):
        s.append(f"| {i} | [{title}](#{slug(f'{i}. {title}')}) | {films.get(n, {}).get('seconds', '–')} s | {files(n)} |")
    s += ["", "GIF for Markdown and web pages, MP4 (1920 pixels wide) for slides and talks. Free to use when [the paper](../README.md#citation) is cited: "
          "the code is under the [MIT license](../LICENSE), animations and figures are under [CC BY 4.0](LICENSE.md), which asks for the citation.", ""]
    for i, (n, title, what, source, chapter) in enumerate(INDEX, 1):
        s += [f"## {i}. {title}", "", f"![{title}]({n}.gif)", "", what, "", f"* Files: {files(n)}", f"* Drawn from {source}", f"* Explained in {chapter}", ""]
    s += ["## Make them again", "", "```bash", "pip install skia-python          # and ffmpeg, gifsicle", "make animations                  # all films and this index",
          "python3 scripts/make_animations.py life", "python3 scripts/make_animations.py --check", "```", "",
          "The scenes are the modules in [`scripts/cinema`](../scripts/cinema). `films.json` notes the digest of the sources of each film; the check compares it "
          "with the present sources, and CI runs it."]
    return "\n".join(s) + "\n"


def make(which: str) -> None:
    from cinema import kit
    name, module, how = FILMS[which]
    f = kit.render(importlib.import_module(f"cinema.{module}").scene, (), OUT / name, **how)
    d = notes()
    d[name] = {"seconds": round(f.seconds), "source_sha256": digest(which)}
    (OUT / "films.json").write_text(json.dumps(dict(sorted(d.items())), indent=1) + "\n", encoding="utf-8")
    print("animations/" + ", ".join(f"{name}.{e} ({size(OUT / f'{name}.{e}')})" for e, _ in KINDS))


def check(which) -> int:
    films, bad = notes(), 0
    for w in which:
        name = FILMS[w][0]
        same = films.get(name, {}).get("source_sha256") == digest(w) and all((OUT / f"{name}.{e}").exists() for e, _ in KINDS)
        print(f"animations/{name}: " + ("made from the present scene" if same else f"made from another version of the scene; run: python3 scripts/make_animations.py {w}"))
        bad += not same
    same = (OUT / "README.md").exists() and (OUT / "README.md").read_text(encoding="utf-8") == index()
    print("animations/README.md: " + ("up to date" if same else "differs; run: python3 scripts/make_animations.py --index"))
    return 1 if bad or not same else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("which", nargs="*", choices=[*FILMS, []], help=f"{', '.join(FILMS)} (all when left out)")
    ap.add_argument("--index", action="store_true", help="write animations/README.md only")
    ap.add_argument("--check", action="store_true", help="compare with the committed files, write nothing")
    a = ap.parse_args()
    if a.check:
        return check(a.which or FILMS)
    OUT.mkdir(exist_ok=True)
    if not a.index:
        for w in a.which or FILMS:
            make(w)
    (OUT / "README.md").write_text(index(), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
