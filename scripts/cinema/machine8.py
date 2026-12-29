"""The 8-point pipeline as a machine: every register is a seat, every word a disc, every clock one step.

The delay lines are wheels with one seat per register.  In every clock a wheel turns by one seat, and in the
middle of the turn the seat that is at the gate changes its passenger: the word that has waited gets off, the
next one gets on.  So a wheel with seven seats brings a word back to the adder after seven clocks, which is
what a line of seven registers does.  Where a word is, and where it goes, comes from
``pdct_apps.trace`` (each register compared with the cycle-accurate model at every clock) and from the
wiring of Fig. 5 below.  Only the copies of a word that somebody still reads are drawn.
"""
from __future__ import annotations

import math

from figs.colors import AMBER, CARD, DOT, EDGE, FRAME, FRAME_SOFT, GROUND, INK, INK2, LINE, PANEL
from pdct.core8 import Config
from pdct.pipeline8 import S1_OUT, S3_OUT, S4_OUT, S4_START
from pdct_apps.trace import follow

from .kit import Pen, clamp, ease_in, ease_in_out, ease_out, lerp, mix, part, smooth

R_WORD = 14.5
PITCH = 38                                              # distance of two words on the belts
Y = 436                                                 # the line

# gates (adder pairs), wheels: centre, radius, number of seats
GATE = {1: (214, Y), 2: (424, Y), 3: (612, Y)}
WHEEL = {1: ("L7", 214, Y - 153, 98, 7), 2: ("F4", 424, Y - 121, 66, 4), 3: ("L2", 612, Y - 99, 44, 2)}
PORT, OUT = (88, Y), (1106, Y)
BRIDGE = (890, Y, 166, 9)                               # the nine-word line of stage 4: an arch over the rotation unit
UNIT = (890, Y)                                         # rotation unit: three register levels
LEVEL = (842, 890, 938)
ARM = 25
LOWER, LOW_A, LOW_D = (980, Y + 2, 118), 121.0, 19.5    # centre and radius of the lower arch, angle of its first seat, step
TURN = {1: ("−π/16", -11.25), 2: ("π/8", 22.5), 3: ("3π/16", 33.75)}
MOVE = 0.22                                             # a clock: rest, then move
HALF = (1 + MOVE) / 2                                   # moment at which the wheels have made half a step


def step(u: float) -> float:
    """Progress of the step of a clock at its fraction u."""
    return part(u, MOVE, 1.0, ease_in_out)


def seat_angle(k: float, seats: int) -> float:
    """Seat k of a wheel between two turns: the gate is at the bottom (90 degrees), words go round clockwise."""
    return 90 + 360 * (k + .5) / seats


def on_circle(cx, cy, r, deg):
    return cx + r * math.cos(math.radians(deg)), cy + r * math.sin(math.radians(deg))


def _places() -> dict:
    p = {"X": PORT, "OUT": OUT, "R1": (180, Y + 66), "R2": (248, Y + 66), "O1": (318, Y), "O2": (518, Y), "Q1": (578, Y + 66), "Q2": (646, Y + 66), "O3": (680, Y)}
    for name, cx, cy, r, n in WHEEL.values():
        for k in range(n):
            p[f"{name}.{k}"] = on_circle(cx, cy, r, seat_angle(k, n))
    cx, cy, r, n = BRIDGE
    for k in range(n):
        p[f"DL.{k}"] = on_circle(cx, cy, r, 180 + 22.5 * k)
    for lv, x in zip(("PA", "PB", "PC"), LEVEL):
        p[f"{lv}.re"], p[f"{lv}.im"] = (x, Y - ARM), (x, Y + ARM)
    p["RE.0"], p["RE.1"] = (988, Y - 40), (1022, Y - 30)
    for k in range(6):                                  # the lower arch: coefficients that wait for their turn
        p[f"IM.{k}"] = on_circle(*LOWER, LOW_A - LOW_D * k)
    return p


PLACE = _places()


