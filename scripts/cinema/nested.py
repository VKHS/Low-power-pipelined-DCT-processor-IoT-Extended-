"""01_one_inside_the_next: from the 8-point processor of the paper to 128 points.

Every size is the size before it, a memory that folds the frame, and a DCT-IV for the odd coefficients.
The camera moves back by one size after the other.  The 8-point processor in the middle runs on the trace of
the cycle-accurate model; the DCT-IV units have the elements of ``pdct.stream`` in their order, every wheel
with one seat per register of its line.
"""
from __future__ import annotations

import math

from figs.colors import AMBER, CARD, DOT, FRAME, FRAME_PALE, GROUND, INK, INK2, LINE, PANEL, STAGE, TEXT
from pdct import stream

from . import machine8 as M8
from .kit import Film, Pen, clamp, ease_in_out, mix, smooth

#: 24 pixels of a row through the cat's eye (scikit-image, CC0), minus 128
FRAMES = [[8, -64, -70, -86, -83, -84, -63, -79], [-58, -30, 0, 12, 26, -2, -11, 1], [14, -64, -74, -56, -26, 3, 1, -49]]
RHO = .62
OFF = (400.0, 26.0)                                     # place of the smaller processor inside the next one
FIX = (OFF[0] / (1 - RHO), OFF[1] / (1 - RHO))          # the point that no step of the camera moves
VIEW = (24.0, 108.0, .96)
W, H, YIN = 1200.0, 560.0, 336.0
LEVELS = 5
LEAF = {64: STAGE[0], 32: STAGE[1], 16: STAGE[3], 8: STAGE[2]}
USE = {8: "JPEG", 16: "HEVC", 32: "HEVC", 64: "VVC", 128: ""}
REST0, REST, MOVE, REST4, DIVE = 2.3, .75, .95, 1.9, 1.35
TOTAL = REST0 + 4 * MOVE + 3 * REST + REST4 + DIVE


