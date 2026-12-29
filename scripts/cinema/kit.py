"""A small stage for films: drawing (Skia), easing, and GIF and MP4 files.

A film is a function ``draw(pen, t)`` that paints the picture of second ``t`` in logical units (1200 wide).
``render`` steps the clock and writes

    <name>.gif   1200 pixels wide, one palette for all pictures, no dithering, so flat areas stay flat and small
    <name>.mp4   1920 pixels wide, for slides and talks

Needs skia-python, numpy, pillow, ffmpeg and gifsicle.  Fonts: Inter, DejaVu Sans Mono.
"""
from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import skia

from figs.colors import GROUND

W = 1200                                                # logical width of every film


# ------------------------------------------------------------------------------------------ time
def clamp(v: float, a: float = 0.0, b: float = 1.0) -> float:
    return a if v < a else b if v > b else v


def lerp(a, b, f: float):
    if isinstance(a, (tuple, list)):
        return tuple(x + (y - x) * f for x, y in zip(a, b))
    return a + (b - a) * f


def smooth(f: float) -> float:
    """Slow, fast, slow."""
    f = clamp(f)
    return f * f * f * (f * (6 * f - 15) + 10)


def ease_in_out(f: float) -> float:
    """The same, less pronounced."""
    f = clamp(f)
    return f * f * (3 - 2 * f)


def ease_out(f: float) -> float:
    return 1 - (1 - clamp(f)) ** 3


def ease_in(f: float) -> float:
    return clamp(f) ** 3


def spring(f: float, over: float = 1.4) -> float:
    """Arrives a little too far and comes back."""
    f = clamp(f) - 1
    return 1 + f * f * ((over + 1) * f + over)


def part(t: float, a: float, b: float, ease=smooth) -> float:
    """Progress 0 ... 1 of the time between a and b."""
    return ease((t - a) / (b - a)) if b > a else float(t >= a)


def pulse(t: float, at: float, rise: float = 0.10, fall: float = 0.35) -> float:
    """A flash at time ``at``: up fast, down slowly."""
    if t < at - rise or t > at + fall:
        return 0.0
    return smooth((t - at + rise) / rise) if t < at else 1 - smooth((t - at) / fall)


def window(t: float, a: float, b: float, fade: float = 0.3) -> float:
    """1 between a and b with soft ends."""
    return min(part(t, a, a + fade), 1 - part(t, b - fade, b))


# ------------------------------------------------------------------------------------------ colour
def rgb(c: str) -> tuple:
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def mix(a: str, b: str, f: float) -> str:
    f = clamp(f)
    return "#" + "".join(f"{round(x + (y - x) * f):02x}" for x, y in zip(rgb(a), rgb(b)))


def colour(c: str, a: float = 1.0) -> int:
    r, g, b = rgb(c)
    return skia.ColorSetARGB(round(255 * clamp(a)), r, g, b)


# ------------------------------------------------------------------------------------------ pen
_FACES: dict = {}


def face(weight: int = 400, mono: bool = False, display: bool = False, plain: bool = False) -> skia.Typeface:
    key = (weight, mono, display, plain)
    if key not in _FACES:
        names = ("DejaVu Sans",) if plain else ("DejaVu Sans Mono",) if mono else (("Inter Display", "Inter") if display else ("Inter",))
        style = skia.FontStyle(weight, skia.FontStyle.kNormal_Width, skia.FontStyle.kUpright_Slant)
        mgr = skia.FontMgr()
        got = None
        for n in names:
            got = mgr.matchFamilyStyle(n, style)
            if got:
                break
        _FACES[key] = got or mgr.legacyMakeTypeface("DejaVu Sans", style)
    return _FACES[key]