def wiring(t: int) -> tuple[dict, dict]:
    """Clock edge t -> t + 1: destination register -> source, and the operands of the active units."""
    mv, unit = {}, {}
    n = t % 8
    for q in range(7):
        mv[f"L7.{q}"] = "X" if q == 0 else f"L7.{q - 1}"
    if n in (2, 4, 6, 7):
        unit[1] = ("L7.6" if n == 7 else "R1", "X")
    mv["R1"] = "R1" if n == 0 else "X" if n in (1, 3, 5) else "D1"
    mv["R2"] = "S1" if n == 7 else "R2"
    mv["O1"] = {"R2": "R2", "R1": "R1", "S": "S1"}[S1_OUT[n]]
    m = (t - 3) % 8
    if 4 <= m < 7:
        unit[2] = ("F4.3", "O1")
        mv["F4.0"], mv["O2"] = "D2", "S2"
    else:
        mv["F4.0"], mv["O2"] = "O1", "F4.3"
    for q in range(1, 4):
        mv[f"F4.{q}"] = f"F4.{q - 1}"
    k = (t - 8) % 8
    if k in (2, 3, 7):
        unit[3] = ("Q1" if k == 7 else "L2.1", "O2")
    mv["L2.0"], mv["L2.1"] = "O2", "L2.0"
    mv["O3"] = {"Q2": "Q2", "Q1": "Q1", "S": "S3", "Z": "O2"}[S3_OUT[k]]
    mv["Q1"] = "D3" if k in (2, 7) else "O2" if k == 4 else "Q1"
    mv["Q2"] = "D3" if k == 3 else "Q2"
    j = (t - 11) % 8
    mv["DL.0"] = "O3"
    for q in range(1, 9):
        mv[f"DL.{q}"] = f"DL.{q - 1}"
    if j in S4_START:
        cor, tap = S4_START[j]
        unit[4] = ("O3", f"DL.{tap}", cor)
        mv["PA.re"], mv["PA.im"] = "O3", f"DL.{tap}"
    else:
        mv["PA.re"], mv["PA.im"] = "PA.re", "PA.im"
    for a, b in (("PB", "PA"), ("PC", "PB")):
        mv[f"{a}.re"], mv[f"{a}.im"] = f"{b}.re", f"{b}.im"
    mv["RE.0"], mv["RE.1"], mv["IM.0"] = "PC.re", "RE.0", "PC.im"
    for q in range(1, 6):
        mv[f"IM.{q}"] = f"IM.{q - 1}"
    mv["OUT"] = {"PCre": "PC.re", "PCim": "PC.im", "RE1": "RE.1", "IM5": "IM.5", "DL6": "DL.6", "DL8": "DL.8"}[S4_OUT[j]]
    return mv, unit


