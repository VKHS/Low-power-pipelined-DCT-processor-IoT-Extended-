# Implementation details

This document describes the processors as they are built in this repository. Part I (sections 1
to 10, from the base repository) covers the paper's 8- and 16-point processors: number formats,
rounding, the flow graph, the per-clock schedule of every stage, the register plan, the shared
rotation unit and its constants, the 2-D processor and the 16-point processor. Part II (sections 11
to 20) covers the extension to 32, 64 and 128 points: the recursion, stage 1, the DCT-IV units, the
table rotation units and their shared micro-rotation pipelines, the leaves and their clock enables,
the output memory and the timing, the word ranges and the generated RTL, HLS and MATLAB code. The Python models
in `python/pdct` are the reference; the RTL, HLS and MATLAB code reproduce them bit for bit and
(RTL, HLS) clock for clock, and `docs/results.md` lists the measured numbers.

## 1. Number format

| Quantity | Value |
|---|---|
| input | signed integer of `B_IN` bits (8 for a pixel minus 128) with `F_IN` fraction bits (0) |
| internal words | `W` bits, two's complement, `F = W − B_IN − 1` fraction bits |
| input alignment | shift left by `F − F_IN`; for `W = 8` (`F = −1`) the input is rounded by one bit with the safe-scaling rule |
| 8-point output | orthonormal DCT divided by √2, `F` fraction bits |
| 16-point output | orthonormal DCT divided by 2, `F` fraction bits |
| 8 × 8 2-D output | rows: DCT/√2 with `W − 9` fraction bits; the column core reads them as 9 integer bits (`B_IN = 9`, `F_IN = W − 9`), so the coefficients are the orthonormal 2-D DCT divided by 2 with `W − 10` fraction bits |

The two safe-scaling divisions by 2 (stages 2 and 3) and the √2/2 factor keep every node inside
its W bits: `pytest python/tests/test_core8.py -k range` scans near-corner and random inputs for
W = 8 … 16 and both constant sets, and the tightest node reaches its limit exactly. In the
16-point processor the stage-5 sums before the √2/2 factor need one more bit; the RTL-free models
carry it, and the scan records it (`overflow.stage5_internal_fill` in the build record).

## 2. Rounding rules

| Where | Rule | Hardware |
|---|---|---|
| safe scaling ÷2 (stages 2, 3; input at W = 8; column-core input) | von Neumann: `(z ≫ 1) | (z & 1)`, i.e. round half to odd for one bit | wiring and one OR gate |
| ×0.1011₂ (or the fine 6-term constant) on x″4 and x″7 | exact shift-add product, then round half to odd | the adders of the product plus the rounding increment |
| rotation outputs | one rounding after the scale-down, half to even | one increment per output |

All three are unbiased on symmetric inputs; `python/tests/test_fixedpoint.py` checks them against
exact fractions. The results page and `pdct.evidence.controls` replace each rule by a cheaper one
(truncation, half up) and show that the golden vectors notice.

## 3. Flow graph

The modified Loeffler graph of Fig. 3 of the paper, with the pairing that the in-order stream
gives (`python/pdct/flowgraph.py`, drawn in `figures/signal_flow_graph.png`):

| Stage | Outputs |
|---|---|
| 1 | x′0 = x0 + x7, x′7 = x0 − x7; x′1 = x1 + x2, x′2 = x1 − x2; x′3 = x3 + x4, x′4 = x3 − x4; x′5 = x5 + x6, x′6 = x5 − x6 |
| 2 (after ÷2) | x″1 = x′1 + x′5, x″5 = x′1 − x′5; x″2 = x′2 + x′6, x″6 = x′2 − x′6; x″0 = x′3 + x′0, x″3 = x′3 − x′0; x″4 = x′4; x″7 = x′7 |
| 3 (after ÷2; x″4, x″7 × √2/2) | x‴0 = x″1 + x″0, x‴1 = x″0 − x″1; x‴2 = x″2 + x″4, x‴4 = x″4 − x″2; x‴5 = x″5 + x″7, x‴7 = x″7 − x″5; x‴3 = x″3; x‴6 = x″6 |
| 4 | X0 = x‴0, X4 = x‴1; COR.1 (−π/16, gain 1) on x‴5 + j x‴2 gives X1 = Re, X7 = −Im; COR.2 (π/8, gain √2) on x‴3 + j x‴6 gives X2 = −Re, X6 = −Im; COR.3 (3π/16, gain 1) on x‴7 + j x‴4 gives X3 = Re, X5 = Im |

