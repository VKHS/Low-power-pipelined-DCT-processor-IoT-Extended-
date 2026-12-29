"""04_thirty_two_angles: the table unit at the end of the 64-point DCT-IV.

Eight turns by 45, 26.6, 14, 7.1, 3.6, 1.8, 0.9 and 0.4 degrees, each one shift and one add per coordinate.
Eight stored bits per angle say left or right.  All 32 angles of the unit at once; directions, order and
errors come from ``pdct.trot`` (unit P64, the paper's constants).
"""
from __future__ import annotations

import math

import numpy as np

from figs.colors import CARD, DOT, FRAME, GROUND, INK, INK2, LINE, PANEL, TEXT
from pdct import dct4

from .kit import Film, Pen, clamp, ease_in_out, lerp, mix, part, window
from .loop import begin_at

OX, OY, R0 = 62, 452, 200
TX, TY, CW, RH = 566, 150, 27, 13.6                     # the table
BX = 830                                                # the angle that is left
T0, STEP, MOVE = .9, .82, .56
N = 8
END = T0 + N * STEP
SCALE, HOLD, BACK = .7, 1.9, .8
TOTAL = END + SCALE + HOLD + BACK


def shade(k: float) -> str:
    """Blue to orange over the 32 angles."""
    return mix("#1f6fd6", "#8a5bc0", k * 2) if k < .5 else mix("#8a5bc0", "#e66b0e", k * 2 - 1)


