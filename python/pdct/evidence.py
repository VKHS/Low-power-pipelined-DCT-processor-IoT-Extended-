"""The numbers behind the results page (artifact/index.html) and docs/results.md.

``collect`` runs every experiment of ``analysis``, the second-route cross-checks and the fault
controls, and states the claims with their basis:

    built      computed here from the bit-accurate and cycle-accurate models and the vectors
    local      checked outside Python on the build machine (scripts/run_rtl_vsim.py: the RTL in
               the repository's Verilog simulator; scripts/run_hls_csim.py: g++ C simulation)
    ci         established by a CI job (Icarus Verilog, official ap_int headers, Octave)
    pending    configured but not yet run (the CI jobs of this repository)
    paper      quoted from the paper, not re-measured here
    projected  estimated by ``projection`` from the paper's measurements and this repository's
               inventory, timing and switching counts: not measured

Freshness: ``meta.source`` is the digest of python/pdct/*.py and vectors/*; a test fails when
the committed evidence.json was built from other sources.
"""
from __future__ import annotations

import hashlib
import json
import math
import platform
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from . import analysis as A
from . import core8, core16, dct2d, dct4, emit, flowgraph, pipeline2d, pipeline8, reference, rotator
from . import scalable, stream, trot
from .core8 import Config

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = 2
STREAM_KINDS = ("dct16", "dct32", "dct64", "dct128")

CITATION = {
    "authors": "AbdolVahab Khalili Sadaghiani, Behjat Forouzandeh",
    "title": "Novel low-power pipelined DCT processor for real-time IoT applications",
    "journal": "Journal of Real-Time Image Processing", "volume": 20, "article": 49, "year": 2023,
    "doi": "10.1007/s11554-023-01304-9",
}


