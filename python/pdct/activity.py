"""Switching activity of the streaming processors, measured on the cycle-accurate models.

Every clock the state of every register, delay line and memory of the design is compared with
the state of the previous clock; the number of bits that changed (masked to the register
widths of the RTL) is the switching measure.  Three classes are kept apart:

    reg   flip-flops (pipeline registers, the 8-point core's delay lines, counters)
    srl   shift-register delay lines (SRLC32E): the bits of the word that enters the line
    ram   distributed and block RAM: the bits that a write changes

Each count is also split by part: ``p16`` (the 16-point processor inside the 32-, 64- and
128-point processors: its stage 1, the 8-point core and the 8-point DCT-IV unit) and ``new``
(everything the larger processors add: their stages 1, the DCT-IV units of 16 to 64 points and
the output memory).

Clock enables are part of the models: a leaf that is not enabled does not change state, so a
leaf enabled on one clock in sixteen switches on one clock in sixteen.  These counts are the
activity input of the power projection (``projection``); they are not a power measurement.
"""
from __future__ import annotations

import numpy as np

from . import images, pipeline8, rotator, stream
from .core8 import Config, align_input
from .trot import widths as trot_widths


def _bits(a: int, b: int, w: int) -> int:
    return bin((a ^ b) & ((1 << w) - 1)).count("1")


def _list_bits(a, b, w):
    return sum(_bits(x, y, w) for x, y in zip(a, b))


class Probe:
    """Snapshot of every stateful element of a ``stream.Processor`` (plus the 8-point core)."""

    def __init__(self, pr: stream.Processor, w: int):
        self.pr, self.w = pr, w
        self.items = []                       # (kind, part, object, attribute, width)
        mode = pr.mode
        W = w
        part = ["new"]

        def add(kind, obj, attr, width):
            self.items.append((kind, part[0], obj, attr, width))

        def walk(node, pt):
            f = node.obj
            if f.M == 16:
                pt = "p16"
            part[0] = pt
            add("ram", f, "ram", W)
            add("reg", f, "y", W)
            for child in node.children:
                part[0] = pt
                if child.kind == "fold":
                    walk(child, pt)
                    continue
                leaf = child.obj
                if isinstance(leaf, stream.Dct8Leaf):
                    wid = rotator.widths(W, rotator.MODES[mode])
                    s = leaf.p.s
                    for nm in ("L7", "R1", "R2", "O1", "F4", "O2", "L2", "Q1", "Q2", "O3", "DL", "RE", "IM", "OUT", "PC"):
                        add("reg", s, nm, W)
                    add("reg", s, "PA", wid["rsu"])
                    add("reg", s, "PB", wid["rot"])
                    continue
                for e in leaf.elems:
                    t = type(e).__name__
                    if t == "PreA":
                        for nm in ("HR", "HI", "G", "O"):
                            add("reg", e, nm, W)
                        add("reg", e, "U", W + 1)
                    elif t == "Sdf":
                        add("srl", e, "line", W)
                        add("reg", e, "y", W)
                    elif t == "Pair":
                        for nm in ("hx", "hy", "O"):
                            add("reg", e, nm, W)
                        add("reg", e, "U", W + 1)
                    elif t == "Gauss4":
                        m = e.m
                        wid = rotator.widths(W, m)
                        add("reg", e, "OU", wid["rsu"])
                        add("reg", e, "HP", wid["rsu"])
                        add("reg", e, "GR", wid["rot"])
                        add("reg", e, "GI", wid["rot"])
                        add("reg", e, "OR", W)
                    elif t == "Trot":
                        tw = trot_widths(W, e.u)
                        for nm in ("hx", "hy", "OQ", "OR"):
                            add("reg", e, nm, W)
                        for nm in ("OU", "HP", "HQ"):
                            add("reg", e, nm, tw["micro"])
                        if e.bypass:
                            add("srl", e, "BQ", W)
                    elif t == "Delay":
                        add("reg", e, "r", W)
                for c in leaf.cordics:
                    add("reg", c, "S", trot_widths(W, c.clients[0].u)["micro"])
        walk(pr.root, "new")

    def snap(self):
        out = []
        for kind, part, obj, attr, width in self.items:
            v = getattr(obj, attr)
            if kind == "srl":
                out.append([v[0]])            # the word entering the line
            elif isinstance(v, (list, tuple)):
                flat = []
                for x in v:
                    flat.extend(x if isinstance(x, (list, tuple)) else [x])
                out.append(list(flat))
            else:
                out.append([v])
        return out

    def diff(self, a, b) -> dict:
        tog = {f"{k}_{p}": 0 for k in ("reg", "srl", "ram") for p in ("p16", "new")}
        for (kind, part, _, _, width), x, y in zip(self.items, a, b):
            tog[f"{kind}_{part}"] += _list_bits(x, y, width)
        return tog


