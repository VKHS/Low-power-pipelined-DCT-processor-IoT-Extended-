"""05_two_units_one_pipeline: how two rotation units of a DCT-IV share their micro-rotations.

A complex number arrives in two clocks, so a unit has a pair for its pipeline only in every second clock and
half of the stages are empty.  Two units whose pairs come on different clocks fill one pipeline together.
Units A16 and P16 of the 16-point DCT-IV; angles and directions from ``pdct.trot``, sharing as in
``stream.Cordic``.
"""
from __future__ import annotations

import math

import numpy as np

from figs.colors import AMBER, CARD, DOT, EDGE, FRAME, GROUND, INK, INK2, LINE, PANEL, TEXT
from pdct import stream

from .kit import Film, Pen, clamp, ease_in_out, lerp, mix, smooth

CLOCK = .36
CLOCKS = 32
X0, STEP, R = 262, 92, 33
YA, YB, YM = 232, 440, 336
JOIN, SPLIT = 11.5, 28.5                                # clocks


class Zipper:
    def __init__(self):
        leaf = stream.dct4_leaf(16, "paper")
        c = leaf.cordics[0]
        assert len(c.clients) == 2 and len(leaf.cordics) == 1
        a, b = c.clients
        assert (a.off - b.off) % 2 == 1                  # their pairs arrive on different clock parities
        self.units = [a.u, b.u]
        self.turn = np.degrees(np.arctan(2.0 ** -np.array(c.shifts, float)))
        self.at = []
        for u in self.units:
            s = np.array([e.sigma for e in u.entries])
            self.at.append(np.concatenate([np.zeros((len(s), 1)), np.cumsum(s * self.turn, 1)], 1))

    def draw(self, pen: Pen, sec: float):
        tau = sec / CLOCK
        c = int(math.floor(tau + 1e-9))
        go = ease_in_out(clamp((tau - c - .18) / .74))
        j = ease_in_out(clamp((tau - JOIN) / 2.6)) * (1 - ease_in_out(clamp((tau - SPLIT) / 2.4)))
        pen.rect(0, 0, 1200, 660, fill=GROUND)
        pen.text(40, 52, "Two units, one pipeline", 30, INK, 700, display=True)
        pen.text(40, 81, "Each unit has a pair only in every second clock. Together they fill every stage.", 17, TEXT)
        ys = (lerp(YA, YM, j), lerp(YB, YM, j))
        # pipelines
        for q in (1, 0):
            y = ys[q]
            al = 1.0 if q == 0 else 1 - smooth(clamp(j * 2.2 - 1.2))
            if al <= 0:
                continue
            pen.layer(al)
            pen.line(-10, y, 1210, y, LINE, 3)
            pen.rect(X0 - 62, y - 58, STEP * 7 + 124, 116, 40, fill=CARD, stroke=AMBER, sw=2.6)
            for s in range(8):
                x = X0 + STEP * s
                pen.circle(x, y, R + 6, fill=PANEL, stroke=EDGE, w=1.6)
                for k in range(12):
                    a0 = math.radians(30 * k)
                    pen.line(x + (R + 1) * math.cos(a0), y + (R + 1) * math.sin(a0), x + (R + 5) * math.cos(a0), y + (R + 5) * math.sin(a0), DOT, 1.3, .8, cap="butt")
            pen.restore()
        for s in range(8):
            pen.text(X0 + STEP * s, lerp(YB, YM, j) + 96, f"± {self.turn[s]:.1f}°", 15.5, INK2, 600, "middle")
        # pairs
        for q in (0, 1):
            y = ys[q]
            for born in range(c - 12, c + 6):
                if (born - q) % 2:
                    continue
                pos = c - born                            # stage in which the pair is now
                if not -3 <= pos <= 10:
                    continue
                x = X0 + STEP * (pos + go)
                # on the way into the pipeline the pairs stay on the line of their own unit
                own = (YA, YB)[q]
                inn, outn = clamp((X0 - 74 - x) / 110), clamp((x - X0 - STEP * 7 - 74) / 110)
                yy = lerp(y, lerp(YM, own, .52), smooth(max(inn, outn)) * j)
                e = ((born - q) // 2) % len(self.at[q])
                ang = self.at[q][e]
                p = clamp(pos + go, 0, 8)
                i = min(int(p), 7)
                deg = lerp(ang[i], ang[i + 1], p - i) if pos + go >= 0 else 0.0
                self.pair(pen, x, yy, deg, q)
        # how many stages work
        pen.text(40, 618, "stages at work", 17, INK2, 500)
        for s in range(16):
            x = 178 + 25 * s
            row2 = s >= 8
            al = 1 - j if row2 else 1.0
            on = ((s % 8) + c) % 2 == (1 if row2 else 0)
            col = FRAME[1] if row2 else FRAME[0]
            full = j > .5 and not row2
            fill = col if on else (FRAME[1] if full else CARD)
            pen.rect(x, 602, 19, 19, 5, fill=fill, a=al, stroke=mix(LINE, fill, .0 if fill == CARD else 1), sw=1.5)
        pen.text(592, 620, "8 of 16", 25, INK, 700, a=clamp(1 - 2.4 * j), display=True)
        pen.text(392, 620, "8 of 8", 25, INK, 700, a=clamp(2.4 * j - 1.4), display=True)
        for q, name in ((0, "unit A"), (1, "unit P")):
            y = lerp((YA, YB)[q], lerp(YM, (YA, YB)[q], .52), j)
            pen.text(1160, y + (-36, 54)[q], name, 17, FRAME[q], 700, "end")             # outside of the two lines

    @staticmethod
    def pair(pen, x, y, deg, q):
        """A pair of coordinates as an arrow that turns from stage to stage."""
        pen.circle(x, y, R - 5, fill=FRAME[q])
        a = math.radians(deg)
        d = R - 13
        pen.arrow(x - d * math.cos(a), y + d * math.sin(a), x + d * math.cos(a), y - d * math.sin(a), "#ffffff", 4.6, head=15)


def scene() -> Film:
    z = Zipper()
    return Film(z.draw, CLOCKS * CLOCK, 660)
