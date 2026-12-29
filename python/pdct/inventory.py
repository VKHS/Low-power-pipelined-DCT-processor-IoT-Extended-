"""Resource inventory of every processor (8 to 128 points), register by register and adder by adder,
mapped to Xilinx 7-series primitives with the rules that Vivado applies to this RTL:

    adder / subtractor, n bits     n LUT6 + ceil(n/4) CARRY4 (a 2:1 operand multiplexer and the
                                   add/subtract control sit in the same LUT6; a one-bit carry-in
                                   - the micro-rotation rounding - is the CARRY4 input)
    sum of T shifted terms         a tree of ceil((T-1)/2) ternary adders (one carry chain each)
    multiplexer, k inputs, n bits  k = 2: n/2 LUT6 (two 2:1 per LUT6_2), k <= 4: n, k <= 8: 2n
                                   (+ MUXF7), k <= 16: 4n
    register bit                   one flip-flop (FDRE)
    delay line of L words, no reset  n SRLC32E per 32 stages of L - 1 (LUTs used as memory) and
                                   n flip-flops for the last stage; L <= 2: flip-flops
    single-port memory, D words    n LUT6 per 64 words (RAM64X1S / RAM32X1S), asynchronous read
    simple dual-port memory        RAM64M (64 x 3 per 4 LUTs) up to 4 kbit, else RAMB18E1
    ROM, E entries, b bits         b LUT6 per 64 entries
    counter, b bits                b LUTs + b flip-flops + carry

The 8-point core (``rtl/pdct8_*.v``) resets its delay lines, so they stay flip-flops (as in the
paper's 8-point design, whose 440 flip-flops are close to the 408 of this core at WL = 8).  The
generated 16- to 128-point RTL does not reset data registers, so its delay lines are SRLs and its
memories are distributed RAM.

``inventory(M, mode, w)`` returns one row per unit and the totals; ``projection`` turns them into
projected FPGA figures.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import dct4 as d4
from . import rotator, stream
from .core16 import MODES16
from .rotator import MODES, csd
from .trot import ROT
from .trot import widths as trot_widths


@dataclass
class Res:
    lut: float = 0.0        # LUTs as logic
    lutm: float = 0.0       # LUTs as memory (SRL, distributed RAM)
    ff: float = 0.0
    carry: float = 0.0      # CARRY4
    bram: float = 0.0       # RAMB18E1
    adders: int = 0         # carry-chain adders / subtractors
    adder_bits: int = 0
    mem_bits: int = 0       # bits held in SRL / LUTRAM / BRAM

    def __add__(self, o: "Res") -> "Res":
        return Res(*(getattr(self, k) + getattr(o, k) for k in self.__dataclass_fields__))

    def scale(self, k: float) -> "Res":
        return Res(*(getattr(self, f) * k for f in self.__dataclass_fields__))

    @property
    def luts(self) -> float:
        return self.lut + self.lutm


def adder(n: int, k: int = 1) -> Res:
    return Res(lut=n * k, carry=math.ceil(n / 4) * k, adders=k, adder_bits=n * k)


def shift_add(n: int, terms: int) -> Res:
    chains = math.ceil(max(terms - 1, 0) / 2)
    return adder(n, chains) if chains else Res()


def mux(n: int, k: int) -> Res:
    if k <= 1:
        return Res()
    if k == 2:
        return Res(lut=math.ceil(n / 2))
    if k <= 4:
        return Res(lut=n)
    if k <= 8:
        return Res(lut=2 * n)
    return Res(lut=4 * n * math.ceil(k / 16))


def reg(n: int) -> Res:
    return Res(ff=n)


def counter(b: int) -> Res:
    return Res(lut=b, ff=b, carry=math.ceil(b / 4))


def srl(length: int, n: int) -> Res:
    if length <= 2:
        return reg(length * n)
    return Res(lutm=n * math.ceil((length - 1) / 32), ff=n, mem_bits=(length - 1) * n)


def ram_sp(depth: int, n: int) -> Res:
    return Res(lutm=n * math.ceil(depth / 64), mem_bits=depth * n)


def ram_sdp(depth: int, n: int) -> Res:
    bits = depth * n
    if bits > 4096:
        return Res(bram=math.ceil(bits / 18432), mem_bits=bits)
    return Res(lutm=4 * math.ceil(n / 3) * math.ceil(depth / 64), mem_bits=bits)


def rom(entries: int, bits: int) -> Res:
    return Res(lut=bits * math.ceil(entries / 64))


def ctrl(luts: int) -> Res:
    return Res(lut=luts)


def clog2(v: int) -> int:
    return max(1, math.ceil(math.log2(v))) if v > 1 else 1


def nterms(t) -> int:
    return len(t)


# ============================================================================== 8-point core
def core8(w: int, mode: str) -> list[tuple[str, Res]]:
    """rtl/pdct8_core.v: stages 1-4 (registers reset, delay lines as flip-flops)."""
    m = MODES[mode]
    wid = rotator.widths(w, m)
    WP, WR, WY = wid["rsu"], wid["rot"], wid["rsd"]
    S2 = m.S2
    rows = []
    rows.append(("stage 1", counter(3) + reg(7 * w) + reg(3 * w) + adder(w, 2) + mux(w, 3) + mux(w, 3)
                 + ctrl(3)))
    rows.append(("stage 2", counter(3) + reg(4 * w) + reg(w) + adder(w, 2) + mux(w, 2) + mux(w, 2) + ctrl(2)))
    ss2 = shift_add(w + S2 + 1, nterms(m.ss2)) + adder(w)
    rows.append(("stage 3", counter(3) + reg(2 * w) + reg(3 * w) + ss2 + mux(w, 2) + adder(w, 2)
                 + mux(w, 4) + mux(w, 2) + ctrl(3)))
    rot = Res()
    for comp in range(2):                         # re and im
        rot += mux(WP, len(m.rotations))
        for r in m.rotations.values():
            rot += shift_add(WP, len(r.rsu))
            nre = len(csd(r.a)) + len(csd(r.b))
            rot += shift_add(WR, nre)
            rot += shift_add(WY, len(r.rsd_re))
        rot += mux(WR, len(m.rotations)) + mux(WY, len(m.rotations)) + adder(w)
    rows.append(("stage 4", counter(3) + reg(9 * w) + reg(8 * w) + reg(w) + mux(w, 6) + mux(w, 2)
                 + reg(2 * WP + 2 * WR + 2 * w + 4) + rot + ctrl(4)))
    rows.append(("valid, index", counter(5) + reg(3) + ctrl(2)))
    return rows


# ============================================================================== new elements
def e_fold(M: int, w: int) -> Res:
    N, AB, PB = M // 2, clog2(M // 2), clog2(M)
    return (counter(PB) + reg(1 + AB + w + 2) + adder(AB) + mux(AB, 2) + adder(w + 1, 2)
            + mux(w, 2) + mux(w, 2) + ram_sp(N, w) + ctrl(3))


def e_prea(e, w: int, mode: str) -> Res:
    S2 = MODES[mode].S2
    PB = clog2(e.period)
    return (counter(PB) + reg(3 * w + w + 1 + 1 + w) + adder(w + 1) + shift_add(w + S2 + 2, nterms(MODES[mode].ss2))
            + adder(w) + mux(w, 2) + mux(w, 2) + ctrl(2))


def e_sdf(e, w: int) -> Res:
    PB = clog2(e.period)
    return counter(PB) + srl(e.L, w) + reg(w) + adder(w + 1, 2) + mux(w, 2) + mux(w, 2)


def e_pair(e, w: int, mode: str) -> Res:
    PB = clog2(e.period)
    uses_k = any(k not in (d4.P4_PASS, d4.P4_J) for k in e.kinds)
    r = counter(PB) + reg(2 * w + w + 1 + 1 + w) + rom(len(e.kinds), 3) + adder(w + 1) + mux(w + 1, 3)
    if uses_k:
        S2 = MODES[mode].S2
        r += shift_add(w + S2 + 2, nterms(MODES[mode].ss2)) + adder(w) + mux(w, 2)
    return r + ctrl(1)


def e_gauss4(e, w: int, mode: str) -> Res:
    m = MODES16[mode]["A"]
    wid = rotator.widths(w, m)
    WP, WR, WY = wid["rsu"], wid["rot"], wid["rsd"]
    r = counter(3) + reg(2 * WP + 2 * WR + w) + mux(WP, 4)
    for rot in e.rots:
        r += shift_add(WP, len(rot.rsu))
    for comp in range(2):
        for rot in e.rots:
            r += shift_add(WR, len(csd(rot.a)) + len(csd(rot.b)))
        r += mux(WR, 4)
    for rot in e.rots:
        r += shift_add(WY, len(rot.rsd_re)) + shift_add(WY, len(rot.rsd_im))
    return r + mux(WY, 8) + adder(w) + ctrl(3)


def e_trot(e, w: int) -> Res:
    u = e.u
    PB = clog2(e.period)
    tw = trot_widths(w, u)
    WC, WD = tw["micro"], tw["rsd"]
    r = (counter(PB) + reg(3 * w + 3 * WC + w) + rom(u.period, 2) + adder(w) + mux(w, 5)
         + shift_add(WC, len(u.U)) + mux(WD, 2) + shift_add(WD, len(u.D)) + adder(w) + adder(PB) + ctrl(2))
    if e.bypass:
        r += srl(u.n + 2, w) + rom(u.period, 1) + mux(w, 2)
    return r


def e_cordic(c, w: int) -> Res:
    n = c.n
    u = c.clients[0].u
    WC = trot_widths(w, u)["micro"]
    r = Res()
    for _ in range(n):
        r += reg(2 * WC) + adder(WC, 2)
    r += reg(n * (n - 1) // 2)                               # direction bits travel with the pair
    for cl in c.clients:
        r += rom(cl.u.period, n) + adder(clog2(cl.period))   # stage-0 ROM, its address
    if len(c.clients) == 2:
        r += mux(2 * WC, 2) + mux(n, 2)
    else:
        r += reg(n - 1)                                      # stage-valid shift register
    return r


def leaf_rows(name: str, leaf, w: int, mode: str) -> list[tuple[str, Res]]:
    rows = []
    for e in leaf.elems:
        t = type(e).__name__
        if t == "PreA":
            rows.append((f"{name} stage A input", e_prea(e, w, mode)))
        elif t == "Sdf":
            rows.append((f"{name} butterfly span {e.L // 2}", e_sdf(e, w)))
        elif t == "Pair":
            rows.append((f"{name} twiddles ({len(e.kinds)})", e_pair(e, w, mode)))
        elif t == "Gauss4":
            rows.append((f"{name} rotation unit (O1-O4)", e_gauss4(e, w, mode)))
        elif t == "Trot":
            rows.append((f"{name} table unit {e.u.name}", e_trot(e, w)))
        elif t == "Delay":
            rows.append((f"{name} parity register", reg(w)))
    for i, c in enumerate(leaf.cordics):
        rows.append((f"{name} micro-rotation pipeline {i} ({len(c.clients)} unit{'s' if len(c.clients) > 1 else ''})",
                     e_cordic(c, w)))
    return rows


def inventory(M: int, mode: str = "paper", w: int = 8) -> dict:
    """Rows (unit, resources) and totals of the M-point processor (M = 8 ... 128)."""
    if M == 8:
        rows = core8(w, mode)
    else:
        pr = stream.Processor(M, w, mode)
        tm = stream.timing(M, mode)
        rows = []

        def walk(node):
            fold = node.obj
            rows.append((f"stage 1 of {fold.M} (fold)", e_fold(fold.M, w)))
            for child in node.children:
                if child.kind == "fold":
                    walk(child)
                elif isinstance(child.obj, stream.Dct8Leaf):
                    for nm, r in core8(w, mode):
                        rows.append((f"8-point core {nm}", r))
                else:
                    rows.extend(leaf_rows(f"DCT-IV {child.obj.frame}", child.obj, w, mode))
        walk(pr.root)
        B, R0 = tm["banks"], tm["R0"]
        KB, BB = clog2(M), clog2(B)
        out = Res()
        for name, nd in pr.leaves.items():
            leaf = nd.obj
            start = stream.leaf_start(leaf)
            PBf = clog2(leaf.frame)
            out += counter(clog2(start + 1)) + reg(1) + counter(PBf) + counter(BB) + ctrl(2)
            if not isinstance(leaf, stream.Dct8Leaf):
                out += rom(leaf.frame, PBf)
        out += mux(clog2(B * M) + w, len(pr.leaves)) + ctrl(len(pr.leaves))
        out += ram_sdp(B * M, w) + reg(w + KB) + counter(clog2(R0 + 1)) + reg(2) + counter(KB) + counter(BB)
        rows.append((f"output memory ({B} frames) and write ports", out))
    tot, p16 = Res(), Res()
    for n, r in rows:
        tot += r
        if part_of(n) == "p16":
            p16 += r
    return {"M": M, "mode": mode, "w": w, "rows": [(n, r) for n, r in rows], "total": tot,
            "p16": p16, "new": Res(*(getattr(tot, k) - getattr(p16, k) for k in tot.__dataclass_fields__))}


def part_of(row: str) -> str:
    """``p16``: the 16-point processor (its stage 1, the 8-point core, the 8-point DCT-IV unit);
    ``new``: what the 32-, 64- and 128-point processors add (and every output memory)."""
    if row.startswith(("8-point core", "DCT-IV 8 ", "stage 1 of 16 ")) or row in [n for n, _ in core8(8, "paper")]:
        return "p16"
    return "new"


def summary(M: int, mode: str = "paper", w: int = 8) -> dict:
    t = inventory(M, mode, w)["total"]
    return {"M": M, "mode": mode, "w": w, "lut_logic": round(t.lut), "lut_mem": round(t.lutm),
            "lut": round(t.luts), "ff": round(t.ff), "carry4": round(t.carry), "bram18": t.bram,
            "adders": t.adders, "adder_bits": t.adder_bits, "mem_bits": t.mem_bits}
