"""Odd halves of the 32-, 64- and 128-point processors: DCT-IV of N = 16, 32, 64 points.

The M-point processor splits after its first stage into the even outputs, the M/2-point processor
on s(n) = x(n) + x(M-1-n) halved, and the odd outputs, a DCT-IV of d(n) = x(n) - x(M-1-n) of
N = M/2 points, which this module computes the way the paper's 16-point processor computes its
DCT-IV of eight points (``core16``), generalised:

    c_m = d(2m) - j d(N-1-2m)                                 m = 0 .. N/2-1, Q = N/4
    stage A    A0_m, A1_m = (c_m  +-  e^{j pi/4} c_{m+Q}) / 4     (pi/4 butterflies; the same
               rounding steps as stages 2 and 3 of the 16-point processor's odd half)
    unit A     B0_m = sqrt2 e^{j pi m/N} A0_m,  B1_m = sqrt2 e^{j 5pi m/N} A1_m
               (table unit: the input twiddle merged with the twiddle of the first split)
    FFT        Q-point radix-2 decimation-in-frequency FFT (inverse kernel) of B0 and of B1,
               each stage (a + b)/2, (a - b)/2 with von Neumann rounding; twiddles
               W_4 = {1, j}: exchange and negate; W_8: pi/4 unit; W_16: table unit
    unit P     W_l = e^{j pi (4l+1)/(4N)} F_l                  (table unit, N/2 angles)
    outputs    Y(2l) = Re W_l,  Y(N-1-2l) = Im W_l

with l = 2 l1 + l2 for the l1-th output of the FFT of B_{l2} (bit-reversed order).  Unit A's
angles reach 5 pi/4, so it multiplies by j or -1 before its micro-rotations.  The result is
sqrt2/N times the unnormalised DCT-IV, which is what the M-point processor needs for its
outputs to be the orthonormal DCT divided by sqrt(M/4).

Every |intermediate| stays below 0.93 of full scale: |A| <= 0.652, the FFT halves, the twiddles and
unit P keep the magnitude, and the table units keep |z| U K_n below 0.96 inside.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional, Tuple

import numpy as np

from .fixedpoint import rno
from .rotator import MODES, apply_terms
from .trot import CORDIC_SETS, J, PASS, ROT, TrotUnit, apply_entry, design_unit, probe

MAG_A = 0.652          # bound on |A0|, |A1| (units of full scale): input of unit A
MAG_B = 0.93           # bound on every complex word after unit A (FFT, twiddles, unit P)

# kinds of the fixed pi/4 twiddle unit
P4_PASS, P4_ROT, P4_J, P4_JROT, P4_CONJ = "pass", "w8", "j", "jw8", "w8c"


@dataclass(frozen=True)
class FftStage:
    span: int                              # butterfly distance in complex samples
    twiddle: str                           # "none", "triv", "p4", "trot"
    table: Tuple[str, ...] = ()            # triv / p4: kind per position of the block
    unit: Optional[TrotUnit] = None        # trot


@dataclass(frozen=True)
class Dct4Plan:
    N: int
    mode: str
    ss2: tuple                             # sqrt(2)/2 constant of the constant set
    unit_a: TrotUnit
    stages: Tuple[FftStage, ...]
    unit_p: TrotUnit
    post_l: Tuple[int, ...]                # l of every position of the FFT output stream

    @property
    def Q(self) -> int:
        return self.N // 4

    @property
    def S2(self) -> int:
        return max(sh for sh, _ in self.ss2)

    def trot_units(self):
        out = [self.unit_a]
        out += [s.unit for s in self.stages if s.twiddle == "trot"]
        return out + [self.unit_p]


def bitrev(i: int, bits: int) -> int:
    return int(format(i, f"0{bits}b")[::-1], 2) if bits else 0


@lru_cache(maxsize=None)
def plan(N: int, mode: str) -> Dct4Plan:
    if N < 16 or N & (N - 1):
        raise ValueError("generic DCT-IV units are built for N = 16, 32, 64, ...")
    cs = CORDIC_SETS[mode]
    Q = N // 4
    qb = Q.bit_length() - 1
    angles_a = [math.pi * m / N for m in range(Q)] + [5 * math.pi * m / N for m in range(Q)]
    unit_a = design_unit(f"A{N}", math.sqrt(2.0), angles_a, MAG_A, cs, quadrants=True)
    stages = []
    for s in range(1, qb + 1):
        span = Q >> s
        L = 2 * span                          # block length of this stage
        if s == qb:
            stages.append(FftStage(span, "none"))
            continue
        ms = [p - span if p >= span else None for p in range(L)]
        if L == 4:
            table = tuple(PASS if m in (None, 0) else J for m in ms)
            stages.append(FftStage(span, "triv", table))
        elif L == 8:
            kinds = {None: P4_PASS, 0: P4_PASS, 1: P4_ROT, 2: P4_J, 3: P4_JROT}
            stages.append(FftStage(span, "p4", tuple(kinds[m] for m in ms)))
        else:
            ang = [0.0 if m is None else 2 * math.pi * m / L for m in ms]
            u = design_unit(f"T{N}.{L}", 1.0, ang, MAG_B, cs, bypass=True, quadrants=True)
            stages.append(FftStage(span, "trot", unit=u))
    post_l = []
    for p in range(2 * Q):
        l2, q = divmod(p, Q)
        post_l.append(2 * bitrev(q, qb) + l2)
    angles_p = [math.pi * (4 * l + 1) / (4 * N) for l in post_l]
    unit_p = design_unit(f"P{N}", 1.0, angles_p, MAG_B, cs)
    return Dct4Plan(N, mode, MODES[mode].ss2, unit_a, tuple(stages), unit_p, tuple(post_l))


# ------------------------------------------------------------------------------ building blocks
def ss2(v, ss2_terms, extra: int = 0):
    """v sqrt(2)/2 2^-extra with von Neumann rounding (the constant of the 8-point stage 3)."""
    s2 = max(sh for sh, _ in ss2_terms)
    return rno(apply_terms(v, ss2_terms, s2), s2 + extra)


def stage_a(c_re, c_im, ss2_terms, tag: str = "A"):
    """pi/4 butterflies of the first split: lists of length N/2 -> (A0, A1), each Q (re, im) pairs.

    First half: c / 4 by two von Neumann halvings; second half: e = c / 2, then
    e^{j pi/4} e / 2 = (sqrt2/2)(e_re - e_im) / 2 + j (sqrt2/2)(e_re + e_im) / 2; then an exact
    butterfly.  (For N = 8 this is exactly stages 2 and 3 of the 16-point processor's odd half.)"""
    Q = len(c_re) // 2
    a0, a1 = [], []
    for m in range(Q):
        g_re, g_im = rno(rno(c_re[m], 1), 1), rno(rno(c_im[m], 1), 1)
        e_re, e_im = rno(c_re[m + Q], 1), rno(c_im[m + Q], 1)
        u1, u2 = e_re - e_im, e_re + e_im
        h_re, h_im = ss2(u1, ss2_terms, 1), ss2(u2, ss2_terms, 1)
        a0.append((g_re + h_re, g_im + h_im))
        a1.append((g_re - h_re, g_im - h_im))
        for v in (u1, u2):
            probe(tag + ".wide", v)
        for v in (g_re, g_im, h_re, h_im) + a0[-1] + a1[-1]:
            probe(tag + ".word", v)
    return a0, a1


def p4_apply(x, y, kind: str, ss2_terms):
    """Fixed twiddle unit of the W_8 stages: x 1, e^{j pi/4}, j, e^{j 3pi/4} (bit-accurate)."""
    if kind == P4_PASS:
        return x, y
    if kind == P4_J:
        return -y, x
    if kind == P4_CONJ:
        return ss2(x + y, ss2_terms), ss2(y - x, ss2_terms)
    re, im = ss2(x - y, ss2_terms), ss2(x + y, ss2_terms)
    return (re, im) if kind == P4_ROT else (-im, re)


def twiddle(z, stage: FftStage, pos: int, ss2_terms, tag: str = "T"):
    x, y = z
    if stage.twiddle == "none":
        return z
    if stage.twiddle == "triv":
        return (x, y) if stage.table[pos] == PASS else (-y, x)
    if stage.twiddle == "p4":
        probe(tag + ".wide", x - y)
        probe(tag + ".wide", x + y)
        return p4_apply(x, y, stage.table[pos], ss2_terms)
    return apply_entry(x, y, stage.unit.entries[pos], stage.unit, tag)


def fft_dif(block, stages, ss2_terms, tag: str = "F"):
    """Q-point radix-2 DIF FFT (inverse kernel) of a list of (re, im); output in bit-reversed
    order, every butterfly (a + b)/2, (a - b)/2 with von Neumann rounding."""
    z = list(block)
    Q = len(z)
    for si, st in enumerate(stages, start=1):
        sp = st.span
        L = 2 * sp
        out = [None] * Q
        for b0 in range(0, Q, L):
            for i in range(sp):
                a, b = z[b0 + i], z[b0 + i + sp]
                out[b0 + i] = (rno(a[0] + b[0], 1), rno(a[1] + b[1], 1))
                out[b0 + i + sp] = (rno(a[0] - b[0], 1), rno(a[1] - b[1], 1))
        z = [twiddle(out[p], st, p % L, ss2_terms, f"{tag}.t{si}") for p in range(Q)]
        for p in range(Q):
            probe(f"{tag}.s{si}.word", out[p][0])
            probe(f"{tag}.s{si}.word", out[p][1])
            probe(f"{tag}.t{si}.word", z[p][0])
            probe(f"{tag}.t{si}.word", z[p][1])
    return z


def dct4_fixed(d, N: int, mode: str, trace: dict | None = None):
    """DCT-IV unit of N >= 16 points on a list of N words (arrays allowed) -> list of N outputs
    (sqrt2/N times the unnormalised DCT-IV, F fraction bits like the inputs)."""
    pl = plan(N, mode)
    Q = pl.Q
    c_re = [d[2 * m] for m in range(N // 2)]
    c_im = [-d[N - 1 - 2 * m] for m in range(N // 2)]
    tg = f"dct4_{N}"
    a0, a1 = stage_a(c_re, c_im, pl.ss2, tg + ".A")
    stream = a0 + a1
    b = [apply_entry(z[0], z[1], pl.unit_a.entries[p], pl.unit_a, tg + ".uA") for p, z in enumerate(stream)]
    for z in b:
        probe(tg + ".uA.word", z[0])
        probe(tg + ".uA.word", z[1])
    f = fft_dif(b[:Q], pl.stages, pl.ss2, tg + ".F") + fft_dif(b[Q:], pl.stages, pl.ss2, tg + ".F")
    y = [None] * N
    w = []
    for p, z in enumerate(f):
        re, im = apply_entry(z[0], z[1], pl.unit_p.entries[p], pl.unit_p, tg + ".uP")
        probe(tg + ".uP.word", re)
        probe(tg + ".uP.word", im)
        l = pl.post_l[p]
        y[2 * l], y[N - 1 - 2 * l] = re, im
        w.append((re, im))
    if trace is not None:
        trace.update({"stage_a": stream, "unit_a": b, "fft": f, "unit_p": w})
    return y


def output_index(N: int, mode: str):
    """(re index, im index) of Y for every position of unit P's output stream."""
    pl = plan(N, mode)
    return [(2 * l, N - 1 - 2 * l) for l in pl.post_l]
