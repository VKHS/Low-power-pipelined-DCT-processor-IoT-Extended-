"""Command line of the models.

    python -m pdct info       constants of both sets, the Fig. 6 note, the table units of the
                              DCT-IV units, rotation counts, timing and 1-D accuracy against W
    python -m pdct project    projected FPGA figures of the 32-, 64- and 128-point processors
                              with their ranges (not measured; see docs/projection.md)
    python -m pdct emit       rewrite the generated RTL, HLS and MATLAB files
    python -m pdct vectors    rewrite the golden vectors in vectors/
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import analysis, core16, emit, rotator, vectors

ROOT = Path(__file__).resolve().parents[2]


def info() -> None:
    for m in rotator.MODE_NAMES:
        mode = rotator.MODES[m]
        print(f"constants: {m}   (G = {mode.G}, E = {mode.E} guard bits)")
        for r in rotator.report(m):
            sg = "+" if r["b"] >= 0 else "-"
            print(f"  {r['name']}  {r['a']:4d} {sg} j{abs(r['b']):<4d} angle {r['realised_deg']:+9.4f} deg "
                  f"(target {r['angle_deg']:+8.4f}, error {r['angle_err_rad']:+.2e} rad)   gain {r['gain']:.6f} "
                  f"(needed {r['gain_needed']:.6f}, error {100 * r['gain_err']:+.4f} %)   "
                  f"terms {r['rsu_terms']}+{r['rot_terms']}+{r['rsd_terms']}")
        ss = rotator.ss2_report(m)
        print(f"  stage-3 constant {ss['value']:.10f} ({100 * ss['relative_error']:+.4f} % from sqrt(2)/2, {ss['terms']} terms)")
        for r in core16.rotation_report(m):
            if r["unit"] == "A":
                print(f"  16-point {r['name']}  {r['a']:4d} {'+' if r['b'] >= 0 else '-'} j{abs(r['b']):<4d} "
                      f"angle error {r['angle_err_rad']:+.2e} rad, gain error {100 * r['gain_err']:+.4f} %")
        print()
    print("Fig. 6 radius scale-down blocks read as drawn (best binary point):")
    for f in rotator.paper_rsd_note():
        print(f"  COR.{f['k']}: RSD = {f['D_fig6']} x 2^-{f['best_shift']}, gain {f['gain_at_best_shift']:.4f} "
              f"against {f['needed']:.4f} needed ({100 * f['relative_error']:+.2f} %)")
    print()
    print("table units of the DCT-IV units (micro-rotations 2^s +- j, s = 0 ... n-1)")
    print(f"  {'unit':8s} {'set':5s} {'DCT-IV':>6s} {'entries':>7s} {'rot':>4s} {'n':>3s} {'G':>3s} {'U':>9s} {'D':>10s} "
          f"{'gain err':>9s} {'max angle err':>14s} {'ROM bits':>8s}")
    for r in analysis.table_units():
        print(f"  {r['unit']:8s} {r['mode']:5s} {r['dct4']:6d} {r['entries']:7d} {r['rotations']:4d} {r['n']:3d} {r['G']:3d} "
              f"{r['U']:9.6f} {r['D']:10.7f} {r['gain_err']:+9.1e} {r['max_angle_err']:14.1e} {r['rom_bits']:8d}")
    print()
    print("complex words rotated in rotation units per frame (Gaussian-integer units and table units)")
    for r in analysis.rotation_counts():
        print(f"  {r['n']:3d} points: {r['general_rotations']:3d} rotations, {r['micro_pipelines']} micro-rotation "
              f"pipelines; units: {', '.join(r['units'])}")
    print()
    print("timing (enabled clocks from x0 to X0; frames held by the output memory)")
    for r in analysis.timing():
        if r["n"] >= 16:
            print(f"  {r['n']:3d} points, {r['mode']:5s}: latency {r['latency']:4d}, output memory {r['banks']} frames")
    print()
    acc = analysis.accuracy_1d()
    print("1-D SQNR (dB) on uniform random 8-bit frames ("
          + ", ".join(f"{n}: {f}" for n, f in acc["frames"].items()) + " frames)")
    ws = list(analysis.WS) + [24]
    print(f"  {'W':11s}" + "".join(f"{w:>7d}" for w in ws))
    for n in analysis.SIZES:
        for m in rotator.MODE_NAMES:
            vals = {r["w"]: r["sqnr"] for r in acc["rows"] if r["n"] == n and r["mode"] == m}
            print(f"  {n:3d}-pt {m:5s}" + "".join(f"{vals[w]:7.2f}" for w in ws))


def project() -> None:
    from . import projection
    print("Projected FPGA figures (Artix-7 XC7A25T, the paper's device and tool flow): NOT MEASURED.")
    print("Nominal value [low ... high] over the ranges of docs/projection.md.")
    for mode in ("paper", "fine"):
        for w in (8, 12, 16):
            print(f"\n{mode} constants, W = {w}")
            print(f"  {'':10s}{'LUT':>20s}{'FF':>20s}{'RAMB18':>8s}{'MHz':>22s}{'mW':>22s}{'latency (clk)':>15s}"
                  f"{'nJ/sample':>11s}")
            for r in projection.table(mode, w):
                lo, hi = r["low"], r["high"]
                print(f"  {r['M']:3d}-point "
                      f"{r['lut']:7.0f} [{lo['lut']:5.0f}-{hi['lut']:5.0f}]{r['ff']:7.0f} [{lo['ff']:5.0f}-{hi['ff']:5.0f}]"
                      f"{r['bram18']:8.0f}{r['mhz']:8.1f} [{lo['mhz']:5.1f}-{hi['mhz']:5.1f}]"
                      f"{r['mw']:8.1f} [{lo['mw']:5.1f}-{hi['mw']:5.1f}]{r['latency']:15d}{r['nj_per_sample']:11.3f}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m pdct", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("info", "project", "emit", "vectors"))
    a = ap.parse_args(argv)
    if a.command == "info":
        info()
    elif a.command == "project":
        project()
    elif a.command == "emit":
        for p in emit.write_all(ROOT):
            print("wrote", p)
    else:
        vectors.write_all()
        print("wrote vectors/ (see vectors/manifest.json)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