class Machine8:
    """Words of a stream of frames, clock by clock, with their places on the stage."""

    def __init__(self, frames, repeat: int = 1, cfg: Config = Config(w=12)):
        self.n_kinds = len(frames)
        stream = [f for _ in range(repeat) for f in frames]
        self.nf = len(stream)
        self.tr = follow(stream, cfg)
        self.clocks = len(self.tr.registers) - 1
        self.frames = stream
        self.wire = [wiring(t) for t in range(self.clocks)]
        self._needed()

    def _needed(self) -> None:
        """The copies of words that still have a reader, found backwards from the output."""
        need = [set() for _ in range(self.clocks + 1)]
        for t in range(self.clocks, -1, -1):
            if t >= 19 and self.tr.registers[t]["OUT"][0] is not None:
                need[t].add("OUT")
            if t == self.clocks:
                continue
            mv, unit = self.wire[t]
            for dst in need[t + 1]:
                src = mv.get(dst)
                if src is None:
                    continue
                if src[0] in "SD" and src[1:].isdigit():
                    need[t].update(unit[int(src[1])])
                else:
                    need[t].add(src)
        self.need = need

    # -------------------------------------------------------------- what is where
    def word(self, t: int, reg: str):
        """(frame, stage, index) of the word that register reg holds at clock t."""
        if reg == "X":
            f, i = divmod(t, 8)
            return (f, 0, i) if 0 <= f < self.nf else None
        w = self.tr.registers[t][reg][0]
        return w.key if w is not None else None

    def busy(self, t: int, stage: int):
        """Frame on which the unit of a stage works in clock t, or None."""
        if not 0 <= t < self.clocks or stage not in self.wire[t][1]:
            return None
        a = self.wire[t][1][stage][0]
        w = self.word(t, a)
        return w[0] if w else None

    def tokens(self, tau: float):
        """Everything that moves at time tau (in clocks): dictionaries with x, y, key, scale."""
        t = int(math.floor(tau))
        u = tau - t
        out = []
        if not 0 <= t < self.clocks:
            return out
        mv, unit = self.wire[t]
        go = step(u)                                     # the wheels have made half a turn of one seat at .5
        for s, ops in unit.items():                      # words that meet in an adder pair
            if s == 4 or go >= .5:
                continue
            if not any(src in (f"S{s}", f"D{s}") and dst in self.need[t + 1] for dst, src in mv.items()):
                continue
            for reg in ops:
                w = self.word(t, reg)
                if w is not None:
                    x, y = self._to_gate(reg, GATE[s], go)
                    out.append(dict(x=x, y=y, key=w, scale=1 - .35 * ease_in(2 * go)))
        for dst in self.need[t + 1]:
            src = mv.get(dst)
            w1 = self.word(t + 1, dst) if src is not None else None
            if w1 is None:
                continue
            if src in ("S1", "D1", "S2", "D2", "S3", "D3"):
                if go >= .5:
                    x, y = self._from_gate(GATE[int(src[1])], dst, go)
                    out.append(dict(x=x, y=y, key=w1, scale=.65 + .35 * ease_out(2 * go - 1)))
                continue
            w0 = self.word(t, src)
            if w0 is None:
                continue
            x, y = self.ride(src, dst, go)
            d = dict(x=x, y=y, key=w0 if go < .5 else w1, scale=1.0)
            if dst[:2] in ("PA", "PB", "PC"):
                d["pair"] = dst
            out.append(d)
        for k in range(1, 5):                            # belts: samples that come, coefficients that have left
            w = self.word(t + k, "X")
            if w is not None:
                out.append(dict(x=PORT[0] - PITCH * (k - go), y=Y, key=w, scale=1.0))
        for k in range(0, 5):
            if t - k >= 0 and "OUT" in self.need[t - k]:
                out.append(dict(x=OUT[0] + PITCH * (k + go), y=Y, key=self.word(t - k, "OUT"), scale=1.0))
        return out

    @staticmethod
    def _to_gate(reg: str, gate, go: float):
        for name, cx, cy, r, n in WHEEL.values():
            if reg == f"{name}.{n - 1}":                 # with the wheel, then down into the gate
                return lerp(on_circle(cx, cy, r, seat_angle(n - 1 + go, n)), gate, smooth((go - .14) / .36))
        return lerp(PLACE[reg], gate, smooth(2 * go))

    @staticmethod
    def _from_gate(gate, dst: str, go: float):
        for name, cx, cy, r, n in WHEEL.values():
            if dst == name + ".0":                       # up into the seat that has just become free
                return lerp(gate, on_circle(cx, cy, r, seat_angle(go - 1, n)), smooth((go - .5) / .30))
        return lerp(gate, PLACE[dst], ease_out(2 * go - 1))

    @staticmethod
    def ride(src: str, dst: str, go: float):
        """The way from one seat to the next: along the rim of a wheel or an arch, else straight."""
        a, b = PLACE[src], PLACE[dst]
        for name, cx, cy, r, n in WHEEL.values():
            if src.startswith(name + ".") and dst.startswith(name + "."):
                return on_circle(cx, cy, r, seat_angle(int(src.split(".")[1]) + go, n))
            if src == f"{name}.{n - 1}":                 # gets off at the gate and goes on to the right
                foot = (cx + 13, cy + r + 24)
                if go < .5:
                    return lerp(on_circle(cx, cy, r, seat_angle(n - 1 + go, n)), foot, smooth((go - .28) / .22))
                return lerp(foot, b, smooth(2 * go - 1))
            if dst == name + ".0":                       # comes from the left and gets on
                foot = (cx - 13, cy + r + 24)
                if go < .5:
                    return lerp(a, foot, smooth(2 * go))
                return lerp(foot, on_circle(cx, cy, r, seat_angle(go - 1, n)), smooth((go - .5) / .26))
        if src.startswith("DL.") and dst.startswith("DL."):
            cx, cy, r, _ = BRIDGE
            return on_circle(cx, cy, r, 180 + 22.5 * (int(src[3:]) + go))
        if src.startswith("IM.") and dst.startswith("IM."):
            return on_circle(*LOWER, LOW_A - LOW_D * (int(src[3:]) + go))
        return lerp(a, b, go)


