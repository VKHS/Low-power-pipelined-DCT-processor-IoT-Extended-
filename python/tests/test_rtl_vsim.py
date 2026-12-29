"""The generated RTL of the 32-point processor and the 8 x 8 processor against their vector sets in
the repository's Verilog simulator (scripts/vsim.py); scripts/run_rtl_vsim.py runs every set."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _runner():
    spec = importlib.util.spec_from_file_location("run_rtl_vsim", ROOT / "scripts" / "run_rtl_vsim.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("name", ["p32_paper_w8", "d2_paper_w12"])
def test_rtl_reproduces_the_vectors(name):
    run = _runner()
    manifest = json.loads((ROOT / "vectors" / "manifest.json").read_text())
    r = run.run(name, manifest[name])
    assert r["pass"], r
