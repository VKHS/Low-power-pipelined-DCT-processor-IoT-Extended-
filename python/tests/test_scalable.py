"""The M-point processors as graphs (pdct.scalable): the 8- and 16-point processors are the
paper's, the larger ones follow the DCT within their constant and word-length errors."""
import numpy as np
import pytest

from pdct import core8, core16, reference, scalable
from pdct.core8 import Config

RNG = np.random.default_rng(3)


def test_8_and_16_points_are_the_papers_processors():
    for w, mode in ((8, "paper"), (12, "fine")):
        cfg = Config(w=w, mode=mode)
        x8 = RNG.integers(-128, 128, (200, 8))
        assert np.array_equal(scalable.dct_fixed(x8, 8, cfg), core8.dct8_fixed(x8, cfg))
        x16 = RNG.integers(-128, 128, (200, 16))
        assert np.array_equal(scalable.dct_fixed(x16, 16, cfg), core16.dct16_fixed(x16, cfg))


def test_even_half_is_the_half_size_processor_on_the_halved_sums():
    cfg = Config(w=12)
    for M in (32, 64, 128):
        x = RNG.integers(-128, 128, (20, M))
        y = scalable.dct_fixed(x, M, cfg)
        v = [scalable.align_input(x[..., i], cfg) for i in range(M)]
        N = M // 2
        s = [scalable.rno(v[n] + v[M - 1 - n], 1) for n in range(N)]
        even = np.stack(scalable.dct_internal(s, N, cfg), axis=-1)
        assert np.array_equal(y[..., 0::2], even)


@pytest.mark.parametrize("M,limit", [(32, 72), (64, 69), (128, 66)])
def test_fine_constants_at_w16(M, limit):
    x = RNG.integers(-128, 128, (400, M))
    y = scalable.dct_approx(x, M, Config(w=16, mode="fine"))
    r = reference.dct(x)
    sqnr = 10 * np.log10(np.mean(r ** 2) / np.mean((y - r) ** 2))
    assert sqnr > limit


@pytest.mark.parametrize("M,limit", [(32, 30), (64, 29), (128, 28)])
def test_paper_constants_at_w12(M, limit):
    x = RNG.integers(-128, 128, (400, M))
    y = scalable.dct_approx(x, M, Config(w=12, mode="paper"))
    r = reference.dct(x)
    sqnr = 10 * np.log10(np.mean(r ** 2) / np.mean((y - r) ** 2))
    assert sqnr > limit


def test_gain_is_one_over_sqrt_m_over_4():
    for M in scalable.SIZES:
        assert scalable.gain(M) == pytest.approx(1 / np.sqrt(M / 4))
