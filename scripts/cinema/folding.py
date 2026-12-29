"""02_four_folds: where the coefficients of a 128-point DCT come from.

A frame of 128 samples is folded in the middle, so that x(n) lies on x(127 - n).  The difference of the two
halves is finished after one DCT-IV and gives every second coefficient; the sum is a frame of half the length
and is folded again.  After four folds eight sums are left for the 8-point processor of the paper.
Samples: a row of a photograph.  Coefficients: the bit-accurate 128-point processor.
"""
from __future__ import annotations

import math

import numpy as np

from figs.colors import CARD, DOT, GROUND, INK, INK2, STAGE, TEXT
from pdct import scalable
from pdct.core8 import Config

from .kit import Film, Pen, clamp, ease_in, ease_in_out, ease_out, lerp, mix, part, pulse, spring, window
from .loop import begin_at

N0 = 128
CW, SH = 8.4, 58                                        # a cell of the strip
CX, SY = 600, 146
LENS = 306
BASE, BX = 628, 60
SLOT = 1080 / N0
LEAF = (STAGE[0], STAGE[1], STAGE[3], STAGE[2], STAGE[4])       # DCT-IV 64, 32, 16, 8, and the 8-point processor
NAME = ("DCT-IV, 64 points", "DCT-IV, 32 points", "DCT-IV, 16 points", "DCT-IV, 8 points", "8-point processor of the paper")
START, LEVEL = 1.0, 1.75
FOLD, SPLIT = .85, .30
TAIL = 2.4


def row() -> np.ndarray:
    from skimage import data
    from pdct.images import luma
    return luma(data.chelsea())[96, 196:196 + N0].astype(np.int64) - 128


