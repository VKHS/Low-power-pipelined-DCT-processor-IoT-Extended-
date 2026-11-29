"""Projected FPGA figures of the 32-, 64- and 128-point processors (Artix-7 XC7A25T, Vivado 2019.1,
as in Tables 3 and 4 of the paper).  None of these numbers is a measurement: they combine the
paper's measured 8- and 16-point results with the inventory of this repository's RTL
(``inventory``), its cycle-exact latency (``stream``) and its switching activity measured on the
cycle model (``activity``).  Every assumption is a named parameter below; ``sensitivity`` varies
each of them.

Construction (M = 32, 64, 128; W the word length):

resources   the M-point processor = the paper's 16-point processor (its even half, measured:
            468 LUT, 621 FF at WL = 8) + the units it adds (two-thirds of the design at M = 128:
            the stages 1 of 32 ... M points, the DCT-IV units of 16 ... M/2 points, the output
            memory), counted primitive by primitive from the generated RTL.  The 16-point part
            scales with W like this repository's 16-point RTL.  DSP blocks: none (multiplierless).
clock       the new units are pipelined so that no register-to-register path holds more carry
            chains than the paper's rotation units (two chains; the 8-point core's stage 3 has
            three): the critical path stays in the 16-point part, measured at 198 MHz.  Routing
            grows with the placed area: +tau per doubling of the LUT count over the 16-point
            design; wider words add 0.114 ns per four bits on each of the n_chain carry chains.
latency     cycle-exact (``stream.timing``): enabled clocks from x0 to X0; ns at the projected clock.
throughput  one sample per clock in natural order: f Msps (f/M transforms per second).
power       P = P_static + P_16part + P_new.
            P_16part: the paper's 16-point processor (112 mW at 198 MHz, measured) inside the
            M-point one: its dynamic power (112 mW - P_static) splits into a clock share gamma
            (its clocked cells, at every clock) and a switching share (only on the 16/M of the
            clocks on which it is enabled: this repository's switching count of the 16-point part
            inside the M-point design over that of the 16-point design alone), both at f.
            P_new = k f E_new for the units the larger processors add, E_new = clocked cells +
            ratio_tog x bits switched per clock (measured on the cycle model, photograph rows).
            The energy per unit k comes from the paper's 8-point processor (80 mW at 256 MHz),
            whose structure the 8-point core of this repository reproduces; taken from the
            16-point processor instead, k is about three times larger (``validation``: the paper's
            16-point design switches more than the streaming 16-point of this repository), which
            gives the upper end of the power range.
energy      P / f per sample, M P / f per transform; PDP = P x latency in clocks (the paper's
            definition, Table 3: 80 mW x 51 = 4080).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from functools import lru_cache

from . import activity, inventory, stream

# ---------------------------------------------------------------------- measured anchors
PAPER = {
    8: {"lut": 352, "ff": 440, "dsp": 0, "latency": 51, "msps": 154, "mhz": 256, "mw": 80, "pdp": 4080},
    16: {"lut": 468, "ff": 621, "dsp": 0, "latency": 89, "msps": 147, "mhz": 198, "mw": 112, "pdp": 9968},
}
DEVICE = {"part": "XC7A25T", "lut": 14600, "ff": 29200, "bram18": 90, "dsp": 80}


@dataclass(frozen=True)
class Assumptions:
    tau_ns: float = 0.10        # critical-path growth per doubling of the LUT count (routing)
    n_chain: int = 3            # carry chains on the critical path (W scaling)
    t_carry4_ns: float = 0.114  # CARRY4 delay per four bits (Artix-7, -1)
    p_static_mw: float = 50.0   # device static power inside the paper's measured totals
    ratio_tog: float = 30.0     # energy of a switched register bit / clock energy of a cell
    bram_clk_cells: float = 32  # clock load of a RAMB18 port pair in flip-flop equivalents
    data: str = "photo"         # switching measured with photograph rows ("photo") or random data
    anchor: int = 8             # 8: anchored on the paper's 8-point design; 16: on the 16-point


NOMINAL = Assumptions()
RANGES = {"tau_ns": (0.0, 0.25), "p_static_mw": (30.0, 70.0), "ratio_tog": (10.0, 50.0),
          "data": ("photo", "random"), "anchor": (8, 16)}
SAMPLES = 6000


@lru_cache(maxsize=None)
def _activity(M: int, mode: str, w: int, data: str) -> dict:
    src = activity.photo_stream(SAMPLES) if data == "photo" else activity.random_stream(SAMPLES)
    if M == 8:
        a = activity.core8_activity(src, w, mode)
        a.update({"reg_p16": a["reg"], "srl_p16": 0.0, "ram_p16": 0.0, "reg_new": 0.0, "srl_new": 0.0,
                  "ram_new": 0.0, "out": 0.0})
        return a
    return activity.stream_activity(M, src, w, mode)


def _tog(a: dict, part: str) -> float:
    return a[f"reg_{part}"] + a[f"srl_{part}"] + a[f"ram_{part}"]


@lru_cache(maxsize=None)
def _inv(M: int, mode: str, w: int):
    return inventory.inventory(M, mode, w)


def resources(M: int, mode: str = "paper", w: int = 8) -> dict:
    """Projected LUT (logic, memory), FF, BRAM18 and DSP of the M-point processor (M >= 16)."""
    inv = _inv(M, mode, w)
    # the paper's 16-point design (paper's constants, WL = 8), scaled like this repository's
    # 16-point RTL to the word length and constant set
    sub8, subw = _inv(16, "paper", 8)["p16"], _inv(16, mode, w)["p16"]
    s_lut, s_ff = subw.luts / sub8.luts, subw.ff / sub8.ff
    new = inv["new"]
    lut16, ff16 = PAPER[16]["lut"] * s_lut, PAPER[16]["ff"] * s_ff
    return {"lut": lut16 + new.luts, "lut_logic": lut16 + new.lut, "lut_mem": new.lutm,
            "ff": ff16 + new.ff, "bram18": new.bram, "dsp": 0, "carry4_new": new.carry,
            "lut_16part": lut16, "ff_16part": ff16, "lut_new": new.luts, "ff_new": new.ff,
            "inventory_lut": inv["total"].luts, "inventory_ff": inv["total"].ff}


def clock_mhz(M: int, mode: str = "paper", w: int = 8, a: Assumptions = NOMINAL) -> float:
    r = resources(M, mode, w)
    t = 1000.0 / PAPER[16]["mhz"]
    t += a.tau_ns * max(0.0, math.log2(r["lut"] / PAPER[16]["lut"]))
    t += a.t_carry4_ns * a.n_chain * (w - 8) / 4.0
    return 1000.0 / t


def _clocked(M: int, mode: str, w: int, a: Assumptions) -> tuple[float, float]:
    """Clocked cells of (16-point part, new units)."""
    r = resources(M, mode, w)
    new = _inv(M, mode, w)["new"]
    return r["ff_16part"], new.ff + new.lutm + a.bram_clk_cells * new.bram


def energy_per_clock(M: int, mode: str, w: int, a: Assumptions) -> float:
    """Dynamic energy per clock in units of one cell's clock energy."""
    act = _activity(M, mode, w, a.data)
    c16, cnew = _clocked(M, mode, w, a)
    tog = _tog(act, "p16") + _tog(act, "new") + act.get("out", 0.0)
    return c16 + cnew + a.ratio_tog * tog


