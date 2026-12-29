"""The projected FPGA figures (pdct.projection): how they are put together and that the record on
the results page is the model's output.  These figures are estimates, not measurements."""
import json
from pathlib import Path

import pytest

from pdct import inventory, projection, stream

ROOT = Path(__file__).resolve().parents[2]
EV = json.loads((ROOT / "artifact" / "data" / "evidence.json").read_text(encoding="utf-8"))


def test_paper_anchors_are_tables_3_and_4():
    assert projection.PAPER[8] == {"lut": 352, "ff": 440, "dsp": 0, "latency": 51, "msps": 154, "mhz": 256,
                                   "mw": 80, "pdp": 4080}
    assert projection.PAPER[16] == {"lut": 468, "ff": 621, "dsp": 0, "latency": 89, "msps": 147, "mhz": 198,
                                    "mw": 112, "pdp": 9968}
    for n in (8, 16):
        assert projection.PAPER[n]["mw"] * projection.PAPER[n]["latency"] == projection.PAPER[n]["pdp"]


def test_resources_are_the_16_point_design_plus_the_counted_units():
    for M in (32, 64, 128):
        r = projection.resources(M)
        new = inventory.inventory(M, "paper", 8)["new"]
        assert r["lut_16part"] == projection.PAPER[16]["lut"] and r["ff_16part"] == projection.PAPER[16]["ff"]
        assert r["lut"] == pytest.approx(projection.PAPER[16]["lut"] + new.luts)
        assert r["ff"] == pytest.approx(projection.PAPER[16]["ff"] + new.ff)
        assert r["dsp"] == 0


def test_figures_follow_the_transform_size():
    p = [projection.project(M) for M in (32, 64, 128)]
    assert p[0]["lut"] < p[1]["lut"] < p[2]["lut"]
    assert p[0]["ff"] < p[1]["ff"] < p[2]["ff"]
    assert projection.PAPER[16]["mhz"] >= p[0]["mhz"] >= p[1]["mhz"] >= p[2]["mhz"]
    assert [q["latency"] for q in p] == [stream.timing(M, "paper")["latency"] for M in (32, 64, 128)]
    for q in p:
        assert q["pdp"] == pytest.approx(q["mw"] * q["latency"])
        assert q["nj_per_sample"] == pytest.approx(q["mw"] / q["mhz"])


def test_power_parts_add_up():
    for M in (32, 128):
        pp = projection.power_parts(M)
        assert pp["total"] == pytest.approx(pp["static"] + pp["p16part"] + pp["new"])
        assert 0 < pp["gamma"] < 1


def test_record_is_the_models_output_and_inside_its_range():
    rows = {(r["M"], r["mode"], r["w"]): r for r in EV["fpga"]["rows"]}
    for M in (32, 64, 128):
        p = projection.project(M)
        rec = rows[(M, "paper", 8)]
        for k in ("lut", "ff", "bram18", "mhz", "mw", "latency", "pdp", "nj_per_sample"):
            assert p[k] == pytest.approx(rec[k], rel=1e-5)
        for k in rec["low"]:
            assert rec["low"][k] <= rec[k] <= rec["high"][k]


def test_the_projected_claim_is_marked_projected():
    claims = {c["id"]: c for c in EV["claims"]}
    assert claims["E13"]["basis"] == "projected"
    assert all(c["basis"] != "built" for c in EV["claims"] if "Projected" in c["claim"])
