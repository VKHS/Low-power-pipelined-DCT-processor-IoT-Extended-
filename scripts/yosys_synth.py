#!/usr/bin/env python3
"""LUTs and flip-flops of every processor: synthesis with Yosys for Xilinx 7-series, the FPGA family of the paper,
and a simulation of every netlist.

    python3 scripts/yosys_synth.py                                  # all designs, W = 8, 12, 16 (some 20 minutes on two cores)
    python3 scripts/yosys_synth.py --only pdct32_paper --w 8
    python3 scripts/yosys_synth.py --out artifact/data/yosys_xc7.json     # rewrite the stored result
    python3 scripts/yosys_synth.py --check                          # compare a fresh run with the stored result

Every design is synthesised out of context and flattened: ``synth_xilinx -family xc7 -flatten -nosrl -nobram``.
The counts are the mapped cells LUT1 ... LUT6, FDRE/FDSE, CARRY4 and LUT RAM (in LUTs).  The netlist then runs in
Icarus Verilog with the cell models of Yosys and has to return every word of the models on the expected clock,
pauses of the input included; words come from ``pdct.vectors`` for each length, constant set and word length.

``-nosrl``: Yosys 0.33 loses the clock enable of a delay line when it maps it to SRL16E cells (the netlist simulation
found it), so the delay lines stay in flip-flops.  ``-nobram``: Yosys has no simulation model of a block RAM.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "artifact" / "data" / "yosys_xc7.json"
sys.path.insert(0, str(ROOT / "python"))
BASE = sorted(str(p) for p in (ROOT / "rtl").glob("pdct*.v") if p.name != "pdct8_2d.v")
FLOW = "synth_xilinx -family xc7 -flatten -nosrl -nobram"
DESIGNS = [(8, "paper"), (8, "fine")] + [(m, mode) for m in (16, 32, 64, 128) for mode in ("paper", "fine")]
#: LUTs that a RAM cell occupies
RAM_LUTS = {"RAM32M": 4, "RAM64M": 4, "RAM32X1D": 2, "RAM64X1D": 2, "RAM128X1D": 4, "RAM32X1S": 1, "RAM64X1S": 1, "RAM128X1S": 2, "RAM256X1S": 4}


def synthesise(m: int, mode: str, w: int, tmp: Path, timeout: int) -> tuple[dict, Path]:
    """Cell counts and the netlist, whose top module takes the parameters of the RTL."""
    top = "pdct8_core" if m == 8 else f"pdct{m}_{mode}"
    files, setw = list(BASE), f"-chparam W {w} -chparam MODE {int(mode == 'fine')}"
    if m > 8:                                          # Yosys 0.33 stops at -chparam on these tops: read a copy with W as its default
        text, n = re.subn(r"parameter W    = 12,", f"parameter W    = {w},", (ROOT / "rtl" / "gen" / f"{top}.v").read_text(), count=1)
        assert n == 1, top
        files.append(str(tmp / f"{top}.v"))
        Path(files[-1]).write_text(text)
        setw = ""
    stat, net = tmp / "stat.json", tmp / "net.v"
    script = [f"read_verilog {' '.join(files)}", f"hierarchy -check -top {top} {setw}", f"{FLOW} -top {top}",
              f"tee -q -o {stat} stat -json", f"rename -top {top}", f"write_verilog -noattr {net}"]
    r = subprocess.run(["yosys", "-q", "-p", "\n".join(script)], capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        raise RuntimeError((r.stdout + r.stderr)[-800:])
    d = json.loads(stat.read_text())["design"]["num_cells_by_type"]
    pick = lambda *pre: sum(v for k, v in d.items() if k.startswith(pre))                              # noqa: E731
    unknown = [k for k in d if k.startswith("RAM") and k not in RAM_LUTS]
    assert not unknown and not pick("SRL", "DSP"), (unknown, d)
    text, n = re.subn(rf"module {top}\(", f"module {top} #(parameter W = {w}, parameter MODE = 0, parameter B_IN = 8, parameter F_IN = 0) (", net.read_text(), count=1)
    assert n == 1, top
    net.write_text(text)
    return {"lut": pick("LUT"), "lut_ram": sum(RAM_LUTS[k] * v for k, v in d.items() if k in RAM_LUTS), "ff": pick("FD"),
            "carry4": d.get("CARRY4", 0), "dsp": 0, "bram": 0}, net


def netlist_passes(m: int, mode: str, w: int, net: Path, tmp: Path) -> tuple[bool, str]:
    """The streaming test bench on the netlist, with words of the models made for this design."""
    from run_rtl import simulate
    from pdct import vectors
    man = vectors.build("net", {"kind": f"dct{m}", "mode": mode, "w": w}, vectors._photo(), tmp)
    cells = next(p for d in ("/usr/share", "/usr/local/share", str(Path(shutil.which("yosys")).parents[1] / "share"))
                 for p in Path(d).glob("yosys/xilinx/cells_sim.v"))
    return simulate("net", man, tmp / "build", [str(net), str(cells)], tmp)


def one(task: tuple) -> tuple[dict | None, str]:
    """Synthesis and netlist simulation of one design at one word length."""
    m, mode, w, timeout = task
    name, t0 = f"pdct{m}_{mode}", time.time()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            cells, net = synthesise(m, mode, w, Path(tmp), timeout)
            ok, msg = netlist_passes(m, mode, w, net, Path(tmp))
        except (RuntimeError, subprocess.TimeoutExpired) as exc:
            return None, f"FAIL {name} W={w}: {exc}"
    return {"design": name, "n": m, "mode": mode, "w": w, **cells, "netlist_simulation": ok}, (
        f"{name:13s} W={w:2d}  LUT {cells['lut']:5d} + {cells['lut_ram']:3d} as RAM  FF {cells['ff']:5d}  CARRY4 {cells['carry4']:4d}  "
        f"netlist: {msg}  [{time.time() - t0:.0f} s]")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default=None, help="comma-separated designs, such as pdct8_paper,pdct64_fine")
    ap.add_argument("--w", default="8,12,16")
    ap.add_argument("--out", default=None, help="file for the result (build/yosys_xc7.json; with --check only if given)")
    ap.add_argument("--check", action="store_true", help=f"compare with {STORE.relative_to(ROOT)} (same Yosys release)")
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1, help="designs at the same time (all cores)")
    a = ap.parse_args()
    for tool in ("yosys", "iverilog", "vvp"):
        if shutil.which(tool) is None:
            print(f"{tool} not found")
            return 2
    tool = " ".join(subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.split()[:2])
    only = set(a.only.split(",")) if a.only else None
    tasks = [(m, mode, w, a.timeout) for m, mode in DESIGNS if not only or f"pdct{m}_{mode}" in only for w in map(int, a.w.split(","))]
    rows, failed = [], []
    with ProcessPoolExecutor(max(1, a.jobs)) as pool:
        for (m, mode, w, _), (row, line) in zip(tasks, pool.map(one, tasks)):
            print(line, flush=True)
            if row:
                rows.append(row)
            if not row or not row["netlist_simulation"]:
                failed.append(f"pdct{m}_{mode} W={w}")
    res = {"tool": tool, "flow": FLOW + ", out of context", "rows": rows}
    if a.check:
        old = json.loads(STORE.read_text())
        if old["tool"] != tool:
            print(f"stored result: {old['tool']}, this machine: {tool}; the counts are not compared")
        else:
            key = lambda r: (r["design"], r["w"])                                                       # noqa: E731
            stored = {key(r): r for r in old["rows"]}
            failed += [f"{key(r)} differs from {STORE.name}" for r in rows if stored.get(key(r)) != r]
    if a.out or not a.check:
        out = Path(a.out or ROOT / "build" / "yosys_xc7.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, indent=1) + "\n")
        print("wrote", out)
    print("ALL PASS" if not failed else "FAILED: " + "; ".join(failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