# ------------------------------------------------------------------------------------------ drawing
def disc(pen: Pen, x, y, key, scale=1.0, a=1.0, r=R_WORD, colours=FRAME, kinds=3):
    """A word: a disc before the last stage, a tile when it is a coefficient."""
    f, stage, i = key
    c = colours[f % kinds]
    q = r * scale
    if a < 1:
        pen.layer(a)
    if stage == 4:
        pen.rect(x - q, y - q, 2 * q, 2 * q, 5 * scale, fill=c)
    else:
        pen.circle(x, y, q, fill=c)
    if scale > .55:
        pen.text(x, y + 5.4 * scale * r / 14.5, str(i), 15 * scale * r / 14.5, "#ffffff", 700, "middle")
    if a < 1:
        pen.restore()


def gear(pen: Pen, cx, cy, r, seats, turn: float, a=1.0, label=True, scale=1.0):
    """A wheel with empty seats and small teeth; ``turn`` in steps of one seat."""
    step = 360 / seats
    pen.save()
    pen.move(cx, cy)
    pen.zoom(scale)
    if a < 1:
        pen.layer(a)
    pen.circle(0, 0, r + 21, fill=PANEL)
    n_teeth = seats * {7: 5, 4: 6, 2: 9}.get(seats, 4)
    pen.save()
    pen.turn(step * turn)
    for k in range(n_teeth):
        x0, y0 = on_circle(0, 0, r + 21, 360 * k / n_teeth)
        x1, y1 = on_circle(0, 0, r + 25.5, 360 * k / n_teeth)
        pen.line(x0, y0, x1, y1, LINE, 3.4, cap="butt")
    pen.circle(0, 0, r + 21, stroke=LINE, w=1.6)
    pen.circle(0, 0, r, stroke=EDGE, w=6)
    for k in range(seats):
        x, y = on_circle(0, 0, r, seat_angle(k, seats))
        pen.circle(x, y, R_WORD + 2.5, fill=CARD, stroke=LINE, w=1.4)
    pen.restore()
    if label:
        pen.text(0, r * .30, str(seats), max(26, r * .80), DOT, 700, "middle", display=True)
    if a < 1:
        pen.restore()
    pen.restore()


def gate(pen: Pen, x, y, heat: float = 0.0, frame: int = 0, phase: float | None = None, busy=(), a=1.0, r=25):
    """An adder pair.  The ring shows the eight phases of its controller: dark while the adder works."""
    if a < 1:
        pen.layer(a)
    if heat > 0:
        pen.halo(x, y, 58 + 6 * heat, FRAME[frame % 3], .34 * heat)
    pen.circle(x, y, r, fill=mix(CARD, FRAME_SOFT[frame % 3], heat), stroke=mix(LINE, FRAME[frame % 3], heat), w=2 + heat)
    pen.line(x - 9, y - 4, x + 9, y - 4, INK, 3.2, cap="butt")
    pen.line(x, y - 13, x, y + 5, INK, 3.2, cap="butt")
    pen.line(x - 9, y + 11, x + 9, y + 11, INK, 3.2, cap="butt")
    if phase is not None:
        for k in range(8):
            pen.arc(x, y, r + 7.5, -90 + 45 * k + 4, 37, INK2 if k in busy else EDGE, 3.6, cap="butt")
        px, py = on_circle(x, y, r + 7.5, -90 + 45 * phase)
        pen.circle(px, py, 4.6, fill=INK, stroke=GROUND, w=1.6)
    if a < 1:
        pen.restore()