The outputs are the orthonormal DCT divided by √2. Each butterfly subtracts the later operand of
the stream from the earlier one (stages 1 and 2) or the earlier from the later (stage 3), which is
what one adder/subtractor pair with fixed wiring does; the remaining signs are taken by the
scale-down constants (negation of X7, negative D for COR.2). The rotations of Loeffler's odd part
move behind the butterflies at the price of the √2/2 on x″4 and x″7; the docstring of
`flowgraph.py` carries the derivation.

## 4. Schedule of the 8-point pipeline

Every stage has a 3-bit controller; stage s works on phase `(t − OFFSET[s]) mod 8` of the
enabled-clock count t, with `OFFSET = {1: 0, 2: 3, 3: 8, 4: 11}`. All registers and controllers
advance only when `in_valid` is 1. Latency: 3 + 5 + 3 + 8 = 19 enabled clocks from x0 to X0.

**Stage 1** (input x at phase n):

| n | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| butterfly operand a | R1 | R1 | R1 | R1 | R1 | R1 | R1 | L7 tap 7 (x0) |
| R1 ← | hold | x1 | x1 − x2 | x3 | x3 − x4 | x5 | x5 − x6 | x0 − x7 |
| O1 ← | R2 (x′0) | R1 (x′7) | a + x (x′1) | R1 (x′2) | a + x (x′3) | R1 (x′4) | a + x (x′5) | R1 (x′6) |

R2 ← x0 + x7 at n = 7. Output order from clock 3: x′1 x′2 x′3 x′4 x′5 x′6 x′0 x′7.

**Stage 2** (y = O1 ÷ 2, a₂ = F4 tap 4): at phases 0–3 and 7 F4 ← y and O2 ← a₂; at phases 4–6
F4 ← a₂ − y and O2 ← a₂ + y. Output order from clock 8: x″1 x″2 x″0 x″4 x″5 x″6 x″3 x″7.

**Stage 3** (z = O2 ÷ 2, or O2 × 0.1011₂ at phases 3 and 7; a₃ = Q1 at phase 7, L2 tap 2 otherwise):

| k | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| O3 ← | Q2 | Q1 | a₃ + z | a₃ + z | Q1 | z | z | a₃ + z |
| Q1 ← | hold | hold | z − a₃ | hold | z | hold | hold | z − a₃ |
| Q2 ← | hold | hold | hold | z − a₃ | hold | hold | hold | hold |

Output order from clock 11: x‴0 x‴2 x‴1 x‴6 x‴3 x‴5 x‴4 x‴7.

**Stage 4** (w = O3; DL is a 9-register line; phase j):

| j | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| rotation start (PA ← RSU) | | | | | COR.2 on (w, DL tap 1) | COR.1 on (w, DL tap 4) | | COR.3 on (w, DL tap 1) |
| OUT ← | PC.re (X1) | RE tap 2 (X2) | PC.re (X3) | DL tap 9 (X4) | PC.im (X5) | IM tap 6 (X6) | IM tap 6 (X7) | DL tap 7 (X0) |

PA, PB and PC are the registers after the scale-up, the Gaussian rotation and the scale-down; a
rotation started at phase s is in PC at phase s + 3. RE (2 registers) and IM (6 registers) delay
the real and imaginary outputs of PC into output order. The rotation unit is busy three clocks in
eight. Output order from clock 19: X0 … X7.

`figures/pipeline_timing.png` draws this schedule for four frames and a run with input pauses;
`pdct.pipeline8` is the register-level model, `rtl/pdct8_stage*.v` the RTL.

## 5. Register plan (W = 12, paper's constants)

