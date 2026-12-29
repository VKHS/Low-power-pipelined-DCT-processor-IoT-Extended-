# RTL (Verilog-2005)

## The 8-point core and the 8 × 8 processor (`rtl/`)

| Module | Role |
|---|---|
| `pdct8_core.v` | the 8-point processor: input alignment, four stages, fill counter and output index. Parameters `W` (word length), `MODE` (0 the paper's constants, 1 the fine constants), `B_IN`, `F_IN` (input format) |
| `pdct8_stage1.v` | stage 1: 7-register line L7, registers R1 and R2, butterfly, output multiplexer |
| `pdct8_stage2.v` | stage 2: safe scaling ÷2 (von Neumann rounding), 4-register feedback line F4, butterfly |
| `pdct8_stage3.v` | stage 3: ÷2, or ×0.1011₂ on x″4 and x″7 (`pdct_ss2`), 2-register line L2, Q1, Q2, butterfly |
| `pdct8_stage4.v` | stage 4: 9-register line DL with taps 1, 4, 7, 9; the shared rotation unit (`pdct_rot`); RE and IM lines; output multiplexer |
| `pdct_rot.v` | shared rotation unit: scale-up → PA → Gaussian-integer rotation → PB → scale-down and round half to even → PC. **Generated** by `python -m pdct emit` from `python/pdct/rotator.py` |
| `pdct_ss2.v` | √2/2 constant of stage 3, exact product, round half to odd. **Generated** |
| `pdct8_2d.v` | the 8 × 8 2-D processor: row core, 64-word transpose memory with alternating address maps, column core. Parameters `W`, `MODE` |

Interface of `pdct8_core`: `in_valid` is the clock enable of every register and controller, so
the input may pause on any clock; `in_data` is a signed sample (8 bits by default); after 19
enabled clocks `out_valid` rises and `out_data` carries X0, X1, … X7 of each frame in order, with
`out_index` = k. The outputs are the orthonormal DCT divided by √2 with F = W − 9 fraction bits.
`pdct8_2d` returns the 2-D coefficients X(u, v), v outer, u inner, divided by 2 with W − 10
fraction bits, 103 enabled clocks after the first pixel.

`pdct_rot.v` has four modes: 0 and 1 are the paper's and the fine constants; 2 and 3 the same for
an 8-point core whose frame arrives reversed (the leaf at the bottom of the 16- to 128-point
processors): COR.1 and COR.3 negate their scale-down.

## The 16-, 32-, 64- and 128-point processors (`rtl/gen/`, generated)

`python -m pdct emit` writes one file per size and constant set from the cycle model
(`python/pdct/rtlgen.py`): `pdct16_paper.v`, `pdct16_fine.v`, … `pdct128_fine.v`. Each holds its top
and its own modules:

| Module | Role |
|---|---|
| `pdct<M>_<set>` | top: input alignment, the tree of stages 1 with the clock enables, the leaves (the 8-point core `pdct8_core` in mode 2 or 3, the DCT-IV units), the output memory with its write ports, `out_valid`, `out_data`, `out_index` |
| `pdct<M>_<set>_fold<K>` | stage 1 of a K-point (sub)processor: a single-port memory of K/2 words with two alternating address maps, one adder/subtractor, the s/d selection |
| `pdct<M>_<set>_dct4_<N>_e<i>` | elements of the DCT-IV unit of N points: stage A, delay-feedback butterflies, W8 pair units, the O1–O4 unit (N = 8), table units (quadrant, scale-up, scale-down, rounding, bypass line), parity registers |
| `pdct<M>_<set>_dct4_<N>_c<i>` | a micro-rotation pipeline (n stages) with the direction ROMs of its one or two table units |
| `pdct<M>_<set>_dct4_<N>` | the DCT-IV unit: elements and pipelines with their enables |

Interface: `in_valid` is the clock enable of every register and memory, so the input may pause on
any clock; `in_data` is a signed 8-bit sample; after the latency (paper's constants: 62, 161, 351,
730 enabled clocks for 16 … 128 points; fine constants 62, 193, 415, 858) `out_valid` rises and
`out_data` carries X0 … X(M−1) of each frame in order with `out_index` = k. Outputs: the
orthonormal DCT divided by √(M/4), F = W − 9 fraction bits. Parameters `W`, `B_IN`, `F_IN`.

## Simulation and synthesis

* `python3 scripts/run_rtl_vsim.py`: every vector set through the RTL in the repository's
  cycle-based Verilog simulator (`scripts/vsim.py`, IEEE 1364 width and sign rules), word by word,
  index by index, with the first output on its clock. No tools needed; all 20 sets pass.
* `python3 scripts/run_rtl.py`: the same in Icarus Verilog with the self-checking test benches of
  `sim/` (`tb_pdct8_core.v`, `tb_pdct8_2d.v`, `tb_pdct_stream.v` for the generated tops); CI also
  runs Verilator lint.
* `scripts/vivado_synth.tcl`: out-of-context synthesis, placement and routing on the Artix-7
  XC7A25T, for example `-tclargs pdct128_paper 8 0 5.32` (top, W, mode, period in ns).
* `python3 scripts/run_rtl.py --sweep`: every length and constant set at W = 8 … 16, 108
  configurations, against words that the models make on the spot.
* `scripts/yosys_synth.py`: Yosys `synth_xilinx` cell counts of every design, and a simulation of
  every netlist against the models (`artifact/data/yosys_xc7.json`).
