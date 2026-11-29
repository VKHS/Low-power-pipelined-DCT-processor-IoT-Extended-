"""Bit-accurate model of the M-point processor, M = 8, 16, 32, 64, 128.

    M = 8     the paper's 8-point processor (``core8``)
    M = 16    the paper's 16-point processor (``core16``): stage 1, the 8-point graph on s / 2 and
              the folded DCT-IV of eight points
    M >= 32   stage 1  s(n) = x(n) + x(M-1-n),  d(n) = x(n) - x(M-1-n),  n = 0 .. M/2-1
              even outputs X(2k)   = the M/2-point processor on s(n) halved (von Neumann)
              odd outputs  X(2k+1) = the DCT-IV unit of M/2 points on d(n) (``dct4``)

so the 128-point processor contains the 64-, 32-, 16- and 8-point processors and DCT-IV units of
64, 32, 16 and 8 points.  The outputs are the orthonormal M-point DCT divided by sqrt(M/4), with
F = W - B_IN - 1 fraction bits (DCT / sqrt2 for M = 8, DCT / 2 for M = 16, DCT / (2 sqrt2),
DCT / 4, DCT / (4 sqrt2) for M = 32, 64, 128): every output stays inside the word.

``dct_fixed`` works on one frame or on a whole array of frames (NumPy int64).
"""
from __future__ import annotations

import numpy as np

from . import core8, core16, dct4
from .core8 import Config, align_input
from .fixedpoint import rno

SIZES = (8, 16, 32, 64, 128)


def gain(M: int) -> float:
    """Processor output / orthonormal DCT."""
    return 1.0 / np.sqrt(M / 4.0)


def _core8(v, cfg: Config):
    p = core8.stage1(v)
    q = core8.stage2(p)
    t = core8.stage3(q, cfg.M)
    return core8.stage4(t, cfg.M)


def _core16(v, cfg: Config):
    """``core16.dct16_fixed`` without the input alignment (v: 16 internal words)."""
    x = np.stack([np.asarray(c, dtype=np.int64) for c in v], axis=-1)
    out = core16.dct16_fixed(x, Config(w=cfg.w, mode=cfg.mode, b_in=cfg.b_in, f_in=cfg.F))
    return [out[..., i] for i in range(16)]


def dct_internal(v, M: int, cfg: Config, trace: dict | None = None):
    """The M-point graph on a list of M internal words (no input alignment)."""
    if M == 8:
        return _core8(v, cfg)
    if M == 16:
        return _core16(v, cfg)
    N = M // 2
    s = [v[n] + v[M - 1 - n] for n in range(N)]
    d = [v[n] - v[M - 1 - n] for n in range(N)]
    for a, b in zip(s, d):
        dct4.probe(f"fold_{M}.wide", a)
        dct4.probe(f"fold_{M}.word", b)
    sub = {} if trace is not None else None
    even = dct_internal([rno(z, 1) for z in s], N, cfg, sub)
    odd = dct4.dct4_fixed(d, N, cfg.mode, sub if trace is None else trace.setdefault(f"dct4_{N}", {}))
    out = [None] * M
    for k in range(N):
        out[2 * k] = even[k]
        out[2 * k + 1] = odd[k]
    if trace is not None:
        trace[f"fold_{M}"] = s + d
        trace[f"even_{M}"] = sub
    return out


def dct_fixed(x, M: int, cfg: Config = Config(), trace: dict | None = None):
    """M-point DCT of the processor: ``x`` int array (..., M) of input words -> (..., M) outputs."""
    x = np.asarray(x, dtype=np.int64)
    if x.shape[-1] != M:
        raise ValueError(f"last axis must have {M} samples")
    if M == 8:
        return core8.dct8_fixed(x, cfg)
    if M == 16:
        return core16.dct16_fixed(x, cfg)
    v = [align_input(x[..., i], cfg) for i in range(M)]
    out = dct_internal(v, M, cfg, trace)
    return np.stack([np.asarray(c, dtype=np.int64) for c in out], axis=-1)


def dct_approx(x, M: int, cfg: Config = Config()) -> np.ndarray:
    """Processor output scaled back to the orthonormal DCT (floating point)."""
    return dct_fixed(x, M, cfg).astype(float) / gain(M) / 2.0 ** cfg.F


def units(M: int, mode: str) -> dict:
    """Rotation and twiddle units of the M-point processor, by DCT-IV size."""
    out = {}
    N = M // 2
    while N >= 16:
        out[N] = dct4.plan(N, mode)
        N //= 2
    return out
