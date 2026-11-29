"""The streaming 16- to 128-point processors (cycle model, pdct.stream) against the bit-accurate
model (pdct.scalable): every output word, the latency, pauses and the leaf schedule."""
import numpy as np
import pytest

from pdct import scalable, stream
from pdct.core8 import Config

RNG = np.random.default_rng(57)
FRAMES = {16: 24, 32: 12, 64: 6, 128: 4}
LATENCY = {"paper": {16: 62, 32: 161, 64: 351, 128: 730}, "fine": {16: 62, 32: 193, 64: 415, 128: 858}}
BANKS = {"paper": {16: 2, 32: 3, 64: 4, 128: 5}, "fine": {16: 2, 32: 4, 64: 5, 128: 5}}


@pytest.mark.parametrize("M,w,mode", [(16, 8, "paper"), (32, 8, "paper"), (32, 16, "fine"), (64, 12, "paper"),
                                      (64, 10, "fine"), (128, 8, "paper"), (128, 16, "fine")])
def test_stream_equals_bit_accurate_model(M, w, mode):
    cfg = Config(w=w, mode=mode)
    frames = RNG.integers(-128, 128, (FRAMES[M], M))
    out, clocks = stream.run_frames(frames.tolist(), M, cfg)
    assert np.array_equal(np.array(out), scalable.dct_fixed(frames, M, cfg))
    assert clocks == M * len(frames) + LATENCY[mode][M]


@pytest.mark.parametrize("M", [32, 128])
def test_paused_input_changes_nothing_but_time(M):
    cfg = Config(w=12)
    frames = RNG.integers(-128, 128, (FRAMES[M], M))
    total = M * len(frames) + LATENCY["paper"][M]
    gaps = set(RNG.choice(np.arange(total), total // 5, replace=False).tolist())
    out, clocks = stream.run_frames(frames.tolist(), M, cfg, gaps=gaps)
    assert np.array_equal(np.array(out), scalable.dct_fixed(frames, M, cfg))
    assert clocks > total


@pytest.mark.parametrize("mode", ["paper", "fine"])
def test_latency_and_output_memory(mode):
    for M in (16, 32, 64, 128):
        tm = stream.timing(M, mode)
        assert tm["latency"] == LATENCY[mode][M]
        assert tm["banks"] == BANKS[mode][M]
        # every coefficient is written before it is read and is not overwritten before it is read
        for k, t in enumerate(tm["write"]):
            assert t < tm["R0"] + k
            assert tm["R0"] + k - t <= tm["banks"] * M - 1


def test_every_clock_enables_exactly_one_leaf():
    pr = stream.Processor(128, 8, "paper")
    counts = {}
    for c in range(128 * 6):
        r = pr.tick(int(RNG.integers(-64, 64)))
        if c < 128 * 2:
            continue
        assert r is not None
        name = next(n for n, nd in pr.leaves.items() if nd is r[0])
        counts[name] = counts.get(name, 0) + 1
    assert counts == {"dct4_64": 256, "dct4_32": 128, "dct4_16": 64, "dct4_8": 32, "dct8": 32}


def test_first_output_is_x0_in_natural_order():
    cfg = Config(w=12)
    M = 64
    pr = stream.StreamProcessor(M, cfg)
    frame = RNG.integers(-128, 128, M)
    ref = scalable.dct_fixed(frame, M, cfg)
    got = []
    for t in range(M + pr.LATENCY + M):
        y, valid = pr.step(int(frame[t]) if t < M else 0)
        if valid:
            got.append(y)
    assert got[:M] == ref.tolist()
