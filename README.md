# 32-, 64- and 128-point extension of the novel low-power pipelined DCT processor

[![ci](https://github.com/VKHS/Low-power-pipelined-DCT-processor-IoT-Extended/actions/workflows/ci.yml/badge.svg)](https://github.com/VKHS/Low-power-pipelined-DCT-processor-IoT-Extended/actions/workflows/ci.yml)
[![paper](https://img.shields.io/badge/doi-10.1007%2Fs11554--023--01304--9-blue)](https://doi.org/10.1007/s11554-023-01304-9)
[![base repository](https://img.shields.io/badge/base-8%20and%2016%20points-lightgrey)](https://github.com/VKHS/Low-power-pipelined-DCT-processor-IoT)
[![license](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**One processor for each length, one inside the next, from adders and shifts only: one sample in and one coefficient out in every clock.**

![From 8 to 128 points: the 8-point processor of the paper, a memory that folds the frame and a unit for the odd coefficients, one inside the next](animations/01_one_inside_the_next.gif)

[The method in motion](#the-method-in-motion) · [This repository](#this-repository) · [At a glance](#at-a-glance) · [Architecture](#architecture) ·
[Accuracy](#accuracy) · [FPGA](#fpga-figures-projected-not-measured) · [Verification](#verification) · [Reproduce](#reproduce) · [Paper](#citation) ·
[Publications](#publications)

## The method in motion

Every word and every register in these films comes from the models of this repository.

**Four folds.** The difference of the halves gives every second coefficient. The sum is folded again.

![A row of 128 pixels is folded four times; each fold sends its differences to a DCT-IV unit, and the coefficients fill up: 64 + 32 + 16 + 8 + 8](animations/02_four_folds.gif)

**Eight seats for sixteen samples.** One memory of half a frame, one port: in every clock a word leaves its seat and another one sits down.

![The memory of stage 1 of the 16-point processor, clock by clock](animations/03_eight_seats.gif)

**One unit, 32 angles, no multiplier.** Eight turns of fixed size, left or right. The signs are the program.

![All 32 angles of a table rotation unit, reached by eight shift-and-add turns each](animations/04_thirty_two_angles.gif)

**Two units, one pipeline.** Each has a pair in every second clock only, so they take turns.

![Two rotation units merge into one pipeline of micro-rotations that works in every stage and every clock](animations/05_two_units_one_pipeline.gif)

**128 points, every register, every clock.** Only the yellow branch is enabled. Everything else holds its word.

![Two frames of 128 samples in the longest processor, one picture per clock](animations/06_every_register.gif)

**What the length is good for.** The same amount of numbers, larger blocks.

![A photograph from 1,536 coefficients, in blocks of 8 by 8 to 128 by 128](animations/07_larger_blocks.gif)

As MP4 for your slides, with sources and chapters: [`animations/`](animations/README.md). The 8-point processor in the same style:
[base repository](https://github.com/VKHS/Low-power-pipelined-DCT-processor-IoT#the-method-in-motion).

## This repository

The paper

> AbdolVahab Khalili Sadaghiani, Behjat Forouzandeh. **Novel low-power pipelined DCT processor for
> real-time IoT applications.** *Journal of Real-Time Image Processing* 20, 49 (2023).
> [doi:10.1007/s11554-023-01304-9](https://doi.org/10.1007/s11554-023-01304-9)

builds 8- and 16-point processors (modified Loeffler graph, multiple-delay-feedback butterflies with
safe scaling, shared Gaussian-integer rotation units); the
[base repository](https://github.com/VKHS/Low-power-pipelined-DCT-processor-IoT)
implements them. This repository extends the architecture to **32, 64 and 128 points** by recursive
halving and carries the full implementation and evidence for every size:

* bit-accurate and cycle-accurate Python models of the 8- to 128-point processors (`python/pdct`);
* synthesizable Verilog of the 16-, 32-, 64- and 128-point processors, generated from the models
  (`rtl/gen`), next to the 8-point RTL of the base repository;
* Vitis HLS C++ and MATLAB functions for every size;
* golden vectors (20 sets, 37,632 output words) read by every implementation;
* experiments on twelve photographs with blocks of 8 × 8 to 128 × 128, zonal compression and a
  resolution ladder from QCIF to 1080p;
* **projected** FPGA figures of the 32-, 64- and 128-point processors on the paper's device:
  LUT, FF, BRAM, DSP, clock, power, latency, throughput, energy and PDP, with the ranges of every
  assumption. Projected values are ${\color{red}\textsf{red}}$ throughout: they are estimates
  built from the paper's measured 8- and 16-point designs and this repository's own counts, not
  measurements ([docs/projection.md](docs/projection.md)).

**Results page:** [`artifact/index.html`](artifact/index.html) is a self-contained page with every
number of this README, the evidence behind each one, and checks that re-run in the browser: a
model written for the page (it shares no code with the Python models) reproduces all 20 vector
sets bit for bit, eighteen injected faults must be caught, and every entry of the table rotation
units is recomputed against its target angle. Full tables: [docs/results.md](docs/results.md);
design: [docs/implementation.md](docs/implementation.md); projection method:
[docs/projection.md](docs/projection.md).

## At a glance

| | 32-point | 64-point | 128-point | Basis |
|---|---:|---:|---:|---|
| latency, paper's constants (clocks, x0 to X0) | 161 | 351 | 730 | cycle model = bit-accurate model; RTL |
| latency, fine constants (clocks) | 193 | 415 | 858 | same |
| output memory (frames of M words) | 3 | 4 | 5 | cycle model; RTL |
| complex words rotated in rotation units, per frame | 23 | 55 | 125 | `python3 -m pdct info` |
| shared micro-rotation pipelines | 1 | 2 | 4 | same |
| 1-D SQNR, paper's constants, W = 8 / W = 12 (dB) | 24.8 / 32.5 | 22.5 / 31.6 | 20.2 / 31.1 | random frames vs double precision |
| 1-D SQNR, fine constants, W = 16 (dB) | 76.2 | 72.9 | 69.8 | same |
| 12 photographs, W = 12, paper's constants: PSNR (dB) | 43.5 | 38.5 | 33.1 | 2-D processors, own sizes |
| LUT, WL = 8 | ${\color{red}\textsf{1,200\ [1,090\ to\ 1,310]}}$ | ${\color{red}\textsf{1,979\ [1,752\ to\ 2,206]}}$ | ${\color{red}\textsf{3,071\ [2,681\ to\ 3,461]}}$ | projected |
| FF | ${\color{red}\textsf{1,227\ [1,136\ to\ 1,318]}}$ | ${\color{red}\textsf{1,849\ [1,665\ to\ 2,033]}}$ | ${\color{red}\textsf{2,814\ [2,485\ to\ 3,143]}}$ | projected |
| RAMB18 / DSP | ${\color{red}\textsf{0\ /\ 0}}$ | ${\color{red}\textsf{0\ /\ 0}}$ | ${\color{red}\textsf{1\ /\ 0}}$ | projected |
| LUT / FF of the Verilog written here, WL = 8 | 2,512 / 1,305 | 3,331 / 2,124 | 4,675 / 3,602 | Yosys, before placement; every netlist simulated |
| clock = throughput (MHz = Msps) | ${\color{red}\textsf{192.8\ [185.5\ to\ 198.0]}}$ | ${\color{red}\textsf{190.2\ [179.5\ to\ 198.0]}}$ | ${\color{red}\textsf{187.9\ [174.5\ to\ 198.0]}}$ | projected |
| power (mW) | ${\color{red}\textsf{109.3\ [96.6\ to\ 188.7]}}$ | ${\color{red}\textsf{115.3\ [91.4\ to\ 254.8]}}$ | ${\color{red}\textsf{137.4\ [91.4\ to\ 370.8]}}$ | projected |
| energy per sample (nJ) | ${\color{red}\textsf{0.567\ [0.497\ to\ 0.963]}}$ | ${\color{red}\textsf{0.606\ [0.473\ to\ 1.302]}}$ | ${\color{red}\textsf{0.731\ [0.476\ to\ 1.893]}}$ | projected |
| PDP (mW × clocks, the paper's definition) | ${\color{red}\textsf{17,590\ [15,546\ to\ 30,374]}}$ | ${\color{red}\textsf{40,453\ [32,088\ to\ 89,419]}}$ | ${\color{red}\textsf{100,322\ [66,705\ to\ 270,658]}}$ | projected |

For comparison, the paper measures on the Artix-7 XC7A25T at WL = 8 (Tables 3 and 4, quoted):
8-point 352 LUT, 440 FF, no DSP, 256 MHz, 80 mW, 51 clocks, PDP 4,080; 16-point 468 LUT, 621 FF,
198 MHz, 112 mW, 89 clocks, PDP 9,968.

## Architecture

![Fold tree of the 128-point processor and its clock-enable schedule](figures/scalable_architecture.png)

**The 128-point processor.** (a) Stage 1 of an M-point processor folds the input in a single-port
memory of M/2 words: s(n) = x(n) + x(M−1−n), halved, goes to the M/2-point processor in reversed
order, d(n) = x(n) − x(M−1−n) to a DCT-IV unit of M/2 points in pair order. The recursion ends in
the paper's 16-point processor (the 8-point core and the 8-point DCT-IV unit O1–O4), so the
M-point output is the orthonormal DCT divided by √(M/4), and the 16-point part is the paper's
graph bit for bit. Every leaf writes its coefficients into an output memory of a few frames, which
is read in natural order. (b) Every clock enables exactly one leaf: the DCT-IV unit of 64 points on
64 of every 128 clocks, the DCT-IV of 32 on 32, …; a child's enable is its parent's enable and the
part its parent sends on that clock, so the whole processor pauses with its input.

![The DCT-IV units of 16, 32 and 64 points](figures/dct4_units.png)

**DCT-IV units.** The unit of N points computes c_m = d(2m) − j d(N−1−2m), the π/4 butterflies of
stage A (c/4 by two von Neumann halvings, and (√2/2)(e_re ∓ e_im)/2 with the paper's 0.1011₂
constant), then rotates each complex word by table unit A (angles πm/N and 5πm/N, gain √2), runs two
FFTs of N/4 points on a radix-2 single-path delay-feedback pipeline (butterflies (a ± b)/2;
twiddles ×1/×j, the W8 pair unit with √2/2, or a table unit for W16 and beyond) and ends with table
unit P (angles π(4l+1)/(4N)); Y(2l) and Y(N−1−2l) leave as the real and imaginary part of one word.
Butterflies, twiddle units and the pair unit are pipelined so that no register-to-register path
holds more carry chains than the paper's rotation units. Panel labels give each element's latency;
the orange brackets show which table units share a micro-rotation pipeline.

![Table rotation unit and its shared micro-rotation pipeline](figures/table_rotation_unit.png)

**Table rotation units.** (a) A table unit multiplies the k-th word of its period by its k-th
entry: ×j^q (one negator), scale-up U (shift-add), n micro-rotations by 2^−s ± j with the
directions of the entry, scale-down D and rounding half to even. The gain U·K_n·D is the same for
every entry, so one scale-up and one scale-down serve the whole table. Unit A's pairs arrive on
even clocks and unit P's on odd ones, so the two share one pipeline whose stage registers carry a
pair on every clock (c). (b) The realised angle error of every entry of every table unit: below
7.6·10⁻³ rad with the paper's eight micro-rotations, below 3.1·10⁻⁵ rad with the sixteen of the fine
constants; directions found by exhaustive search over the 2ⁿ sequences.

![Address map of stage 1](figures/stage1_memory.png)

**Stage 1 in one single-port memory.** (a) The address used on each clock by stage 1 of the
16-point processor over two frames: in the first half of a frame the new sample takes the address
of the difference of the frame before, in the second half the stored sample is read and the
difference written back in its place. (b) The map p → p (p even), N − p (p odd) is its own inverse,
so the two maps alternate frame by frame and the differences leave in the pair order the DCT-IV unit
needs, d0, −d7, d2, −d5, …, at no cost.

The 8- and 16-point processors of the paper, their register-level pipeline, rotation unit and
timing are documented, and shown in motion, in the base repository and reproduced here
([signal flow graph](figures/signal_flow_graph.png), [8-point pipeline](figures/pipeline_architecture.png),
[rotation unit](figures/rotation_unit.png), [pipeline timing](figures/pipeline_timing.png),
[16-point processor](figures/dct16_architecture.png), [2-D processor](figures/processor_2d.png)).

## Accuracy

![1-D SQNR of the 8- to 128-point processors](figures/accuracy.png)

**1-D accuracy.** SQNR against the double-precision DCT on uniform random 8-bit frames. (a) With
the paper's constants every size reaches a ceiling set by the constants: 36.3 dB at 8 points (the
0.1011₂ scaling of stage 3), 31–33 dB from 16 points on, where stage A and the W8 twiddles reuse that
constant and the table units add their angle errors. (b) With the fine constants the word length
is the only limit: from 16 points on, each doubling of M costs about 3.3 dB, half a bit. (c) SQNR at W = 24: the
limit of each constant set.

![Photographs through the 2-D processors](figures/photographs.png)

**Photographs.** Twelve photographs at their own sizes through the 2-D processors (rows,
transpose, columns), reconstructed by a double-precision inverse DCT and rounded to 8 bits; PSNR of
the mean squared error over the twelve. (a) Paper's constants: each block size stops at its own
ceiling (56.0, 51.0, 49.9, 47.5, 45.8 dB for 8 × 8 … 128 × 128). (b) Fine constants: every doubling of
the block side divides the 2-D coefficients by two more, so the 8 × 8 result at W = 12 (53.2 dB)
takes W = 12, 13, 14, 15, 16 with 8 × 8 … 128 × 128 blocks, and an exact reconstruction W = 14, 16, 18,
20. (c) Every photograph at W = 12 with 8 × 8, 32 × 32 and 128 × 128 blocks.

![Zonal compression](figures/zonal_compression.png)

**Zonal compression.** The lowest 1/64, 1/16 or 1/4 of the coefficients of every block in zig-zag
order, from the processor's coefficients (paper's constants) and in double precision, mean over
four photographs. Larger blocks compact the energy better; at 4:1 the kept coefficients reach the
processor's rounding level: at W = 12 the largest gap to double precision grows from 0.44 dB (8 × 8)
to 14.5 dB (128 × 128), and W = 16 brings it to 0.16 … 3.5 dB.

![Resolution ladder](figures/resolution_ladder.png)

**Resolution ladder (projected).** (a) 2-D frames per second at one pixel per clock from QCIF to
1080p: 8 × 8 and 16 × 16 at the paper's measured clocks (256 and 198 MHz), 32 × 32 … 128 × 128 at the
projected clocks of this repository (192.8, 190.2, 187.9 MHz); 1080p runs at 123.5, 94.8, 92.3, 91.0
and 85.0 frames per second. (b) Mean PSNR of three scenes resampled to the five sizes, W = 16.

## FPGA figures: projected, not measured

![Projected FPGA figures against the paper's measurements](figures/fpga_projection.png)

**Projected FPGA figures (projected).** Grey: the paper's measured 8- and 16-point processors
(Tables 3 and 4); orange: this repository's projection for 32, 64 and 128 points at WL = 8 with the
paper's constants, the band spanning every combination of the assumption ranges. (a) LUTs,
(b) flip-flops, (c) clock, (d) power, (e) energy per sample, (f) latency in ns.

The projection takes the measured pieces as they are and counts only what the larger processors
add ([docs/projection.md](docs/projection.md)):

* **Resources.** The M-point processor holds the paper's 16-point processor as its even half: its
  measured 468 LUT and 621 FF (scaled with W like this repository's 16-point RTL), plus the units
  the larger processors add, counted primitive by primitive from the generated RTL (adders one LUT
  per bit, delay lines in SRL16/SRLC32, memories of up to 64 words in LUT-RAM, larger ones in
  RAMB18), ±15 % for the mapping. No multiplier, so no DSP.
* **Clock.** The new units are pipelined so that no register-to-register path holds more carry
  chains than the paper's rotation units; the critical path stays that of the 16-point part
  (198 MHz), plus routing growth of τ = 0.1 ns (0 to 0.25 ns) per doubling of the LUT count, plus
  0.114 ns per four bits of W on three carry chains.
* **Power.** Static power (50 mW, 30 to 70 mW) + the 16-point part (its measured dynamic power: the
  clock share at every clock, the switching share on the 16 of M clocks on which it is enabled) +
  the added units (energy per clocked cell and per switched bit from the paper's 8-point processor,
  with this repository's switching counts measured on the cycle model); the 16-point anchor, about
  three times more energy per unit, gives the upper end of the range.

| WL = 8, paper's constants | 32-point | 64-point | 128-point |
|---|---:|---:|---:|
| LUT (logic and memory) | ${\color{red}\textsf{1,200\ [1,090\ to\ 1,310]}}$ | ${\color{red}\textsf{1,979\ [1,752\ to\ 2,206]}}$ | ${\color{red}\textsf{3,071\ [2,681\ to\ 3,461]}}$ |
| of which the paper's 16-point design | 468 | 468 | 468 |
| FF | ${\color{red}\textsf{1,227\ [1,136\ to\ 1,318]}}$ | ${\color{red}\textsf{1,849\ [1,665\ to\ 2,033]}}$ | ${\color{red}\textsf{2,814\ [2,485\ to\ 3,143]}}$ |
| RAMB18, DSP | ${\color{red}\textsf{0,\ 0}}$ | ${\color{red}\textsf{0,\ 0}}$ | ${\color{red}\textsf{1,\ 0}}$ |
| share of the XC7A25T (LUT) | ${\color{red}\textsf{8.2\ \%}}$ | ${\color{red}\textsf{13.6\ \%}}$ | ${\color{red}\textsf{21.0\ \%}}$ |
| clock (MHz) = throughput (Msps) | ${\color{red}\textsf{192.8\ [185.5\ to\ 198.0]}}$ | ${\color{red}\textsf{190.2\ [179.5\ to\ 198.0]}}$ | ${\color{red}\textsf{187.9\ [174.5\ to\ 198.0]}}$ |
| transforms per second (millions) | ${\color{red}\textsf{6.03}}$ | ${\color{red}\textsf{2.97}}$ | ${\color{red}\textsf{1.47}}$ |
| latency (clocks, cycle-exact) | 161 | 351 | 730 |
| latency (ns) | ${\color{red}\textsf{835\ [813\ to\ 868]}}$ | ${\color{red}\textsf{1,846\ [1,773\ to\ 1,955]}}$ | ${\color{red}\textsf{3,885\ [3,687\ to\ 4,182]}}$ |
| power (mW) | ${\color{red}\textsf{109.3\ [96.6\ to\ 188.7]}}$ | ${\color{red}\textsf{115.3\ [91.4\ to\ 254.8]}}$ | ${\color{red}\textsf{137.4\ [91.4\ to\ 370.8]}}$ |
| static / 16-point part / added units (mW) | ${\color{red}\textsf{50.0\ /\ 33.0\ /\ 26.2}}$ | ${\color{red}\textsf{50.0\ /\ 24.0\ /\ 41.2}}$ | ${\color{red}\textsf{50.0\ /\ 20.3\ /\ 67.1}}$ |
| energy per sample (nJ) | ${\color{red}\textsf{0.567\ [0.497\ to\ 0.963]}}$ | ${\color{red}\textsf{0.606\ [0.473\ to\ 1.302]}}$ | ${\color{red}\textsf{0.731\ [0.476\ to\ 1.893]}}$ |
| energy per transform (nJ) | ${\color{red}\textsf{18.1\ [15.9\ to\ 30.8]}}$ | ${\color{red}\textsf{38.8\ [30.3\ to\ 83.3]}}$ | ${\color{red}\textsf{93.6\ [60.9\ to\ 242.3]}}$ |
| PDP (mW × clocks) | ${\color{red}\textsf{17,590\ [15,546\ to\ 30,374]}}$ | ${\color{red}\textsf{40,453\ [32,088\ to\ 89,419]}}$ | ${\color{red}\textsf{100,322\ [66,705\ to\ 270,658]}}$ |

At WL = 12 and 16 (paper's constants) the 128-point processor projects to
${\color{red}\textsf{3,989}}$ and ${\color{red}\textsf{4,907}}$ LUT, ${\color{red}\textsf{175.4}}$ and
${\color{red}\textsf{164.6}}$ MHz, ${\color{red}\textsf{195.9}}$ and ${\color{red}\textsf{227.4}}$ mW;
with the fine constants at WL = 8 to ${\color{red}\textsf{5,232}}$ LUT, ${\color{red}\textsf{185.2}}$ MHz
and ${\color{red}\textsf{181.4}}$ mW. Every word length and constant set is tabulated in
[docs/results.md](docs/results.md#fpga) and by `python3 -m pdct project`.

**The Verilog of this repository in FPGA cells.** Synthesised, not projected: Yosys 0.33 for the FPGA family of the paper, before placement,
delay lines in flip-flops. Every netlist was simulated and returned every word on its clock (`scripts/yosys_synth.py`).

| WL = 8, paper's constants | 16-point | 32-point | 64-point | 128-point |
|---|---:|---:|---:|---:|
| LUT (logic and memory), Yosys | 1,864 | 2,512 | 3,331 | 4,675 |
| FF (delay lines included), Yosys | 669 | 1,305 | 2,124 | 3,602 |
| DSP, block RAM | 0, 0 | 0, 0 | 0, 0 | 0, 0 |
| LUTs added to the 16-point processor, Yosys | – | 648 | 1,467 | 2,811 |
| the same, projected | – | ${\color{red}\textsf{732\ [622\ to\ 842]}}$ | ${\color{red}\textsf{1,511\ [1,284\ to\ 1,738]}}$ | ${\color{red}\textsf{2,603\ [2,213\ to\ 2,993]}}$ |

With the paper's constants, the units that a longer processor adds come out inside the projected range at every word length. The 16-point
processor itself is larger here than the design that the paper placed with Vivado (468 LUT). The projection starts from the paper's design, so
its totals lie below those of this RTL ([docs/projection.md](docs/projection.md#check-by-synthesis)).

![Where the resources go](figures/resource_breakdown.png)

**Resources by unit (projected).** LUTs (a) and flip-flops (b) of the 32-, 64- and 128-point
processors at WL = 8: the paper's 16-point design and the units the larger processors add. At 128
points the micro-rotation pipelines and the table units take half of the logic; the memories of
stage 1 and the output memory stay small (one RAMB18 for the five 128-word frames).

![Switching activity](figures/switching_activity.png)

**Switching activity.** Bits switched per clock at W = 8 on the cycle models, (a) photograph rows,
(b) uniform random samples: the 16-point part is enabled on 16 of every M clocks, so its share falls
with M while the DCT-IV units take over. These counts are the activity input of the power
projection.

Measuring replaces the red values: `scripts/vivado_synth.tcl` synthesises, places and routes any of
the generated tops on the paper's device (for example
`vivado -mode batch -source scripts/vivado_synth.tcl -tclargs pdct128_paper 8 0 5.32`), and
[artifact/data/fpga_measured.template.json](artifact/data/fpga_measured.template.json) lists the
fields that carry the measured figures.

## Verification

![Verification flow](figures/verification_flow.png)

**Verification flow.** The bit-accurate models write the golden vectors; the cycle-accurate models,
the generated RTL, the HLS kernels, the MATLAB functions and the results page each reproduce them;
faults injected into the models must make vector sets fail.

| Check | Sets | Where | Status |
|---|---|---|---|
| cycle model = bit-accurate model, every word, paused inputs | 20 | Python (`pytest`) | pass |
| generated RTL, word by word and clock by clock | 20 | repository Verilog simulator (`scripts/run_rtl_vsim.py`) | pass |
| HLS C simulation (stand-in ap_int headers, g++) | 20 | `scripts/run_hls_csim.py` | pass |
| page model (JavaScript, independent), digests of every file | 20 | `node artifact/tests/selfcheck.js`, the browser | pass |
| faults injected into the Python models / the page model | 21 / 18 | build record / page | all caught |
| ONNX graphs, word by word (ONNX Runtime 1.29.0 and the repository's interpreter of the graphs) | 20 | `scripts/make_models.py --check` | pass |
| Icarus Verilog, Verilator lint, official ap_int headers, MATLAB under Octave, the onnx checker and h5py on the model files | 20 | CI (`.github/workflows/ci.yml`) | pass |
| generated RTL at every word length, W = 8 … 16, both constant sets, with fresh words | 108 | Icarus Verilog (`scripts/run_rtl.py --sweep`), CI | pass |
| netlists of FPGA cells, word by word and clock by clock | 30 | Yosys and Icarus Verilog (`scripts/yosys_synth.py`), CI | pass |
| the films show the present models | 7 | `scripts/make_animations.py --check`, CI | pass |

The CI jobs run on every push ([runs](https://github.com/VKHS/Low-power-pipelined-DCT-processor-IoT-Extended/actions)).

## Model files: ONNX and HDF5

Every processor is also a pair of model files in [`models/`](models)
([index](models/README.md), [documentation](docs/models.md)):

* **30 ONNX graphs** (opset 18): the 8- to 128-point processors and the 2-D processors on 8 × 8 to
  128 × 128 blocks with both constant sets, bit-accurate (185 to 29,257 nodes), and the
  double-precision DCT-II references. Inputs `x` (samples) and `W` (word length 8 … 24); outputs
  `X`, the processor's words, and `X_dct` on the orthonormal scale. Every node is one adder, wiring
  shift, constant product or rounding step of the hardware, named after its place in the
  architecture; the four rounding rules are ONNX local functions built from standard operators.
* **10 HDF5 files**, one per processor and constant set: the exact and effective transform
  matrices, the architecture (rotation units, table units, FFT stages, address maps, registers,
  adders), timing, the operation inventory, resources, FPGA figures (quoted for 8 and 16 points,
  ${\color{red}\textsf{projected}}$ for 32 to 128), accuracy and experiment results, the golden
  vectors and both graphs embedded.

![Interface of the graphs and the rounding functions](figures/onnx_functions.png)

**Interface of the graphs and the rounding functions.** (a) W sets only the input alignment and the
output scale; the arithmetic between is the same for every W. (b)–(e) The rounding rules as stored
in the files, node by node: von Neumann rounding, round half to odd, round half to even, round half
up.

![The ONNX graph of the 8-point processor](figures/onnx_graph_dct8.png)

**The ONNX graph of the 8-point processor**, every node grouped by its place in the architecture:
alignment to W, the four pipeline stages, the three rotations of the shared rotation unit, output.

![Nodes of the 128-point graph by scope](figures/onnx_scopes.png)

**Nodes of the 128-point graph by scope**: box width = nodes; levels = fold and recursion, DCT-IV
units, table units, micro-rotation pipelines.

![Effective transforms from the graphs](figures/effective_transform.png)

**Effective transforms from the graphs.** Every rounding replaced by the exact scaling gives the
linear map the constants realise; its SQNR limit equals the SQNR measured at W = 24 within 0.02 dB.

```python
import numpy as np, onnxruntime as ort
proc = ort.InferenceSession("models/onnx/pdct64_paper.onnx")
x = np.loadtxt("vectors/p64_paper_w12_in.txt", dtype=np.int32, ndmin=2)
X, X_dct = proc.run(None, {"x": x, "W": np.array(12, dtype=np.int64)})   # X = vectors/p64_paper_w12_out.txt
```

All 20 vector sets (37,632 words) come out of the graphs bit for bit in ONNX Runtime 1.29.0 and in
the repository's own interpreter of the graphs; `python3 scripts/make_models.py --check` repeats
the replay and compares the files with a rebuild.

![How the model files are made and checked](figures/model_files.png)

## Repository

| Path | Content |
|---|---|
| `python/pdct` | models: `core8`, `core16` (the paper's processors), `trot` (table rotation units), `dct4` (DCT-IV units), `scalable` (8- to 128-point graphs), `stream` (cycle model of the streaming processors), `rtlgen` (RTL generator), `inventory`, `activity`, `projection`, `analysis`, `evidence` |
| `rtl/`, `rtl/gen/` | the 8-point RTL and the generated 16- to 128-point processors ([rtl/README.md](rtl/README.md)) |
| `hls/` | Vitis HLS C++ of every size ([hls/README.md](hls/README.md)) |
| `matlab/` | bit-accurate MATLAB functions of every size ([matlab/README.md](matlab/README.md)) |
| `vectors/` | 20 golden vector sets ([vectors/README.md](vectors/README.md)) |
| `sim/` | Icarus Verilog test benches |
| `scripts/` | figures, results page, report, model files (`make_models.py`, `modelfiles/`), RTL and HLS runners, the repository's Verilog simulator, Vivado and Yosys scripts |
| `models/` | ONNX graphs and HDF5 files of every processor ([models/README.md](models/README.md)) |
| `artifact/` | the results page, its sources, its build record and its self-check |
| `docs/` | [results](docs/results.md), [implementation](docs/implementation.md), [projection](docs/projection.md), [model files](docs/models.md) |
| `animations/` | seven films as GIF and MP4 ([animations/README.md](animations/README.md)), drawn by `scripts/cinema` |

## Reproduce

```bash
pip install -e "python[test,figures]"
pytest -q python/tests                     # models, stream, DCT-IV, table units, projection, RTL (two sets), build record
python3 scripts/run_rtl_vsim.py            # every vector set through the RTL (no tools needed)
python3 scripts/run_rtl.py                 # the same in Icarus Verilog
python3 scripts/run_rtl.py --sweep         # every length and constant set at W = 8 ... 16
python3 scripts/yosys_synth.py             # LUTs and flip-flops (Yosys), and a simulation of every netlist
python3 scripts/run_hls_csim.py            # HLS C simulation of every set
octave --eval "addpath('matlab'); run_tests"
python3 -m pdct info                       # constants, table units, rotations, timing, SQNR
python3 -m pdct project                    # projected FPGA figures with ranges (not measured)
python3 scripts/make_figures.py            # figures/
python3 scripts/make_animations.py         # animations/ (skia-python, ffmpeg, gifsicle)
python3 scripts/make_artifact.py --check   # recompute every number of the results page
python3 scripts/make_models.py --check     # ONNX graphs and HDF5 files equal a rebuild; vectors through the graphs
bash scripts/smoke_test.sh                 # everything the installed tools can run
```

## Citation

If you use this work, please cite the paper above ([CITATION.cff](CITATION.cff)).

```bibtex
@article{KhaliliSadaghiani2023PipelinedDCT,
  author  = {Khalili Sadaghiani, AbdolVahab and Forouzandeh, Behjat},
  title   = {Novel low-power pipelined {DCT} processor for real-time {IoT} applications},
  journal = {Journal of Real-Time Image Processing},
  volume  = {20},
  pages   = {49},
  year    = {2023},
  doi     = {10.1007/s11554-023-01304-9}
}
```

## Publications

The processor of this repository:

1. A. Khalili Sadaghiani, B. Forouzandeh. **Novel low-power pipelined DCT processor for real-time IoT applications.** *Journal of Real-Time
   Image Processing* 20, 49 (2023). [doi:10.1007/s11554-023-01304-9](https://doi.org/10.1007/s11554-023-01304-9) ·
   code: this repository, [8 and 16 points](https://github.com/VKHS/Low-power-pipelined-DCT-processor-IoT)

Two more DCT processors:

2. A. Khalili Sadaghiani, B. Forouzandeh. **Low-power hardware-efficient memory-based DCT processor.** *Journal of Real-Time Image Processing*
   19, 1105–1121 (2022). [doi:10.1007/s11554-022-01243-x](https://doi.org/10.1007/s11554-022-01243-x) ·
   [code](https://github.com/VKHS/Low-power-hardware-efficient-memory-based-DCT-processor)
3. A. Khalili Sadaghiani, M. Ghanbari. **An optimized hardware design for high speed 2D-DCT processor based on modified Loeffler architecture.**
   *27th Iranian Conference on Electrical Engineering (ICEE)*, 1476–1480 (2019).
   [doi:10.1109/IranianCEE.2019.8786608](https://doi.org/10.1109/IranianCEE.2019.8786608) ·
   [code](https://github.com/VKHS/2D-DCT-modified-Loeffler-architecture)

FFT processors and spectral estimators:

4. A. Khalili Sadaghiani, B. Forouzandeh. **High-performance power spectral/bispectral estimator for biomedical signal processing applications
   using novel memory-based FFT processor.** *Integration, the VLSI Journal* 99, 102241 (2024).
   [doi:10.1016/j.vlsi.2024.102241](https://doi.org/10.1016/j.vlsi.2024.102241) ·
   [code](https://github.com/VKHS/Power-Spectral-Bispectral-Estimator-Biomedical-Signal)
5. A. Khalili Sadaghiani, S. Sheikhaei, B. Forouzandeh. **Low complexity multiplierless Welch estimator based on memory-based FFT.** *Journal of
   Circuits, Systems and Computers* 31(15), 2220003 (2022). [doi:10.1142/S0218126622200031](https://doi.org/10.1142/S0218126622200031) ·
   [code](https://github.com/VKHS/Low-complexity-multiplierless-Welch-estimator-based-on-memory-based-FFT)
6. A. Khalili Sadaghiani, S. Sheikhaei. **Hardware-efficient Bartlett spectral density estimator based on optimized R2²FFT processor using CCSSI
   method.** *Journal of Circuits, Systems and Computers* 30(2), 2150023 (2021).
   [doi:10.1142/S0218126621500237](https://doi.org/10.1142/S0218126621500237)
7. A. Khalili Sadaghiani, S. Sheikhaei. **Hardware implementation of high speed Bartlett spectral density estimator based on R4MDC FFT.** *27th
   Iranian Conference on Electrical Engineering (ICEE)*, 1518–1522 (2019).
   [doi:10.1109/IranianCEE.2019.8786645](https://doi.org/10.1109/IranianCEE.2019.8786645) ·
   [code](https://github.com/VKHS/Bartlett-spectral-density-estimator-based-on-R4MDC-FFT)

## License

MIT, see [LICENSE](LICENSE).

The animations and figures are under [CC BY 4.0](animations/LICENSE.md): use them wherever you like and cite the paper as their source. If the code
or the models help your work, please cite the paper as well.

© 2023–2026 **Abdolvahab Khalili Sadaghiani** ([ORCID 0000-0003-4870-2768](https://orcid.org/0000-0003-4870-2768)), Department of Electrical
Engineering, Linköping University, the only author of this repository.
