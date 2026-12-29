#!/usr/bin/env python3
"""Replay the golden vectors through the RTL with the repository's cycle-based Verilog simulator
(scripts/vsim.py), clock by clock, as the Icarus Verilog test benches in sim/ do: every output
word, its index and the clock of the first output are compared with vectors/.

    python3 scripts/run_rtl_vsim.py                      # every set
    python3 scripts/run_rtl_vsim.py p32_paper_w8 d2_paper_w12

The simulator implements the synthesizable Verilog-2001 subset the RTL uses with the IEEE 1364
width and sign rules (two-state, one clock); it is the local check of claim E9 where no Verilog
simulator is installed.  Exit status 0 when every selected set passes.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import vsim  # noqa: E402


def design(entry: dict):
    """Top module, parameters and source files of a vector set."""
    rtl = sorted(str(p) for p in (ROOT / "rtl").glob("*.v"))
    if entry["kind"] == "dct8":
        return "pdct8_core", {"W": entry["w"], "MODE": entry["mode_id"], "B_IN": 8, "F_IN": 0}, rtl
    if entry["kind"] == "dct2d8":
        return "pdct8_2d", {"W": entry["w"], "MODE": entry["mode_id"]}, rtl
    return entry["top"], {"W": entry["w"], "B_IN": 8, "F_IN": 0}, rtl + [str(ROOT / "rtl" / "gen" / f"{entry['top']}.v")]


def run(name: str, entry: dict) -> dict:
    top, params, files = design(entry)
    sim = vsim.load(files, [str(ROOT / "rtl")], top, params)
    stim = [int(s, 16) for s in (ROOT / "vectors" / f"{name}_stim.hex").read_text().split()]
    exp = [int(s, 16) for s in (ROOT / "vectors" / f"{name}_expect.hex").read_text().split()]
    m = entry["n"] if entry["kind"] != "dct2d8" else 8
    sim.set("rst", 1)
    sim.set("in_valid", 0)
    sim.set("in_data", 0)
    sim.settle()
    sim.clock()
    sim.clock()
    sim.set("rst", 0)
    n = errors = 0
    first = None
    for c, word in enumerate(stim):
        sim.set("in_valid", word >> 8)
        sim.set("in_data", word & 0xFF)
        sim.settle()
        if sim.get("out_valid", False):
            if first is None:
                first = c
            if n < len(exp):
                if sim.get("out_data", False) != exp[n]:
                    errors += 1
                if entry["kind"] != "dct2d8" and sim.get("out_index", False) != n % m:
                    errors += 1
            n += 1
        sim.clock()
    ok = errors == 0 and n >= len(exp) and first == entry["first_out_clock"]
    return {"set": name, "top": top, "outputs": n, "expected": len(exp), "errors": errors, "first_out_clock": first,
            "expected_first": entry["first_out_clock"], "pass": ok}


def main(argv) -> int:
    manifest = json.loads((ROOT / "vectors" / "manifest.json").read_text())
    sets = manifest["sets"] if "sets" in manifest else manifest
    names = argv or list(sets)
    results = []
    for name in names:
        t0 = time.time()
        r = run(name, sets[name])
        results.append(r)
        print(f"{name:16s} {r['top']:14s} outputs {r['outputs']:6d}/{r['expected']:<6d} errors {r['errors']:3d} "
              f"first output clock {r['first_out_clock']} (expected {r['expected_first']})  "
              f"{'PASS' if r['pass'] else 'FAIL'}  [{time.time() - t0:.0f} s]", flush=True)
    ok = all(r["pass"] for r in results)
    print(f"{sum(r['pass'] for r in results)}/{len(results)} sets pass" + ("" if ok else "  FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
