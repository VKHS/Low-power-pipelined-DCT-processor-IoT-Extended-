"""06_every_register: the 128-point processor at work, one picture per clock.

Every dot is a register, every small square a word of a memory; the colour says to which frame it belongs.
The wheels are the feedback lines of the butterflies, the capsules the micro-rotation units, the squares on the
left the memories of the folds, the strip at the bottom the output memory.  State and timing are those of the
cycle-accurate model ``pdct.stream``: the model runs beside the picture.
"""
from __future__ import annotations

import math

import numpy as np

from figs.colors import AMBER, CARD, DOT, EDGE, EMPTY, FRAME, FRAME_PALE, GROUND, INK, INK2, LINE, PANEL, TEXT
from pdct import stream

from .kit import Film, Pen, mix

FPS = 25
M = 128
ROUND = 2 * M                                           # two frames, then the picture is the same again
PITCH, DOTR = 12.0, 4.6
ROWS = {"dct8": 138, "dct4_8": 198, "dct4_16": 262, "dct4_32": 346, "dct4_64": 482}
NAME = {"dct8": "8-point processor", "dct4_8": "DCT-IV, 8 points", "dct4_16": "DCT-IV, 16 points", "dct4_32": "DCT-IV, 32 points", "dct4_64": "DCT-IV, 64 points"}
FOLDS = {128: (92, 482, 8, 8), 64: (196, 346, 4, 8), 32: (270, 262, 4, 4), 16: (334, 198, 2, 4)}       # centre, rows, columns
CELL = 9.0
MEM_X, MEM_Y, MEM_W, MEM_H = 88, 596, 8.0, 10.0
LIGHT, LAMP = "#fff0c4", "#e3a51a"                      # a branch that is enabled


