"""Figures of the 32-, 64- and 128-point processors: architecture, DCT-IV unit, table unit,
stage-1 memory schedule, and the charts of accuracy, photographs, compression, switching,
resources and the FPGA projection."""
from __future__ import annotations

import math

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

from pdct import dct4, stream
from pdct.trot import ROT

from . import style as S

SIZES = (8, 16, 32, 64, 128)
SIZE_COLOR = {8: "#9c9c9c", 16: "#6a4ce2", 32: "#257de0", 64: "#00b894", 128: "#f47230"}
LEAF_COLOR = {"dct8": "#9c9c9c", "dct4_8": "#6a4ce2", "dct4_16": "#257de0", "dct4_32": "#00b894", "dct4_64": "#f47230"}


# ============================================================================ architecture
def _leaf_label(name):
    return "8-point core\n(the paper's, reversed frame)" if name == "dct8" else (
        "DCT-IV of 8\n(the paper's unit O1-O4)" if name == "dct4_8" else f"DCT-IV of {name.split('_')[1]}")


def architecture(path, ev):
    """(a) the fold tree of the 128-point processor; (b) the clock-enable schedule of its leaves."""
    tm = {(r["n"], r["mode"]): r for r in ev["timing"]}
    t128 = tm[(128, "paper")]
    fig = plt.figure(figsize=(13.0, 7.4))
    ax = fig.add_axes([0.0, 0.3, 1.0, 0.7])
    ax.set_xlim(0, 27.4)
    ax.set_ylim(1.3, 12.9)
    ax.axis("off")
    S.panel_label(ax, "a", x=0.012, y=0.96)
    S.box(ax, 0.3, 10.2, 1.9, 1.3, "x(n)\n1 word / clock\nnatural order", S.IO_FILL, S.IO_EDGE, fs=7.5)
    folds = [128, 64, 32, 16]
    xs = [3.0 + i * 4.3 for i in range(4)]
    yf = 10.0
    for i, (M, x) in enumerate(zip(folds, xs)):
        S.box(ax, x, yf, 3.0, 1.7, f"stage 1 of {M}\n{M // 2}-word memory\nread before write",
              S.MEM_FILL, S.MEM_EDGE, fs=8)
        S.label(ax, x + 1.5, yf - 0.25, "s/2 reversed  |  d in pair order", fs=6.6, color=S.INK2)
        x_prev = 2.2 if i == 0 else xs[i - 1] + 3.0
        S.arrow(ax, (x_prev, 10.85), (x, 10.85))
        if i:
            S.label(ax, (x_prev + x) / 2, 11.15, "s/2", fs=7.5, color=S.INK)
    leaves = [("dct4_64", xs[0]), ("dct4_32", xs[1]), ("dct4_16", xs[2]), ("dct4_8", xs[3])]
    duty = {"dct4_64": "1/2", "dct4_32": "1/4", "dct4_16": "1/8", "dct4_8": "1/16", "dct8": "1/16"}
    yl = 6.1
    for name, x in leaves:
        lv = t128["leaves"][name]
        S.box(ax, x, yl, 3.0, 2.1, "", "#ffffff", LEAF_COLOR[name], lw=1.6)
        S.label(ax, x + 1.5, yl + 1.55, _leaf_label(name), fs=8.2, color=S.INK, bold=True)
        S.label(ax, x + 1.5, yl + 0.65, f"enabled on {duty[name]} of the clocks\nlatency {lv['latency']} of its clocks",
                fs=7.0, color=S.INK2)
        S.arrow(ax, (x + 1.5, yf), (x + 1.5, yl + 2.1))
        S.label(ax, x + 1.8, (yf + yl + 2.1) / 2, "d", fs=7.5, color=S.INK, ha="left")
    x8 = xs[3] + 4.3
    lv = t128["leaves"]["dct8"]
    S.box(ax, x8, yf - 0.2, 3.9, 2.1, "", "#ffffff", LEAF_COLOR["dct8"], lw=1.6)
    S.label(ax, x8 + 1.95, yf + 1.45, "8-point core", fs=8.2, color=S.INK, bold=True)
    S.label(ax, x8 + 1.95, yf + 0.55, "the paper's pipeline; X1 X3 X5 X7\nsigns for a reversed frame;\n"
            f"1/16 of the clocks, latency {lv['latency']}", fs=6.8, color=S.INK2)
    S.arrow(ax, (xs[3] + 3.0, 10.85), (x8, 10.85))
    S.label(ax, (xs[3] + 3.0 + x8) / 2, 11.15, "s/2", fs=7.5)
    ax.add_patch(Rectangle((xs[3] - 0.25, yl - 0.3), x8 + 3.9 - xs[3] + 0.5, yf + 1.9 - yl + 0.65, fill=False,
                           edgecolor=S.HL_EDGE, lw=1.0, ls=(0, (4, 3)), zorder=1))
    S.label(ax, (xs[3] - 0.25 + x8 + 4.15) / 2, yf + 2.55, "the paper's 16-point processor (the even half of the "
            "32-point one)", fs=7.2, color=S.HL_EDGE)
    B = t128["banks"]
    yo = 2.9
    xo0, xo1 = 3.0, x8 + 3.9
    S.box(ax, xo0, yo, xo1 - xo0, 1.5, "", S.MEM_FILL, S.MEM_EDGE)
    S.label(ax, (xo0 + xo1) / 2, yo + 0.95, f"output memory: {B} frames x 128 words", fs=8.4, color=S.INK, bold=True)
    S.label(ax, (xo0 + xo1) / 2, yo + 0.45, "one write per clock (the enabled leaf, at the index of its coefficient), "
            "read in natural order", fs=7.4, color=S.INK2)
    for name, x in leaves:
        S.path(ax, [(x + 1.5, yl), (x + 1.5, yo + 1.5)], color=LEAF_COLOR[name], lw=1.2)
    S.path(ax, [(x8 + 1.95, yf - 0.2), (x8 + 1.95, yo + 1.5)], color=S.NEUTRAL, lw=1.2)
    S.box(ax, xo1 + 0.6, yo + 0.1, 2.6, 1.3, f"X(k), k = 0 ... 127\n1 word / clock\n{t128['latency']} clk after x0",
          S.IO_FILL, S.IO_EDGE, fs=7.5)
    S.arrow(ax, (xo1, yo + 0.75), (xo1 + 0.6, yo + 0.75))
    S.label(ax, 13.0, 2.05, "every clock enables exactly one leaf: a child's enable is its parent's enable and the part "
            "(s or d) that the parent's stage 1 sends on that clock", fs=7.6, color=S.INK2)
    bx = fig.add_axes([0.06, 0.12, 0.9, 0.1])
    S.panel_label(bx, "b", x=-0.035, y=1.05)
    pr = stream.Processor(128, 8, "paper")
    seq = []
    for c in range(128 * 6):
        r = pr.tick(0)
        seq.append(None if r is None else next(n for n, nd in pr.leaves.items() if nd is r[0]))
    t0 = 128 * 3
    for i, nm in enumerate(seq[t0:t0 + 256]):
        if nm:
            bx.add_patch(Rectangle((i, 0), 1, 1, facecolor=LEAF_COLOR[nm], edgecolor="none"))
    bx.set_xlim(0, 256)
    bx.set_ylim(0, 1)
    bx.set_yticks([])
    bx.set_xticks(range(0, 257, 32))
    bx.grid(False)
    bx.set_xlabel("clock (two 128-sample frames in the steady state)")
    bx.set_title("leaf enabled on each clock", loc="left", fontsize=9.5)
    order = ("dct4_64", "dct4_32", "dct4_16", "dct4_8", "dct8")
    handles = [Rectangle((0, 0), 1, 1, facecolor=LEAF_COLOR[n]) for n in order]
    bx.legend(handles, ["DCT-IV of 64 (64 of every 128 clocks)", "DCT-IV of 32 (32)", "DCT-IV of 16 (16)",
                        "DCT-IV of 8 (8)", "8-point core (8)"],
              loc="upper center", bbox_to_anchor=(0.5, -0.75), ncol=5, handlelength=1.5, fontsize=7.6)
    S.save(fig, path)