class Pen:
    """Skia canvas with short calls.  Angles in degrees, colours as #rrggbb with an alpha."""

    def __init__(self, canvas: skia.Canvas):
        self.c = canvas

    # -------------------------------------------------------------- state
    def save(self):
        self.c.save()

    def restore(self):
        self.c.restore()

    def move(self, x: float, y: float):
        self.c.translate(x, y)

    def turn(self, deg: float):
        self.c.rotate(deg)

    def zoom(self, k: float, ky: float | None = None):
        self.c.scale(k, k if ky is None else ky)

    def layer(self, a: float):
        """Everything until restore() with one common alpha."""
        self.c.saveLayerAlpha(None, round(255 * clamp(a)))

    def clip(self, x, y, w, h, r=0.0):
        self.c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), r, r), skia.ClipOp.kIntersect, True)

    # -------------------------------------------------------------- shapes
    @staticmethod
    def _fill(c, a):
        return skia.Paint(AntiAlias=True, Color=colour(c, a))

    @staticmethod
    def _stroke(c, w, a, cap="round", dash=None, phase=0.0):
        p = skia.Paint(AntiAlias=True, Color=colour(c, a), Style=skia.Paint.kStroke_Style, StrokeWidth=w,
                       StrokeCap={"round": skia.Paint.kRound_Cap, "butt": skia.Paint.kButt_Cap}[cap], StrokeJoin=skia.Paint.kRound_Join)
        if dash:
            p.setPathEffect(skia.DashPathEffect.Make(list(dash), phase))
        return p

    def circle(self, x, y, r, fill=None, a=1.0, stroke=None, w=1.0, sa=None):
        if r <= 0:
            return
        if fill:
            self.c.drawCircle(x, y, r, self._fill(fill, a))
        if stroke:
            self.c.drawCircle(x, y, r, self._stroke(stroke, w, a if sa is None else sa))

    def rect(self, x, y, w, h, r=0.0, fill=None, a=1.0, stroke=None, sw=1.0, sa=None, dash=None):
        box = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), r, r)
        if fill:
            self.c.drawRRect(box, self._fill(fill, a))
        if stroke:
            self.c.drawRRect(box, self._stroke(stroke, sw, a if sa is None else sa, dash=dash))

    def line(self, x0, y0, x1, y1, c, w=2.0, a=1.0, cap="round", dash=None, phase=0.0):
        self.c.drawLine(x0, y0, x1, y1, self._stroke(c, w, a, cap, dash, phase))

    def path(self, p: skia.Path, c, w=2.0, a=1.0, trim=None, dash=None, phase=0.0, cap="round"):
        """Outline of a path; ``trim`` = (from, to) draws only that part of its length."""
        if trim is not None:
            f0, f1 = clamp(trim[0]), clamp(trim[1])
            if f1 <= f0:
                return
            m = skia.PathMeasure(p, False)
            cut = skia.Path()
            m.getSegment(f0 * m.getLength(), f1 * m.getLength(), cut, True)
            p = cut
        self.c.drawPath(p, self._stroke(c, w, a, cap, dash, phase))

    def area(self, p: skia.Path, c, a=1.0):
        self.c.drawPath(p, self._fill(c, a))

    def poly(self, pts, c, a=1.0):
        p = skia.Path()
        p.addPoly([skia.Point(*q) for q in pts], True)
        self.c.drawPath(p, self._fill(c, a))

    def arc(self, x, y, r, a0, sweep, c, w=2.0, a=1.0, cap="round"):
        self.c.drawArc(skia.Rect.MakeLTRB(x - r, y - r, x + r, y + r), a0, sweep, False, self._stroke(c, w, a, cap))

    def pie(self, x, y, r, a0, sweep, c, a=1.0):
        self.c.drawArc(skia.Rect.MakeLTRB(x - r, y - r, x + r, y + r), a0, sweep, True, self._fill(c, a))

    def halo(self, x, y, r, c, a=0.3):
        """Light around something at work: two flat rings, which a GIF stores in few bytes."""
        if a > 0.004 and r > 0:
            self.c.drawCircle(x, y, r, self._fill(c, a * .45))
            self.c.drawCircle(x, y, r * .70, self._fill(c, a * .55))

    def arrow(self, x0, y0, x1, y1, c, w=3.0, a=1.0, head=11.0):
        d = math.hypot(x1 - x0, y1 - y0)
        if d < 1e-6:
            return
        ux, uy = (x1 - x0) / d, (y1 - y0) / d
        h = min(head, d)
        bx, by = x1 - ux * h * .9, y1 - uy * h * .9
        self.line(x0, y0, bx, by, c, w, a, cap="butt")
        self.poly([(x1, y1), (x1 - ux * h - uy * h * .48, y1 - uy * h + ux * h * .48), (x1 - ux * h + uy * h * .48, y1 - uy * h - ux * h * .48)], c, a)

    def image(self, im: skia.Image, x, y, w, h, a=1.0, crisp=False):
        s = skia.SamplingOptions(skia.FilterMode.kNearest) if crisp else skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)
        p = skia.Paint(AntiAlias=True)
        p.setAlphaf(clamp(a))
        self.c.drawImageRect(im, skia.Rect.MakeWH(im.width(), im.height()), skia.Rect.MakeXYWH(x, y, w, h), s, p)

    # -------------------------------------------------------------- text
    def _font(self, size, weight, mono, display, plain=False):
        f = skia.Font(face(weight, mono, display, plain), size)
        f.setSubpixel(True)
        f.setEdging(skia.Font.Edging.kAntiAlias)
        f.setHinting(skia.FontHinting.kNone)
        return f

    def _runs(self, s, size, weight, mono, display):
        """The text in pieces, each with a font that has its characters (Inter lacks a few signs)."""
        main, plain, out = self._font(size, weight, mono, display), None, []
        for ch in s:
            f = main
            if main.unicharToGlyph(ord(ch)) == 0:
                plain = plain or self._font(size * .92, 400, False, False, True)
                f = plain
            if out and out[-1][1] is f:
                out[-1][0] += ch
            else:
                out.append([ch, f])
        return out

    def width(self, s, size, weight=400, mono=False, display=False) -> float:
        return sum(f.measureText(r) for r, f in self._runs(s, size, weight, mono, display))

    def text(self, x, y, s, size=16, c="#1d1f23", weight=400, anchor="start", a=1.0, mono=False, display=False):
        if a <= 0.004 or not s:
            return 0.0
        runs = self._runs(s, size, weight, mono, display)
        w = sum(f.measureText(r) for r, f in runs)
        x -= {"start": 0, "middle": w / 2, "end": w}[anchor]
        for r, f in runs:
            self.c.drawTextBlob(skia.TextBlob.MakeFromString(r, f), x, y, self._fill(c, a))
            x += f.measureText(r)
        return w

    def digits(self, x, y, s, size=16, c="#1d1f23", weight=600, anchor="start", a=1.0, display=False):
        """A number whose digits all take the same width, so it does not tremble while it counts."""
        f = self._font(size, weight, False, display)
        cell = f.measureText("0")
        ws = [cell if ch.isdigit() else f.measureText(ch) for ch in s]
        x -= {"start": 0, "middle": sum(ws) / 2, "end": sum(ws)}[anchor]
        for ch, w in zip(s, ws):
            self.c.drawTextBlob(skia.TextBlob.MakeFromString(ch, f), x + (w - f.measureText(ch)) / 2, y, self._fill(c, a))
            x += w