class Folding:
    def __init__(self):
        x = row()
        self.X = scalable.dct_approx(x[None], N0, Config(w=12))[0]
        self.level = [x.astype(float)]                   # the strip before every fold
        self.diff = []
        for _ in range(4):
            v = self.level[-1]
            n = len(v)
            a, b = v[: n // 2], v[n // 2:][::-1]
            self.level.append((a + b) / 2)
            self.diff.append((a - b) / 2)
        self.height = 7 + 212 * (np.abs(self.X) / np.abs(self.X).max()) ** .5
        assert [len(v) for v in self.level] == [128, 64, 32, 16, 8]
        self.slots = []                                  # which coefficients a leaf gives
        for q in range(4):
            step = 2 ** (q + 1)
            self.slots.append(np.arange(step // 2, N0, step))
        self.slots.append(np.arange(0, N0, 16))
        assert sorted(np.concatenate(self.slots)) == list(range(N0))
        self.seconds = START + 4 * LEVEL + 1.7 + TAIL

    @staticmethod
    def grey(v: float) -> str:
        g = int(clamp((v + 128) / 255) * 235 + 10)
        return f"#{g:02x}{g:02x}{g:02x}"

    def strip(self, pen, v, x0, y, a=1.0, col=None, scale=None, h=SH):
        """Cells side by side: samples and sums in grey, differences in the colour of their leaf."""
        for i, s in enumerate(v):
            c = self.grey(s) if col is None else mix("#ffffff", col, .12 + .88 * min(1, abs(s) / scale))
            pen.rect(x0 + CW * i, y, CW + .3, h, 0, fill=c, a=a)
        pen.rect(x0 - 1, y - 1, CW * len(v) + 2, h + 2, 3, stroke=INK if col is None else col, sw=1.8, sa=a)

    def draw(self, pen: Pen, t: float):
        pen.rect(0, 0, 1200, 676, fill=GROUND)
        pen.text(40, 52, "Four folds make 128 points out of eight", 30, INK, 700, display=True)
        pen.text(40, 81, "The difference of the halves gives every second coefficient. The sum is folded again.", 17, TEXT)
        out = 1 - part(t, self.seconds - .5, self.seconds - .05)
        self.spectrum(pen, t, out)
        q = int(clamp((t - START) // LEVEL, -1, 4))
        u = t - START - q * LEVEL
        if q < 0:
            f = part(t, 0, .6, ease_out)
            v = self.level[0]
            self.strip(pen, v, CX - CW * N0 / 2, SY - 20 * (1 - f), f)
            self.count(pen, 128, f)
        elif q < 4:
            self.fold(pen, q, u)
        self.falling(pen, t, out)
        done = self.arrive(4) + 1.45                     # the count of all leaves
        for k, (n, x) in enumerate(zip((64, 32, 16, 8, 8), (408, 504, 600, 684, 760))):
            f = part(t, done + .12 * k, done + .12 * k + .3, lambda v: spring(v, 1.6)) * out
            if f > 0:
                pen.text(x, SY + 78, str(n), 46 * f, LEAF[k], 700, "middle", display=True)
                if k < 4:
                    pen.text(x + (48, 48, 45, 38)[k], SY + 75, "+", 30 * f, INK2, 500, "middle", display=True)
        for k in range(5):                               # the lens: the leaf that works on this difference
            t0 = self.arrive(k)
            a = window(t, t0 - .45, t0 + 1.15, .22)
            if a > 0:
                n = len(self.diff[k]) if k < 4 else 8
                w = max(CW * n + 46, 270)
                hot = pulse(t, t0 + .30, .2, .5)
                pen.rect(CX - w / 2 - 5 * hot, LENS - 5 * hot, w + 10 * hot, 40 + 10 * hot, 20 + 5 * hot, fill=mix(CARD, LEAF[k], .10 + .18 * hot), a=a, stroke=LEAF[k], sw=2.6)
                pen.text(CX, LENS + 26.5, NAME[k], 17, INK, 650, "middle", a=a)

    def arrive(self, k: int) -> float:
        """When the difference of fold k reaches its leaf."""
        return START + k * LEVEL + FOLD + SPLIT + .42 if k < 4 else START + 4 * LEVEL + .55

    def count(self, pen, n, a):
        pen.digits(CX, SY + SH + 34, str(n), 26, INK, 700, "middle", a=a, display=True)

    def fold(self, pen, q, u):
        v = self.level[q]
        n = len(v)
        half = n // 2
        x0 = CX - CW * half
        f = part(u, .05, FOLD, ease_in_out)
        self.count(pen, n if f < .5 else half, 1.0 if abs(f - .5) > .2 else abs(f - .5) / .2)
        if f < 1:
            self.strip(pen, v[:half], x0, SY)
            th = math.pi * f
            lift = min(.62, 50 / (CW * half))                      # stays below the title
            shade = .30 * math.sin(th)
            pts = lambda d: (CX + d * math.cos(th), -lift * d * math.sin(th))        # noqa: E731
            for i in range(half):                        # the right half turns over the fold line
                (xa, da), (xb, db) = pts(CW * i), pts(CW * (i + 1))
                c = mix(self.grey(v[half + i]), "#000000" if f < .5 else "#ffffff", shade)
                pen.poly([(xa, SY + da), (xb, SY + db), (xb, SY + SH + db), (xa, SY + SH + da)], c)
            (xb, db) = pts(CW * half)
            for y0, y1 in ((SY - 1, SY - 1), (SY + SH + 1, SY + SH + 1)):
                pen.line(CX, y0, xb, y1 + db, INK, 1.8)
            pen.line(xb, SY - 1 + db, xb, SY + SH + 1 + db, INK, 1.8)
            pen.line(CX, SY - 9, CX, SY + SH + 9, INK, 2.6)
            return
        # sum and difference part; the sum goes to the middle
        s, d = self.level[q + 1], self.diff[q]
        g = part(u, FOLD + SPLIT * .5, LEVEL - .10, ease_in_out)
        xs = lerp(x0, CX - CW * half / 2, g)
        scale = max(np.abs(d).max(), 1)
        go = part(u, FOLD, FOLD + SPLIT + .55, ease_in_out)
        y = lerp(SY, LENS - 6, go)
        if go < 1:
            pen.save()
            pen.clip(0, SY - 20, 1200, LENS + 8 - SY + 20)
            self.strip(pen, d, xs, y, 1.0, LEAF[q], scale, h=lerp(SH, 26, go))
            pen.restore()
        hit = pulse(u, FOLD + .02, .06, .35)
        if hit > 0:
            pen.rect(x0 - 10 * hit, SY - 10 * hit, CW * half + 20 * hit, SH + 20 * hit, 8, fill=LEAF[q], a=.25 * hit)
        self.strip(pen, s, xs, SY)

    def falling(self, pen, t, out):
        """Coefficients on their way from the leaf to their places."""
        if t > START + 4 * LEVEL:                        # the last eight sums go down into the 8-point processor
            g = part(t, START + 4 * LEVEL, START + 4 * LEVEL + .60, ease_in_out)
            if g < 1:
                pen.save()
                pen.clip(0, SY - 20, 1200, LENS + 8 - SY + 20)
                self.strip(pen, self.level[4], CX - CW * 4, lerp(SY, LENS - 6, g), h=lerp(SH, 26, g))
                pen.restore()
                self.count(pen, 8, 1 - part(g, 0, .3))
        for k in range(5):
            t0 = self.arrive(k) + .32
            if not t0 - .1 < t < t0 + 1.0:
                continue
            sl = self.slots[k]
            n = len(sl)
            for i, s in enumerate(sl):
                d = .22 * abs(i - n / 2) / (n / 2)
                f = (t - t0 - d) / .52
                if not 0 < f < 1:
                    continue
                xa, xb = CX + CW * (i - n / 2 + .5), BX + SLOT * (s + .5)
                e = ease_in_out(f)
                x, y = lerp(xa, xb, e), lerp(LENS + 40, BASE - 4, ease_in(f) * .6 + f * .4)
                f2 = max(0.0, f - .10)
                e2 = ease_in_out(f2)
                x2, y2 = lerp(xa, xb, e2), lerp(LENS + 40, BASE - 4, ease_in(f2) * .6 + f2 * .4)
                pen.line(x2, y2, x, y, LEAF[k], 3.4, .35)
                pen.circle(x, y, 3.6, fill=LEAF[k])

    def spectrum(self, pen, t, out):
        pen.line(BX - 8, BASE, BX + 1080 + 8, BASE, DOT, 1.8)
        ready = 0
        for k in range(5):
            t0 = self.arrive(k) + .32 + .52
            sl = self.slots[k]
            n = len(sl)
            for i, s in enumerate(sl):
                d = .22 * abs(i - n / 2) / (n / 2)
                f = part(t, t0 + d, t0 + d + .40, lambda v: spring(v, 1.6)) * out
                if f > 0:
                    h = self.height[s] * f
                    pen.rect(BX + SLOT * s + 1.0, BASE - h, SLOT - 2.0, h, 1.6, fill=LEAF[k])
            ready += round(n * part(t, t0, t0 + .3))
        pen.text(BX, BASE + 24, "X0", 14, INK2, 600)
        pen.text(BX + 1080, BASE + 24, "X127", 14, INK2, 600, "end")
        pen.digits(BX + 540, BASE + 28, f"{ready}", 22, INK, 700, "end", a=out, display=True)
        pen.text(BX + 548, BASE + 27, "of 128 coefficients ready", 15, INK2, 500, a=out)


def scene() -> Film:
    f = Folding()
    return begin_at(Film(f.draw, f.seconds, 676), f.seconds - 1.3)                    # all 128 coefficients