# ============================================================================ helpers
def _clean(o, nd: int = 7):
    """JSON-safe copy: NumPy scalars to Python, floats rounded to ``nd`` significant digits,
    non-finite floats to None."""
    if isinstance(o, dict):
        return {str(k): _clean(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v, nd) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        if not math.isfinite(f):
            return None
        return float(f"{f:.{nd}g}")
    return o


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def source_digest(root: Path = ROOT) -> dict:
    """Digest of everything the numbers depend on: model sources and golden vectors."""
    files = sorted((root / "python" / "pdct").glob("*.py")) + sorted(p for p in (root / "vectors").iterdir()
                                                                       if p.is_file())
    h, n = hashlib.sha256(), 0
    for p in files:
        rel = p.relative_to(root).as_posix()
        h.update(f"{rel}:{_sha(p.read_bytes())}\n".encode())
        n += 1
    return {"sha256": h.hexdigest(), "n_files": n}


def environment() -> dict:
    env = {"python": platform.python_version(), "numpy": np.__version__, "platform": platform.system().lower()}
    try:
        import skimage
        env["scikit-image"] = skimage.__version__
    except Exception:                                                  # pragma: no cover
        pass
    return env


# ============================================================================ constants
def constants() -> dict:
    out = {}
    for m in rotator.MODE_NAMES:
        mode = rotator.MODES[m]
        rows = []
        for r in rotator.report(m):
            rot = mode.rotations[r["k"]]
            rows.append({**r, "rsu_terms_list": [list(t) for t in rot.rsu],
                         "rsd_re_list": [list(t) for t in rot.rsd_re], "rsd_im_list": [list(t) for t in rot.rsd_im],
                         "gain_err_im": rot.gain_error("im")})
        out[m] = {"rotations": rows, "ss2": {**rotator.ss2_report(m), "terms_list": [list(t) for t in mode.ss2]},
                  "G": mode.G, "E": mode.E, "S2": mode.S2, "widths_w12": rotator.widths(12, mode),
                  "widths_w16": rotator.widths(16, mode), "sixteen": core16.rotation_report(m)}
    out["fig6_note"] = rotator.paper_rsd_note()
    return out


def ss2_limit() -> dict:
    """1-D SQNR of the paper's constants with the stage-3 constant exact (sqrt(2)/2) and as drawn
    (0.1011_2), the rotations as realised -- isolates what limits the paper mode."""
    rng = np.random.default_rng(7)
    x = rng.integers(-128, 128, (20000, 8)).astype(float)
    ref = reference.dct(x) / np.sqrt(2)
    out = {}
    for name, c in (("0.1011_2", 0.6875), ("exact", 1 / np.sqrt(2))):
        y = flowgraph.dct8_graph(x, ss2=c, mode=rotator.MODES["paper"], exact_rot=False)
        out[name] = A.sqnr_db(ref, y)
    y = flowgraph.dct8_graph(x, ss2=0.6875)
    out["0.1011_2 with exact rotations"] = A.sqnr_db(ref, y)
    return out


# ============================================================================ vectors
def vector_sets(root: Path = ROOT) -> dict:
    vdir = root / "vectors"
    man = json.loads((vdir / "manifest.json").read_text())
    sets = {}
    for name, e in man.items():
        files = {}
        for suf in ("in.txt", "out.txt", "stim.hex", "expect.hex"):
            p = vdir / f"{name}_{suf}"
            if p.exists():
                b = p.read_bytes()
                files[suf] = {"sha256": _sha(b), "bytes": len(b)}
        sets[name] = {**e, "files": files}
    m = (vdir / "manifest.json").read_bytes()
    return {"sets": sets, "manifest": {"sha256": _sha(m), "bytes": len(m)}}


def _load_set(root: Path, name: str):
    vdir = root / "vectors"
    x = np.loadtxt(vdir / f"{name}_in.txt", dtype=np.int64, ndmin=2)
    y = np.loadtxt(vdir / f"{name}_out.txt", dtype=np.int64, ndmin=2)
    return x, y


def _functional(e: dict, x: np.ndarray) -> np.ndarray:
    if e["kind"] == "dct8":
        return core8.dct8_fixed(x, Config(w=e["w"], mode=e["mode"]))
    if e["kind"] == "dct16":
        return core16.dct16_fixed(x, Config(w=e["w"], mode=e["mode"]))
    if e["kind"] in STREAM_KINDS:
        return scalable.dct_fixed(x, e["n"], Config(w=e["w"], mode=e["mode"]))
    b = x.reshape(len(x), 8, 8)
    return np.swapaxes(dct2d.dct2d_fixed(b, e["w"], e["mode"], 8), -1, -2).reshape(len(x), 64)


def _cycle(e: dict, x: np.ndarray) -> np.ndarray:
    if e["kind"] == "dct8":
        out, _ = pipeline8.run_frames(x.tolist(), Config(w=e["w"], mode=e["mode"]))
        return np.array(out)
    if e["kind"] == "dct2d8":
        res = pipeline2d.run_blocks(x.reshape(len(x), 8, 8).tolist(), e["w"], e["mode"])
        return np.swapaxes(np.array(res), -1, -2).reshape(len(x), 64)
    if e["kind"] in STREAM_KINDS:
        out, _ = stream.run_frames(x.tolist(), e["n"], Config(w=e["w"], mode=e["mode"]))
        return np.array(out)
    return None


# ============================================================================ fault controls
@contextmanager
def _patched(obj, attr, value):
    old = getattr(obj, attr)
    setattr(obj, attr, value)
    try:
        yield
    finally:
        setattr(obj, attr, old)


def _with_rotation(mode: str, k: int, **changes):
    m = rotator.MODES[mode]
    rots = dict(m.rotations)
    rots[k] = rotator.Rotation(**{**rots[k].__dict__, **changes})
    return rotator.Mode(m.name, m.ss2, rots)


def controls(root: Path = ROOT) -> list[dict]:
    """Deliberate faults in the functional and in the cycle model; each must make at least one
    vector set fail (the vectors notice a wrong constant, rounding rule, tap or phase)."""
    man = json.loads((root / "vectors" / "manifest.json").read_text())
    data = {n: _load_set(root, n) for n in man}

    def failing(fn) -> list[str]:
        bad = []
        for n, e in man.items():
            x, y = data[n]
            try:
                got = fn(e, x)
            except Exception:
                got = None
            if got is not None and not np.array_equal(got, y):
                bad.append(n)
        return bad

    out = []

    def run(fault, layer, fn):
        bad = failing(fn)
        out.append({"fault": fault, "layer": layer, "failing": bad, "detected": len(bad) > 0})

    modes = dict(rotator.MODES)

    def with_modes(new, odd=None):
        """Run the functional models with other constant sets (8-point units and, through the
        16-point units built from them, the 16-point processor)."""
        m16 = {m: {"A": rotator.Mode(core16.MODES16[m]["A"].name, new[m].ss2,
                                     (odd or {}).get(m, core16.MODES16[m]["A"].rotations)), "B": new[m]}
               for m in new}

        def fn(e, x):
            with _patched(rotator, "MODES", new), _patched(core8, "MODES", new), _patched(core16, "MODES16", m16):
                return _functional(e, x)
        return fn

    run("x\u20334 and x\u20337 scaled by 0.1010\u2082 instead of 0.1011\u2082", "constants",
        with_modes({**modes, "paper": rotator.Mode("paper", ((1, 1), (3, 1)), modes["paper"].rotations)}))
    run("COR.2 Gaussian integer 50 + j20 instead of 50 + j21", "constants",
        with_modes({**modes, "paper": _with_rotation("paper", 2, b=20)}))
    run("RSD-2 without its last term", "constants",
        with_modes({**modes, "paper": _with_rotation("paper", 2, rsd_re=((5, -1), (12, 1)), rsd_im=((5, -1), (12, 1)))}))
    run("RSD-1 without the negation of X7", "constants",
        with_modes({**modes, "paper": _with_rotation("paper", 1, rsd_im=((3, 1), (5, 1)))}))
    odd = {}
    for m in rotator.MODE_NAMES:
        rots = dict(core16.MODES16[m]["A"].rotations)
        o3 = rots["O3"]
        rots["O3"] = rotator.Rotation(**{**o3.__dict__, "rsd_im": tuple((sh, -g) for sh, g in o3.rsd_im)})
        odd[m] = rots
    run("16-point O3 without the negation of its imaginary part", "constants", with_modes(modes, odd))

    def trunc_ss(e, x):
        with _patched(core8, "rno", lambda z, s: z >> s):
            return _functional(e, x)
    run("safe scaling \u00f72 truncates instead of OR-ing the dropped bit into the LSB", "rounding", trunc_ss)

    def half_up(e, x):
        from . import rotator as R
        with _patched(R, "rne", lambda z, s: (z + (1 << (s - 1))) >> s):
            return _functional(e, x)
    run("rotation outputs rounded half up instead of half to even", "rounding", half_up)

    def cyc(table, value):
        def fn(e, x):
            if e["kind"] == "dct16":
                return None
            with _patched(pipeline8, table, value):
                return _cycle(e, x)
        return fn
    s4 = list(pipeline8.S4_OUT)
    s4[7] = "DL8"
    run("stage 4 takes X0 from tap 9 instead of tap 7", "cycle model", cyc("S4_OUT", tuple(s4)))
    s4 = list(pipeline8.S4_OUT)
    s4[5] = "RE1"
    run("stage 4 takes X6 from the real line", "cycle model", cyc("S4_OUT", tuple(s4)))
    run("stage 4 starts COR.1 on tap 1 instead of tap 4", "cycle model",
        cyc("S4_START", {4: (2, 0), 5: (1, 0), 7: (3, 0)}))
    s3 = list(pipeline8.S3_OUT)
    s3[0], s3[1] = s3[1], s3[0]
    run("stage 3 sends x\u20347 before x\u20344", "cycle model", cyc("S3_OUT", tuple(s3)))
    s1 = list(pipeline8.S1_OUT)
    s1[0] = "R1"
    run("stage 1 sends x\u20327 in the slot of x\u20320 (register R1 instead of R2)", "cycle model", cyc("S1_OUT", tuple(s1)))
    out.extend(controls_long(man, data, failing))
    return out


@contextmanager
def _plan_patch(fn):
    """Replace dct4.plan by fn(original plan) for the duration (functional and cycle models)."""
    orig = dct4.plan

    def patched(N, mode):
        return fn(orig(N, mode))
    with _patched(dct4, "plan", patched):
        stream._TIMING.clear()
        try:
            yield
        finally:
            stream._TIMING.clear()


def controls_long(man, data, failing) -> list[dict]:
    """Faults in the units of the 32-, 64- and 128-point processors."""
    from dataclasses import replace
    out = []

    def run(fault, layer, fn):
        bad = failing(fn)
        out.append({"fault": fault, "layer": layer, "failing": bad, "detected": len(bad) > 0})

    def func_only(e, x):
        return _functional(e, x) if e["kind"] in STREAM_KINDS[1:] else None

    def cyc_only(e, x):
        return _cycle(e, x) if e["kind"] in STREAM_KINDS else None

    def flip_sigma(pl):
        u = pl.unit_a
        ent = list(u.entries)
        e1 = ent[1]
        ent[1] = replace(e1, sigma=(-e1.sigma[0],) + e1.sigma[1:])
        return replace(pl, unit_a=replace(u, entries=tuple(ent)))

    def fn_sigma(e, x):
        with _plan_patch(flip_sigma):
            return func_only(e, x)
    run("table unit A: the first direction bit of entry 1 inverted", "constants", fn_sigma)

    def swap_post(pl):
        pl_ = list(pl.post_l)
        pl_[1], pl_[2] = pl_[2], pl_[1]
        return replace(pl, post_l=tuple(pl_))

    def fn_post(e, x):
        with _plan_patch(swap_post):
            return func_only(e, x)
    run("table unit P: two output positions exchanged", "constants", fn_post)

    def fn_floor(e, x):
        with _patched(trot, "rnd", lambda z, s: z >> s):
            return func_only(e, x)
    run("micro-rotations truncate the shifted word instead of rounding it (no carry-in)", "rounding", fn_floor)

    def fn_jrot(e, x):
        orig = dct4.p4_apply
        with _patched(dct4, "p4_apply", lambda a, b, k, t: orig(a, b, dct4.P4_ROT if k == dct4.P4_JROT else k, t)):
            return func_only(e, x)
    run("W8 twiddle e^(j 3pi/4) applied as e^(j pi/4)", "constants", fn_jrot)

    def fn_fft_trunc(e, x):
        with _patched(dct4, "rno", lambda z, s: z >> s):
            return func_only(e, x)
    run("FFT butterflies and stage A truncate instead of von Neumann rounding", "rounding", fn_fft_trunc)

    def fn_rev(e, x):
        with _patched(stream, "reversed_mode8", lambda mode: rotator.MODES[mode]):
            return cyc_only(e, x)
    run("8-point leaf keeps the scale-down signs of a natural frame (its input is reversed)", "cycle model", fn_rev)

    def fn_fold(e, x):
        orig = stream.Fold.__init__

        def init(self, M, rev):
            orig(self, M, False)
        with _patched(stream.Fold, "__init__", init):
            return cyc_only(e, x)
    run("stage 1 of a reversed frame keeps the subtraction order", "cycle model", fn_fold)

    def fn_owner(e, x):
        def owner(self, s):
            return self.clients[0]
        with _patched(stream.Cordic, "owner", owner):
            return cyc_only(e, x)
    run("shared micro-rotation pipeline: every stage uses the first unit's directions", "cycle model", fn_owner)

    def fn_banks(e, x):
        orig = stream.StreamProcessor.__init__

        def init(self, M, cfg):
            orig(self, M, cfg)
            self.B = max(1, self.B - 1)
            self.mem = [0] * (self.B * M)
        with _patched(stream.StreamProcessor, "__init__", init):
            return cyc_only(e, x)
    run("output memory with one frame fewer", "cycle model", fn_banks)
    return out


# ============================================================================ cross-checks
def cross_checks(root: Path = ROOT) -> list[dict]:
    out = []

    def add(cid, text, ok, detail):
        out.append({"id": cid, "check": text, "ok": bool(ok), "detail": detail})

    rng = np.random.default_rng(3)
    x = rng.standard_normal((300, 8)) * 100
    n = np.arange(8)
    direct = np.array([[sum(v[i] * math.cos((2 * i + 1) * k * math.pi / 16) for i in range(8))
                        * (math.sqrt(0.125) if k == 0 else 0.5) for k in range(8)] for v in x])
    e1 = float(np.abs(direct - reference.dct(x)).max())
    add("reference", "the reference DCT equals Eq. (1) of the paper evaluated term by term", e1 < 1e-9, f"max difference {e1:.1e}")
    e2 = float(np.abs(flowgraph.dct8_graph(x) - reference.dct(x) / math.sqrt(2)).max())
    add("graph", "the flow graph with exact constants is the DCT divided by \u221a2", e2 < 1e-9, f"max difference {e2:.1e}")
    man = json.loads((root / "vectors" / "manifest.json").read_text())
    for name, e in man.items():
        xin, yout = _load_set(root, name)
        f_ok = np.array_equal(_functional(e, xin), yout)
        c = _cycle(e, xin)
        c_ok = c is None or np.array_equal(c, yout)
        add(f"vec:{name}", f"{name}: bit-accurate model{' and cycle model' if c is not None else ''} reproduce the committed outputs",
            f_ok and c_ok, f"{len(xin)} frames")
    rng = np.random.default_rng(4)
    worst = 0.0
    for N in (16, 32, 64):
        d = rng.uniform(-200, 200, (50, N))
        k = np.arange(N)
        ref = np.array([[math.sqrt(2) / N * sum(v[i] * math.cos(math.pi * (2 * i + 1) * (2 * kk + 1) / (4 * N))
                                                for i in range(N)) for kk in k] for v in d])
        y = np.array(dct4.dct4_fixed([(d[:, i] * (1 << 20)).astype(np.int64) for i in range(N)], N, "fine")).T / (1 << 20)
        worst = max(worst, float(np.abs(y - ref).max()))
    add("dct4", "the DCT-IV units (fine constants, 20 fraction bits) equal sqrt2/N times the DCT-IV definition",
        worst < 0.02, f"max difference {worst:.1e} on inputs up to 200")
    add("emit", "generated RTL, HLS and MATLAB files equal a fresh run", emit.stale(root) == [],
        ", ".join(emit.stale(root)) or f"{len(emit.FILES)} files")
    return out


# ============================================================================ claims
def _pc(x: float, nd: int) -> str:
    """Signed percentage with a typographic minus."""
    return f"{x * 100:+.{nd}f} %".replace("-", "\u2212")


def _row(rows, **kw):
    return next(r for r in rows if all(r.get(k) == v for k, v in kw.items()))


def _fmt(v, nd=0):
    return f"{v:,.{nd}f}"


def claims(d: dict) -> list[dict]:
    acc = d["accuracy_1d"]["rows"]
    sq = lambda n, m, w: _row(acc, n=n, mode=m, w=w)["sqnr"]          # noqa: E731
    tm = {(r["n"], r["mode"]): r for r in d["timing"]}
    rs = d["range_scan"]["rows"]
    ph = d["photos"]["rows"]
    comp = d["compression"]["rows"]
    lad = d["ladder"]["rows"]
    sw = d["switching"]["rows"]
    pj = d["fpga"]["rows"]
    vec = d["vectors"]["sets"]
    ctrl = d["controls"]
    units = d["table_units"]
    rc = {r["n"]: r for r in d["rotation_counts"]}
    area = d["area"]
    small = [_row(area["rows"], n=m, mode="paper", w=8) for m in (16, 32, 64, 128)]

    def pooled(rows):
        mse = [0.0 if r["exact"] else 255.0 ** 2 / 10 ** (r["psnr"] / 10) for r in rows]
        m = sum(mse) / len(mse)
        return math.inf if m == 0 else 10 * math.log10(255.0 ** 2 / m)

    def mean(rows, key):
        v = [r[key] for r in rows if r.get(key) is not None]
        return sum(v) / len(v) if v else float("nan")

    def mean_psnr(n, w, mode="paper"):
        rows = [r for r in ph if r["n"] == n and r["w"] == w and r["mode"] == mode]
        return mean(rows, "psnr"), mean(rows, "ssim")

    def pooled_psnr(n, w, mode="paper"):
        return pooled(r for r in ph if r["n"] == n and r["w"] == w and r["mode"] == mode)

    stream_sets = [n for n, e in vec.items() if e["kind"] in STREAM_KINDS]
    long_sets = [n for n, e in vec.items() if e["kind"] in STREAM_KINDS[1:]]
    p = {r["M"]: r for r in pj if r["mode"] == "paper" and r["w"] == 8}
    worst_fill = max(r["max_fill"] for r in rs)
    inner = max(v for r in rs for k, v in r["fill_by_class"].items() if not k.startswith("word") and k != "fold")
    ua = {m: max(abs(u["max_angle_err"]) for u in units if u["mode"] == m) for m in ("paper", "fine")}
    ug = {m: max(abs(u["gain_err"]) for u in units if u["mode"] == m) for m in ("paper", "fine")}
    hd = {n: _row(lad, source="retina", size="1080p", n=n, w=12) for n in (8, 32, 128)}
    gap = {(n, w): max(abs(r[f"psnr_w{w}"] - r["psnr_float"]) for r in comp if r["n"] == n)
           for n in (8, 16, 32, 64, 128) for w in (12, 16)}
    s_photo = {r["n"]: r for r in sw if r["input"].startswith("photo") and r["mode"] == "paper" and r["w"] == 8}
    target = pooled_psnr(8, 12)
    w_needed = {n: next((w for w in A.WS_PHOTO if pooled_psnr(n, w, "fine") >= target), None) for n in A.SIZES}
    exact_from = {n: next((w for w in A.WS_PHOTO if pooled_psnr(n, w, "fine") == math.inf), None) for n in A.SIZES}
    cap = {n: pooled_psnr(n, max(A.WS_PHOTO)) for n in A.SIZES}
    return [
        {"id": "E1", "basis": "built",
         "claim": "The streaming 16-, 32-, 64- and 128-point processors take one sample per clock in natural order and return "
                  "X0 ... X(M-1) in natural order, frame after frame, the input may pause on any clock; first coefficient "
                  + ", ".join(f"{tm[(m, 'paper')]['latency']}" for m in (16, 32, 64, 128))
                  + " enabled clocks after x0 (paper's constants; fine constants "
                  + ", ".join(f"{tm[(m, 'fine')]['latency']}" for m in (16, 32, 64, 128)) + ").",
         "evidence": f"cycle model = bit-accurate model on {len(stream_sets)} streamed vector sets with paused clocks; "
                     "the schedule (write clock of every coefficient) is periodic from frame to frame",
         "reproduce": "pytest python/tests/test_stream.py"},
        {"id": "E2", "basis": "built",
         "claim": "The M-point processor is stage 1, the M/2-point processor on s/2 and a DCT-IV unit of M/2 points; its outputs "
                  "are the orthonormal DCT divided by sqrt(M/4). With the paper's constants the 1-D SQNR is "
                  + ", ".join(f"{sq(m, 'paper', 12):.1f}" for m in (32, 64, 128)) + " dB at W = 12 and "
                  + ", ".join(f"{sq(m, 'paper', 8):.1f}" for m in (32, 64, 128)) + " dB at W = 8 (32, 64, 128 points); "
                  "with the fine constants " + ", ".join(f"{sq(m, 'fine', 16):.1f}" for m in (32, 64, 128)) + " dB at W = 16.",
         "evidence": "accuracy_1d: 160 000 uniform random 8-bit samples per size against the double-precision DCT",
         "reproduce": "python3 -m pdct info"},
        {"id": "E3", "basis": "built",
         "claim": f"No word of the 32-, 64- and 128-point processors leaves its register, for W = 8, 10, 12, 16 and both constant "
                  f"sets: the fullest are the stage-1 differences ({worst_fill:.4f} of the range, the input range itself); "
                  f"inside the DCT-IV units at most {inner:.4f}.",
         "evidence": f"range_scan: every node driven to its maximum and minimum by the sign pattern of its exact linear "
                     f"coefficients, plus random and random extreme frames ({sum(r['inputs'] for r in rs if r['w'] == 8):,} "
                     "frames per word length)",
         "reproduce": "pytest python/tests/test_dct4.py -k range"},
        {"id": "E4", "basis": "built",
         "claim": f"Per frame the 128-point processor rotates {rc[128]['general_rotations']} complex words in rotation units "
                  f"(64 points: {rc[64]['general_rotations']}, 32: {rc[32]['general_rotations']}): the paper's two "
                  f"Gaussian-integer units and table units on {rc[128]['micro_pipelines']} micro-rotation pipelines (64 points: "
                  f"{rc[64]['micro_pipelines']}, 32: {rc[32]['micro_pipelines']}), each shared by two table units whose pairs "
                  f"arrive on opposite clocks. Table units: angle errors up to {ua['paper']:.1e} rad and gain errors up to "
                  f"{ug['paper']:.1e} (paper's set, 8 micro-rotations), {ua['fine']:.1e} rad and {ug['fine']:.1e} (fine set, 16).",
         "evidence": "table_units, rotation_counts (entries that pass the micro-rotations, including the angle-0 entries "
                     "of units A, which apply their gain sqrt 2); directions chosen by exhaustive search over the 2^n sequences",
         "reproduce": "python3 -m pdct info"},
        {"id": "E5", "basis": "built",
         "claim": "On 12 photographs at their own sizes, the 2-D processors with the paper's constants at W = 12 give a PSNR of "
                  + ", ".join(f"{pooled_psnr(n, 12):.1f}" for n in A.SIZES) + " dB with 8 x 8 ... 128 x 128 blocks. Each "
                  "doubling of the block side costs about one bit: with the fine constants the 8 x 8 result "
                  f"({target:.1f} dB) takes W = " + ", ".join(str(w_needed[n]) for n in A.SIZES) + " and an exact "
                  "reconstruction W = " + ", ".join(str(exact_from[n] or f"> {max(A.WS_PHOTO)}") for n in A.SIZES)
                  + "; the paper's constants stop at " + ", ".join(f"{cap[n]:.1f}" for n in A.SIZES)
                  + " dB whatever the word length.",
         "evidence": "photos: reconstruction by a double-precision inverse DCT rounded to 8 bits; PSNR of the mean squared "
                     f"error over the 12 photographs (an exact reconstruction counts as zero error), W = "
                     + ", ".join(str(w) for w in A.WS_PHOTO) + "; SSIM and every photograph on the page",
         "reproduce": "python3 scripts/make_artifact.py"},
        {"id": "E6", "basis": "built",
         "claim": "Zonal compression (64:1, 16:1, 4:1 of every block, zig-zag order) from the processor's coefficients against "
                  "double precision, largest gap over four photographs and the three ratios: at W = 12 "
                  + ", ".join(f"{gap[(n, 12)]:.2f}" for n in (8, 16, 32, 64, 128)) + " dB, at W = 16 "
                  + ", ".join(f"{gap[(n, 16)]:.2f}" for n in (8, 16, 32, 64, 128))
                  + " dB (8 x 8 ... 128 x 128); larger blocks need the longer words.",
         "evidence": "compression: four photographs, five block sizes",
         "reproduce": "python3 scripts/make_artifact.py"},
        {"id": "E7", "basis": "built",
         "claim": f"Each of {len(ctrl)} deliberate faults (constants, rounding rules, delay-line taps, output order, the table "
                  "units, the reversed frames, the shared pipeline, the output memory) makes at least one vector set fail.",
         "evidence": "; ".join(f"{c['fault']}: {len(c['failing'])} sets" for c in ctrl),
         "reproduce": "python3 scripts/make_artifact.py"},
        {"id": "E8", "basis": "built",
         "claim": "Bits switched per clock at W = 8 on photograph rows: "
                  + ", ".join(f"{s_photo[n]['reg'] + s_photo[n]['srl'] + s_photo[n]['ram']:.0f}" for n in (8, 16, 32, 64, 128))
                  + " (8 ... 128 points); a leaf switches only on the clocks it is enabled.",
         "evidence": "switching: cycle models, every register, delay line and memory (activity input of the projection)",
         "reproduce": "python3 scripts/make_artifact.py"},
        {"id": "E9", "basis": "local",
         "claim": f"The generated RTL of the 16- to 128-point processors (rtl/gen) reproduces all {len(stream_sets)} streamed "
                  "vector sets word for word, with the first output on the expected clock; the 8-point and 8 x 8 sets pass too. "
                  "Every length, 8 x 8 and both constant sets also pass at every word length from 8 to 16 bits: 108 configurations.",
         "evidence": "scripts/run_rtl_vsim.py: the repository's cycle-based Verilog simulator (IEEE 1364 width and sign "
                     "rules), every set; scripts/run_rtl.py --sweep: Icarus Verilog, words made on the spot; CI job rtl",
         "reproduce": "python3 scripts/run_rtl_vsim.py; python3 scripts/run_rtl.py --sweep"},
        {"id": "E10", "basis": "local",
         "claim": f"The HLS kernels (8-point and 8 x 8 cycle-exact, 16- to 128-point frame functions) reproduce all {len(vec)} "
                  "vector sets.",
         "evidence": "scripts/run_hls_csim.py: g++ C simulation with the stand-in ap_int headers",
         "reproduce": "python3 scripts/run_hls_csim.py"},
        {"id": "E11", "basis": "ci",
         "claim": "The Icarus Verilog test benches, C simulation with the official ap_int headers and the MATLAB model under Octave "
                  f"reproduce all {len(vec)} vector sets; Verilator lints every design.",
         "evidence": "CI jobs rtl (Icarus Verilog, Verilator lint), hls-csim and octave (.github/workflows/ci.yml), on every push",
         "reproduce": "python3 scripts/run_rtl.py; octave --eval \"addpath('matlab'); run_tests\""},
        {"id": "E12", "basis": "paper",
         "claim": "Artix-7 XC7A25T, WL = 8, Vivado 2019.1: 8-point 352 LUT, 440 FF, no DSP, 256 MHz, 80 mW, latency 51 clocks; "
                  "16-point 468 LUT, 621 FF, 198 MHz, 112 mW, latency 89 clocks.",
         "evidence": "Tables 3 and 4 of the paper", "reproduce": "-"},
        {"id": "E13", "basis": "projected",
         "claim": "Projected on the same device at WL = 8 (paper's constants): "
                  + "; ".join(f"{m}-point {_fmt(p[m]['lut'])} LUT, {_fmt(p[m]['ff'])} FF, {p[m]['bram18']:.0f} RAMB18, 0 DSP, "
                              f"{p[m]['mhz']:.0f} MHz, {p[m]['mw']:.0f} mW" for m in (32, 64, 128)) + ".",
         "evidence": "fpga: the paper's 16-point design plus this repository's added units counted primitive by primitive; "
                     "clock from the 16-point critical path with routing growth; power anchored on the paper's measurements "
                     "with this repository's switching counts. Ranges and assumptions on the page and in docs/projection.md",
         "reproduce": "python3 -m pdct project"},
        {"id": "E14", "basis": "local",
         "claim": f"Synthesised with {area['tool']} for the FPGA family of the paper (Xilinx 7-series, W = 8, the paper's constants) the RTL of "
                  "16, 32, 64 and 128 points takes " + ", ".join(_fmt(q["lut"] + q["lut_ram"]) for q in small) + " LUTs and "
                  + ", ".join(_fmt(q["ff"]) for q in small) + " flip-flops, no DSP slice and no block RAM. Each of the "
                  f"{sum(q['netlist_simulation'] for q in area['rows'])} netlists (8 to 128 points, W = 8, 12, 16, both constant sets) returns every "
                  "word on its clock.",
         "evidence": "artifact/data/yosys_xc7.json: out of context, before placement, delay lines in flip-flops; netlists simulated in Icarus "
                     "Verilog with the cell models of Yosys",
         "reproduce": "python3 scripts/yosys_synth.py"},
    ]


# ============================================================================ plans
def plans() -> list[dict]:
    """The DCT-IV units of 16, 32 and 64 points as data: table units (scale terms, micro-rotation
    shifts, every entry with its quadrant and directions), FFT stages and output order.  The
    results page computes the 32- to 128-point processors from these tables with its own
    arithmetic and checks every entry's realised angle against its target."""
    def unit(u):
        return {"name": u.name, "gain": u.gain, "G": u.G, "E": u.E, "U": [list(t) for t in u.U],
                "D": [list(t) for t in u.D], "shifts": list(u.shifts),
                "entries": [[e.kind, e.angle, e.quad, "".join("+" if v > 0 else "-" for v in e.sigma)]
                            for e in u.entries]}
    out = []
    for mode in ("paper", "fine"):
        for N in (16, 32, 64):
            pl = dct4.plan(N, mode)
            out.append({"N": N, "mode": mode, "unit_a": unit(pl.unit_a), "unit_p": unit(pl.unit_p),
                        "stages": [{"span": st.span, "twiddle": st.twiddle, "table": list(st.table),
                                    "unit": unit(st.unit) if st.unit is not None else None} for st in pl.stages],
                        "post_l": list(pl.post_l)})
    return out


# ============================================================================ collect
def collect(root: Path = ROOT, log=lambda s: None) -> dict:
    d: dict = {"schema": SCHEMA}
    d["meta"] = {"citation": CITATION,
                 "repository": "https://github.com/VKHS/Low-power-pipelined-DCT-processor-IoT-Extended",
                 "base_repository": "https://github.com/VKHS/Low-power-pipelined-DCT-processor-IoT",
                 "source": source_digest(root), "environment": environment(),
                 "commands": {"rebuild": "python3 scripts/make_artifact.py", "verify": "python3 scripts/make_artifact.py --check",
                              "node": "node artifact/tests/selfcheck.js artifact/index.html"}}
    d["paper"] = A.PAPER
    log("constants")
    d["constants"] = constants()
    d["ss2_limit"] = ss2_limit()
    d["table_units"] = A.table_units()
    d["plans"] = plans()
    d["rotation_counts"] = A.rotation_counts()
    log("vectors")
    d["vectors"] = vector_sets(root)
    log("accuracy 1-D")
    d["accuracy_1d"] = A.accuracy_1d()
    log("range")
    d["overflow"] = A.overflow_scan()
    d["range_scan"] = A.range_scan()
    log("photographs")
    d["photos"] = A.photos()
    log("compression")
    d["compression"] = A.compression()
    log("resolution ladder")
    d["ladder"] = A.resolution_ladder()
    log("implementation")
    d["timing"] = A.timing()
    d["inventory"] = A.resource_inventory()
    d["breakdown"] = {"128_paper_w8": A.unit_breakdown(128, "paper", 8), "32_paper_w8": A.unit_breakdown(32, "paper", 8)}
    d["implementation"] = {"latency": pipeline8.LATENCY, "latency_2d": pipeline2d.LATENCY_2D,
                           "stages": A.stage_timing(),
                           "registers": {f"{m}_w{w}": A.register_inventory(w, m) for m in rotator.MODE_NAMES for w in (8, 12, 16)},
                           "adders": {m: A.adder_inventory(m) for m in rotator.MODE_NAMES}}
    log("switching")
    d["switching"] = A.switching()
    log("projection")
    d["fpga"] = A.fpga_projection()
    d["area"] = json.loads((root / "artifact" / "data" / "yosys_xc7.json").read_text(encoding="utf-8"))
    log("controls")
    d["controls"] = controls(root)
    log("cross-checks")
    d["cross_checks"] = cross_checks(root)
    d = _clean(d)
    d["claims"] = claims(d)
    return d


def to_json(d: dict) -> str:
    return json.dumps(d, indent=1, ensure_ascii=True) + "\n"


if __name__ == "__main__":                                             # pragma: no cover
    sys.stdout.write(to_json(collect(log=lambda s: print(s, file=sys.stderr))))