# ------------------------------------------------------------------------------------------ paths
def curve(p0, p1, bend: float = 0.5) -> skia.Path:
    """Horizontal at both ends."""
    p = skia.Path()
    m = (p1[0] - p0[0]) * bend
    p.moveTo(*p0)
    p.cubicTo(p0[0] + m, p0[1], p1[0] - m, p1[1], *p1)
    return p


class Way:
    """A path on which something travels: ``at(f)`` is the place after the fraction f of its length."""

    def __init__(self, path: skia.Path):
        self.p = path
        self.m = skia.PathMeasure(path, False)
        self.len = self.m.getLength()

    def at(self, f: float) -> tuple:
        got = self.m.getPosTan(clamp(f) * self.len)
        q = got[0]
        return q.x(), q.y()

    def angle(self, f: float) -> float:
        v = self.m.getPosTan(clamp(f) * self.len)[1]
        return math.degrees(math.atan2(v.y(), v.x()))


# ------------------------------------------------------------------------------------------ film
_SCENE = None


def _paint(draw, t: float, h: float, width: int) -> np.ndarray:
    k = width / W
    s = skia.Surface(width, round(h * k / 2) * 2)
    c = s.getCanvas()
    c.clear(colour(GROUND))                              # an odd height leaves a line that the scene does not reach
    c.scale(k, k)
    draw(Pen(c), t)
    return s.makeImageSnapshot().toarray(colorType=skia.kRGB_888x_ColorType)[..., :3]


