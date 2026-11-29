"""Cycle-accurate model of the streaming M-point processors (M = 16, 32, 64, 128), register for
register.  ``rtlgen`` writes the Verilog from the same element list, with the same registers.

Interface: one input word per enabled clock, frames of M samples back to back in natural order;
one output word per enabled clock in natural order X0 .. X(M-1), LATENCY enabled clocks after x0.
Every register advances only on an enabled clock, so the input may pause anywhere.

The processor is a tree:

    FOLD_M   stage 1: an M/2-word single-port memory (read before write at one address per clock)
             pairs x(n) with x(M-1-n).  In the second half of a frame it sends s(n)/2 on at once
             (n = M/2-1 down to 0: the even child gets its frame reversed) and writes d(n) where
             x(n) was; in the first half of the next frame the d(n) leave while the new samples
             take their places.  The address map alternates between identity and
             p -> (p even ? p : M/2 - p), so the d(n) leave in pair order
             d(0), -d(N-1), d(2), -d(N-3), ...: real and imaginary part of c_m, word by word.
             Its output register drives the even child (s part) or the odd child (d part):
             each child's clock enable is the parent's enable and the part select, so exactly
             one leaf is enabled per clock.
    even     FOLD_{M/2} (reversed input: the subtraction order is swapped) ... down to FOLD_16,
             whose even child is the paper's 8-point pipeline (``pipeline8``) with the scale-down
             signs of COR.1 and COR.3 inverted (a reversed frame negates the odd outputs).
    odd      DCT-IV units: the paper's folded unit for 8 points, ``dct4`` units for 16, 32, 64,
             built from the real-serial elements below (complex numbers travel as re, im on
             consecutive clocks).
    output   every leaf writes its words into an output memory at their final index; the memory
             is read in natural order (``OutBuf``).

Elements (all clocked by their leaf's enable; ``tick`` returns the output register of the clock,
then advances the registers):

    PreA     stage A input: c/4 on the first half, (sqrt2/2)(e_re -+ e_im)/2 on the second
    Sdf      single-path delay-feedback butterfly on a real-serial stream (exact or halving)
    Gauss4   the paper's shared rotation unit of the 8-point DCT-IV (Table 2 constants)
    Trot     table rotation unit: quadrant, scale-up, n micro-rotations, scale-down
    P4, Triv fixed twiddle units (x 1, j, e^{j pi/4}, e^{j 3pi/4}, e^{-j pi/4})
"""
from __future__ import annotations

from dataclasses import dataclass

from . import dct4 as d4
from . import pipeline8
from .core16 import MODES16
from .core8 import Config
from .fixedpoint import rne, rno
from .rotator import MODES, Mode, Rotation, apply_terms, gauss, rsd, rsu
from .trot import J, PASS, ROT, TrotUnit, micro


def neg_terms(t):
    return tuple((sh, -s) for sh, s in t)


def reversed_mode8(mode: str) -> Mode:
    """8-point constants for a reversed input frame: COR.1 and COR.3 outputs negated."""
    m = MODES[mode]
    rots = {}
    for k, r in m.rotations.items():
        if k in (1, 3):
            r = Rotation(r.k, r.angle, r.gain, r.a, r.b, r.rsu, neg_terms(r.rsd_re), neg_terms(r.rsd_im),
                         r.inputs, r.outputs)
        rots[k] = r
    return Mode(m.name + "-rev", m.ss2, rots)


# ============================================================================== elements
class Element:
    latency = 0
    period = 1

    def __init__(self, off: int):
        self.off = off                       # leaf clock of the first word of its first frame
        self.ph = (-off) % self.period

    def advance(self):
        self.ph = (self.ph + 1) % self.period


class Fold(Element):
    """Stage 1 of an M-point (sub)processor."""

    def __init__(self, M: int, rev: bool):
        self.M, self.N, self.rev = M, M // 2, rev
        self.period = M
        super().__init__(0)
        self.ram = [0] * self.N
        self.f = 0
        self.y, self.sel, self.valid = 0, 0, 0

    def amap(self, f: int, n: int) -> int:
        return n if (f == 0 or n % 2 == 0) else self.N - n

    def tick(self, x: int):
        out = (self.y, self.sel, self.valid)
        p, N = self.ph, self.N
        if p < N:
            a = self.amap(self.f, p)
            rd = self.ram[a]
            self.ram[a] = x
            self.y, self.sel = rd, 1
        else:
            n = self.M - 1 - p
            a = self.amap(self.f, n)
            rd = self.ram[a]
            neg = self.rev ^ (n & 1)
            self.ram[a] = (x - rd) if neg else (rd - x)
            self.y, self.sel = rno(rd + x, 1), 0
        self.valid = 1
        self.advance()
        if self.ph == 0:
            self.f ^= 1
        return out