def lines(pen: Pen, a=1.0):
    """The wires between the seats."""
    if a < 1:
        pen.layer(a)
    w = 2.2
    pen.line(-10, Y, UNIT[0] - 76, Y, LINE, w)
    pen.line(UNIT[0] + 76, Y, 1210, Y, LINE, w)
    for s in (1, 3):
        gx = GATE[s][0]
        for q in ("R1", "R2") if s == 1 else ("Q1", "Q2"):
            x, y = PLACE[q]
            pen.line(gx, Y, x, y, LINE, w)
            pen.line(x, y, PLACE["O1" if s == 1 else "O3"][0], Y, LINE, w, .6)
    cx, cy, r, _ = BRIDGE
    pen.arc(cx, cy, r, 180, 180, LINE, w)
    p6 = PLACE["DL.6"]
    pen.line(*p6, *OUT, LINE, w, .6)
    pen.arc(*LOWER, LOW_A - 5 * LOW_D, 5 * LOW_D, LINE, w)
    x5, y5 = PLACE["IM.5"]
    pen.line(x5, y5, *OUT, LINE, w)
    pen.line(LEVEL[2], Y - ARM, *PLACE["RE.0"], LINE, w, .6)
    pen.line(*PLACE["RE.0"], *PLACE["RE.1"], LINE, w, .6)
    pen.line(*PLACE["RE.1"], *OUT, LINE, w, .6)
    pen.line(LEVEL[2], Y + ARM, *PLACE["IM.0"], LINE, w, .6)
    if a < 1:
        pen.restore()


SEATS = ["R1", "R2", "O1", "O2", "Q1", "Q2", "O3", "RE.0", "RE.1", "OUT"] + [f"DL.{k}" for k in range(9)] + [f"IM.{k}" for k in range(6)]


def seats(pen: Pen, a=1.0, names=SEATS):
    for s in names:
        x, y = PLACE[s]
        pen.circle(x, y, R_WORD + 2.5, fill=CARD, a=a, stroke=LINE, w=1.4)


def unit_box(pen: Pen, heat=0.0, a=1.0):
    """The rotation unit: three register levels behind one amber border."""
    x, y = UNIT
    if a < 1:
        pen.layer(a)
    if heat:
        pen.rect(x - 90, y - 69, 180, 138, 46, fill=AMBER, a=.10 * heat)
    pen.rect(x - 76, y - 55, 152, 110, 32, fill=CARD, stroke=AMBER, sw=2.4 + heat)
    for lx in LEVEL:
        pen.line(lx, y - ARM, lx, y + ARM, EDGE, 2)
    if a < 1:
        pen.restore()


def pairs(pen: Pen, m: Machine8, tau: float):
    """The words inside the rotation unit: two and two on a rod, which turns by the angle of the rotation."""
    t = int(math.floor(tau))
    u = tau - t
    if not 0 <= t < m.clocks:
        return
    go = step(u)
    mv, _ = m.wire[t]
    for a, lv in (("PA", 0), ("PB", 1), ("PC", 2)):
        dst_re, dst_im = f"{a}.re", f"{a}.im"
        if dst_re not in m.need[t + 1] and dst_im not in m.need[t + 1]:
            continue
        wr, wi = m.word(t + 1, dst_re), m.word(t + 1, dst_im)
        if wr is None or wi is None:
            continue
        cor = _cor(wr, wi)
        deg = -TURN[cor][1]                              # counter-clockwise is positive
        if lv == 0:                                      # the two words arrive on their own ways
            for reg, w0 in ((mv[dst_re], dst_re), (mv[dst_im], dst_im)):
                x, y = m.ride(reg, w0, go)
                disc(pen, x, y, m.word(t, reg))
            continue
        x = lerp(LEVEL[lv - 1], LEVEL[lv], go)
        ang = deg * (go if lv == 1 else 1.0)
        ax, ay = ARM * math.sin(math.radians(ang)), -ARM * math.cos(math.radians(ang))
        kr, ki = m.word(t, mv[dst_re]) if go < .5 else wr, m.word(t, mv[dst_im]) if go < .5 else wi
        pen.line(x + ax, Y + ay, x - ax, Y - ay, FRAME[wr[0] % 3], 4)
        disc(pen, x + ax, Y + ay, kr)
        disc(pen, x - ax, Y - ay, ki)