def _init(maker, args):
    global _SCENE
    _SCENE = maker(*args)


def _job(a):
    t, width = a
    return _paint(_SCENE.draw, t, _SCENE.h, width)


class Film:
    """What a scene module returns: draw(pen, t), its length and its height in logical units."""

    def __init__(self, draw, seconds: float, h: float = 675):
        self.draw, self.seconds, self.h = draw, seconds, h


def still(film: Film, t: float, out: Path, width: int = W) -> None:
    from PIL import Image
    Image.fromarray(_paint(film.draw, t, film.h, width)).save(out)


def frames(maker, args, film: Film, fps: float, width: int, workers: int | None = None):
    """The pictures of a film, in order; every worker builds the scene once."""
    n = round(film.seconds * fps)
    todo = [(i / fps, width) for i in range(n)]
    with ProcessPoolExecutor(workers or os.cpu_count() or 1, initializer=_init, initargs=(maker, args)) as ex:
        yield from ex.map(_job, todo, chunksize=4)


# ------------------------------------------------------------------------------------------ palette
def _lab(c: np.ndarray) -> np.ndarray:
    """OKLab of 8-bit colours (n, 3)."""
    v = c.astype(np.float32) / 255
    v = np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)
    m = v @ np.array([[.4122214708, .2119034982, .0883024619], [.5363325363, .6806995451, .2817188376], [.0514459929, .1073969566, .6299787005]], np.float32)
    m = np.cbrt(m)
    return m @ np.array([[.2104542553, 1.9779984951, .0259040371], [.7936177850, -2.4285922050, .7827717662], [-.0040720468, .4505937099, -.8086757660]], np.float32)


def palette(sample: list, keep: int = 64, size: int = 255) -> np.ndarray:
    """One palette for a film: the flat colours exactly, the steps between them by clustering in OKLab."""
    packed = np.concatenate([(p[..., 0].astype(np.uint32) << 16 | p[..., 1].astype(np.uint32) << 8 | p[..., 2]).ravel() for p in sample])
    val, cnt = np.unique(packed, return_counts=True)
    col = np.stack([val >> 16, val >> 8 & 255, val & 255], 1).astype(np.uint8)
    if len(col) <= size:
        return col
    order = np.argsort(-cnt)
    lab = _lab(col)
    fixed = [order[0]]
    for i in order[1:4000]:                              # frequent colours that differ from each other
        if len(fixed) >= keep:
            break
        if np.min(np.sum((lab[fixed] - lab[i]) ** 2, 1)) > 6e-5:
            fixed.append(i)
    rng = np.random.default_rng(0)
    weight = cnt.astype(np.float64) ** 0.5
    pick = order[:60000]
    p, wgt = lab[pick], weight[pick]
    cen = np.concatenate([lab[fixed], p[rng.choice(len(p), size - len(fixed), replace=False, p=wgt / wgt.sum())]])
    for _ in range(14):
        d = ((p ** 2).sum(1)[:, None] + (cen ** 2).sum(1)[None] - 2 * p @ cen.T)
        near = d.argmin(1)
        for k in range(len(fixed), size):
            m = near == k
            if m.any():
                cen[k] = np.average(p[m], axis=0, weights=wgt[m])
            else:
                cen[k] = p[np.argmax(d.min(1) * wgt)]
    out = np.zeros((size, 3), np.uint8)
    out[:len(fixed)] = col[fixed]
    d = ((p ** 2).sum(1)[:, None] + (cen ** 2).sum(1)[None] - 2 * p @ cen.T)
    for k in range(len(fixed), size):
        out[k] = col[pick[d[:, k].argmin()]]
    return out


