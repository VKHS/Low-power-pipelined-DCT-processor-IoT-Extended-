# Changes

## 1.1.0 (2026-12-29)

**The method in motion**

* `animations/`: seven films that explain the processors of 16 to 128 points with moving parts instead of text: one processor inside the next, the four folds,
  the memory of stage 1, the table rotation unit, the shared micro-rotations, every register of the 128-point processor, and what larger blocks are good
  for. GIF for web pages, MP4 for slides.
* `scripts/cinema/`: the scenes. They take every word and register from the models and check what they draw.
* `README.md`: the films, and a list of publications.
* Animations and figures are under CC BY 4.0, which asks for credit to the paper (`animations/LICENSE.md`). The code stays under the MIT license.

**Verilog**

* Fixed: 32, 64 and 128 points with the fine constants at W = 8. The last micro-rotation shifts by 15 places in a word of 14 bits and read a bit beyond
  the word; it reads the sign now. The odd outputs of these three configurations were undefined in simulation. No vector set covered them.
* Fixed: the input alignment of `pdct8_core` at W = 8 in synthesis tools that treat an overridden parameter as unsigned, as in the base repository.
* `scripts/run_rtl.py --sweep`: every length and constant set at W = 8 ... 16, 108 configurations, with words that the models make on the spot.
* `scripts/yosys_synth.py` works on the long processors now, and simulates every netlist. The simulation found that Yosys 0.33 loses the clock enable of delay
  lines in SRL16E cells, so the delay lines stay in flip-flops. Results: `artifact/data/yosys_xc7.json`, printed in `docs/results.md`.

## 1.0.0 (2026-12-04)

* 32-, 64- and 128-point processors: bit-accurate and cycle-accurate models, generated Verilog of 16 to 128 points, HLS C++, MATLAB, 20 golden vector sets,
  experiments, projected FPGA figures, results page, ONNX and HDF5 files.