def _anchor_energy(n: int, mode: str, a: Assumptions) -> float:
    """E of a measured processor of the paper: its flip-flops and this repository's switching
    count of the same design (paper's constants, WL = 8)."""
    act = _activity(n, "paper", 8, a.data)
    tog = _tog(act, "p16") + _tog(act, "new") + act.get("out", 0.0)
    return PAPER[n]["ff"] + a.ratio_tog * tog


def k_fj(n: int, a: Assumptions = NOMINAL) -> float:
    """Dynamic energy per unit of E (fJ) implied by the measured processor n of the paper."""
    return (PAPER[n]["mw"] - a.p_static_mw) / (PAPER[n]["mhz"] * _anchor_energy(n, "paper", a)) * 1e6


def power_parts(M: int, mode: str = "paper", w: int = 8, a: Assumptions = NOMINAL,
                f_mhz: float | None = None) -> dict:
    f = clock_mhz(M, mode, w, a) if f_mhz is None else f_mhz
    act = _activity(M, mode, w, a.data)
    act16 = _activity(16, "paper", 8, a.data)
    t16 = _tog(act16, "p16") + _tog(act16, "new") + act16.get("out", 0.0)
    gamma = PAPER[16]["ff"] / (PAPER[16]["ff"] + a.ratio_tog * t16)
    r = resources(M, mode, w)
    s_ff = r["ff_16part"] / PAPER[16]["ff"]
    p16 = (PAPER[16]["mw"] - a.p_static_mw) * (f / PAPER[16]["mhz"]) * (
        gamma * s_ff + (1.0 - gamma) * _tog(act, "p16") / t16)
    c16, cnew = _clocked(M, mode, w, a)
    e_new = cnew + a.ratio_tog * (_tog(act, "new") + act.get("out", 0.0))
    p_new = k_fj(a.anchor, a) * 1e-6 * f * e_new
    return {"static": a.p_static_mw, "p16part": p16, "new": p_new, "gamma": gamma, "e_new": e_new,
            "total": a.p_static_mw + p16 + p_new}