class Nested:
    def __init__(self):
        self.m = M8.Machine8(FRAMES, repeat=8)
        self.leaf = {}
        for n in (8, 16, 32, 64):
            self.leaf[n] = self._plan(stream.dct4_leaf(n, "paper"))

    @staticmethod
    def _plan(leaf):
        """Wheels, units and small elements of a DCT-IV, scaled to the width of its box."""
        pitch, x, out = 12.0, 0.0, []
        for e in leaf.elems:
            t = type(e).__name__
            if t == "Sdf":
                r = max(6.5, e.L * pitch / (2 * math.pi))
                x += r + 11
                out.append(("wheel", x, r, e.L))
                x += r + 11
            elif t in ("Trot", "Gauss4"):
                w = 100 if t == "Trot" else 52
                out.append(("unit", x + 6, w, 8 if t == "Trot" else 4))
                x += w + 12
            elif t != "Delay":
                out.append(("box", x + 11, 9, 1))
                x += 24
        high = max(it[2] for it in out if it[0] == "wheel") + 9
        k = min(690 / x, 58 / high)
        return out, x, k

    # ------------------------------------------------------------------ camera
    def zeta(self, t: float) -> float:
        """How far the camera has moved back, in sizes."""
        a = REST0
        for k in range(4):
            if t < a:
                return float(k)
            if t < a + MOVE:
                return k + ease_in_out((t - a) / MOVE)
            a += MOVE + (REST if k < 3 else REST4)
        if t < a:
            return 4.0
        return 4.0 * (1 - smooth(clamp((t - a) / DIVE)))

    def draw(self, pen: Pen, t: float):
        z = self.zeta(t)
        pen.rect(0, 0, 1200, 676, fill=GROUND)
        cx, cy = VIEW[0] + VIEW[2] * FIX[0], VIEW[1] + VIEW[2] * FIX[1]
        pen.save()
        pen.clip(0, 96, 1200, 580)
        for k in range(LEVELS - 1, -1, -1):
            s = VIEW[2] * RHO ** (z - k)
            if s > 3.2 or (k > z + 1):
                continue
            a = clamp((z - (k - 1)) * 1.7 - .15) if k > z else 1.0
            if a <= 0:
                continue
            pen.save()
            pen.move(cx, cy)
            pen.zoom(s)
            pen.move(-FIX[0], -FIX[1])
            if a < 1:
                pen.layer(a)
            self.box(pen, k, t, s)
            if a < 1:
                pen.restore()
            pen.restore()
        pen.restore()
        pen.rect(0, 0, 1200, 96, fill=GROUND)
        pen.text(40, 52, "One processor inside the next", 30, INK, 700, display=True)
        pen.text(40, 81, "Fold the frame once, add a unit for the odd coefficients: twice the length.", 17, TEXT)
        n = int(round(z))
        d = abs(z - n)
        size = 8 << n
        pop = 1 - smooth(clamp((d - .28) / .22))
        wd = pen.width("points", 20, 500)
        pen.text(1160, 60, "points", 20, INK2, 500, "end", a=pop)
        pen.text(1160 - wd - 10, 61, str(size), 50, INK, 700, "end", a=pop, display=True)
        if USE[size]:
            pen.text(1160, 84, USE[size], 14.5, INK2, 600, "end", a=pop)

    # ------------------------------------------------------------------ one size
    def flow(self, pen, pts, t, w=4.0, speed=60.0):
        """A line with words running along it."""
        run = 0.0
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            pen.line(x0, y0, x1, y1, LINE, w)
            d = math.hypot(x1 - x0, y1 - y0)
            pen.line(x0, y0, x1, y1, FRAME[0], w + 1, 1.0, cap="butt", dash=(13, 17), phase=run - speed * t)
            run += d

    def box(self, pen, k, t, s):
        size = 8 << k
        pen.rect(0, 0, W, H, 34, fill=GROUND if k % 2 == 0 else PANEL, stroke=INK2, sw=min(3.2, 1.7 / s + 1.2))
        if k == 0:                                       # the processor of the paper
            pen.save()
            pen.clip(3, 3, W - 6, H - 6, 32)
            pen.move(0, YIN - M8.Y)
            tau = 72 + 24 * t / TOTAL
            M8.machine(pen, self.m, tau)
            pen.restore()
            pen.text(38, 526, "8", 78, INK, 700, display=True)
            pen.text(96, 526, "the processor of the paper", 23, INK2, 500)
            return
        n = size // 2
        pen.text(38, 92, str(size), 78, INK, 700, display=True)
        v = 30 * 34 / TOTAL                              # whole number of dashes per round of the film
        mx, my = 196, YIN
        ci = OFF[1] + RHO * YIN
        self.flow(pen, [(-60 if k == LEVELS - 1 else 0, YIN), (mx, my)], t, speed=v)
        self.flow(pen, [(mx, my), (mx, ci), (OFF[0], ci)], t, speed=v)
        ly = 398 + 68
        self.flow(pen, [(mx, my), (mx, ly), (OFF[0], ly)], t, speed=v)
        self.flow(pen, [(OFF[0] + RHO * W, ci), (1172, ci), (1172, YIN), (W, YIN)], t, speed=v)
        self.flow(pen, [(OFF[0] + 744, ly), (1172, ly), (1172, YIN)], t, speed=v)
        # the memory that folds the frame: a sample waits in it for its partner
        rows, cols = {8: (2, 4), 16: (4, 4), 32: (4, 8), 64: (8, 8)}[n]
        c = {8: 46, 16: 46, 32: 23, 64: 23}[n]
        x0, y0 = mx - cols * c / 2, my - rows * c / 2
        pen.rect(x0 - 12, y0 - 12, cols * c + 24, rows * c + 24, 14, fill=CARD, stroke=DOT, sw=2.6)
        turns = max(1, round(TOTAL * 1.5 / (n / 8)))     # frames that pass through this memory during the film
        ph = (t / TOTAL * turns) % 1 * 2 * n
        for a in range(n):
            if ph < n:                                   # first half: samples take the places of the differences
                col = FRAME[0] if a < ph else FRAME_PALE[0]
            else:                                        # second half, backwards: differences take their places
                col = FRAME_PALE[0] if a >= 2 * n - ph else FRAME[0]
            r, q = divmod(a, cols)
            pen.rect(x0 + q * c + c * .07, y0 + r * c + c * .07, c * .86, c * .86, c * .16, fill=col)
        pen.text(x0 - 10, y0 - 24, f"{n} words", 20, INK2, 600)
        # the DCT-IV of the odd coefficients
        col = LEAF[n]
        pen.rect(OFF[0], 398, 744, 136, 24, fill=mix(CARD, col, .08), stroke=col, sw=2.4)
        pen.text(OFF[0] + 728, 522, f"DCT-IV {n}", 19, mix(col, INK, .25), 700, "end")
        items, w, kk = self.leaf[n]
        pen.save()
        pen.move(OFF[0] + 372 - w * kk / 2, ly)
        pen.zoom(kk)
        pen.line(0, 0, w, 0, LINE, 2)
        for kind, x, r, m in items:
            if kind == "wheel":
                pen.circle(x, 0, r + 7.5, fill=CARD, stroke=DOT, w=1.4)
                a0 = 2 * math.pi * t / TOTAL * max(1, round(48 / m))
                for q in range(m):
                    a = a0 + 2 * math.pi * q / m
                    pen.circle(x + r * math.cos(a), r * math.sin(a), 4.4, fill=col, a=1.0 if q < m / 2 else .42)
            elif kind == "unit":
                pen.rect(x, -11, r, 22, 10.5, fill=CARD, stroke=AMBER, sw=2)
                p = int(t / TOTAL * 96)
                for q in range(m):
                    pen.circle(x + (q + .5) * r / m, 0, 3.8, fill=AMBER, a=1.0 if (q - p) % 2 == 0 else .3)
            else:
                pen.rect(x - 8, -8, 16, 16, 4.5, fill=col)
                pen.line(x - 4, -1.5, x + 4, -1.5, "#ffffff", 1.7, cap="butt")
                pen.line(x, -5.5, x, 2.5, "#ffffff", 1.7, cap="butt")
                pen.line(x - 4, 5, x + 4, 5, "#ffffff", 1.7, cap="butt")
        pen.restore()


def scene() -> Film:
    n = Nested()
    return Film(n.draw, TOTAL, 676)