class Life:
    """The state of every register, clock by clock, as numbers of frames."""

    def __init__(self, clocks: int = ROUND, start: int = 4 * ROUND):
        pr = stream.Processor(M, 12, "paper")
        tm = stream.timing(M, "paper")
        self.banks, r0 = tm["banks"], tm["R0"]
        self.leaves = {k: nd.obj for k, nd in pr.leaves.items()}
        folds, node = {}, pr.root
        while node.kind == "fold":
            folds[node.obj.M] = node.obj
            node = node.children[0]
        tags = {m: [None] * (m // 2) for m in folds}
        count = {m: 0 for m in folds}
        for m, fo in folds.items():
            fo.tick = self._watched(fo, tags[m], count, m)
        mem = np.full((self.banks, M), -1)
        self.shots = []
        lt = {k: 0 for k in self.leaves}
        for c in range(start + clocks):
            r = pr.tick(0)
            read = write = None
            if c >= r0:
                f, k = divmod(c - r0, M)
                read = (f % self.banks, k)
                mem[read] = -1
            leaf = None
            if r is not None:
                leaf = next(k for k, v in pr.leaves.items() if v is r[0])
                lf = r[0].obj
                tl = lf.t - 1 - stream.leaf_start(lf)
                lt[leaf] = lf.t
                if tl >= 0:
                    f, pos = divmod(tl, lf.frame)
                    write = (f % self.banks, r[0].base + r[0].stride * lf.order[pos])
                    mem[write] = f
            if c >= start:
                self.shots.append(dict(leaf=leaf, t=dict(lt), folds={m: list(v) for m, v in tags.items()}, n=dict(count), mem=mem.copy(), read=read, write=write))
        self.size = {k: self.registers(k) for k in self.leaves}

    @staticmethod
    def _watched(fo, tag, count, m):
        plain = fo.tick

        def tick(x):
            p, n = fo.ph, fo.N
            first = p < n
            a = fo.amap(fo.f, p if first else fo.M - 1 - p)
            tag[a] = (count[m] // m, first)
            count[m] += 1
            return plain(x)
        return tick

    def registers(self, name: str) -> int:
        """Words held in registers by a leaf."""
        lf = self.leaves[name]
        if name == "dct8":
            return 44
        n = 0
        for e in lf.elems:
            n += {"PreA": 5, "Gauss4": 5, "Pair": 4, "Delay": 1}.get(type(e).__name__, 0)
            if isinstance(e, stream.Sdf):
                n += e.L + 1
            if isinstance(e, stream.Trot):
                n += 7 + (e.n + 2 if e.bypass else 0)
        return n + sum(2 * c.n for c in lf.cordics)

    def frame_at(self, name: str, tau: int) -> int:
        """Frame of the word that enters an element at leaf clock tau (its offset already subtracted)."""
        lf = self.leaves[name]
        return math.floor(tau / lf.frame) - (0 if name == "dct8" else 1)


class Scene:
    def __init__(self):
        self.life = Life()
        self.plan = {k: self._plan(k) for k in self.life.leaves}
        awake = [s["leaf"] for s in self.life.shots]
        self.share = {k: awake.count(k) / len(awake) for k in ROWS}
        total = sum(self.life.size.values())
        self.total = total
        self.mean = sum(self.share[k] * self.life.size[k] for k in ROWS) / total
        self.glow = []
        lev = {k: 0.0 for k in ROWS}
        for s in self.life.shots * 2:                    # light that fades within a few clocks
            for k in ROWS:
                lev[k] = 1.0 if k == s["leaf"] else max(0.0, lev[k] - .14)
            self.glow.append(dict(lev))
        self.glow = self.glow[len(self.life.shots):]

    def _plan(self, name: str):
        """Places of the elements of a leaf along its row."""
        y, out = ROWS[name], []
        if name == "dct8":
            x = 404
            for n, off, d in ((7, 0, 7), (4, 3, 4), (2, 8, 2)):
                r = max(7.0, n * PITCH / (2 * math.pi))
                x += r + 12
                out.append(("wheel", x, r, n, off))
                x += r + 12
            out.append(("line", x + 4, 0, 9, 11))
            x += 4 + 9 * 10.5
            out.append(("unit", x + 8, 0, 3, 14))
            x += 8 + 3 * 11 + 12
            return out, x, y
        m = int(name.split("_")[1])
        x = {8: 384, 16: 330, 32: 262, 64: 168}[m]
        for e in self.life.leaves[name].elems:
            t = type(e).__name__
            if t == "Sdf":
                r = max(7.0 if e.L > 2 else 5.4, e.L * PITCH / (2 * math.pi))
                x += r + 10
                out.append(("wheel", x, r, e.L, e.off))
                x += r + 10
            elif t == "Trot":
                out.append(("trot", x + 6, 0, e.n, e.off, len(e.cordic.clients), e))
                x += 6 + e.n * 11 + 10 + 6
            elif t == "Delay":
                continue
            else:
                out.append(("box", x + 11, 9, t, e.off))
                x += 24
        return out, x, y

    # ------------------------------------------------------------------ picture
    def draw(self, pen: Pen, sec: float):
        c = int(round(sec * FPS)) % len(self.life.shots)
        s, glow = self.life.shots[c], self.glow[c]
        pen.rect(0, 0, 1200, 676, fill=GROUND)
        pen.text(40, 52, "128 points, every register, every clock", 30, INK, 700, display=True)
        pen.text(40, 81, "In every clock only one branch of the tree is enabled. All others hold still.", 17, TEXT)
        self.wires(pen, c, s, glow)
        for m in FOLDS:
            self.fold(pen, m, s)
        for k in ROWS:
            self.leaf(pen, k, s, glow[k])
        self.memory(pen, s)
        self.side(pen, c, s, glow)

    def dots(self, pen, x0, y0, x1, y1, on, c, w=2.2):
        pen.line(x0, y0, x1, y1, LINE, w, .9)
        if on > .5:
            pen.line(x0, y0, x1, y1, INK, w + .4, 1.0, cap="butt", dash=(7, 7), phase=-(c * 3.5) % 14)

    def wires(self, pen, c, s, glow):
        leaf = s["leaf"]
        depth = {"dct4_64": 0, "dct4_32": 1, "dct4_16": 2, "dct4_8": 3, "dct8": 4}[leaf]
        self.dots(pen, -10, FOLDS[128][1], FOLDS[128][0] - 44, FOLDS[128][1], 1, c)
        order = (128, 64, 32, 16)
        for q, m in enumerate(order):
            x, y, rows, cols = FOLDS[m]
            # odd part: straight on into the DCT-IV
            x1 = {8: 384, 16: 330, 32: 262, 64: 168}[m // 2]
            self.dots(pen, x + cols * CELL / 2 + 3, y, x1, y, depth == q, c)
            # even part: up to the next fold
            nx, ny = (FOLDS[order[q + 1]][0], FOLDS[order[q + 1]][1] + FOLDS[order[q + 1]][2] * CELL / 2 + 3) if q < 3 else (372, ROWS["dct8"])
            top = y - rows * CELL / 2 - 3
            if q < 3:
                self.dots(pen, x, top, x, ny + 16, depth > q, c)
                self.dots(pen, x, ny + 16, nx, ny + 16, depth > q, c)
                self.dots(pen, nx, ny + 16, nx, ny, depth > q, c)
            else:
                self.dots(pen, x, top, x, ny, depth > q, c)
                self.dots(pen, x, ny, 404, ny, depth > q, c)
        # words that go to the output memory
        w = s["write"]
        for k in ROWS:
            xe, y = self.plan[k][1], ROWS[k]
            pen.line(xe, y, 1146, y, LINE, 1.6, .55)
        pen.line(1146, ROWS["dct8"], 1146, MEM_Y - 12, LINE, 1.6, .55)
        if w is not None:
            y = ROWS[leaf]
            self.dots(pen, self.plan[leaf][1], y, 1146, y, 1, c)
            self.dots(pen, 1146, y, 1146, MEM_Y - 12, 1, c)
            x = MEM_X + MEM_W * (w[1] + .5)
            pen.line(1146, MEM_Y - 12, x, MEM_Y - 12, INK, 2.2)
            pen.line(x, MEM_Y - 12, x, MEM_Y + w[0] * MEM_H, INK, 2.2)

    def fold(self, pen, m, s):
        x, y, rows, cols = FOLDS[m]
        x0, y0 = x - cols * CELL / 2, y - rows * CELL / 2
        pen.rect(x0 - 5, y0 - 5, cols * CELL + 10, rows * CELL + 10, 6, fill=CARD, stroke=DOT, sw=1.5)
        for a, tag in enumerate(s["folds"][m]):
            r, q = divmod(a, cols)
            col = EMPTY if tag is None else (FRAME if tag[1] else FRAME_PALE)[tag[0] % 2]
            pen.rect(x0 + q * CELL + .6, y0 + r * CELL + .6, CELL - 1.2, CELL - 1.2, 1.5, fill=col)
        if m < 128:
            pen.text(x0 - 9, y + 5, str(m), 15, INK2, 700, "end")
        else:
            pen.text(x + 9, y0 - 13, str(m), 15, INK2, 700)                              # beside the wire that goes up

    def leaf(self, pen, name, s, g):
        items, xe, y = self.plan[name]
        t = s["t"][name]
        x_in = items[0][1] - (items[0][2] if items[0][0] == "wheel" else 11)
        big = max([it[2] for it in items if it[0] == "wheel"])
        h = 2 * max(big + 11, 19)
        pen.rect(x_in - 12, y - h / 2, xe - x_in + 22, h, min(18, h / 2), fill=mix(PANEL, LIGHT, g), stroke=mix(EDGE, INK, g), sw=1.3 + .9 * g)
        pen.line(x_in - 8, y, xe + 4, y, mix(LINE, INK, g * .4), 1.6)
        fr = lambda tau: self.life.frame_at(name, tau)   # noqa: E731
        dim = .42 + .58 * g
        for it in items:
            kind, x, r, n, off = it[:5]
            if kind == "wheel":
                pen.circle(x, y, r + DOTR + 2.4, fill=CARD, stroke=mix(LINE, INK, g * .4), w=1.2)
                for k in range(n):
                    a = math.radians(90 + 360 * (k + .5) / n)
                    f = fr(t - 1 - k - off)
                    pen.circle(x + r * math.cos(a), y + r * math.sin(a), DOTR if n > 2 else 4.0, fill=FRAME[f % 2], a=dim)
            elif kind == "line":
                for k in range(n):
                    f = fr(t - 1 - k - off)
                    pen.circle(x + 10.5 * k, y, DOTR, fill=FRAME[f % 2], a=dim)
            elif kind == "unit":
                pen.rect(x - 4, y - 10, 3 * 11 + 8, 20, 9, fill=CARD, stroke=AMBER, sw=1.6)
                for k in range(3):
                    ph = (t - 1 - k - off + 3 - 11) % 8
                    if ph in (4, 5, 7):
                        pen.circle(x + 5.5 + 11 * k, y, DOTR, fill=FRAME[fr(t - 1 - k - off) % 2], a=dim)
                    else:
                        pen.circle(x + 5.5 + 11 * k, y, 2.0, fill=LINE)
            elif kind == "trot":
                pen.rect(x - 1, y - 10.5, n * 11 + 10, 21, 10, fill=CARD, stroke=AMBER, sw=1.6)
                for k in range(n):
                    i = t - 1 - off - 4 - k              # index of the word whose pair was loaded last
                    if i % 2:
                        if it[5] == 2:                   # shared pipeline: this clock belongs to the other unit
                            pen.circle(x + 9.5 + 11 * k, y, 2.0, fill=LINE)
                            continue
                        i -= 1
                    pen.circle(x + 9.5 + 11 * k, y, DOTR, fill=FRAME[fr(i) % 2], a=dim)
            else:
                f = fr(t - 1 - off)
                pen.rect(x - 8, y - 8, 16, 16, 4.5, fill=mix(CARD, FRAME[f % 2], dim), stroke=DOT, sw=1.1)
                pen.line(x - 4, y - 1.5, x + 4, y - 1.5, "#ffffff", 1.7, cap="butt")
                pen.line(x, y - 5.5, x, y + 2.5, "#ffffff", 1.7, cap="butt")
                pen.line(x - 4, y + 5, x + 4, y + 5, "#ffffff", 1.7, cap="butt")

    def memory(self, pen, s):
        w = MEM_W * M
        pen.rect(MEM_X - 4, MEM_Y - 4, w + 8, MEM_H * self.life.banks + 8, 6, fill=CARD, stroke=DOT, sw=1.5)
        mem = s["mem"]
        for b in range(self.life.banks):
            row = mem[b]
            k = 0
            while k < M:                                 # runs of equal words in one piece
                j = k
                while j < M and row[j] == row[k]:
                    j += 1
                if row[k] >= 0:
                    for q in range(k, j):
                        pen.rect(MEM_X + MEM_W * q + .5, MEM_Y + MEM_H * b + .8, MEM_W - 1, MEM_H - 1.6, 1.4, fill=FRAME[row[k] % 2])
                k = j
        if s["read"]:
            b, k = s["read"]
            x = MEM_X + MEM_W * (k + .5)
            pen.rect(x - 1.6, MEM_Y - 4, 3.2, MEM_H * self.life.banks + 8, 0, fill=INK)
            y = MEM_Y + MEM_H * (b + .5)
            pen.circle(x, y, 5.6, fill=INK)
            pen.poly([(x - 7, MEM_Y + MEM_H * self.life.banks + 16), (x + 7, MEM_Y + MEM_H * self.life.banks + 16), (x, MEM_Y + MEM_H * self.life.banks + 6)], INK)
        if s["write"]:
            b, k = s["write"]
            pen.rect(MEM_X + MEM_W * k - 2.5, MEM_Y + MEM_H * b - 2, MEM_W + 5, MEM_H + 4, 3, stroke=INK, sw=2)
        pen.text(MEM_X, MEM_Y + MEM_H * self.life.banks + 20, "X0", 13.5, INK2, 600)
        pen.text(MEM_X + w, MEM_Y + MEM_H * self.life.banks + 20, "X127", 13.5, INK2, 600, "end")

    def side(self, pen, c, s, glow):
        for k in ROWS:
            xe = max(self.plan[k][1] + 24, 0)
            if k != "dct4_64":
                pen.text(xe, ROWS[k] - 7, NAME[k], 14.5, mix(INK2, INK, glow[k]), 700 if glow[k] > .5 else 500)
        pen.text(168, ROWS["dct4_64"] + 92, NAME["dct4_64"], 14.5, mix(INK2, INK, glow["dct4_64"]), 700 if glow["dct4_64"] > .5 else 500)
        # how many registers of the leaves are enabled now
        x0, w = 800, 324
        pen.text(x0, 42, "registers enabled now", 15, INK2, 500)
        now = self.life.size[s["leaf"]]
        pen.digits(x0 + w, 43, f"{now}", 25, INK, 700, "end", display=True)
        pen.rect(x0, 54, w, 12, 6, fill=EMPTY)
        pen.rect(x0, 54, w * now / self.total, 12, 6, fill=LAMP)
        pen.text(x0 + w, 84, f"of {self.total} in the five leaves, {100 * self.mean:.0f} % on average", 13.5, INK2, anchor="end")


def scene() -> Film:
    s = Scene()
    return Film(s.draw, ROUND / FPS, 676)