def power_mw(M: int, mode: str = "paper", w: int = 8, a: Assumptions = NOMINAL, f_mhz: float | None = None) -> float:
    return power_parts(M, mode, w, a, f_mhz)["total"]


def project(M: int, mode: str = "paper", w: int = 8, a: Assumptions = NOMINAL) -> dict:
    r = resources(M, mode, w)
    f = clock_mhz(M, mode, w, a)
    p = power_mw(M, mode, w, a)
    lat = stream.timing(M, mode)["latency"]
    return {"M": M, "mode": mode, "w": w, "lut": r["lut"], "lut_logic": r["lut_logic"], "lut_mem": r["lut_mem"],
            "ff": r["ff"], "bram18": r["bram18"], "dsp": 0, "mhz": f, "msps": f, "latency": lat,
            "latency_ns": lat * 1000.0 / f, "mw": p, "pdp": p * lat, "nj_per_sample": p / f,
            "nj_per_transform": p * M / f, "transforms_per_s": f * 1e6 / M,
            "lut_pct": 100.0 * r["lut"] / DEVICE["lut"], "ff_pct": 100.0 * r["ff"] / DEVICE["ff"]}


def _variants():
    """Every corner of the assumption ranges (one parameter at a time and all extremes)."""
    keys = list(RANGES)
    import itertools
    for vals in itertools.product(*(RANGES[k] for k in keys)):
        yield replace(NOMINAL, **dict(zip(keys, vals)))


def bounds(M: int, mode: str = "paper", w: int = 8) -> dict:
    """Low and high of each projected figure over all combinations of the assumption ranges."""
    lo, hi = {}, {}
    for a in _variants():
        p = project(M, mode, w, a)
        for k in ("mhz", "mw", "latency_ns", "pdp", "nj_per_sample", "nj_per_transform"):
            lo[k] = min(lo.get(k, math.inf), p[k])
            hi[k] = max(hi.get(k, -math.inf), p[k])
    r = resources(M, mode, w)
    # resources: +-15 % on the counted new units (mapping uncertainty)
    for k, base, new in (("lut", r["lut_16part"], r["lut_new"]), ("ff", r["ff_16part"], r["ff_new"])):
        lo[k], hi[k] = base + 0.85 * new, base + 1.15 * new
    return {"low": lo, "high": hi}


def sensitivity(M: int = 128, mode: str = "paper", w: int = 8) -> list[dict]:
    """Projected clock and power when one assumption moves to the ends of its range."""
    base = project(M, mode, w)
    rows = []
    for k, vals in RANGES.items():
        for v in vals:
            p = project(M, mode, w, replace(NOMINAL, **{k: v}))
            rows.append({"parameter": k, "value": v, "mhz": p["mhz"], "mw": p["mw"],
                         "d_mhz": p["mhz"] - base["mhz"], "d_mw": p["mw"] - base["mw"]})
    return rows


def validation(a: Assumptions = NOMINAL) -> dict:
    """Cross-check of the two anchors: each measured processor predicted from the other, and the
    energy per unit of E (fJ) that each implies."""
    e8, e16 = _anchor_energy(8, "paper", a), _anchor_energy(16, "paper", a)
    ps = a.p_static_mw
    k8 = (PAPER[8]["mw"] - ps) / (PAPER[8]["mhz"] * e8) * 1e6       # fJ per unit per clock
    k16 = (PAPER[16]["mw"] - ps) / (PAPER[16]["mhz"] * e16) * 1e6
    return {"E8": e8, "E16": e16, "fJ_per_unit_8": k8, "fJ_per_unit_16": k16, "ratio_16_to_8": k16 / k8,
            "pJ_per_switched_bit_8": k8 * a.ratio_tog / 1000, "pJ_per_switched_bit_16": k16 * a.ratio_tog / 1000,
            "p16_from_8_mw": ps + k8 * 1e-6 * PAPER[16]["mhz"] * e16, "p16_measured_mw": PAPER[16]["mw"],
            "p8_from_16_mw": ps + k16 * 1e-6 * PAPER[8]["mhz"] * e8, "p8_measured_mw": PAPER[8]["mw"],
            "inventory_8_lut": _inv(8, "paper", 8)["total"].luts, "inventory_8_ff": _inv(8, "paper", 8)["total"].ff,
            "inventory_16_lut": _inv(16, "paper", 8)["total"].luts, "inventory_16_ff": _inv(16, "paper", 8)["total"].ff}


def table(mode: str = "paper", w: int = 8) -> list[dict]:
    rows = []
    for M in (32, 64, 128):
        p = project(M, mode, w)
        b = bounds(M, mode, w)
        p["low"], p["high"] = b["low"], b["high"]
        rows.append(p)
    return rows