# ============================================================================ DCT-IV unit
ELEM_STYLE = {"PreA": ("stage A\ninput", S.HL_FILL, S.HL_EDGE), "Sdf": ("", S.BF_FILL, S.BF_EDGE),
              "Trot": ("", S.MR_FILL, S.MR_EDGE), "Pair": ("", S.HL_FILL, S.HL_EDGE),
              "Delay": ("1 reg", S.CTL_FILL, S.CTL_EDGE), "Gauss4": ("O1-O4", S.MR_FILL, S.MR_EDGE)}


def _elem_text(e):
    t = type(e).__name__
    if t == "PreA":
        return "stage A\nc/4 | pi/4"
    if t == "Sdf":
        return f"butterfly\nspan {e.L // 2}" + ("\n(a+-b)/2" if e.halve else "\nexact")
    if t == "Trot":
        return f"table unit\n{e.u.name}\n{e.u.period} entries"
    if t == "Pair":
        kinds = set(e.kinds)
        return "x1, xj" if kinds <= {"pass", "j"} else "x1, xj,\ne^(j pi/4)..."
    if t == "Delay":
        return "1 reg"
    return "O1-O4"


def dct4_unit(path, ev):
    fig, axes = plt.subplots(3, 1, figsize=(13.5, 7.6))
    for ax, N, lab in zip(axes, (64, 32, 16), "abc"):
        leaf = stream.dct4_leaf(N, "paper")
        ax.set_xlim(-0.6, 23.4)
        ax.set_ylim(-1.15, 2.05)
        ax.axis("off")
        S.panel_label(ax, lab, x=0.0, y=0.92)
        ax.text(0.03, 0.97, f"DCT-IV of {N} points (odd half of the {2 * N}-point processor), latency {leaf.latency} "
                f"of its clocks", transform=ax.transAxes, fontsize=9.5, fontweight="bold", va="top")
        n = len(leaf.elems)
        wbox = min(1.75, 21.0 / n - 0.25)
        x = 0.9
        S.label(ax, 0.2, 0.55, "d", fs=9, color=S.INK)
        centers = {}
        for i, e in enumerate(leaf.elems):
            t = type(e).__name__
            _, fill, edge = ELEM_STYLE[t]
            S.box(ax, x, 0.0, wbox, 1.1, _elem_text(e), fill, edge, fs=6.8)
            S.label(ax, x + wbox / 2, -0.25, f"{e.latency} clk", fs=6.2, color=S.INK2)
            centers[id(e)] = x + wbox / 2
            if i:
                S.arrow(ax, (x - 0.25, 0.55), (x, 0.55), ms=6)
            x += wbox + 0.25
        S.arrow(ax, (x - 0.25, 0.55), (x + 0.35, 0.55), ms=6)
        S.label(ax, x + 0.75, 0.55, "Y", fs=9, color=S.INK)
        for ci, c in enumerate(leaf.cordics):
            xs = [centers[id(cl)] for cl in c.clients]
            y = 1.35 + 0.28 * ci
            ax.plot([min(xs), max(xs)], [y, y], color=S.MR_EDGE, lw=1.4)
            for xx in xs:
                ax.plot([xx, xx], [1.1, y], color=S.MR_EDGE, lw=1.4)
            S.label(ax, (min(xs) + max(xs)) / 2 if len(xs) > 1 else xs[0] - 0.3, y + 0.17,
                    f"micro-rotation pipeline {ci}: {c.n} stages, " + ("shared by two table units on opposite clock parities"
                                                                       if len(xs) > 1 else "one table unit"),
                    fs=6.6, color=S.MR_EDGE, ha="center" if len(xs) > 1 else "right")
        pl = dct4.plan(N, "paper")
        S.label(ax, 11.4, -0.75, f"c_m = d(2m) - j d({N - 1}-2m); A0, A1 = (c_m +- e^(j pi/4) c_(m+{N // 4}))/4;  "
                f"B = sqrt2 e^(j pi m/{N}) A0, sqrt2 e^(j 5pi m/{N}) A1;  {pl.Q}-point FFT of each;  "
                f"Y(2l), Y({N - 1}-2l) = Re, Im e^(j pi (4l+1)/{4 * N}) F_l", fs=6.7, color=S.INK2)
    S.save(fig, path)


