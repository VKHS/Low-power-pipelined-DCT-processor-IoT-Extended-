# HLS (Vitis HLS, C++14)

| File | Content |
|---|---|
| `src/pdct_hls.h` | the processor as synthesizable C++: rounding rules, stage controllers, delay lines, the shared rotation unit (`Pipe8`), the 2-D processor (`Pipe2D`), the 16-point frame function |
| `src/pdct_top.cpp` | top functions: `pdct8_top` and `pdct2d_top` (one loop iteration = one clock, `II = 1`, AXI streams, bit- and cycle-exact with the RTL), `pdct16_top`, `pdct32_top`, `pdct64_top`, `pdct128_top` (one frame per call, bit-exact) |
| `src/pdct_long.h` | the 32- to 128-point processors: `Dct<M, MODE>` (stage 1, recursion), `dct4<N, MODE>` (stage A, table unit A, two FFTs, table unit P), `fft_block`, `p4` (W8 pair unit), `trot` (table units: quadrant, scale-up, micro-rotations with the carry-in rounding, scale-down) |
| `src/pdct_tables.h` | the tables of every table unit (directions, quadrants, scale terms) and FFT stage, **generated** by `python -m pdct emit` |
| `src/pdct_consts.h` | constants, **generated** by `python -m pdct emit` |
| `tb/tb_pdct_stream.cpp` | C simulation of `pdct8_top` / `pdct2d_top` against a streamed vector set: every word, the index sequence and the clock of the first output |
| `tb/tb_pdct16.cpp` | C simulation of `pdct16_top` against a 16-point vector set |
| `tb/tb_pdct_long.cpp` | C simulation of `pdct32_top`, `pdct64_top`, `pdct128_top` against their vector sets (macro `PDCT_M`) |
| `csim_compat/` | a stand-in for `ap_int.h` and `hls_stream.h`, enough for C simulation with g++ |
| `run_hls.tcl` | Vitis HLS flow: C simulation, synthesis, IP export (Artix-7 XC7A25T, 3.9 ns) |

The word length and the constant set are the macros `PDCT_W` and `PDCT_MODE`. C simulation of
every vector set: `python3 scripts/run_hls_csim.py` (stand-in headers) or
`python3 scripts/run_hls_csim.py --ap-include <HLS_arbitrary_Precision_Types>/include` (the
official headers); CI runs both.
