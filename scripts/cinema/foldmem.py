"""03_eight_seats: the memory that folds a frame of 16 samples.

One memory of eight words with one port: in every clock the word at one address is read and another one takes
its place.  First half of a frame: a difference of the frame before leaves, a sample sits down.  Second half:
the sample meets its partner x(15 - n), the sum goes on at once, the difference sits down.  In every second
frame the addresses jump, so that the differences leave in the pairs that the DCT-IV needs.
Addresses, order and signs: ``stream.Fold``.
"""
from __future__ import annotations

import math

from figs.colors import CARD, DOT, EDGE, FRAME, FRAME_PALE, FRAME_SOFT, GROUND, INK, INK2, LINE, PANEL, TEXT
from pdct import stream

from .kit import Film, Pen, clamp, ease_in, ease_in_out, ease_out, lerp, mix, part, smooth

CLOCK = 0.40
N, M = 8, 16
X0, STEP, CELL = 196, 88, 72
RAIL, MEM, UP, DOWN = 262, 372, 158, 500
BOX = 962
LIGHT = "#fff0c4"
R = 19


class Seats:
    def __init__(self):
        self.fold = stream.Fold(M, False)
        self.check()

    def addr(self, c: int) -> int:
        """Address that is read and written in clock c."""
        f, p = divmod(c, M)
        n = p if p < N else M - 1 - p
        return self.fold.amap(f % 2, n)

    def check(self):
        """The schedule of the picture against the model: which word leaves in which clock."""
        fo = stream.Fold(M, False)
        val = lambda f, n: 1000 * (f + 1) + 7 * n * n + 3 * n + 1      # noqa: E731
        got = []
        for c in range(6 * M + 1):
            f, p = divmod(c, M)
            y, sel, ok = fo.tick(val(f, p))
            if ok:
                got.append((y, sel))
        for c in range(M, 6 * M):
            f, p = divmod(c, M)
            y, sel = got[c]
            if p < N:                                    # a difference of the frame before, with its sign
                n = self.leaves(c)
                assert sel == 1 and abs(y) == abs(val(f - 1, n) - val(f - 1, M - 1 - n)), c
            else:
                n = M - 1 - p
                s = val(f, n) + val(f, p)
                assert sel == 0 and y == (s >> 1 | s & 1), c

    def leaves(self, c: int) -> int:
        """Index n of the difference d(n) that leaves in clock c (first half of a frame)."""
        a = self.addr(c)
        f = c // M
        return self.fold.amap((f - 1) % 2, a)            # both maps are their own inverse

    def holds(self, c: int, a: int):
        """What address a holds at the start of clock c: (frame, kind, n)."""
        for b in range(c - 1, c - 2 * M, -1):
            if self.addr(b) == a:
                f, p = divmod(b, M)
                return (f, "x", p) if p < N else (f, "d", M - 1 - p)
        return None

    # ------------------------------------------------------------------ drawing
    @staticmethod
    def seat(a: float) -> float:
        return X0 + STEP * a

    def word(self, pen, x, y, f, kind, n, k=1.0, a=1.0):
        if a <= 0 or k <= 0:
            return
        col = (FRAME_PALE if kind == "d" else FRAME)[f % 2]
        ink = INK if kind == "d" else "#ffffff"
        if a < 1:
            pen.layer(a)
        r = R * k
        if kind == "s":
            pen.rect(x - r, y - r, 2 * r, 2 * r, 7, fill=col)
        else:
            pen.circle(x, y, r, fill=col, stroke=FRAME[f % 2] if kind == "d" else None, w=1.6)
        pen.text(x, y + 5.5 * k, f"{kind}{n}", 15 * k, ink, 700, "middle")
        if a < 1:
            pen.restore()

    def draw(self, pen: Pen, sec: float):
        tau = 4 * M + sec / CLOCK
        c = int(math.floor(tau + 1e-9))
        u = tau - c
        f, p = divmod(c, M)
        first = p < N
        pen.rect(0, 0, 1200, 676, fill=GROUND)
        pen.text(40, 52, "Eight seats fold sixteen samples", 30, INK, 700, display=True)
        pen.text(40, 81, "Whoever leaves makes room for the next. Sums go up at once, differences go down in the next frame.", 17, TEXT)
        # rails
        pen.line(-10, RAIL, self.seat(N - 1), RAIL, LINE, 2.6)
        for y in (UP, DOWN):
            pen.line(self.seat(0), y, BOX, y, LINE, 2.6)
        lit = {}
        for y, name, sub, part_no in ((UP, "8-point processor", "even coefficients", 0), (DOWN, "DCT-IV, 8 points", "odd coefficients", 1)):
            on = part(u, .75, 1.0) if (p < N) != ((p + 1) % M < N) else 0.0
            now = float((not first) == (part_no == 0))
            nxt = 1 - now if on else now
            g = lerp(now, nxt, on)
            lit[part_no] = g
            pen.rect(BOX, y - 38, 208, 76, 18, fill=mix(PANEL, LIGHT, g), stroke=mix(LINE, INK, g), sw=1.6 + 1.0 * g)
            pen.text(BOX + 104, y - 3, name, 17.5, mix(INK2, INK, g), 700, "middle")
            pen.text(BOX + 104, y + 19, sub, 14, INK2, 500, "middle")
        # seats
        for a in range(N):
            x = self.seat(a)
            pen.rect(x - CELL / 2, MEM - CELL / 2, CELL, CELL, 14, fill=CARD, stroke=LINE, sw=2)
            pen.text(x, MEM + CELL / 2 + 19, str(a), 13.5, DOT, 600, "middle")
        # the carriage with the adder pair
        a0, a1 = self.addr(c - 1), self.addr(c)
        go = part(u, 0, .34, ease_in_out)
        cx = self.seat(lerp(a0, a1, go))
        heat = 0.0
        fr = f % 2
        if not first:
            d = u - .60
            heat = smooth((d + .10) / .10) if -.10 < d < 0 else (1 - smooth(d / .40) if 0 <= d < .40 else 0)
        pen.line(cx, RAIL + 26, cx, MEM - CELL / 2, EDGE, 7, cap="butt")
        if not first:
            pen.line(cx, RAIL - 26, cx, UP, EDGE, 7, cap="butt")
        if heat:
            pen.halo(cx, RAIL, 54, FRAME[fr], .40 * heat)
        pen.circle(cx, RAIL, 26, fill=mix(CARD, FRAME_SOFT[fr], heat), stroke=mix(DOT if not first else LINE, FRAME[fr], heat), w=2.4)
        k = INK if not first else "#c9c4b8"
        pen.line(cx - 9, RAIL - 4, cx + 9, RAIL - 4, k, 3.2, cap="butt")
        pen.line(cx, RAIL - 13, cx, RAIL + 5, k, 3.2, cap="butt")
        pen.line(cx - 9, RAIL + 11, cx + 9, RAIL + 11, k, 3.2, cap="butt")
        # words that stay
        for a in range(N):
            if a != a1:
                w = self.holds(c, a)
                self.word(pen, self.seat(a), MEM, *w)
        # samples that wait
        for q in range(1, 4):
            ff, pp = divmod(c + q, M)
            self.word(pen, 92 - 46 * (q - part(u, .0, .5)), RAIL, ff, "x", pp)
        old = self.holds(c, a1)
        x1 = self.seat(a1)
        come = part(u, 0, .36, ease_in_out)
        xs = lerp(92, x1, come)
        if first:                                        # the difference gets up, the sample sits down
            y = lerp(MEM, DOWN, part(u, .36, .66, ease_in_out))
            self.word(pen, lerp(x1, lerp(x1, BOX, .06), part(u, .66, 1)), y, *old)
            y = lerp(RAIL, MEM, part(u, .46, .80, ease_in_out))
            self.word(pen, xs, y, f, "x", p)
        else:                                            # partners meet
            m = part(u, .34, .60, ease_in)
            if u < .60:
                self.word(pen, x1, lerp(MEM, RAIL, m), *old, k=1 - .35 * m)
                self.word(pen, xs, RAIL, f, "x", p, k=1 - .35 * m)
            else:
                n = M - 1 - p
                g = part(u, .60, .92, ease_out)
                self.word(pen, x1, lerp(RAIL, UP, g), f, "s", n, k=.65 + .35 * g)
                self.word(pen, x1, lerp(RAIL, MEM, g), f, "d", n, k=.65 + .35 * g)
        # words on their way to the two units
        for b in range(1, 4):
            q = c - b
            ff, pp = divmod(q, M)
            v = u + b
            x = lerp(self.seat(self.addr(q)), BOX + 30, ease_in_out(clamp((v - 1.0) / 1.7)))
            if x > BOX + 8:
                continue
            if pp < N:
                w = self.holds(q, self.addr(q))
                self.word(pen, x, DOWN, *w, a=1 - smooth((x - BOX + 40) / 44))
            else:
                self.word(pen, x, UP, ff, "s", M - 1 - pp, a=1 - smooth((x - BOX + 40) / 44))
        self.clock(pen, tau)

    def clock(self, pen, tau):
        """Which of the two units is enabled, over two frames."""
        x0, w = 196, 24
        y = 588
        t = tau % (2 * M)
        for part_no, name in ((0, "even"), (1, "odd")):
            yy = y + 24 * part_no
            pen.text(x0 - 18, yy + 12, name, 14, INK2, 600, "end")
            pen.rect(x0, yy, w * 2 * M, 16, 5, fill=PANEL)
            for q in range(2 * M):
                if (q % M < N) == (part_no == 1):
                    f = q // M
                    pen.rect(x0 + w * q + 1.5, yy + 1.5, w - 3, 13, 3.5, fill=(FRAME[f] if part_no == 0 else FRAME_PALE[1 - f]), a=1.0 if q <= t else .28)
        x = x0 + w * t
        pen.line(x, y - 8, x, y + 48, INK, 2.4)
        pen.circle(x, y - 8, 4.6, fill=INK)
        pen.text(x0 + w * 2 * M + 14, y + 24, "clocks", 14, INK2, 500)


def scene() -> Film:
    s = Seats()
    return Film(s.draw, 2 * M * CLOCK, 676)