class Mapper:
    """Every colour to its nearest entry, always the same one, so a still area stays still."""

    def __init__(self, pal: np.ndarray):
        self.pal, self.lab = pal, _lab(pal)
        self.lut = np.full(1 << 24, 255, np.uint8)

    def __call__(self, im: np.ndarray) -> np.ndarray:
        k = im[..., 0].astype(np.uint32) << 16 | im[..., 1].astype(np.uint32) << 8 | im[..., 2]
        idx = self.lut[k]
        if (idx == 255).any():
            new = np.unique(k[idx == 255])
            c = _lab(np.stack([new >> 16, new >> 8 & 255, new & 255], 1).astype(np.uint8))
            for a in range(0, len(new), 20000):
                q = c[a:a + 20000]
                d = (q ** 2).sum(1)[:, None] + (self.lab ** 2).sum(1)[None] - 2 * q @ self.lab.T
                self.lut[new[a:a + 20000]] = d.argmin(1).astype(np.uint8)
            idx = self.lut[k]
        return idx


def write_gif(pics, out: Path, fps: float, lossy: int = 30, colours: int = 128, sample_every: int = 12) -> None:
    from PIL import Image
    pics = list(pics)
    pal = palette(pics[::sample_every] + [pics[-1]], colours * 7 // 16, colours)
    to = Mapper(pal)
    flat = list(pal.ravel()) + [0] * (768 - pal.size)
    ims = []
    for p in pics:
        im = Image.fromarray(to(p), "P")
        im.putpalette(flat)
        ims.append(im)
    ims[0].save(out, save_all=True, append_images=ims[1:], duration=round(1000 / fps), loop=0, optimize=False, disposal=1)
    if shutil.which("gifsicle"):
        cmd = ["gifsicle", "-b", "-O3", "--no-warnings"] + ([f"--lossy={lossy}"] if lossy else [])
        subprocess.run([*cmd, str(out)], check=True)


COLOUR = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]


def write_mp4(pics, out: Path, fps: float, size: tuple, crf: int = 23) -> None:
    w, h = size
    with tempfile.TemporaryDirectory() as tmp:
        part_file = Path(tmp) / "film.mp4"
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
               "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=bicubic+accurate_rnd+full_chroma_int+full_chroma_inp,format=yuv420p",
               "-c:v", "libx264", "-preset", "slow", "-crf", str(crf), *COLOUR, "-movflags", "+faststart", str(part_file)]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for im in pics:
            p.stdin.write(np.ascontiguousarray(im).tobytes())
        p.stdin.close()
        if p.wait():
            raise RuntimeError("ffmpeg failed")
        shutil.move(str(part_file), out)


def render(maker, args, out: Path, gif_fps: float = 25, mp4_fps: float = 30, lossy: int = 30, colours: int = 128, gif_width: int = W, mp4: bool = True) -> Film:
    film = maker(*args)
    write_gif(frames(maker, args, film, gif_fps, gif_width), out.with_suffix(".gif"), gif_fps, lossy, colours)
    if mp4:
        write_mp4(frames(maker, args, film, mp4_fps, 1920), out.with_suffix(".mp4"), mp4_fps, (1920, round(film.h * 1920 / W / 2) * 2))
    return film