# ============================================================================ table unit
def table_unit(path, ev):
    fig = plt.figure(figsize=(13.0, 7.6))
    ax = fig.add_axes([0.0, 0.44, 1.0, 0.56])
    ax.set_xlim(0, 26)
    ax.set_ylim(-0.2, 9.2)
    ax.axis("off")
    S.panel_label(ax, "a", x=0.012, y=0.95)
    S.label(ax, 13.0, 8.75, "two table units of one DCT-IV unit, one micro-rotation pipeline: 8 stages with the paper's "
            "constants, 16 with the fine constants", fs=8.4, color=S.INK, bold=True)
    for row, (nm, y) in enumerate((("unit A (pairs on even clocks)", 7.0), ("unit P (pairs on odd clocks)", 1.6))):
        S.label(ax, 0.2, y + 0.75, nm, fs=8, color=S.INK, ha="left", bold=True)
        S.box(ax, 0.2, y - 0.6, 1.6, 0.9, "re, im\nserial", S.IO_FILL, S.IO_EDGE, fs=7)
        S.box(ax, 2.3, y - 0.6, 2.0, 0.9, "x j^q\n(one negator)", S.CTL_FILL, S.CTL_EDGE, fs=7)
        S.box(ax, 4.8, y - 0.6, 2.0, 0.9, "scale-up U\n(shift-add)", S.HL_FILL, S.HL_EDGE, fs=7)
        S.box(ax, 7.3, y - 0.75, 2.2, 1.2, "pair (P, Q) and its\nn direction bits\n(ROM of the table)", S.MEM_FILL,
              S.MEM_EDGE, fs=6.8)
        for x0, x1 in ((1.8, 2.3), (4.3, 4.8), (6.8, 7.3)):
            S.arrow(ax, (x0, y - 0.15), (x1, y - 0.15), ms=6)
        S.box(ax, 19.6, y - 0.6, 2.3, 0.9, "scale-down D\nround half even", S.HL_FILL, S.HL_EDGE, fs=7)
        S.box(ax, 22.4, y - 0.6, 1.6, 0.9, "re, im\nserial", S.IO_FILL, S.IO_EDGE, fs=7)
        S.arrow(ax, (21.9, y - 0.15), (22.4, y - 0.15), ms=6)
    ym = 4.1
    S.box(ax, 9.9, ym - 0.5, 1.0, 1.0, "mux\nparity", S.CTL_FILL, S.CTL_EDGE, fs=6.8)
    S.path(ax, [(9.5, 6.85), (10.4, 6.85), (10.4, ym + 0.5)], lw=1.0)
    S.path(ax, [(9.5, 1.45), (10.4, 1.45), (10.4, ym - 0.5)], lw=1.0)
    x = 11.4
    for st in range(8):
        S.box(ax, x, ym - 0.5, 0.82, 1.0, f"s = {st}", S.MR_FILL, S.MR_EDGE, fs=6.6)
        if st:
            S.arrow(ax, (x - 0.13, ym), (x, ym), ms=5)
        x += 0.95
    S.arrow(ax, (10.9, ym), (11.4, ym), ms=6)
    S.label(ax, 15.2, ym + 0.95, "stage s: P -+ rnd(Q >> s), Q +- rnd(P >> s); the pair's direction bits travel with it",
            fs=7.2, color=S.MR_EDGE)
    S.label(ax, 15.2, ym - 0.95, "rnd: the dropped bit s - 1 enters as the carry (round half up)", fs=7.0, color=S.INK2)
    S.path(ax, [(x - 0.13, ym), (19.1, ym), (19.1, 6.85), (19.6, 6.85)], lw=1.0, arrow_end=True)
    S.path(ax, [(19.1, ym), (19.1, 1.45), (19.6, 1.45)], lw=1.0)
    S.label(ax, 13.0, 0.1, "the gain U K_n D is the same for every entry (K_n = prod sqrt(1 + 4^-s)), so one scale-up and "
            "one scale-down serve the whole table;\nx 1 and x j entries skip the micro-rotations through a delay line of "
            "n + 2 words", fs=7.2, color=S.INK2)
    bx = fig.add_axes([0.06, 0.07, 0.42, 0.3])
    S.panel_label(bx, "b")
    for mode, mk in (("paper", "o"), ("fine", "s")):
        errs, xsv = [], []
        for N in (16, 32, 64):
            for u in dct4.plan(N, mode).trot_units():
                for e in u.entries:
                    if e.kind == ROT:
                        errs.append(abs(e.error(u.shifts)))
                        xsv.append(e.angle)
        bx.semilogy(xsv, np.maximum(errs, 1e-9), mk, ms=4, color=S.MODE_COLOR[mode], alpha=0.75,
                    label=f"{S.MODE_LABEL[mode]} ({8 if mode == 'paper' else 16} micro-rotations)")
    bx.set_xlabel("target angle (rad)")
    bx.set_ylabel("|angle error| (rad)")
    bx.set_title("every entry of every table unit (16-, 32-, 64-point DCT-IV)", loc="left")
    bx.legend(loc="lower right", fontsize=7.4)
    cx = fig.add_axes([0.56, 0.07, 0.4, 0.3])
    S.panel_label(cx, "c")
    for st in range(8):
        for c in range(16):
            owner = "A" if (c - st) % 2 == 0 else "P"
            cx.add_patch(Rectangle((c, st), 0.92, 0.85, facecolor=S.MR_FILL if owner == "A" else S.BF_FILL,
                                   edgecolor=S.MR_EDGE if owner == "A" else S.BF_EDGE, lw=0.6))
            cx.text(c + 0.46, st + 0.42, owner, ha="center", va="center", fontsize=6, color=S.INK)
    cx.set_xlim(0, 16)
    cx.set_ylim(8, 0)
    cx.set_xlabel("clock")
    cx.set_ylabel("stage s")
    cx.grid(False)
    cx.set_title("every stage register holds a pair of A or of P on every clock", loc="left")
    S.save(fig, path)