| Stage | Registers | Bits |
|---|---|---|
| 1 | L7 (7 × W), R1, R2, O1, controller | 123 |
| 2 | F4 (4 × W), O2, controller | 63 |
| 3 | L2 (2 × W), Q1, Q2, O3, controller | 63 |
| 4 | DL (9 × W), PA (2 × 17), kA, kB, PB (2 × 23), PC (2 × W), RE (2 × W), IM (6 × W), OUT, controller | 327 |
| control | fill counter and output index | 8 |
| total | | 584 |

The rotation unit's PA carries the scale-up guard bits (G = 5 for the paper's constants), PB the
product of the Gaussian rotation before the scale-down; `pdct.analysis.register_inventory` lists
every register for any W and both constant sets.

## 6. Rotation unit and constants

One datapath serves COR.1, COR.2 and COR.3: the scale-up `U_k` (RSU, exact, G guard bits),
the Gaussian-integer rotation `R = a_k P − b_k Q, I = b_k P + a_k Q` (shift-add), the scale-down
`D_k` (RSD, E guard bits) with the output signs, and one rounding. The index k travels with the
data (kA, kB). `rtl/pdct_rot.v` is generated from `python/pdct/rotator.py`.

| Rotation | Paper's constants: a + jb | U | D (real part) | Fine constants: a + jb | U | D |
|---|---|---|---|---|---|---|
| COR.1 (−π/16, gain 1) | 10 − j2 | 2⁻¹ + 2⁻³ | 2⁻³ + 2⁻⁵ (imaginary: −D) | 191 − j38 | 2⁻⁷ | 2⁻¹ + 2⁻³ + 2⁻⁵ + 2⁻¹⁰ + 2⁻¹⁴ (imaginary: −D) |
| COR.2 (π/8, gain √2) | 50 + j21 | 2⁻¹ + 2⁻² + 2⁻⁴ + 2⁻⁵ | −2⁻⁵ + 2⁻¹² + 2⁻¹³ | 268 + j111 | 2⁻⁸ | −1 − 2⁻² + 2⁻⁹ − 2⁻¹⁵ |
| COR.3 (3π/16, gain 1) | 50 + j33 | 2⁻² + 2⁻³ + 2⁻⁴ + 2⁻⁵ | 2⁻⁵ + 2⁻⁸ + 2⁻¹¹ | 431 + j288 | 2⁻⁹ | 1 − 2⁻⁶ + 2⁻⁸ − 2⁻¹¹ − 2⁻¹⁴ |
| stage-3 constant (√2/2) | 0.1011₂ = 0.6875 | | | 0.70709228515625 (6 terms) | | |

The Gaussian integers of the paper's set are those of Table 1; RSU-1, RSU-2, RSU-3 and RSD-1 are
those of Fig. 6. RSD-2 and RSD-3 as drawn in Fig. 6 give gains 20 % above and 18 % below the gains
the flow graph needs at any binary point (`python -m pdct info`, `figures/rotation_unit.png`);
this repository uses the three-term scale-downs above, which keep the shift-add structure and
give gain errors of −0.074 % and +0.097 %.

The fine constants are a second set chosen for this repository: Gaussian integers of larger
radius with a single power of two as scale-up. Their angle errors are below 4·10⁻⁵ rad and their
gain errors below 2·10⁻⁵; with them the same datapath reaches 85 dB SQNR at W = 16 and exact
8-bit reconstruction of every photograph from W = 14 on (8 × 8 blocks). They show where the
accuracy of the datapath ends; with the paper's constants the 1-D SQNR levels off at 36.3 dB
from W = 11, set by the 0.1011₂ approximation of √2/2 (−2.8 %).

## 7. 8 × 8 2-D processor

`rtl/pdct8_2d.v`, `pdct.pipeline2d`: the row core takes the pixels of each block in raster order;
its outputs go to a 64-word memory with one port. On every valid row output the memory reads the
old word and writes the new one at the same address; the address is the counter i for even
blocks and `{i[2:0], i[5:3]}` for odd blocks, so the row order of one block is the column order of
the next and no second buffer is needed. The column core starts after the first read and gets
the memory word one clock later (register MR). Latency: 19 (rows) + 64 (one block in memory) + 1
(MR) + 19 (columns) = 103 clocks; then one coefficient per clock, X(u, v) with v outer and u inner.
The column core's input is the row output read as 9 integer bits, rounded by one bit with the
safe-scaling rule. `figures/processor_2d.png` shows the address maps and the block timeline.

