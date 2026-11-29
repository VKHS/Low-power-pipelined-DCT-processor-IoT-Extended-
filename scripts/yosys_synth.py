#!/usr/bin/env python3
"""Synthesis of every processor with Yosys for Xilinx 7-series (synth_xilinx -family xc7).

    python3 scripts/yosys_synth.py                         # all designs, W = 8, 12, 16
    python3 scripts/yosys_synth.py --only pdct32_paper --w 8

For each design and word length it records the mapped cells (LUT1..LUT6, flip-flops, CARRY4,
SRL16E/SRLC32E shift registers, distributed and block RAM, MUXF7/F8) and the longest
combinational path between registers in cells (``ltp -noff``), and writes them to a JSON file.
CI runs it (job ``synth``) and prints the JSON.  Its counts are a second, synthesised view of
the designs next to the primitive-by-primitive inventory (python/pdct/inventory.py) that the
FPGA projection (python/pdct/projection.py) uses; Yosys maps for the device family, not for the
XC7A25T with Vivado, so neither replaces a Vivado run (scripts/vivado_synth.tcl).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = sorted(str(p) for p in (ROOT / "rtl").glob("pdct*.v") if p.name != "pdct8_2d.v")
DESIGNS = [("pdct8_core", 0, None), ("pdct8_core", 1, None)]
for m in (16, 32, 64, 128):
    for mode in ("paper", "fine"):
        DESIGNS.append((f"pdct{m}_{mode}", None, str(ROOT / "rtl" / "gen" / f"pdct{m}_{mode}.v")))

LUTS = ("LUT1", "LUT2", "LUT3", "LUT4", "LUT5", "LUT6")
FFS = ("FDRE", "FDSE", "FDCE", "FDPE")
SRLS = ("SRL16E", "SRLC32E", "SRLC16E")
LUTRAM = ("RAM32X1S", "RAM32X1D", "RAM64X1S", "RAM64X1D", "RAM128X1S", "RAM128X1D", "RAM256X1S",
          "RAM32M", "RAM64M", "RAM32M16", "RAM64M8")
BRAM = ("RAMB18E1", "RAMB36E1")


def run(top: str, mode, extra, w: int, timeout: int) -> dict:
    files = BASE + ([extra] if extra else [])
    params = f"-chparam W {w}" + (f" -chparam MODE {mode}" if mode is not None else "")
    with tempfile.TemporaryDirectory() as tmp:
        js = Path(tmp) / "stat.json"
        script = "\n".join([
            "read_verilog " + " ".join(files),
            f"hierarchy -check -top {top} {params}",
            f"synth_xilinx -family xc7 -top {top} -flatten",
            f"tee -q -o {js} stat -json",
            "ltp -noff",
        ])
        t0 = time.time()
        r = subprocess.run(["yosys", "-q", "-p", script], capture_output=True, text=True, timeout=timeout)
        if r.returncode:
            raise RuntimeError(r.stderr[-2000:] + r.stdout[-2000:])
        stat = json.loads(js.read_text())
    mods = stat.get("modules", {})
    cells = {}
    for mod in mods.values():
        for k, v in mod.get("num_cells_by_type", {}).items():
            cells[k] = cells.get(k, 0) + v
    m = re.findall(r"Longest topological path in \S+ \(length=(\d+)\)", r.stdout + r.stderr)
    out = {"top": top, "w": w, "mode_param": mode, "cells": dict(sorted(cells.items())),
           "lut": sum(cells.get(k, 0) for k in LUTS), "ff": sum(cells.get(k, 0) for k in FFS),
           "carry4": cells.get("CARRY4", 0), "srl": sum(cells.get(k, 0) for k in SRLS),
           "lutram_cells": sum(cells.get(k, 0) for k in LUTRAM), "bram18": cells.get("RAMB18E1", 0)
           + 2 * cells.get("RAMB36E1", 0), "muxf": cells.get("MUXF7", 0) + cells.get("MUXF8", 0),
           "ltp": int(m[-1]) if m else None, "seconds": round(time.time() - t0, 1)}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--w", default="8,12,16")
    ap.add_argument("--out", default=str(ROOT / "build" / "yosys_xc7.json"))
    ap.add_argument("--timeout", type=int, default=3600)
    a = ap.parse_args()
    if shutil.which("yosys") is None:
        print("yosys not found")
        return 2
    ver = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
    ws = [int(v) for v in a.w.split(",")]
    only = set(a.only.split(",")) if a.only else None
    res = {"tool": ver, "flow": "synth_xilinx -family xc7 -flatten", "designs": []}
    for top, mode, extra in DESIGNS:
        name = top if mode is None else f"{top}_m{mode}"
        if only and name not in only and top not in only:
            continue
        for w in ws:
            try:
                r = run(top, mode, extra, w, a.timeout)
            except Exception as exc:                      # noqa: BLE001 - report and go on
                print(f"FAIL {name} W={w}: {exc}")
                res["designs"].append({"top": top, "w": w, "mode_param": mode, "error": str(exc)[:400]})
                continue
            res["designs"].append(r)
            print(f"{name:16s} W={w:2d}  LUT {r['lut']:5d}  FF {r['ff']:5d}  CARRY4 {r['carry4']:4d}  "
                  f"SRL {r['srl']:4d}  LUTRAM {r['lutram_cells']:3d}  BRAM18 {r['bram18']}  ltp {r['ltp']}  "
                  f"[{r['seconds']}s]", flush=True)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1) + "\n")
    print("wrote", a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