# ============================================================================ stage-1 memory
def fold_memory(path, ev):
    M, N = 16, 8
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 4.6), gridspec_kw={"width_ratios": [1.5, 1]})
    ax = axes[0]
    S.panel_label(ax, "a", y=1.1)
    fold = stream.Fold(M, False)
    for f in range(2):
        for p in range(M):
            i = f * M + p
            first = p < N
            a = fold.amap(f, p if first else M - 1 - p)
            ax.add_patch(Rectangle((i + 0.04, a + 0.06), 0.92, 0.88, facecolor=S.MEM_FILL if first else S.BF_FILL,
                                   edgecolor=S.MEM_EDGE if first else S.BF_EDGE, lw=0.8))
    for xv in (8, 16, 24):
        ax.axvline(xv, color=S.AXIS, lw=0.8, ls=(0, (3, 3)))
    ax.set_xlim(0, 2 * M)
    ax.set_ylim(N, 0)
    ax.set_xticks(range(0, 2 * M + 1, 4))
    ax.set_yticks([i + 0.5 for i in range(N)])
    ax.set_yticklabels([str(i) for i in range(N)])
    ax.set_xlabel("clock (two frames of 16 samples)")
    ax.set_ylabel("memory address")
    ax.grid(False)
    ax.set_title("stage 1 of 16: the one address used on each clock", loc="left", pad=22)
    ax.text(0.25, 1.02, "frame f: map p -> p", transform=ax.transAxes, ha="center", fontsize=7.6, color=S.INK2)
    ax.text(0.75, 1.02, "frame f+1: map p -> p (p even), 8 - p (p odd)", transform=ax.transAxes, ha="center",
            fontsize=7.6, color=S.INK2)
    h = [Rectangle((0, 0), 1, 1, facecolor=S.MEM_FILL, edgecolor=S.MEM_EDGE),
         Rectangle((0, 0), 1, 1, facecolor=S.BF_FILL, edgecolor=S.BF_EDGE)]
    ax.legend(h, ["first half: read d of the frame before, write x(p)", "second half: read x(n), write d(n), send s(n)/2"],
              loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2, fontsize=7.4)
    bx = axes[1]
    S.panel_label(bx, "b", y=1.1)
    bx.axis("off")
    lines = [("second half of frame f (n = 7 ... 0):", S.INK),
             ("   send s(n)/2 at once (the even child gets s7 ... s0)", S.INK2),
             ("   write d(n) = x(n) - x(15-n) where x(n) was", S.INK2),
             ("first half of frame f+1:", S.INK),
             ("   read at the next map: d0, -d7, d2, -d5, d4, -d3, d6, -d1", S.INK2),
             ("   = re, im of c_m = d(2m) - j d(7-2m), word by word,", S.INK2),
             ("   while the new samples take the same addresses", S.INK2),
             ("", S.INK),
             ("the map p -> (p even ? p : N - p) is its own inverse, so the", S.INK),
             ("two maps alternate frame by frame and one single-port", S.INK),
             ("memory of M/2 words serves the whole stage", S.INK),
             ("(LUT-RAM up to 64 words; read before write)", S.INK2)]
    for i, (t, col) in enumerate(lines):
        bx.text(0.0, 0.97 - i * 0.083, t, transform=bx.transAxes, fontsize=8.2, color=col, va="top")
    S.save(fig, path)


