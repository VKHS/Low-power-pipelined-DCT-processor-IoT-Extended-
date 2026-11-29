"""Table rotation units (TROT) of the 32-, 64- and 128-point processors.

A rotation unit of the 8- and 16-point processors serves three or four rotations, each with its
own Gaussian integer a + jb and its own scale-up and scale-down (``rotator``).  The odd halves of
the larger processors need 8, 16 or 32 rotation angles per unit, so the single Gaussian integer
is replaced by a cascade of n elementary Gaussian integers 2^s + j sigma (sigma = +1 or -1):

    radius scale-up   P = U p,  Q = U q                          (shift-add, G guard bits)
    micro-rotations   for i = 0 .. n-1:                           (one shift-add pair each)
                          P <- P - sigma_i rnd(Q, s_i),  Q <- Q + sigma_i rnd(P, s_i)
    radius scale-down X = D P, Y = D Q, rounded once (half to even) back to the word length

The angle of entry k is sum_i sigma_i atan(2^-s_i); its gain U K_n D does not depend on the
directions (K_n = prod_i sqrt(1 + 4^-s_i)), so one scale-up and one scale-down serve the whole
table and only the n direction bits of each entry are stored (a ROM of n bits per entry).
``rnd`` drops the shifted-out bits with the last one as a carry-in (round half up), which an
adder does for free.

Entries that are trivial factors (1 or j) bypass the micro-rotations exactly; a quadrant number q
multiplies by j^q (q = 0, 1, 2: exchange and negate, one negator on the serial stream) before
the micro-rotations, so that they only cover [0, pi/2).

``design_unit`` chooses the directions of every entry by exhaustive search (the best of the 2^n
sequences, not the greedy CORDIC choice), and the scale-up and scale-down with a bound on the
input magnitude so that no node can overflow.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Tuple

import numpy as np

from .fixedpoint import rnd, rne
from .rotator import Terms, apply_terms, csd, value

ROT, PASS, J = "rot", "pass", "j"


@dataclass(frozen=True)
class Entry:
    kind: str                       # "rot" (micro-rotations), "pass" (x 1) or "j" (x j)
    angle: float = 0.0              # target angle (rad) of the complete rotation
    quad: int = 0                   # multiply by j^quad (0, 1, 2) before the micro-rotations
    sigma: Tuple[int, ...] = ()     # directions of the micro-rotations

    def realised(self, shifts) -> float:
        if self.kind == PASS:
            return 0.0
        if self.kind == J:
            return math.pi / 2
        return self.quad * math.pi / 2 + sum(s * math.atan(2.0 ** -sh) for s, sh in zip(self.sigma, shifts))

    def error(self, shifts) -> float:
        return self.realised(shifts) - self.angle


@dataclass(frozen=True)
class CordicSet:
    """Parameters shared by every table unit of one constant set."""
    name: str
    n: int                          # micro-rotations
    G: int                          # guard bits of the micro-rotation datapath
    u_terms: int                    # most terms of a scale-up
    d_terms: int                    # most terms of a scale-down
    d_max_shift: int                # largest shift of a scale-down term

    @property
    def shifts(self) -> Tuple[int, ...]:
        return tuple(range(self.n))

    @property
    def K(self) -> float:
        return float(np.prod([math.sqrt(1.0 + 4.0 ** -s) for s in self.shifts]))


CORDIC_SETS = {
    "paper": CordicSet("paper", n=8, G=4, u_terms=2, d_terms=3, d_max_shift=12),
    "fine": CordicSet("fine", n=16, G=6, u_terms=2, d_terms=6, d_max_shift=20),
}


@dataclass(frozen=True)
class TrotUnit:
    name: str
    gain: float                     # gain the flow graph needs
    U: Terms
    D: Terms
    G: int
    shifts: Tuple[int, ...]
    entries: Tuple[Entry, ...]      # one per complex sample of the unit's period, in stream order
    mag_in: float                   # bound on |input| / 2^(W-1) used for the design

    @property
    def n(self) -> int:
        return len(self.shifts)

    @property
    def E(self) -> int:
        return max(sh for sh, _ in self.D)

    @property
    def K(self) -> float:
        return float(np.prod([math.sqrt(1.0 + 4.0 ** -s) for s in self.shifts]))

    @property
    def realised_gain(self) -> float:
        return value(self.U) * self.K * value(self.D)

    @property
    def gain_error(self) -> float:
        return self.realised_gain / self.gain - 1.0

    @property
    def period(self) -> int:
        return len(self.entries)

    def max_angle_error(self) -> float:
        errs = [abs(e.error(self.shifts)) for e in self.entries if e.kind == ROT]
        return max(errs) if errs else 0.0

    @property
    def quadrants(self) -> int:
        return max(e.quad for e in self.entries)

    def rom_bits(self) -> int:
        """Direction ROM: n direction bits, the quadrant bits and the kind bits per entry."""
        qb = self.quadrants.bit_length()
        kb = 1 if any(e.kind != ROT for e in self.entries) else 0
        return self.period * (self.n + qb + kb)


# ------------------------------------------------------------------------------ design
@lru_cache(maxsize=None)
def _reachable(n: int):
    sig = np.array(list(itertools.product((-1, 1), repeat=n)), dtype=np.int64)
    ang = sig @ np.arctan(2.0 ** -np.arange(n))
    order = np.argsort(ang)
    return ang[order], sig[order]


def best_sigma(theta: float, n: int) -> Tuple[int, ...]:
    """Directions whose angle is closest to ``theta`` (exhaustive over the 2^n sequences)."""
    ang, sig = _reachable(n)
    i = int(np.searchsorted(ang, theta))
    cand = [j for j in (i - 1, i) if 0 <= j < len(ang)]
    j = min(cand, key=lambda k: (abs(ang[k] - theta), tuple(sig[k])))
    return tuple(int(v) for v in sig[j])


def _terms_near(target: float, max_terms: int, max_shift: int, min_shift: int = 0):
    """All sums of up to ``max_terms`` signed powers of two 2^-s (min_shift <= s <= max_shift),
    as (value, terms), sorted by value.  Terms are listed with increasing shift."""
    out = {}
    shifts = range(min_shift, max_shift + 1)
    for k in range(1, max_terms + 1):
        for combo in itertools.combinations(shifts, k):
            for signs in itertools.product((1, -1), repeat=k):
                if signs[0] < 0:
                    continue                      # the largest term is positive
                v = sum(s * 2.0 ** -sh for sh, s in zip(combo, signs))
                if v <= 0:
                    continue
                t = tuple(zip(combo, signs))
                key = round(v, 15)
                if key not in out or len(t) < len(out[key]):
                    out[key] = t
    return sorted((v, t) for v, t in out.items())


@lru_cache(maxsize=None)
def _u_candidates(max_terms: int, max_shift: int):
    return _terms_near(0.0, max_terms, max_shift)


def design_scale(gain: float, K: float, mag_in: float, cs: CordicSet, headroom: float = 0.96):
    """Scale-up U (shifts <= G) and scale-down D for a unit of the given gain.

    The micro-rotation datapath holds |z| U K, which must stay below ``headroom`` of full scale for
    inputs with |z| <= ``mag_in`` (both in units of 2^(W-1)).  Among the admissible U the largest
    is taken (the fewest bits lost), then the D with the smallest gain error."""
    best = None
    for u, ut in _u_candidates(cs.u_terms, cs.G):
        if mag_in * u * K > headroom:
            continue
        if best is None or u > best[0]:
            best = (u, ut)
    u, ut = best
    return ut, best_terms(gain / (u * K), cs.d_terms, cs.d_max_shift)


def best_terms(target: float, max_terms: int, max_shift: int) -> Terms:
    """Closest sum of at most ``max_terms`` signed powers of two 2^-s (0 <= s <= max_shift):
    the canonical signed-digit forms of round(target 2^E) +- 1 for every E, fewest terms first."""
    best = None
    for e in range(0, max_shift + 1):
        for dv in (0, -1, 1):
            v = int(round(target * 2 ** e)) + dv
            if v <= 0:
                continue
            t = tuple(sorted(((e - b, s) for b, s in csd(v)), key=lambda q: q[0]))
            if len(t) > max_terms or min(sh for sh, _ in t) < 0:
                continue
            err = abs(v / 2 ** e / target - 1.0)
            key = (round(err, 14), len(t), e)
            if best is None or key < best[0]:
                best = (key, t)
    return best[1]


def design_unit(name: str, gain: float, angles, mag_in: float, cs: CordicSet,
                bypass: bool = False, quadrants: bool = False) -> TrotUnit:
    """Table unit for the target angles (one per stream position).

    ``bypass``: angles 0 and pi/2 are applied exactly (x 1, x j) instead of by micro-rotations
    (only for gain-1 units).  ``quadrants``: an angle theta >= pi/2 multiplies by j^q first,
    q = floor(theta / (pi/2)), and the micro-rotations cover theta - q pi/2."""
    entries = []
    for th in angles:
        th = float(th)
        if bypass and abs(th) < 1e-12:
            entries.append(Entry(PASS, 0.0))
            continue
        if bypass and abs(th - math.pi / 2) < 1e-12:
            entries.append(Entry(J, th))
            continue
        q = int(math.floor((th + 1e-12) / (math.pi / 2))) if quadrants else 0
        if not quadrants and not -1.7 < th < 1.7:
            raise ValueError(f"angle {th} outside the micro-rotation range")
        entries.append(Entry(ROT, th, q, best_sigma(th - q * math.pi / 2, cs.n)))
    if bypass and abs(gain - 1.0) > 1e-12:
        raise ValueError("bypass entries need a gain-1 unit")
    U, D = design_scale(gain, cs.K, mag_in, cs)
    return TrotUnit(name, gain, U, D, cs.G, cs.shifts, tuple(entries), mag_in)


# ------------------------------------------------------------------------------ arithmetic
PROBE = None          # dict name -> list of node values (``analysis.range_scan``)


def probe(name: str, v) -> None:
    if PROBE is not None:
        PROBE.setdefault(name, []).append(v)


def micro(P, Q, sigma, shifts):
    """The micro-rotation cascade on scaled words (exactly what the datapath computes)."""
    for sg, sh in zip(sigma, shifts):
        if sg > 0:
            P, Q = P - rnd(Q, sh), Q + rnd(P, sh)
        else:
            P, Q = P + rnd(Q, sh), Q - rnd(P, sh)
    return P, Q


def apply_entry(x, y, e: Entry, unit: TrotUnit, tag: str | None = None):
    """One complex sample (x + jy) through entry ``e`` of ``unit`` (bit-accurate).
    ``tag``: name prefix of the probed internal words (micro-rotation datapath)."""
    if e.kind == PASS:
        return x, y
    if e.kind == J:
        return -y, x
    if e.quad == 1:
        x, y = -y, x
    elif e.quad == 2:
        x, y = -x, -y
    P, Q = apply_terms(x, unit.U, unit.G), apply_terms(y, unit.U, unit.G)
    if PROBE is not None and tag:
        probe(tag + ".micro", P)
        probe(tag + ".micro", Q)
        for sg, sh in zip(e.sigma, unit.shifts):
            P, Q = micro(P, Q, (sg,), (sh,))
            probe(tag + ".micro", P)
            probe(tag + ".micro", Q)
    else:
        P, Q = micro(P, Q, e.sigma, unit.shifts)
    s = unit.G + unit.E
    return rne(apply_terms(P, unit.D, unit.E), s), rne(apply_terms(Q, unit.D, unit.E), s)


def widths(w: int, unit: TrotUnit) -> dict:
    """Word lengths inside the unit for W-bit words (sign included), from the design bound."""
    full = 1 << (w - 1)
    rsu = math.ceil(full * unit.mag_in * value(unit.U) * unit.K * 2 ** unit.G * 1.01)
    acc = abs(sum(abs(s) * 2.0 ** -sh for sh, s in unit.D))
    rsd = math.ceil(rsu * acc * 2 ** unit.E)
    return {"micro": rsu.bit_length() + 1, "rsd": rsd.bit_length() + 1}


def report(unit: TrotUnit) -> dict:
    rot = [e for e in unit.entries if e.kind == ROT]
    errs = np.array([e.error(unit.shifts) for e in rot]) if rot else np.zeros(1)
    return {"unit": unit.name, "entries": unit.period, "rotations": len(rot),
            "bypass": unit.period - len(rot), "n": unit.n, "G": unit.G, "E": unit.E,
            "U": value(unit.U), "U_terms": len(unit.U), "D": value(unit.D), "D_terms": len(unit.D),
            "K": unit.K, "gain_needed": unit.gain, "gain": unit.realised_gain,
            "gain_err": unit.gain_error, "max_angle_err": float(np.max(np.abs(errs))),
            "rms_angle_err": float(np.sqrt(np.mean(errs ** 2))), "rom_bits": unit.rom_bits()}