## 8. 16-point processor

`pdct.core16`, `matlab/pdct16_fixed.m`, `hls pdct16_top`; RTL: `rtl/gen/pdct16_paper.v` and
`pdct16_fine.v` (section 19). Stage 1 forms
s(n) = x(n) + x(15 − n) and d(n) = x(n) − x(15 − n). The even outputs X(2k) are the 8-point
processor applied to s/2 (stages 2–5). The odd half is a DCT-IV of d computed as a folded FFT:
e = d/2; the pairs (e3, e4) and (e1, e6) are combined and scaled by √2/2 (with a further ÷2), the
others halved; four rotations in the shared unit A of stage 4 (Table 2 angles: π/32 as 10 + j,
5π/32 as 50 + j27, −13π/32 as 3 − j10, −π/32 as 10 − j, each with gain √2/2) produce
p and q terms; stage 5 forms X1, X15, X13, X3 as sums and X9, X7, X5, X11 as √2/2-scaled sums and
differences, while the three 8-point rotations (unit B) finish the even half. Outputs are the
orthonormal DCT divided by 2. `figures/dct16_architecture.png` shows the structure.

## 9. Generated files and configuration

| File | Generated by | Content |
|---|---|---|
| `rtl/pdct_rot.v`, `rtl/pdct_ss2.v` | `python -m pdct emit` | rotation unit and √2/2 constant for both constant sets (`MODE` parameter) |
| `hls/src/pdct_consts.h`, `matlab/pdct_consts.m` | `python -m pdct emit` | the same constants for HLS and MATLAB |
| `vectors/*` | `python -m pdct vectors` | golden vectors of every set |

`pytest python/tests/test_generated.py` fails when a generated file differs from a fresh run.
W is a parameter of the RTL (`W`), a macro of the HLS code (`PDCT_W`) and an argument of the
MATLAB and Python functions; the constant set is `MODE` / `PDCT_MODE` / `mode` (0 or "paper",
1 or "fine").

## 10. Differences from the paper's implementation

| Item | Paper | This repository |
|---|---|---|
| latency of the 8-point processor | 51 clocks (Table 3) | 19 clocks (the schedule above) |
| RSD-2, RSD-3 | as drawn in Fig. 6 | three-term scale-downs with the gains the graph needs (section 6) |
| 16-point processor | RTL on the FPGA (Table 4), latency 89 clocks | generated RTL (section 19), latency 62 clocks; Python, MATLAB and HLS |
| FPGA figures | Tables 3 and 4 | not synthesised yet (`scripts/vivado_synth.tcl`; shown as pending) |


# Part II: the 32-, 64- and 128-point processors

![From 8 to 128 points, one processor inside the next](../animations/01_one_inside_the_next.gif)

## 11. Recursion and number format

![Four folds make 128 points out of eight](../animations/02_four_folds.gif)

The M-point processor (M = 32, 64, 128) is