# ============================================================================ charts
def _rows(ev, key):
    return ev[key]["rows"]


def accuracy(path, ev):
    rows = _rows(ev, "accuracy_1d")
    fig, axes = plt.subplots(1, 3, figsize=(13.2, 3.9))
    for ax, mode, lab in zip(axes[:2], ("paper", "fine"), "ab"):
        S.panel_label(ax, lab)
        for M in SIZES:
            rr = sorted([r for r in rows if r["n"] == M and r["mode"] == mode and r["w"] <= 16], key=lambda r: r["w"])
            ax.plot([r["w"] for r in rr], [r["sqnr"] for r in rr], color=SIZE_COLOR[M], label=f"{M} points",
                    **S.marker_kw(SIZE_COLOR[M], 5))
        ax.set_xlabel("word length W (bits)")
        ax.set_ylabel("1-D SQNR (dB)")
        ax.set_title(S.MODE_LABEL[mode], loc="left")
        ax.legend(loc="upper left" if mode == "fine" else "lower right", ncol=1)
    ax = axes[2]
    S.panel_label(ax, "c")
    x = np.arange(len(SIZES))
    for k, mode in enumerate(("paper", "fine")):
        v = [next(r["sqnr"] for r in rows if r["n"] == M and r["mode"] == mode and r["w"] == 24) for M in SIZES]
        ax.bar(x + (k - 0.5) * 0.38, v, 0.36, color=S.MODE_COLOR[mode], label=S.MODE_LABEL[mode])
    ax.set_xticks(x)
    ax.set_xticklabels([str(m) for m in SIZES])
    ax.set_xlabel("transform size M")
    ax.set_ylabel("SQNR at W = 24 (dB)")
    ax.set_ylim(0, 112)
    ax.set_title("limit set by the constants (W = 24)", loc="left")
    ax.legend(loc="upper center", ncol=2, fontsize=7.6)
    S.save(fig, path)


def pooled_psnr(rows):
    """PSNR of the mean squared error over the photographs (an exact reconstruction counts as
    zero error); infinite when every photograph is reconstructed exactly."""
    mse = [0.0 if r["exact"] else 255.0 ** 2 / 10 ** (r["psnr"] / 10) for r in rows]
    m = sum(mse) / len(mse)
    return math.inf if m == 0 else 10 * math.log10(255.0 ** 2 / m)


def photographs(path, ev):
    rows = _rows(ev, "photos")
    ws = sorted({r["w"] for r in rows})
    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.0))
    for ax, mode, lab in zip(axes[:2], ("paper", "fine"), "ab"):
        S.panel_label(ax, lab)
        for M in SIZES:
            xs, ys, exact = [], [], None
            for w in ws:
                v = pooled_psnr([r for r in rows if r["n"] == M and r["w"] == w and r["mode"] == mode])
                if v == math.inf:
                    exact = w
                    break
                xs.append(w)
                ys.append(v)
            lab_txt = f"{M} x {M}" + (f" (exact from W = {exact})" if exact else "")
            ax.plot(xs, ys, color=SIZE_COLOR[M], label=lab_txt, **S.marker_kw(SIZE_COLOR[M], 5))
        ax.set_xlabel("word length W (bits)")
        ax.set_ylabel("PSNR over 12 photographs (dB)")
        ax.set_title(S.MODE_LABEL[mode], loc="left")
        ax.legend(loc="lower right" if mode == "paper" else "upper left", fontsize=7.2)
    ax = axes[2]
    S.panel_label(ax, "c")
    names = [i["name"] for i in ev["photos"]["images"]]
    x = np.arange(len(names))
    for k, (M, w, col) in enumerate(((8, 12, SIZE_COLOR[8]), (32, 12, SIZE_COLOR[32]), (128, 12, SIZE_COLOR[128]))):
        v = [next(r["psnr"] for r in rows if r["image"] == nm and r["n"] == M and r["w"] == w and r["mode"] == "paper")
             for nm in names]
        ax.bar(x + (k - 1) * 0.27, v, 0.26, color=col, label=f"{M} x {M}")
    ax.set_xticks(x)
    ax.set_xticklabels([n.replace("_", " ") for n in names], rotation=60, ha="right", fontsize=6.5)
    ax.set_ylabel("PSNR (dB)")
    ax.set_ylim(0, 72)
    ax.set_title("each photograph, W = 12, paper's constants", loc="left")
    ax.legend(loc="upper center", ncol=3, fontsize=7)
    S.save(fig, path)


