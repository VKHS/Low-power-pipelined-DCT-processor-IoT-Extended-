# Common tasks.  Python 3.10+ with the packages of python/pyproject.toml.
PY ?= python3
export PYTHONPATH := $(CURDIR)/python

.PHONY: all test smoke emit vectors rtl rtl-vsim sweep synth hls matlab figures animations models models-check report artifact check selfcheck project clean

all: test

test:                     ## unit tests, generated files, vectors, build record
	$(PY) -m pytest -q python/tests

smoke:                    ## everything the installed tools can run
	bash scripts/smoke_test.sh

emit:                     ## regenerate rtl/gen/*.v, rtl/pdct_rot.v, rtl/pdct_ss2.v, the HLS and MATLAB constants and tables
	$(PY) -m pdct emit

vectors:                  ## regenerate the golden vectors
	$(PY) -m pdct vectors

rtl:                      ## Icarus Verilog against every vector set
	$(PY) scripts/run_rtl.py

sweep:                    ## Icarus Verilog: every length and constant set at W = 8 ... 16, with words made on the spot
	$(PY) scripts/run_rtl.py --sweep

synth:                    ## LUTs and flip-flops (Yosys, Xilinx 7-series), and a simulation of every netlist
	$(PY) scripts/yosys_synth.py --out artifact/data/yosys_xc7.json

rtl-vsim:                 ## the repository's Verilog simulator against every vector set (no tools needed)
	$(PY) scripts/run_rtl_vsim.py

project:                  ## projected FPGA figures of the 32- to 128-point processors (not measured)
	$(PY) -m pdct project

hls:                      ## HLS C simulation against every vector set
	$(PY) scripts/run_hls_csim.py

matlab:                   ## MATLAB / Octave against every vector set
	octave --no-gui --eval "addpath('matlab'); run_tests"

figures:                  ## figures/*.png from the models and the build record
	$(PY) scripts/make_figures.py

animations:               ## animations/*.gif and *.mp4 from the models (skia-python, ffmpeg, gifsicle; about ten minutes)
	$(PY) scripts/make_animations.py

models:                   ## ONNX graphs and HDF5 files of every processor (models/), with models/README.md
	$(PY) scripts/make_models.py

models-check:             ## the model files equal a rebuild; every vector set through the ONNX graphs
	$(PY) scripts/make_models.py --check

report:                   ## docs/results.md from the build record
	$(PY) scripts/report.py > docs/results.md

artifact:                 ## recompute the build record and the results page
	$(PY) scripts/make_artifact.py

check:                    ## recompute everything and compare with what is committed
	$(PY) scripts/make_artifact.py --check
	$(PY) scripts/report.py | diff -q - docs/results.md
	$(PY) scripts/make_animations.py --check

selfcheck:                ## the results page without a browser
	node artifact/tests/selfcheck.js

clean:
	rm -rf build .pytest_cache python/.pytest_cache python/*.egg-info