class Needles:
    def __init__(self):
        self.unit = dct4.plan(64, "paper").unit_p
        e = sorted(self.unit.entries, key=lambda q: q.angle)
        self.goal = np.degrees([q.angle for q in e])
        self.sig = np.array([q.sigma for q in e])
        turn = np.degrees(np.arctan(2.0 ** -np.array(self.unit.shifts, float)))
        self.turn = turn
        self.at = np.concatenate([np.zeros((len(e), 1)), np.cumsum(self.sig * turn, 1)], 1)
        self.long = np.concatenate([[1.0], np.cumprod(np.sqrt(1 + 4.0 ** -np.array(self.unit.shifts, float)))])
        self.left = np.abs(self.goal[:, None] - self.at)
        assert abs(math.radians(self.left[:, -1].max()) - self.unit.max_angle_error()) < 1e-9
        assert self.unit.rom_bits() == 32 * N

    def draw(self, pen: Pen, t: float):
        pen.rect(0, 0, 1200, 676, fill=GROUND)
        pen.text(40, 52, "Thirty-two angles from eight turns", 30, INK, 700, display=True)
        pen.text(40, 81, "Every turn is a shift and an add. Eight stored bits say left or right.", 17, TEXT)
        k = int(clamp((t - T0) // STEP, -1, N - 1))
        f = ease_in_out((t - T0 - k * STEP) / MOVE) if k >= 0 else 0.0
        sc = part(t, END, END + SCALE * .8, ease_in_out)
        back = part(t, TOTAL - BACK, TOTAL - .05, ease_in_out)
        a = self.at[:, 0] if k < 0 else lerp(self.at[:, k], self.at[:, k + 1], f)
        r = 1.0 if k < 0 else lerp(self.long[k], self.long[k + 1], f)
        r = lerp(r, 1.62, sc) if sc else r               # scale-down, drawn as the last touch on the length
        a, r = a * (1 - back), lerp(r, 1.0, back)
        self.fan(pen, t, a, r, k, f, sc, back)
        self.table(pen, t, k, back)
        self.rest(pen, k, f, back)

    def fan(self, pen, t, a, r, k, f, sc, back):
        rad = R0 * 1.62
        pen.pie(OX, OY, rad + 26, -90, 90, PANEL, .9)
        pen.arc(OX, OY, rad + 26, -90, 90, LINE, 2)
        pen.line(OX, OY, OX, OY - rad - 26, LINE, 2)
        pen.line(OX, OY, OX + rad + 26, OY, LINE, 2)
        g = part(t, END + .1, END + SCALE) * (1 - back)
        for i, w in enumerate(self.goal):                # the angles that the DCT needs
            x0, y0 = OX + (rad + 14) * math.cos(math.radians(w)), OY - (rad + 14) * math.sin(math.radians(w))
            x1, y1 = OX + (rad + 26) * math.cos(math.radians(w)), OY - (rad + 26) * math.sin(math.radians(w))
            pen.line(x0, y0, x1, y1, mix(DOT, shade(i / 31), g), 2 + 1.4 * g, cap="butt")
        for i in range(32):
            c = shade(i / 31)
            w = math.radians(a[i])
            x, y = OX + R0 * r * math.cos(w), OY - R0 * r * math.sin(w)
            pen.line(OX, OY, x, y, c, 2.6, .85)
            pen.circle(x, y, 5.0, fill=c)
        pen.circle(OX, OY, 7, fill=INK)
        if k >= 0:
            al = window(t, T0 + k * STEP, T0 + (k + 1) * STEP, .12) if t < END else 0
            pen.text(OX + 372, 640, f"± {self.turn[k]:.1f}°", 30, INK, 700, "middle", a=al, display=True)
        pen.text(OX + 190, 640, "32 directions", 30, INK, 700, "middle", a=window(t, END + .15, TOTAL - BACK + .2, .2), display=True)

    def table(self, pen, t, k, back):
        """The stored bits, one row per angle."""
        pen.text(TX, TY - 34, "256 stored bits", 16, INK, 650)
        for q in range(N):
            on = q == k and t < END
            pen.text(TX + CW * q + CW / 2, TY - 9, str(q + 1), 13, INK if on else INK2, 700 if on else 500, "middle")
            if on:
                pen.rect(TX + CW * q - 1, TY - 2, CW + 1, RH * 32 + 3, 4, stroke=INK, sw=2)
        for i in range(32):
            y = TY + RH * (31 - i)
            c = shade(i / 31)
            for q in range(N):
                g = clamp((t - T0 - q * STEP - .004 * (31 - i)) / .16) * (1 - back)
                left = self.sig[i, q] > 0
                x = TX + CW * q + 2
                pen.rect(x, y + 1.4, CW - 5, RH - 2.8, 3, fill=mix("#ebe7de", c if left else CARD, g), stroke=mix("#ebe7de", c, g), sw=1.3)
        y = TY + RH * 32 + 28
        pen.rect(TX, y - 10, 20, 11, 3, fill=FRAME[0], stroke=FRAME[0], sw=1.3)
        pen.text(TX + 27, y, "left", 13.5, INK2)
        pen.rect(TX + 74, y - 10, 20, 11, 3, fill=CARD, stroke=FRAME[0], sw=1.3)
        pen.text(TX + 101, y, "right", 13.5, INK2)

    def rest(self, pen, k, f, back):
        """The part of the angle that is still missing."""
        pen.text(BX, TY - 34, "angle still missing", 16, INK, 650)
        now = self.goal if k < 0 else lerp(self.left[:, k], self.left[:, k + 1], f)
        now = lerp(now, self.goal, back)
        for i in range(32):
            y = TY + RH * (31 - i)
            w = 300 * now[i] / 90
            pen.rect(BX, y + 1.4, max(w, 1.2), RH - 2.8, 2.5, fill=shade(i / 31))
        pen.line(BX, TY - 4, BX, TY + RH * 32 + 4, INK2, 1.6)
        y = TY + RH * 32 + 28
        pen.text(BX, y, "largest", 13.5, INK2)
        pen.digits(BX + 56, y + 3, f"{now.max():.1f}°", 24, INK, 700, display=True)


def scene() -> Film:
    n = Needles()
    return begin_at(Film(n.draw, TOTAL, 676), TOTAL - BACK - .9)                      # all 32 angles
