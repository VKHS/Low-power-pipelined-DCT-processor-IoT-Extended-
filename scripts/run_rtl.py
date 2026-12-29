#!/usr/bin/env python3
"""RTL simulation with Icarus Verilog against every streaming vector set in vectors/manifest.json.

    python3 scripts/run_rtl.py                       # all sets
    python3 scripts/run_rtl.py --only p8_paper_w12,d2_paper_w12
    python3 scripts/run_rtl.py --sweep               # every length, constant set and W = 8 ... 16, with fresh words

Each set is compiled with its parameters; the self-checking test benches in sim/ compare
every output word bit for bit and the clock of the first output.  The script exits non-zero
unless every run prints PASS.
"""
from __future__ import annotations

import argparse
import glob
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOP = {"dct8": "tb_pdct8_core", "dct2d8": "tb_pdct8_2d"}
TOP.update({f"dct{m}": "tb_pdct_stream" for m in (16, 32, 64, 128)})


def simulate(name: str, e: dict, build: Path, sources: list | None = None, vec: Path = ROOT / "vectors") -> tuple[bool, str]:
    """One vector set (manifest entry ``e``, files in ``vec``) through its test bench; ``sources``: a netlist
    with its cell models instead of the RTL."""
    build.mkdir(parents=True, exist_ok=True)
    top = TOP[e["kind"]]
    params = {"W": e["w"], "N_STIM": e["clocks"], "N_EXP": e["outputs"], "FIRST_OUT": e["first_out_clock"]}
    exe = build / f"{name}.vvp"
    cmd = ["iverilog", "-g2012" if sources else "-g2005", "-I", str(ROOT / "rtl"), "-s", top, "-o", str(exe)]
    src = list(sources or sorted(glob.glob(str(ROOT / "rtl" / "*.v"))))
    if top == "tb_pdct_stream":
        params.update({"M": e["n"], "KB": e["n"].bit_length() - 1})
        cmd += [f"-DDUT={e['top']}"]
        src += [] if sources else [str(ROOT / "rtl" / "gen" / f"{e['top']}.v")]
    else:
        params["MODE"] = e["mode_id"]
    for k, v in params.items():
        cmd += ["-P", f"{top}.{k}={v}"]
    r = subprocess.run(cmd + src + [str(ROOT / "sim" / f"{top}.v")], capture_output=True, text=True)
    if r.returncode:
        return False, "COMPILE FAIL " + r.stderr[-3000:]
    r = subprocess.run(["vvp", "-n", str(exe), f"+stim={vec / (name + '_stim.hex')}", f"+expect={vec / (name + '_expect.hex')}"],
                       capture_output=True, text=True)
    lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("PASS", "FAIL"))]
    return bool(lines) and lines[-1].startswith("PASS"), lines[-1] if lines else r.stdout[-800:]


def sweep(build: Path) -> list:
    """Every processor at every word length, also those without a committed vector set."""
    sys.path.insert(0, str(ROOT / "python"))
    from pdct import vectors
    failed, photo = [], vectors._photo()
    build.mkdir(parents=True, exist_ok=True)
    for kind in TOP:
        for mode in ("paper", "fine"):
            for w in range(8, 17):
                name = f"{kind}_{mode}_w{w}"
                ok, msg = simulate(name, vectors.build(name, {"kind": kind, "mode": mode, "w": w}, photo, build), build, vec=build)
                print(f"{name:20s}: {msg}", flush=True)
                failed += [] if ok else [name]
    return failed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None, help="comma-separated vector set names")
    ap.add_argument("--sweep", action="store_true", help="every length, constant set and word length, with words made on the spot")
    ap.add_argument("--build", default=str(ROOT / "build" / "rtl"))
    a = ap.parse_args()
    for tool in ("iverilog", "vvp"):
        if shutil.which(tool) is None:
            print(f"{tool} not found (install Icarus Verilog)")
            return 2
    man = json.loads((ROOT / "vectors" / "manifest.json").read_text())
    build = Path(a.build)
    if a.sweep:
        failed = sweep(build / "sweep")
    else:
        failed = []
        for name in a.only.split(",") if a.only else [n for n, e in man.items() if e["kind"] in TOP]:
            ok, msg = simulate(name, man[name], build)
            print(f"{name:15s}: {msg}")
            failed += [] if ok else [name]
    print("ALL PASS" if not failed else f"FAILED: {', '.join(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