def compression(path, ev):
    rows = _rows(ev, "compression")
    fig, axes = plt.subplots(1, 3, figsize=(13.2, 3.9), sharey=False)
    ratios = ["64:1", "16:1", "4:1"]
    for ax, ratio, lab in zip(axes, ratios, "abc"):
        S.panel_label(ax, lab)
        for key, col, nm in (("psnr_float", S.NEUTRAL, "double precision"), ("psnr_w16", S.S2, "processor, W = 16"),
                             ("psnr_w12", S.S1, "processor, W = 12")):
            v = []
            for M in SIZES:
                rr = [r[key] for r in rows if r["n"] == M and r["ratio"] == ratio]
                v.append(sum(rr) / len(rr))
            ax.plot(range(len(SIZES)), v, color=col, label=nm, **S.marker_kw(col, 5))
        ax.set_xticks(range(len(SIZES)))
        ax.set_xticklabels([f"{m}x{m}" for m in SIZES])
        ax.set_xlabel("block size")
        ax.set_ylabel("mean PSNR (dB)")
        ax.set_title(f"zonal compression {ratio}", loc="left")
        if lab == "a":
            ax.legend(loc="lower right")
    S.save(fig, path)


def switching(path, ev):
    rows = _rows(ev, "switching")
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 3.9))
    for ax, src, lab in zip(axes, ("photo rows (camera)", "uniform random"), "ab"):
        S.panel_label(ax, lab)
        x = np.arange(len(SIZES))
        p16 = [next(r["p16"] for r in rows if r["n"] == M and r["input"] == src and r["mode"] == "paper" and r["w"] == 8) for M in SIZES]
        new = [next(r["new"] for r in rows if r["n"] == M and r["input"] == src and r["mode"] == "paper" and r["w"] == 8) for M in SIZES]
        ax.bar(x, p16, 0.6, color=S.S4, label="the 16-point part (8-point core alone at M = 8)")
        ax.bar(x, new, 0.6, bottom=p16, color=S.S3, label="units added by the larger processors")
        ax.set_xticks(x)
        ax.set_xticklabels([str(m) for m in SIZES])
        ax.set_xlabel("transform size M")
        ax.set_ylabel("bits switched per clock (W = 8)")
        ax.set_title(src, loc="left")
        ax.legend(loc="upper left", fontsize=7.5)
    S.save(fig, path)


RES_GROUPS = (("the paper's 16-point design", None), ("stage-1 memories", ("stage 1 of",)),
              ("micro-rotation pipelines", ("micro-rotation pipeline",)), ("table units", ("table unit",)),
              ("butterflies", ("butterfly",)), ("stage A, twiddles, parity", ("stage A", "twiddles", "parity")),
              ("output memory", ("output memory",)))
RES_COLORS = ("#6a4ce2", "#00b894", "#f47230", "#ffb48a", "#257de0", "#8fc1f7", "#9c9c9c")


def resource_groups(M, ev, mode="paper", w=8):
    """LUT and FF per group of the M-point processor: the paper's 16-point design as the
    projection takes it, and the added units as counted by ``inventory``."""
    from pdct import inventory as inv
    row = next(r for r in ev["fpga"]["rows"] if r["M"] == M and r["mode"] == mode and r["w"] == w)
    d = inv.inventory(M, mode, w)
    out = {}
    for gname, keys in RES_GROUPS:
        if keys is None:
            out[gname] = (row["lut_16part"], row["ff_16part"])
            continue
        sel = [r for n, r in d["rows"] if inv.part_of(n) == "new" and any(k in n for k in keys)]
        out[gname] = (sum(r.luts for r in sel), sum(r.ff for r in sel))
    return out


