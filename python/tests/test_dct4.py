"""DCT-IV units of 16, 32 and 64 points: the merged factorization, the plan of units, the word
ranges (no overflow) and the definition."""
import numpy as np
import pytest

from pdct import analysis, dct4, scalable, trot

RNG = np.random.default_rng(11)


def dct4_definition(d):
    N = d.shape[-1]
    n = np.arange(N)
    C = np.cos(np.pi / N * (n[:, None] + 0.5) * (n[None, :] + 0.5))
    return d @ C.T


@pytest.mark.parametrize("N", [16, 32, 64])
def test_fine_constants_follow_the_definition(N):
    d = RNG.uniform(-0.5, 0.5, (64, N))
    words = [(d[:, i] * (1 << 20)).astype(np.int64) for i in range(N)]
    y = np.array(dct4.dct4_fixed(words, N, "fine")).T / (1 << 20)
    ref = np.sqrt(2) / N * dct4_definition(d)
    err = np.sqrt(np.mean((y - ref) ** 2)) / np.sqrt(np.mean(ref ** 2))
    assert err < 1e-4


@pytest.mark.parametrize("N", [16, 32, 64])
def test_paper_constants_stay_within_their_angle_and_gain_errors(N):
    d = RNG.uniform(-0.5, 0.5, (64, N))
    words = [(d[:, i] * (1 << 20)).astype(np.int64) for i in range(N)]
    y = np.array(dct4.dct4_fixed(words, N, "paper")).T / (1 << 20)
    ref = np.sqrt(2) / N * dct4_definition(d)
    err = np.sqrt(np.mean((y - ref) ** 2)) / np.sqrt(np.mean(ref ** 2))
    assert err < 0.03


def test_output_index_is_a_permutation():
    for N in (16, 32, 64):
        for mode in ("paper", "fine"):
            idx = [i for pair in dct4.output_index(N, mode) for i in pair]
            assert sorted(idx) == list(range(N))


def test_rotation_counts_and_pipelines():
    rc = {r["n"]: r for r in analysis.rotation_counts()}
    assert {n: rc[n]["general_rotations"] for n in (32, 64, 128)} == {32: 23, 64: 55, 128: 125}
    assert {n: rc[n]["micro_pipelines"] for n in (32, 64, 128)} == {32: 1, 64: 2, 128: 4}


def test_bypass_entries_only_where_the_gain_is_one():
    """x 1 and x j entries skip the micro-rotations only in the twiddle units (gain 1); units A and
    P scale every entry by sqrt(2) or 1 through the same micro-rotations."""
    for N in (16, 32, 64):
        pl = dct4.plan(N, "paper")
        for u in pl.trot_units():
            if any(e.kind != trot.ROT for e in u.entries):
                assert u.gain == pytest.approx(1.0)


def test_range_no_word_leaves_its_register():
    """Every node of the 32-, 64- and 128-point processors driven to its extremes (sign patterns of
    its exact linear coefficients) and by random frames: no overflow at W = 8 and W = 16."""
    scan = analysis.range_scan(ws=(8, 16), n_random=300)
    for r in scan["rows"]:
        assert not r["overflow"], r
        assert r["max_fill"] <= 1.0


def test_range_of_the_scalable_model_on_extreme_frames():
    for M in (32, 64, 128):
        for s in (127, -128):
            x = np.full((1, M), s)
            y = scalable.dct_fixed(x, M, scalable.Config(w=8))
            assert np.all((y >= -(1 << 7)) & (y < 1 << 7))
