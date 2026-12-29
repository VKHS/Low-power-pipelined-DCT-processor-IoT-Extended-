# MATLAB / GNU Octave

Bit-accurate functions of the processor; `run_tests` checks them against every vector set.

| Function | Role |
|---|---|
| `pdct8_fixed(X, w, mode, b_in, f_in)` | 8-point processor on the rows of `X` (outputs DCT/√2 with F = W − b_in − 1 fraction bits) |
| `pdct16_fixed(X, w, mode)` | 16-point processor on the rows of `X` (outputs DCT/2) |
| `pdct_fixed(X, M, w, mode)` | M-point processor, M = 8 … 128, on the rows of `X` (outputs DCT/√(M/4)): stage 1, the M/2-point processor on the halved sums, the DCT-IV unit on the differences |
| `pdct16_internal` | the 16-point graph on internal words (the even half of the larger processors) |
| `pdct_dct4(d, N, c, t)` | DCT-IV unit of N = 16, 32, 64 points (stage A, table unit A, two FFTs, table unit P) |
| `pdct_trot`, `pdct_p4`, `pdct_rnd` | an entry of a table unit, the W8 pair unit, the micro-rotation rounding (half up) |
| `pdct_tables.m` | the tables of every table unit and FFT stage, **generated** by `python -m pdct emit` |
| `pdct2d_fixed(B, w, mode)` | 8 × 8 2-D processor; `B` holds one block per row in raster order, the result one block per row with v outer, u inner |
| `pdct8_graph`, `pdct_rotate`, `pdct_ss2`, `pdct_align` | the flow graph, the rotation unit, the stage-3 constant, the input alignment |
| `pdct_rno`, `pdct_rne`, `pdct_terms` | rounding (half to odd / von Neumann, half to even) and shift-add terms |
| `pdct_ref` | orthonormal DCT in double precision |
| `pdct_consts.m` | constants of both sets, **generated** by `python -m pdct emit` |
| `run_tests.m` | every vector set (8 … 128 points), the accuracy of every size at several word lengths, full-scale DC |

```matlab
addpath('matlab'); run_tests
```
or `octave --no-gui --eval "addpath('matlab'); run_tests"`.
