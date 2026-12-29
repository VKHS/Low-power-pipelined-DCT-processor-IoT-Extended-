"""Table rotation units: directions found by exhaustive search, realised angles and gains, and the
rounding of the micro-rotations."""
import itertools
import math

import numpy as np
import pytest

from pdct import analysis, dct4, trot


def test_best_sigma_is_the_exhaustive_optimum():
    n = 8
    shifts = range(n)
    for theta in (0.05, 0.3, -0.61, 0.9, 1.1):
        best = trot.best_sigma(theta, n)
        err = abs(sum(s * math.atan(2.0 ** -k) for s, k in zip(best, shifts)) - theta)
        for sg in itertools.product((-1, 1), repeat=n):
            assert err <= abs(sum(s * math.atan(2.0 ** -k) for s, k in zip(sg, shifts)) - theta) + 1e-12


@pytest.mark.parametrize("mode,angle,gain", [("paper", 7.7e-3, 1.0e-3), ("fine", 3.1e-5, 2e-6)])
def test_angle_and_gain_errors(mode, angle, gain):
    rows = [r for r in analysis.table_units() if r["mode"] == mode]
    assert rows
    assert max(r["max_angle_err"] for r in rows) < angle
    assert max(abs(r["gain_err"]) for r in rows) < gain


def test_micro_rotation_rounds_with_the_dropped_bit():
    # P - rnd(Q >> 1): rnd adds bit 0 of Q (the dropped bit) as a carry
    for P in (-9, 0, 7, 100):
        for Q in (-7, -6, -1, 0, 1, 5, 6):
            p, q = trot.micro(P, Q, (1,), (1,))
            assert p == P - ((Q >> 1) + (Q & 1))
            assert q == Q + ((P >> 1) + (P & 1))


def test_every_unit_has_one_gain_for_all_entries():
    for N in (16, 32, 64):
        for mode in ("paper", "fine"):
            for u in dct4.plan(N, mode).trot_units():
                assert abs(u.realised_gain - u.gain) / u.gain == pytest.approx(abs(u.gain_error), abs=1e-12)
                assert u.n == trot.CORDIC_SETS[mode].n


def test_apply_entry_rotates_by_the_realised_angle():
    u = dct4.plan(32, "fine").unit_a
    for e in u.entries[:6]:
        x, y = 3000 << 8, -1200 << 8
        re, im = trot.apply_entry(x, y, e, u)
        z = complex(re, im) / complex(x, y)
        assert abs(abs(z) - u.realised_gain) < 1e-3
        ang = math.atan2(z.imag, z.real) % (2 * math.pi)
        assert min(abs(ang - e.realised(u.shifts) % (2 * math.pi)), 2 * math.pi - abs(ang - e.realised(u.shifts) % (2 * math.pi))) < 1e-3