class PreA(Element):
    """Input of stage A: c/4 on the first half; on the second half e = c/2 and
    u = e_re - e_im, e_re + e_im (one adder/subtractor, registered), then (sqrt2/2) u / 2
    (one sqrt(2)/2 constant and the rounding).  Real part out three clocks after it arrives."""
    latency = 3

    def __init__(self, Q: int, ss2_terms, off: int):
        self.period, self.half = 4 * Q, 2 * Q
        super().__init__(off)
        self.ss2 = ss2_terms
        self.HR = self.HI = self.O = 0
        self.U, self.G, self.SEC = 0, 0, 0

    def tick(self, x: int):
        out = self.O
        i = self.ph
        e = rno(x, 1)
        # stage 2: rounding of the registered sum (or the c/4 word)
        o = d4.ss2(self.U, self.ss2, 1) if self.SEC else self.G
        # stage 1: the sum or difference, and c/4
        if i & 1:                                   # imaginary part of pair i//2 arrives
            sec = int(i >= self.half)
            u, g = self.HR - e, rno(self.HR, 1)
            self.HI = e
        else:                                       # real part of the next pair arrives
            sec = int((i - 1) % self.period >= self.half)
            u, g = self.HR + self.HI, rno(self.HI, 1)
            self.HR = e
        self.U, self.G, self.SEC, self.O = u, g, sec, o
        self.advance()
        return out


class Sdf(Element):
    """Delay-feedback butterfly of span S complex samples: a 2S-word feedback line."""

    def __init__(self, span: int, halve: bool, off: int):
        self.L = 2 * span
        self.period = 4 * span
        self.latency = self.L + 1
        super().__init__(off)
        self.halve = halve
        self.line = [0] * self.L
        self.y = 0

    def tick(self, x: int):
        out = self.y
        a = self.line[-1]
        if self.ph < self.L:
            nl, self.y = x, a
        elif self.halve:
            nl, self.y = rno(a - x, 1), rno(a + x, 1)
        else:
            nl, self.y = a - x, a + x
        self.line = [nl] + self.line[:-1]
        self.advance()
        return out


