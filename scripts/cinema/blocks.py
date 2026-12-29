"""07_larger_blocks: the same photograph, the same number of coefficients, five sizes of the transform.

One of 64 coefficients is kept (zig-zag order) with blocks of 8 x 8, 16 x 16, 32 x 32, 64 x 64 and 128 x 128.
Coefficients from the bit-accurate processors with words of 12 bits, rows first, then columns.
"""
from __future__ import annotations

import numpy as np
import skia

from figs.colors import CARD, FRAME, FRAME_TEXT, GROUND, INK, INK2, LINE, TEXT
from pdct import dct2d
from pdct.images import luma

from .kit import Film, Pen, clamp, ease_in_out, lerp, mix, part, window

SIZES = (8, 16, 32, 64, 128)
RATIO = 64
PX, PY, PK = 436, 112, 1.9
SWEEP, HOLD, LAST = .75, 1.25, 2.1


def image(a: np.ndarray) -> skia.Image:
    g = np.asarray(a, np.uint8)
    return skia.Image.fromarray(np.dstack([g, g, g, np.full_like(g, 255)]).copy(), colorType=skia.kRGBA_8888_ColorType)


class Blocks:
    def __init__(self):
        from skimage import data
        self.img = luma(data.chelsea())[20:276, 40:424]
        self.pics, self.psnr = [], []
        for n in SIZES:
            c = dct2d.image_coefficients(self.img, 12, "paper", n) * dct2d.zonal_mask(n, n * n // RATIO)
            rec = np.clip(np.round(dct2d.reconstruct(c, self.img.shape)), 0, 255)
            self.pics.append(image(rec))
            self.psnr.append(dct2d.psnr(self.img, rec))
        assert all(b > a for a, b in zip(self.psnr, self.psnr[1:]))
        self.sent = self.img.size // RATIO
        self.starts, t = [], 0.0
        for q in range(5):
            self.starts.append(t)
            t += SWEEP + (HOLD if q < 4 else LAST)
        self.seconds = t

    def draw(self, pen: Pen, t: float):
        pen.rect(0, 0, 1200, 676, fill=GROUND)
        pen.text(40, 52, f"The same {self.sent:,} numbers, larger blocks", 30, INK, 700, display=True)
        pen.text(40, 81, f"One coefficient of {RATIO} is kept. A longer transform makes more of it.", 17, TEXT)
        q = max(i for i, a in enumerate(self.starts) if t >= a)
        u = t - self.starts[q]
        f = ease_in_out(u / SWEEP)
        h, w = (v * PK for v in self.img.shape)
        pen.image(self.pics[(q - 1) % 5], PX, PY, w, h)
        pen.save()
        pen.clip(PX, PY, w * f, h)
        pen.image(self.pics[q], PX, PY, w, h)
        pen.restore()
        n = SIZES[q]
        a = window(u, .25, SWEEP + .75, .3) * .55         # the blocks for a moment
        if a > 0 and n > 8:
            pen.save()
            pen.clip(PX, PY, w * f, h)
            for x in range(0, self.img.shape[1] + 1, n):
                pen.line(PX + PK * x, PY, PX + PK * x, PY + h, "#ffffff", 1.3, a, cap="butt")
            for y in range(0, self.img.shape[0] + 1, n):
                pen.line(PX, PY + PK * y, PX + w, PY + PK * y, "#ffffff", 1.3, a, cap="butt")
            pen.restore()
        if f < 1:
            pen.line(PX + w * f, PY, PX + w * f, PY + h, FRAME[0], 3.4, cap="butt")
        # the block sizes to the scale of the picture
        x0, y0 = 66, 598
        for i in range(4, -1, -1):
            s = SIZES[i] * PK
            on = f if i == q else (1 - f if i == (q - 1) % 5 else 0.0)
            pen.rect(x0, y0 - s, s, s, min(8, s * .18), fill=mix(CARD, FRAME[0], .16 * on) if i < 4 or on else CARD, stroke=mix(LINE, FRAME[0], on), sw=1.8 + 1.8 * on)
        g = part(u, SWEEP * .3, SWEEP * .8)
        for i, al in ((q, clamp(2 * g - 1)), ((q - 1) % 5, clamp(1 - 2 * g))):
            pen.text(66, 176, f"{SIZES[i]} × {SIZES[i]}", 52, FRAME_TEXT[0], 700, a=al, display=True)
        p = lerp(self.psnr[(q - 1) % 5], self.psnr[q], ease_in_out(u / SWEEP))
        pen.text(66, 226, "PSNR", 18, INK2, 500)
        pen.digits(126, 227, f"{p:.1f}", 32, INK, 700, display=True)
        pen.text(206, 226, "dB", 18, INK2, 500)
        pen.text(66, 262, f"{self.sent:,} numbers for the picture", 17, INK2, 500)
        pen.text(66, 285, "in every size", 17, INK2, 500)
        pen.text(PX, PY + h + 30, "bit-accurate processors, words of 12 bits", 15, INK2)


def scene() -> Film:
    b = Blocks()
    return Film(b.draw, b.seconds, 676)