def stream_activity(M: int, data, w: int = 8, mode: str = "paper") -> dict:
    """Average bits switched per clock (by class) while ``data`` (8-bit samples) streams through
    the M-point processor (M = 16 ... 128), after the pipeline is full."""
    cfg = Config(w=w, mode=mode)
    sp = stream.StreamProcessor(M, cfg)
    pr = sp.core
    probe = Probe(pr, w)
    skip = sp.LATENCY + 2 * M
    prev, tot, n = None, {f"{k}_{p}": 0 for k in ("reg", "srl", "ram") for p in ("p16", "new")}, 0
    out_prev, out_tog = 0, 0
    obuf_prev = list(sp.mem)
    ram_out = 0
    for i, x in enumerate(data):
        y, valid = sp.step(int(x))
        cur = probe.snap()
        if prev is not None and i >= skip:
            d = probe.diff(cur, prev)
            for k in tot:
                tot[k] += d[k]
            ram_out += _list_bits(sp.mem, obuf_prev, w)
            out_tog += _bits(y, out_prev, w)
            n += 1
        prev = cur
        obuf_prev = list(sp.mem)
        out_prev = y
    tot["ram_new"] += ram_out                        # the output memory belongs to the new part
    res = {"M": M, "w": w, "mode": mode, "clocks": n, "out": out_tog / n}
    res.update({k: v / n for k, v in tot.items()})
    for k in ("reg", "srl", "ram"):
        res[k] = res[f"{k}_p16"] + res[f"{k}_new"]
    return res


def core8_activity(data, w: int = 8, mode: str = "paper") -> dict:
    """The same measure for the 8-point core on its own (one sample per clock)."""
    cfg = Config(w=w, mode=mode)
    p = pipeline8.Pipeline8(cfg)
    wid = rotator.widths(w, cfg.M)
    names = ("L7", "R1", "R2", "O1", "F4", "O2", "L2", "Q1", "Q2", "O3", "DL", "RE", "IM", "OUT", "PC")
    prev, tot, n = None, 0, 0
    for i, x in enumerate(data):
        p.step(int(x))
        s = p.s
        cur = [list(getattr(s, nm)) if isinstance(getattr(s, nm), (list, tuple)) else [getattr(s, nm)] for nm in names]
        cur += [list(s.PA), list(s.PB)]
        widths = [w] * len(names) + [wid["rsu"], wid["rot"]]
        if prev is not None and i > 2 * pipeline8.LATENCY:
            tot += sum(_list_bits(a, b, ww) for a, b, ww in zip(cur, prev, widths))
            n += 1
        prev = cur
    return {"M": 8, "w": w, "mode": mode, "clocks": n, "reg": tot / n, "srl": 0.0, "ram": 0.0}


def photo_stream(n: int, name: str = "camera") -> np.ndarray:
    """Rows of a photograph as one stream of 8-bit samples - 128 (raster order)."""
    img = np.asarray(images.load(name), dtype=np.int64) - 128
    return img.reshape(-1)[:n]


def random_stream(n: int, seed: int = 0) -> np.ndarray:
    return np.random.default_rng(seed).integers(-128, 128, n)