def _cor(wr, wi) -> int:
    """Rotation to which a pair of words belongs."""
    i = (wr[1], wr[2])
    return {(3, 5): 1, (3, 3): 2, (3, 7): 3, (4, 1): 1, (4, 2): 2, (4, 3): 3}[i]


def leaving(m: Machine8, t: int) -> dict:
    """Angle of the rod from which a coefficient leaves the unit in clock t."""
    out = {}
    if 0 <= t < m.clocks and ("PC.re" in m.need[t] or "PC.im" in m.need[t]):
        wr, wi = m.word(t, "PC.re"), m.word(t, "PC.im")
        if wr and wi:
            deg = -TURN[_cor(wr, wi)][1]
            ax, ay = ARM * math.sin(math.radians(deg)), -ARM * math.cos(math.radians(deg))
            out = {"PC.re": (LEVEL[2] + ax, Y + ay), "PC.im": (LEVEL[2] - ax, Y - ay)}
    return out


def words(pen: Pen, m: Machine8, tau: float):
    """All discs of the moment, those in the rotation unit included."""
    t = int(math.floor(tau))
    go = step(tau - t)
    away = leaving(m, t)
    toks = [k for k in m.tokens(tau) if "pair" not in k]
    mv = m.wire[t][0] if 0 <= t < m.clocks else {}
    if away:                                             # start of the ways out of the turned rod
        for dst in m.need[t + 1]:
            src = mv.get(dst)
            if src in away:
                x0, y0 = PLACE[src]
                for k in toks:
                    a, b = PLACE[src], PLACE[dst]
                    want = lerp(a, b, go)
                    if abs(k["x"] - want[0]) < .01 and abs(k["y"] - want[1]) < .01 and k["key"][1] == 4:
                        k["x"], k["y"] = lerp(away[src], b, go)
    for k in toks:
        disc(pen, k["x"], k["y"], k["key"], k["scale"])
    pairs(pen, m, tau)


BUSY = {1: (2, 4, 6, 7), 2: (4, 5, 6), 3: (2, 3, 7)}
OFFS = {1: 0, 2: 3, 3: 8, 4: 11}


def heat(m: Machine8, tau: float, stage: int) -> tuple[float, int]:
    """How strongly the unit of a stage glows, and for which frame."""
    t = int(math.floor(tau))
    u = tau - t
    best = (0.0, 0)
    for c, du in ((t, u), (t - 1, u + 1)):
        f = m.busy(c, stage)
        if f is None:
            continue
        d = du - HALF
        h = smooth((d + .14) / .14) if -.14 < d < 0 else (1 - smooth(d / .55) if 0 <= d < .55 else 0)
        if h > best[0]:
            best = (h, f)
    return best


def machine(pen: Pen, m: Machine8, tau: float, wheels=1.0, wires=1.0):
    """The whole machine at time tau (clocks)."""
    t = int(math.floor(tau))
    turn = t + step(tau - t)
    lines(pen, wires)
    for s, (name, cx, cy, r, n) in WHEEL.items():
        if wheels > 0:
            gx, gy = GATE[s]
            k = max(.02, wheels)
            gear(pen, gx, lerp(gy, cy, k), r, n, turn, a=clamp(wheels * 1.5), scale=k)
    seats(pen, a=1.0)
    hot = max((heat(m, tau - d, 4)[0] for d in (0, 1)), default=0)
    unit_box(pen, hot)
    for s, (gx, gy) in GATE.items():
        h, f = heat(m, tau, s)
        gate(pen, gx, gy, h, f, (turn - OFFS[s]) % 8, BUSY[s])
    words(pen, m, tau)