class Pair(Element):
    """Fixed twiddle unit (x 1, j, e^{j pi/4}, e^{j 3pi/4}, e^{-j pi/4} per complex sample).
    Stage 1: one adder/subtractor with both signs selectable forms u (a pass word, -x, or
    +-hx +- x / hx +- hy) and is registered; stage 2: (sqrt2/2) u with rounding, or u.
    Real part out three clocks after it arrives, imaginary part one clock later."""
    latency = 3

    def __init__(self, kinds, ss2_terms, off: int):
        self.kinds = tuple(kinds)                   # one per complex sample of the period
        self.period = 2 * len(self.kinds)
        super().__init__(off)
        self.ss2 = ss2_terms
        self.hx = self.hy = self.O = 0
        self.U, self.K = 0, 0                       # registered word, scale it by sqrt(2)/2

    def tick(self, x: int):
        out = self.O
        i = self.ph
        o = d4.ss2(self.U, self.ss2) if self.K else self.U
        if i & 1:                                   # y of pair i//2 arrives: real part
            k = self.kinds[i // 2]
            hx, y = self.hx, x
            u = {d4.P4_PASS: hx, d4.P4_J: -y, d4.P4_ROT: hx - y, d4.P4_JROT: -hx - y, d4.P4_CONJ: hx + y}[k]
            self.hy = y
        else:                                       # next x arrives: imaginary part
            k = self.kinds[((i - 1) % self.period) // 2]
            hx, hy = self.hx, self.hy
            u = {d4.P4_PASS: hy, d4.P4_J: hx, d4.P4_ROT: hx + hy, d4.P4_JROT: hx - hy, d4.P4_CONJ: hy - hx}[k]
            self.hx = x
        self.U, self.K, self.O = u, int(k not in (d4.P4_PASS, d4.P4_J)), o
        self.advance()
        return out


class Gauss4(Element):
    """The paper's four-rotation unit of the 8-point DCT-IV (O1..O4 of ``core16``) on a serial
    stream: scale-up per word, Gaussian rotation per pair, scale-down per word."""
    latency = 4

    def __init__(self, mode: str, off: int):
        self.period = 8
        super().__init__(off)
        self.m = MODES16[mode]["A"]
        self.rots = [self.m.rotations[k] for k in ("O1", "O2", "O3", "O4")]
        self.conj = (0, 0, 1, 1)
        self.OU = self.HP = self.GR = self.GI = self.OR = 0

    def tick(self, x: int):
        out = self.OR
        i = self.ph
        ou = rsu(x, self.rots[i // 2], self.m)          # scale-up of the arriving word
        j = (i - 1) % 8                                 # rotation when OU holds an imaginary part
        if j & 1:
            k = j // 2
            P, Q = self.HP, (-self.OU if self.conj[k] else self.OU)
            gr, gi = gauss(P, Q, self.rots[k])
        else:
            gr, gi = self.GR, self.GI
        j3 = (i - 3) % 8                                # scale-down: real part, then imaginary
        o = rsd(self.GR, self.GI, self.rots[j3 // 2], self.m)[j3 & 1]
        self.HP, self.OU = self.OU, ou
        self.GR, self.GI = gr, gi
        self.OR = o
        self.advance()
        return out


class Cordic:
    """Micro-rotation pipeline of the table units: n stages, one shift-add pair each.

    A unit's (P, Q) pairs enter on every other clock, so two units whose pairs arrive on
    opposite clock parities share one pipeline (``clients``: one or two ``Trot``); every stage
    register then carries a valid pair on every clock.  With one client a stage register loads
    only when a pair reaches it (half the switching)."""

    def __init__(self, shifts):
        self.shifts = tuple(shifts)
        self.n = len(self.shifts)
        self.S = [(0, 0)] * self.n
        self.clients = []

    def owner(self, s: int):
        for c in self.clients:
            if (c.ph_now - 4 - s) % 2 == 0:
                return c
        return None

    def commit(self):
        new = list(self.S)
        for st in range(self.n):
            c = self.owner(st)
            if c is None:
                continue
            P, Q = c.c0 if st == 0 else self.S[st - 1]
            e = c.entry(c.ph_now - 4 - st)
            sg = e.sigma[st] if e.kind == ROT else 1
            new[st] = micro(P, Q, (sg,), (self.shifts[st],))
        self.S = new


class Trot(Element):
    """Table rotation unit on a serial stream (``trot``): quadrant (one negator), scale-up,
    the micro-rotations (a ``Cordic``, possibly shared), scale-down and rounding, real part
    then imaginary part.  Bypass entries (x 1, x j) use the quadrant stage and a delay line."""

    def __init__(self, unit: TrotUnit, off: int, cordic: Cordic):
        self.u = unit
        self.n = unit.n
        self.period = 2 * unit.period
        self.latency = self.n + 5
        super().__init__(off)
        self.cordic = cordic
        cordic.clients.append(self)
        self.hx = self.hy = self.OQ = 0
        self.OU = self.HP = 0
        self.OR = self.HQ = 0
        self.bypass = any(e.kind != ROT for e in unit.entries)
        self.BQ = [0] * (self.n + 2)
        self.ph_now, self.c0 = 0, (0, 0)

    def entry(self, i: int):
        return self.u.entries[(i % self.period) // 2]

    @staticmethod
    def quad_of(e):
        return 0 if e.kind == PASS else (1 if e.kind == J else e.quad)

    def tick(self, x: int):
        out = self.OR
        i, n, u = self.ph, self.n, self.u
        self.ph_now, self.c0 = i, (self.HP, self.OU)
        # quadrant stage: real output at odd i (pair i//2), imaginary output at even i
        if i & 1:
            q = self.quad_of(self.entry(i))
            oq = (self.hx, -x, -self.hx)[q]
            hy, hx = x, self.hx
        else:
            q = self.quad_of(self.entry(i - 1))
            oq = (self.hy, self.hx, -self.hy)[q]
            hy, hx = self.hy, x
        ou = apply_terms(self.OQ, u.U, u.G)              # scale-up (serial)
        # scale-down and rounding (serial): real part when i - 4 - n is even
        j = i - 4 - n
        e = self.entry(j - (j & 1))
        sc = u.G + u.E
        if j % 2 == 0:
            Pn, Qn = self.cordic.S[n - 1]
            o, hq = rne(apply_terms(Pn, u.D, u.E), sc), Qn
        else:
            o, hq = rne(apply_terms(self.HQ, u.D, u.E), sc), self.HQ
        if self.bypass and e.kind != ROT:
            o = self.BQ[n + 1]
        # clock edge (the shared pipeline commits after every element of the leaf)
        self.BQ = [self.OQ] + self.BQ[:-1]
        self.hx, self.hy, self.OQ = hx, hy, oq
        self.HP = self.OU if (i & 1) else self.HP
        self.OU = ou
        self.OR, self.HQ = o, hq
        self.advance()
        return out


class Delay(Element):
    """One register (aligns the clock parity of a unit with its partner on a shared pipeline)."""
    latency = 1

    def __init__(self, off: int):
        super().__init__(off)
        self.r = 0

    def tick(self, x: int):
        out, self.r = self.r, x
        return out


# ============================================================================== leaves
class Leaf:
    """A pipeline of elements with one clock enable; ``order`` gives the local output index of
    every word of an output frame."""

    def __init__(self, elems, latency: int, order, frame: int, cordics=()):
        self.elems, self.latency, self.order, self.frame = elems, latency, list(order), frame
        self.cordics = list(cordics)
        self.t = 0

    def tick(self, x: int):
        v = x
        for e in self.elems:
            v = e.tick(v)
        for c in self.cordics:
            c.commit()
        self.t += 1
        return v


def dct4_leaf(N: int, mode: str) -> Leaf:
    """DCT-IV unit of N points (N = 8: the paper's unit; N >= 16: ``dct4``)."""
    if N == 8:
        ss2 = MODES[mode].ss2
        el, off = [], 0
        for cls, args in ((PreA, (2, ss2)), (Sdf, (2, False)), (Gauss4, (mode,)),
                          (Sdf, (1, False)), (Pair, ((d4.P4_PASS, d4.P4_ROT, d4.P4_PASS, d4.P4_CONJ), ss2))):
            e = cls(*args, off)
            el.append(e)
            off += e.latency
        return Leaf(el, off, [0, 7, 4, 3, 6, 1, 2, 5], 8)
    pl = d4.plan(N, mode)
    Q = pl.Q
    el, off = [], 0
    cordics, open_c = [], []

    def add(e):
        nonlocal off
        el.append(e)
        off += e.latency

    def add_trot(unit):
        # share a pipeline with an earlier unit whose pairs arrive on the other clock parity;
        # one register in front of this unit flips its parity if needed
        if open_c:
            c = open_c.pop()
            if c.clients[0].off % 2 == off % 2:
                add(Delay(off))
        else:
            c = Cordic(unit.shifts)
            cordics.append(c)
            open_c.append(c)
        add(Trot(unit, off, c))

    add(PreA(Q, pl.ss2, off))
    add(Sdf(Q, False, off))
    add_trot(pl.unit_a)
    for st in pl.stages:
        add(Sdf(st.span, True, off))
        if st.twiddle in ("triv", "p4"):
            add(Pair(st.table, pl.ss2, off))
        elif st.twiddle == "trot":
            add_trot(st.unit)
    add_trot(pl.unit_p)
    order = []
    for re_i, im_i in d4.output_index(N, mode):
        order += [re_i, im_i]
    return Leaf(el, off, order, N, cordics)


class Dct8Leaf(Leaf):
    def __init__(self, w: int, mode: str):
        cfg = Config(w=w, mode=mode, b_in=8, f_in=w - 9)
        self.p = pipeline8.Pipeline8(cfg)
        self.p.mode = reversed_mode8(mode)
        super().__init__([], pipeline8.LATENCY, range(8), 8)

    def tick(self, x: int):
        y, _ = self.p.step(x, True)
        self.t += 1
        return y


# ============================================================================== processor
@dataclass
class Node:
    kind: str           # "fold" or "leaf"
    obj: object
    children: tuple = ()
    base: int = 0       # global index = base + stride * local index
    stride: int = 1


class Processor:
    """The streaming M-point processor (M = 16 .. 128) without the output memory: ``tick``
    returns the leaf output of the clock as (leaf name, word) or None."""

    def __init__(self, M: int, w: int = 12, mode: str = "paper"):
        self.M, self.w, self.mode = M, w, mode
        self.cfg = Config(w=w, mode=mode)
        self.leaves = {}
        self.root = self._build(M, rev=False, base=0, stride=1)

    def _build(self, M, rev, base, stride):
        fold = Fold(M, rev)
        if M == 16:
            even = Node("leaf", Dct8Leaf(self.w, self.mode), (), base, stride * 2)
        else:
            even = self._build(M // 2, True, base, stride * 2)
        odd = Node("leaf", dct4_leaf(M // 2, self.mode), (), base + stride, stride * 2)
        for nd, name in ((even, "dct8"), (odd, f"dct4_{M // 2}")):
            if nd.kind == "leaf":
                self.leaves[name] = nd
        return Node("fold", fold, (even, odd), base, stride)

    def tick(self, x_word: int):
        """One enabled clock with internal-format input ``x_word``."""
        return self._tick(self.root, x_word)

    def _tick(self, node, x):
        y, sel, valid = node.obj.tick(x)
        if not valid:
            return None
        child = node.children[sel]
        if child.kind == "fold":
            return self._tick(child, y)
        v = child.obj.tick(y)
        return child, v


# ============================================================================== timing
def leaf_start(leaf) -> int:
    """Leaf clocks before the leaf's first output word of frame 0: its latency, plus one frame for
    the DCT-IV units (their first window carries the empty d part of frame -1)."""
    return leaf.latency + (0 if isinstance(leaf, Dct8Leaf) else leaf.frame)


_TIMING = {}


def timing(M: int, mode: str) -> dict:
    """Write clock of every output index (frame 0, top enabled clocks after x0 of frame 0), the
    read start R0 of the output memory, its number of banks and the latency."""
    key = (M, mode)
    if key in _TIMING:
        return _TIMING[key]
    pr = Processor(M, 12, mode)
    nf = 4
    wt = {}
    for c in range(M * (nf + 14)):
        r = pr.tick(0)
        if r is None:
            continue
        node, _ = r
        leaf = node.obj
        t = leaf.t - 1 - leaf_start(leaf)
        if t < 0:
            continue
        f, pos = divmod(t, leaf.frame)
        if f < nf:
            wt[(f, node.base + node.stride * leaf.order[pos])] = c - f * M
    for f in range(nf):
        if any(wt.get((f, k)) != wt[(0, k)] for k in range(M)):
            raise RuntimeError("output schedule is not periodic")
    rel = [wt[(0, k)] - k for k in range(M)]
    R0 = max(rel) + 1
    spread = max(rel) - min(rel)
    banks = -(-(spread + 2) // M)
    out = {"M": M, "mode": mode, "write": [wt[(0, k)] for k in range(M)], "R0": R0,
           "banks": banks, "latency": R0 + 1, "spread": spread,
           "leaves": {name: {"latency": nd.obj.latency, "start": leaf_start(nd.obj), "frame": nd.obj.frame,
                             "base": nd.base, "stride": nd.stride}
                      for name, nd in pr.leaves.items()}}
    _TIMING[key] = out
    return out


class StreamProcessor:
    """The complete streaming processor: ``step(x, en)`` with an input sample (B_IN integer bits,
    F_IN fraction bits) returns the output port (out_data, out_valid) of the clock."""

    def __init__(self, M: int, cfg: Config = Config()):
        self.M, self.cfg = M, cfg
        self.core = Processor(M, cfg.w, cfg.mode)
        tm = timing(M, cfg.mode)
        self.R0, self.B, self.LATENCY = tm["R0"], tm["banks"], tm["latency"]
        self.mem = [0] * (self.B * M)
        self.t = 0
        self.OUT = 0
        self.lt = {id(nd.obj): 0 for nd in self.core.leaves.values()}

    def step(self, x: int, en: bool = True):
        from .core8 import align_input
        out = (self.OUT, en and self.t >= self.LATENCY)
        if not en:
            return out[0], False
        r = self.core.tick(int(align_input(int(x), self.cfg)))
        # read port (registered): X(k) of frame f at R0 + f M + k
        rd = None
        if self.t >= self.R0:
            f, k = divmod(self.t - self.R0, self.M)
            rd = self.mem[(f % self.B) * self.M + k]
        # write port: the word of the enabled leaf
        if r is not None:
            node, v = r
            leaf = node.obj
            tl = leaf.t - 1 - leaf_start(leaf)
            if tl >= 0:
                f, pos = divmod(tl, leaf.frame)
                self.mem[(f % self.B) * self.M + node.base + node.stride * leaf.order[pos]] = v
        if rd is not None:
            self.OUT = rd
        self.t += 1
        return out


def run_frames(frames, M: int, cfg: Config = Config(), gaps=None):
    """Stream frames (lists of M samples) through the processor; returns (outputs, clocks)."""
    pr = StreamProcessor(M, cfg)
    stream = [int(v) for f in frames for v in f] + [0] * pr.LATENCY
    out, clk, i = [], 0, 0
    while i < len(stream):
        en = not (gaps and clk in gaps)
        y, valid = pr.step(stream[i] if en else 0, en)
        if valid:
            out.append(y)
        if en:
            i += 1
        clk += 1
    need = M * len(frames)
    return [out[j:j + M] for j in range(0, need, M)], clk