def resources(path, ev):
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 4.1))
    groups = {M: resource_groups(M, ev) for M in (32, 64, 128)}
    for ax, k, lab in zip(axes, (0, 1), "ab"):
        S.panel_label(ax, lab)
        bottoms = np.zeros(3)
        for (gname, _), col in zip(RES_GROUPS, RES_COLORS):
            vals = np.array([groups[M][gname][k] for M in (32, 64, 128)])
            ax.bar(range(3), vals, 0.6, bottom=bottoms, color=col, label=gname, edgecolor=S.SURFACE, lw=1.0)
            bottoms += vals
        for i, tot in enumerate(bottoms):
            ax.text(i, tot + bottoms.max() * 0.015, f"{tot:,.0f}", ha="center", va="bottom", fontsize=8, color=S.INK)
        ax.set_xticks(range(3))
        ax.set_xticklabels(["32 points", "64 points", "128 points"])
        ax.set_ylabel("LUTs" if k == 0 else "flip-flops")
        ax.set_ylim(0, bottoms.max() * 1.1)
        ax.set_title(("LUTs (logic and memory)" if k == 0 else "flip-flops") + ", WL = 8, paper's constants", loc="left")
        if lab == "a":
            ax.legend(loc="upper left", fontsize=7.2)
    S.save(fig, path)


def projection(path, ev):
    rows = [r for r in ev["fpga"]["rows"] if r["mode"] == "paper" and r["w"] == 8]
    paper = ev["fpga"]["paper"]
    Ms = [r["M"] for r in rows]
    fig, axes = plt.subplots(2, 3, figsize=(13.2, 7.2))
    specs = [("lut", "LUTs"), ("ff", "flip-flops"), ("mhz", "clock (MHz)"), ("mw", "power (mW)"),
             ("nj_per_sample", "energy per sample (nJ)"), ("latency_ns", "latency (ns)")]
    for ax, (key, yl), lab in zip(axes.ravel(), specs, "abcdef"):
        S.panel_label(ax, lab)
        meas = {8: paper["8"], 16: paper["16"]}
        mkey = {"lut": "lut", "ff": "ff", "mhz": "mhz", "mw": "mw"}.get(key)
        if key == "nj_per_sample":
            mv = {n: meas[n]["mw"] / meas[n]["mhz"] for n in meas}
        elif key == "latency_ns":
            mv = {n: meas[n]["latency"] * 1000 / meas[n]["mhz"] for n in meas}
        else:
            mv = {n: meas[n][mkey] for n in meas}
        ax.plot([8, 16], [mv[8], mv[16]], color=S.QUOTED, label="the paper (Tables 3, 4)", **S.marker_kw(S.QUOTED, 7))
        v = [r[key] for r in rows]
        lo = [r["low"].get(key, r[key]) for r in rows]
        hi = [r["high"].get(key, r[key]) for r in rows]
        ax.fill_between(Ms, lo, hi, color=S.S2, alpha=0.18, lw=0)
        ax.plot(Ms, v, color=S.S2, label="this extension", **S.marker_kw(S.S2, 7))
        ax.plot([16, 32], [mv[16], v[0]], color=S.S2, lw=1.0, ls=(0, (3, 3)))
        ax.set_xscale("log", base=2)
        ax.set_xticks([8, 16, 32, 64, 128])
        ax.set_xticklabels(["8", "16", "32", "64", "128"])
        ax.minorticks_off()
        ax.set_xlabel("transform size M")
        ax.set_ylabel(yl)
        if lab == "a":
            ax.legend(loc="upper left")
    S.save(fig, path)


def ladder(path, ev):
    rows = _rows(ev, "ladder")
    clk = ev["ladder"]["projected_clock_mhz"]
    paper = ev["ladder"]["paper_clock_mhz"]
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 3.9))
    ax = axes[0]
    S.panel_label(ax, "a")
    sizes = ["QCIF", "CIF", "VGA", "720p", "1080p"]
    for M in SIZES:
        f = {8: paper["8-point (Table 3)"], 16: paper["16-point (Table 4)"]}.get(M) or clk[str(M)]
        fps = []
        for sz in sizes:
            r = next(r for r in rows if r["size"] == sz and r["n"] == M and r["w"] == 12 and r["source"] == "retina")
            fps.append(f * 1e6 / r["clocks_per_frame"])
        ax.semilogy(range(len(sizes)), fps, color=SIZE_COLOR[M], label=f"{M} x {M}", **S.marker_kw(SIZE_COLOR[M], 5))
    ax.set_xticks(range(len(sizes)))
    ax.set_xticklabels(sizes)
    ax.set_ylabel("frames per second (one pixel per clock)")
    ax.set_title("2-D frame rate, one pixel per clock, W = 12", loc="left")
    ax.legend(loc="upper right", ncol=2)
    ax = axes[1]
    S.panel_label(ax, "b")
    for M in SIZES:
        v = []
        for sz in sizes:
            rr = [r["psnr"] for r in rows if r["size"] == sz and r["n"] == M and r["w"] == 16 and r["psnr"]]
            v.append(sum(rr) / len(rr))
        ax.plot(range(len(sizes)), v, color=SIZE_COLOR[M], label=f"{M} x {M}", **S.marker_kw(SIZE_COLOR[M], 5))
    ax.set_xticks(range(len(sizes)))
    ax.set_xticklabels(sizes)
    ax.set_ylabel("mean PSNR (dB), W = 16")
    ax.set_title("three scenes at five resolutions", loc="left")
    S.save(fig, path)