* **stage 1**: s(n) = x(n) + x(M−1−n) and d(n) = x(n) − x(M−1−n), n = 0 … M/2 − 1;
* **the M/2-point processor** on rno(s(n), 1), the halved sums (von Neumann rounding, as the
  paper's safe scaling); it is again a processor of this kind down to M/2 = 16, where it is the
  paper's 16-point processor;
* **a DCT-IV unit of N = M/2 points** on d(n): Y(k) = (√2/N) Σ d(n) cos(π/N (n + ½)(k + ½));
* **interleaving**: X(2k) from the M/2-point processor, X(2k+1) = Y(k).

With these gains the outputs are the orthonormal DCT divided by √(M/4) (8 points: /√2, 16: /2,
32: /(2√2), 64: /4, 128: /(4√2)) with F = W − 9 fraction bits, the format of the 8- and 16-point
processors, so every size uses W-bit words throughout and no word overflows
(section 18). Inside an M-point processor the 16-point processor receives words that are already in
the internal format (its input alignment is the identity).

## 12. Stage 1: one single-port memory of M/2 words

![Eight seats for sixteen samples](../animations/03_eight_seats.gif)

Stage 1 sees the frame in natural order. In the first half (p = 0 … M/2 − 1) it writes x(p) into the
memory and reads, at the same address, the difference of the frame before; in the second half
(n = M/2 − 1 … 0, p = M − 1 − n) it reads x(n), sends rno(x(n) + x(p), 1) at once to the M/2-point
processor (which therefore receives its frame in reversed order) and writes the difference back in
place of x(n). Two address maps alternate frame by frame: the identity, and
σ(p) = p for even p, M/2 − p for odd p. σ is its own inverse, so the differences written under one
map are read under the other exactly in the order (d0, −d(N−1), d2, −d(N−3), …) = (Re c_0, Im c_0,
Re c_1, …) of c_m = d(2m) − j d(N−1−2m), the first operation of the DCT-IV unit; the sign of the odd
words comes free by subtracting in the other order. The read-before-write memory is registered and
its address computed one clock ahead (figure `stage1_memory.png`).

A stage 1 inside a reversed frame (every stage below the top) sees x(M−1) first; it uses the same
schedule with the subtraction order reversed for even words (the control `neg = rev XOR odd(n)`),
and the 8-point core at the bottom of the tree, whose frame is reversed too, negates the
scale-down of COR.1 and COR.3 (modes 2 and 3 of `pdct_rot.v`).

## 13. DCT-IV units

The unit of N = 16, 32, 64 points (`python/pdct/dct4.py`), with Q = N/4:

1. **c_m** = d(2m) − j d(N−1−2m), m = 0 … N/2 − 1, as delivered by stage 1.
2. **Stage A**, the first radix-2 split with the π/4 butterfly: g = rno(rno(c_m, 1), 1) = c_m/4
   (two halvings), e = rno(c_{m+Q}, 1), h = e^{jπ/4} e/2 computed as
   (ss2(e_re − e_im, 1), ss2(e_re + e_im, 1)) with the √2/2 constant of the 8-point stage 3
   (0.1011₂ with the paper's constants), then A0 = g + h and A1 = g − h exactly.
3. **Table unit A**: B = √2 e^{jπm/N} A0 (first Q words) and √2 e^{j5πm/N} A1 (next Q words);
   angles beyond π/2 use the quadrant multiplication ×j^q.
4. **Two Q-point FFTs**, radix-2 decimation in frequency on a single-path delay-feedback pipeline:
   every butterfly (rno(a + b, 1), rno(a − b, 1)); twiddles after each stage but the last: ×1/×j
   for blocks of 4 (sign changes and a swap), the W8 pair unit for blocks of 8 (×1, e^{jπ/4}, ×j,
   e^{j3π/4} with the √2/2 constant), a table unit of gain 1 for blocks of 16 and more (×1 and ×j
   entries bypass its micro-rotations). Outputs in bit-reversed order.
5. **Table unit P**: e^{jπ(4l+1)/(4N)} with l = 2·bitrev(q) + l2 for the q-th word of FFT l2;
   Y(2l) = Re, Y(N−1−2l) = Im.

The result is (√2/N) times the unnormalised DCT-IV (a cross-check of the build record compares
the fine-constant unit with the definition). The 8-point DCT-IV of the 16-point processor is the
paper's (stages 2 to 5 of its odd half, the O1–O4 Gaussian-integer unit), rebuilt as a leaf:
stage A on 2 words, an exact butterfly of span 2, O1–O4, an exact butterfly of span 1 and the pair
unit (×1, e^{jπ/4}, ×1, e^{−jπ/4}); outputs in the order 0, 7, 4, 3, 6, 1, 2, 5.

| DCT-IV | Table units | FFT stages (span: twiddle) | Words through micro-rotations per frame | Latency (its clocks) |
|---|---|---|---:|---:|
| 16 (in the 32-point processor) | A16, P16 | 2: ×1/×j; 1: none | 16 | 50 |
| 32 (64-point) | A32, P32 | 4: W8 pair; 2: ×1/×j; 1: none | 32 | 70 |
| 64 (128-point) | A64, T64.16, P64 | 8: table T64.16; 4: W8 pair; 2: ×1/×j; 1: none | 70 | 116 |

## 14. Table rotation units

![One unit, 32 angles, no multiplier](../animations/04_thirty_two_angles.gif)

A table unit holds one entry per complex word of its period (`python/pdct/trot.py`):

* **quadrant** q ∈ {0, 1, 2}: ×j^q by one negator and a swap, so that the micro-rotations cover
  the residual angle only;
* **scale-up** U (shift-add, guard bits G): P = U·x·2^G, Q = U·y·2^G;
* **n micro-rotations** s = 0 … n−1 by 2^−s ± j: P ← P ∓ rnd(Q, s), Q ← Q ± rnd(P, s), where
  rnd(z, s) = (z + 2^(s−1)) ≫ s, the dropped bit entering as the carry of the adder; the n
  directions of each entry are found by exhaustive search over the 2ⁿ sequences for the smallest
  angle error;
* **scale-down** D (shift-add, E = its largest shift) and one rounding half to even by G + E bits.

The gain U·K_n·D (K_n = Π √(1 + 4^−s)) is the same for every entry, so one scale-up and one
scale-down serve the table; U and D are chosen together (canonical signed digits) for the gain the
graph needs (√2 for units A, 1 for the others) with U·K_n·|input| inside the word (design bounds
|A| ≤ 0.652 and |B| ≤ 0.93 of full scale, headroom 0.96). Entries ×1 and ×j of the twiddle units
skip the micro-rotations through a delay line of n + 2 words. Latency n + 5 clocks; the real part
leaves before the imaginary part.

| Constant set | n | G | U terms | D terms | Largest D shift | Largest angle error | Largest gain error |
|---|---:|---:|---:|---:|---:|---:|---:|
| paper's | 8 | 4 | ≤ 2 | ≤ 3 | 12 | 7.6·10⁻³ rad | 9.6·10⁻⁴ |
| fine | 16 | 6 | ≤ 2 | ≤ 6 | 20 | 3.0·10⁻⁵ rad | 1.3·10⁻⁶ |

The paper's set gives the table units the precision of the paper's own rotation units (Tables 1
and 2 quote radius errors of 0.1 % to 1.1 %); the fine set shows where the datapath's accuracy ends.

## 15. Shared micro-rotation pipelines

![Two units, one pipeline](../animations/05_two_units_one_pipeline.gif)

A table unit receives a (P, Q) pair every other clock, so two units whose pairs arrive on opposite
clock parities share one micro-rotation pipeline: stage s works on unit A's pair when the clock
parity matches A's and on unit P's otherwise, and every stage register holds a valid pair on every
clock (figure `table_rotation_unit.png`, panel c). One register in front of a unit flips its
parity when needed. The directions of a pair travel with it down the pipeline (n(n−1)/2 flip-flops),
read from the ROM once, at stage 0. A pipeline with a single client loads a stage register only
when a pair reaches it. Pipelines per processor: 32 points 1 (A16 + P16), 64 points 2, 128 points 4
(the DCT-IV of 64 has three table units: A64 + T64.16 share one, P64 has its own).

## 16. Leaves and clock enables

![128 points, every register, every clock](../animations/06_every_register.gif)

Unrolled, an M-point processor is a tree of stages 1 whose leaves are the 8-point core and the
DCT-IV units of 8, 16, … M/2 points. Stage 1 sends one word per clock to one of its two children
(s in the second half of its frame, d in the first half of the next), so the clock enable of a child
is the enable of its parent and the selection of that clock: on every enabled clock exactly one
leaf is enabled, and a paused input pauses the whole tree. In the 128-point processor the DCT-IV
unit of 64 points is enabled on 64 of every 128 clocks, the one of 32 on 32, of 16 on 16, of 8 on 8,
and the 8-point core on 8 (figure `scalable_architecture.png`, panel b).

## 17. Output memory and timing

Every leaf writes each output word into the output memory, at frame f mod B and index
base + stride·k of its coefficient (k the leaf's local index); the read port reads frame f in
natural order from clock R0 + f·M on, one word per clock. The timing (`stream.timing`) runs the
cycle model, records the write clock of every coefficient, checks that the schedule repeats frame
after frame, and sets R0 = latest write + 1, B = number of frames the memory must hold. Latency
(enabled clocks from x0 to X0) = R0 + 1.

| Points | Latency, paper's constants | Latency, fine constants | B (paper's / fine) | Output memory |
|---|---:|---:|---:|---|
| 16 | 62 | 62 | 2 / 2 | 32 words, LUT-RAM |
| 32 | 161 | 193 | 3 / 4 | 96 / 128 words, LUT-RAM |
| 64 | 351 | 415 | 4 / 5 | 256 / 320 words, LUT-RAM |
| 128 | 730 | 858 | 5 / 5 | 640 words, one RAMB18 |

The fine constants lengthen every table unit by eight micro-rotations, hence the longer latency.

## 18. Word ranges

`analysis.range_scan` drives every node of the 32-, 64- and 128-point processors to its extremes:
for each node it computes the exact linear coefficients of the node in the input samples (by
impulses through the exact graph) and applies the sign pattern that maximises and minimises it,
plus random and random extreme frames. For W = 8, 10, 12, 16 and both constant sets no word leaves
its register; the fullest words are the stage-1 differences (0.9961 of the range, the input range
itself), and inside the DCT-IV units the fullest word reaches 0.9376 of its range.

## 19. Generated RTL

`python -m pdct emit` writes `rtl/gen/pdct<M>_<paper|fine>.v` (`python/pdct/rtlgen.py`), one file
per size and constant set; each file holds its own modules:

| Module | Content |
|---|---|
| `pdct<M>_<set>` | top: input alignment, the tree of stages 1 with the clock enables, the leaves, the output memory with its write ports and read counter, `out_valid`, `out_data`, `out_index` |
| `..._fold<M>` | stage 1: single-port memory of M/2 words, the two address maps, the adder/subtractor, the selection |
| `..._dct4_<N>_e<i>` | the elements of a DCT-IV unit in pipeline order: stage A, butterflies, pair units, the O1–O4 unit, table units, parity registers |
| `..._dct4_<N>_c<i>` | a micro-rotation pipeline with its direction ROMs (one or two clients) |
| `..._dct4_<N>` | the DCT-IV unit: elements and pipelines wired with their enables |

The 8-point core of every processor is `rtl/pdct8_core.v` with MODE 2 or 3 (reversed frame). The
interface is that of the 8-point core: `in_valid` is the clock enable of everything, `in_data` an
8-bit sample, `out_valid` rises after the latency of the table above, `out_data` carries X0 … X(M−1)
of each frame in order and `out_index` = k. Parameters W, B_IN, F_IN; the constant set is part of
the file. The test bench `sim/tb_pdct_stream.v` (Icarus Verilog) and `scripts/run_rtl_vsim.py`
(the repository's cycle-based simulator) check every word, its index and the clock of the first
output against the vectors. `scripts/run_rtl.py --sweep` does the same for every length and
constant set at W = 8 … 16 with words made on the spot, and `scripts/yosys_synth.py` for the
netlists of FPGA cells.

## 20. HLS and MATLAB

**HLS** (`hls/src/pdct_long.h`): the 16- to 128-point processors as frame functions,
`pdct32_top`, `pdct64_top`, `pdct128_top` (one frame per call through AXI streams, bit-exact with
the vectors); templates `Dct<M, MODE>` (recursion), `dct4<N, MODE>`, `fft_block`, `stage_a`, `p4`,
`trot`, with the tables of every table unit in `pdct_tables.h` (generated). C simulation:
`hls/tb/tb_pdct_long.cpp` per size (`scripts/run_hls_csim.py`).

**MATLAB** (`matlab/`): `pdct_fixed(X, M, w, mode)` for M = 8 … 128 on the rows of X;
`pdct_dct4`, `pdct_trot`, `pdct_p4`, `pdct_rnd` for the DCT-IV units and table units, with the
tables in `pdct_tables.m` (generated); `run_tests.m` checks every vector set and the accuracy of
every size.