# ============================================================================ verification
def verification(path, ev):
    from .diagrams import wire
    fig, ax = S.canvas(17.6, 8.0, scale=0.84)
    vec = ev["vectors"]["sets"]
    kinds = {}
    for e in vec.values():
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    words = sum(e.get("outputs", e["frames"] * e["n"]) for e in vec.values())
    S.box(ax, 6.7, 3.0, 4.2, 2.3, "", fill=S.MEM_FILL, edge=S.MEM_EDGE, lw=1.3, radius=0.1)
    S.label(ax, 8.8, 4.95, "golden vectors", fs=10, color=S.INK, bold=True)
    S.label(ax, 8.8, 4.5, f"{len(vec)} sets, {words:,} output words", fs=7.8, color=S.INK)
    short = {"dct8": "8", "dct2d8": "8 x 8", "dct16": "16", "dct32": "32", "dct64": "64", "dct128": "128"}
    S.label(ax, 8.8, 4.12, "sets per size: " + ", ".join(f"{short.get(k, k)}: {v}" for k, v in kinds.items()),
            fs=6.6, color=S.INK2)
    S.label(ax, 8.8, 3.75, "streamed sets: stim.hex with paused clocks,", fs=7.0, color=S.INK2)
    S.label(ax, 8.8, 3.45, "expect.hex, first output clock in manifest.json", fs=7.0, color=S.INK2)
    gens = [(6.3, "Python bit-accurate models", "core8, core16, dct4 (merged DCT-IV),\ntrot (table units), scalable: write the vectors", S.BF_FILL, S.BF_EDGE),
            (4.25, "Python cycle-accurate models", "pipeline8, pipeline2d, stream: every register,\nshared pipelines, output memory; = bit-accurate", S.BF_FILL, S.BF_EDGE),
            (2.2, "generators (pdct.emit, pdct.rtlgen)", "rtl/gen/*.v, pdct_rot.v, pdct_ss2.v,\nhls pdct_tables.h, matlab pdct_tables.m", S.HL_FILL, S.HL_EDGE)]
    for y, title, sub, fill, edge in gens:
        S.box(ax, 0.3, y - 0.75, 5.0, 1.5, "", fill=fill, edge=edge, lw=1.1, radius=0.08)
        S.label(ax, 2.8, y + 0.38, title, fs=8.6, color=S.INK, bold=True)
        S.label(ax, 2.8, y - 0.22, sub, fs=6.9, color=S.INK2)
    wire(ax, [(5.3, 6.3), (6.0, 6.3), (6.0, 4.7), (6.7, 4.7)], color=S.BF_EDGE, lw=1.3)
    wire(ax, [(5.3, 4.25), (6.7, 4.25)], color=S.BF_EDGE, lw=1.3, ls=(0, (4, 2)))
    cons = [(6.9, "RTL (Verilog)", "rtl/gen: the 16- to 128-point processors;\ncycle-based simulator, every set, clock by clock", "E9 local"),
            (5.1, "RTL in Icarus Verilog / Verilator", "sim/ test benches, the same sets, every word length;\nlint of every top; netlists of FPGA cells", "E9, E11, E14"),
            (3.3, "HLS (C++)", "8-point, 8 x 8 cycle-exact; 16 ... 128 frame functions;\ng++ C simulation (stand-in, official ap_int)", "E10 local; E11 CI"),
            (1.5, "MATLAB", "bit-accurate functions for every size;\nrun_tests.m under Octave", "E11 CI")]
    for y, title, sub, job in cons:
        S.box(ax, 12.5, y - 0.7, 4.9, 1.4, "", fill=S.IO_FILL, edge=S.INK2, lw=1.0, radius=0.08)
        S.label(ax, 12.7, y + 0.38, title, fs=8.4, color=S.INK, bold=True, ha="left")
        S.label(ax, 12.7, y - 0.15, sub, fs=6.8, color=S.INK2, ha="left")
        S.label(ax, 17.25, y + 0.38, job, fs=6.8, color=S.MEM_EDGE, ha="right")
        wire(ax, [(10.9, 4.15), (11.7, 4.15), (11.7, y), (12.5, y)], color=S.MEM_EDGE, lw=1.2)
    wire(ax, [(5.3, 2.2), (12.0, 2.2), (12.0, 6.6), (12.5, 6.6)], color=S.HL_EDGE, lw=1.1)
    wire(ax, [(12.0, 2.2), (12.0, 1.2), (12.5, 1.2)], color=S.HL_EDGE, lw=1.1)
    for y in (4.8, 3.0):
        wire(ax, [(12.0, y), (12.5, y)], color=S.HL_EDGE, lw=1.1)
    S.label(ax, 8.8, 2.42, "generated files", fs=6.8, color=S.HL_EDGE)
    n_ctrl = len(ev["controls"])
    S.label(ax, 8.8, 1.45, f"{n_ctrl} faults injected into the models\neach must make a vector set fail", fs=7.4, color=S.INK2)
    S.label(ax, 8.8, 0.55, "python3 scripts/make_artifact.py --check recomputes every number of the results page; "
            "the projection (E13) is computed, not measured", fs=7.4, color=S.INK)
    ax.set_ylim(0.2, 7.8)
    S.save(fig, path)
