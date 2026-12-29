# Projected FPGA figures of the 32-, 64- and 128-point processors

None of the figures in this document is a measurement. The paper measures its 8- and 16-point
processors on an Artix-7 XC7A25T with Vivado 2019.1 at WL = 8 (Tables 3 and 4); the 32-, 64- and
128-point processors of this repository have not been through Vivado. The projection combines the
paper's measurements with what this repository can count exactly: the units of the generated RTL,
the cycle-exact latency, and the bits switched per clock on the cycle models. Every projected value
is printed ${\color{red}\textsf{red}}$ with the range it takes over every combination of the
assumption ranges below. The code is `python/pdct/projection.py`; `python3 -m pdct project` prints
every table.

## Anchors (quoted from the paper)

| Design | LUT | FF | DSP | Clock (MHz) | Throughput (Msps) | Power (mW) | Latency (clocks) | PDP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 8-point (Table 3) | 352 | 440 | 0 | 256 | 154 | 80 | 51 | 4,080 |
| 16-point (Table 4) | 468 | 621 | 0 | 198 | 147 | 112 | 89 | 9,968 |

PDP is the paper's: power × latency in clocks (80 mW × 51 = 4,080).

## What the larger processors are made of

The M-point processor is stage 1 (a single-port memory of M/2 words with its adders), the
M/2-point processor on the halved sums, and a DCT-IV unit of M/2 points on the differences
([implementation.md](implementation.md)). Unrolled, the 32-point processor is the paper's
16-point processor plus one stage 1 and one DCT-IV unit of 16 points; the 128-point processor adds
three stages 1 and DCT-IV units of 16, 32 and 64 points, and every size adds an output memory. The
paper's 16-point processor therefore sits inside every larger processor, bit for bit, enabled on 16
of every M clocks.

## Resources

LUT and FF = the paper's 16-point design + the added units.

* **The 16-point part** keeps its measured 468 LUT and 621 FF at WL = 8 with the paper's constants.
  For other word lengths and the fine constants it is scaled by the ratio of this repository's
  inventory of its own 16-point RTL (W, constants) to the same inventory at WL = 8 with the paper's
  constants.
* **The added units** are counted primitive by primitive from the generated RTL
  (`python/pdct/inventory.py`): a two-input adder or subtractor of n bits is n LUTs and ⌈n/4⌉
  CARRY4; a constant multiplication by t shift-and-add terms is ⌈(t − 1)/2⌉ adders (ternary adders
  where three terms meet); a multiplexer of n bits is n/2 LUTs for 2 inputs, n for up to 4, 2n for
  up to 8 (LUT6 with MUXF7); registers are FFs; a delay line of more than two words is one SRL per
  bit per 32 words plus the FF at its tap; a single-port memory is one LUT-RAM per bit per 64 words;
  a simple dual-port memory above 4 kbit is RAMB18 (18 kbit each), below it LUT-RAM; a ROM is one
  LUT per output bit per 64 entries; counters are one LUT, one FF per bit; decoding a few LUTs.
* **Mapping uncertainty:** ±15 % on the added units.
* **DSP:** none; every multiplication is by a constant and built from shifts and adds.

The same inventory counts the paper's own designs higher than Vivado reports them (8-point 814 LUT
against 352 measured; 16-point 1,692 against 468): synthesis shrinks the constant multipliers of
the Gaussian-integer rotation units (truncated partial products, shared terms, ternary adders)
far below a term-by-term count, or the paper's design holds fewer adders than the RTL written here (Yosys finds as many
as the inventory, see [below](#check-by-synthesis)). The FF counts agree within 7 % (408 against 440; 661 against 621).
This is why the projection takes the 16-point part at its measured size instead of the inventory.
The added units are mostly datapaths with two variable operands (butterflies, micro-rotation
stages) and memories, which the count describes closely; their constant multipliers (the scale-up
and scale-down of the table units, the √2/2 of the pair units) are counted term by term like the
paper's, so if synthesis shrinks them in the same way, the LUT figures are on the high side.

| WL = 8, paper's constants | 32-point | 64-point | 128-point |
|---|---:|---:|---:|
| 16-point part (LUT / FF) | 468 / 621 | 468 / 621 | 468 / 621 |
| stage-1 memories | 48 / 20 | 99 / 42 | 152 / 66 |
| micro-rotation pipelines | 232 / 220 | 466 / 440 | 907 / 887 |
| table units (quadrant, scale-up, scale-down, ROM, bypass) | 176 / 144 | 356 / 290 | 643 / 519 |
| butterflies | 103 / 65 | 245 / 151 | 427 / 259 |
| stage A, twiddles, parity registers | 70 / 91 | 193 / 221 | 317 / 352 |
| output memory and write ports | 103 / 66 | 152 / 84 | 157 / 110 |
| **total** | ${\color{red}\textsf{1,200\ /\ 1,227}}$ | ${\color{red}\textsf{1,979\ /\ 1,849}}$ | ${\color{red}\textsf{3,071\ /\ 2,814}}$ |
| range (±15 % on the added units) | ${\color{red}\textsf{1,090\ to\ 1,310\ /\ 1,136\ to\ 1,318}}$ | ${\color{red}\textsf{1,752\ to\ 2,206\ /\ 1,665\ to\ 2,033}}$ | ${\color{red}\textsf{2,681\ to\ 3,461\ /\ 2,485\ to\ 3,143}}$ |
| RAMB18 | ${\color{red}\textsf{0}}$ | ${\color{red}\textsf{0}}$ | ${\color{red}\textsf{1}}$ (output memory, 5 × 128 words) |

## Clock

The units the extension adds are pipelined so that no register-to-register path holds more carry
chains than the paper's rotation units (two in series; the 8-point core's stage 3 has three):
stage A and the pair unit register their sums before the √2/2 scaling, the O1–O4 unit of the
8-point DCT-IV folds its conjugate into the term signs, and every micro-rotation stage is one
shift-add pair. The critical path is therefore that of the 16-point part, measured at 198 MHz, and
the projection adds what the larger design changes around it:

T = 1000/198 ns + τ · log2(LUT / 468) + 0.114 ns · n_chain · (W − 8)/4

* routing growth τ per doubling of the placed LUTs: nominal 0.10 ns, range 0 to 0.25 ns;
* longer words: 0.114 ns per CARRY4 (four bits) on each of the n_chain = 3 carry chains of the
  longest path.

One sample per clock: throughput in Msps equals the clock in MHz; M/f per transform.

## Latency

Cycle-exact from the cycle model (`python/pdct/stream.py`), reproduced by the RTL: enabled clocks
from x0 to X0. Paper's constants 161, 351, 730 clocks; fine constants 193, 415, 858. In ns at the
projected clock. (This repository's streaming 16-point processor has a latency of 62 clocks; the
paper reports 89 for its own 16-point design, whose schedule differs.)

## Power

P = P_static + P_16 + P_new

* **P_static**, the device's static power: nominal 50 mW, range 30 to 70 mW.
* **P_16**, the paper's 16-point processor inside the M-point one. Its measured dynamic power,
  112 mW − P_static at 198 MHz, splits into a clock share γ (its 621 clocked cells, every clock)
  and a switching share 1 − γ (its switched bits). Inside the M-point processor the clock share
  stays (the clock tree reaches it on every clock) and the switching share scales with the bits it
  switches per clock there, which this repository counts on the cycle model of the M-point
  processor against the 16-point processor alone (it is enabled on 16 of M clocks). Both scale
  with the clock f:

  P_16 = (112 − P_static) · (f/198) · [γ · s_ff + (1 − γ) · T_16(M)/T_16]

  with γ = 621/(621 + r·T_16), s_ff the FF scaling of the 16-point part, T_16 its switched bits per
  clock alone and T_16(M) inside the M-point processor.
* **P_new**, the added units: P_new = k · f · E_new, E_new = clocked cells (FF, LUT-RAM and SRL
  cells, 32 per RAMB18) + r × bits switched per clock (registers, the word entering each delay
  line, memory words written), counted on the cycle models with photograph rows. r, the energy of a
  switched bit in units of a cell clock: nominal 30, range 10 to 50. k, the energy of one unit: from
  the paper's 8-point processor, whose structure the 8-point core of this repository reproduces,
  k = (80 − P_static)/(256 MHz · E_8). With the nominal assumptions k = 48.2 fJ.

**How the anchors agree.** The same k taken from the 16-point processor is 146.4 fJ, three times
larger: the paper's 16-point design spends more energy per counted unit than this repository's
count of it (from the 8-point anchor the 16-point power would be 70.4 mW against the 112 mW
measured). This is why the 16-point part keeps its measured power, and why the 16-point anchor
(anchor = 16) is part of the range: it gives the upper end of every power figure.

**Assumption ranges:** τ 0 to 0.25 ns; P_static 30 to 70 mW; r 10 to 50; activity from photograph
rows or from uniform random samples; k from the 8-point or the 16-point processor; and ±15 % on the
added units' resources. The ranges below are the lowest and highest values over every combination.

## Energy and PDP

Energy per sample P/f; per transform M·P/f; PDP = P × latency in clocks (the paper's definition).

## Results (WL = 8, paper's constants)

| | 32-point | 64-point | 128-point |
|---|---:|---:|---:|
| LUT | ${\color{red}\textsf{1,200\ [1,090\ to\ 1,310]}}$ | ${\color{red}\textsf{1,979\ [1,752\ to\ 2,206]}}$ | ${\color{red}\textsf{3,071\ [2,681\ to\ 3,461]}}$ |
| FF | ${\color{red}\textsf{1,227\ [1,136\ to\ 1,318]}}$ | ${\color{red}\textsf{1,849\ [1,665\ to\ 2,033]}}$ | ${\color{red}\textsf{2,814\ [2,485\ to\ 3,143]}}$ |
| RAMB18 / DSP | ${\color{red}\textsf{0\ /\ 0}}$ | ${\color{red}\textsf{0\ /\ 0}}$ | ${\color{red}\textsf{1\ /\ 0}}$ |
| clock (MHz) | ${\color{red}\textsf{192.8\ [185.5\ to\ 198.0]}}$ | ${\color{red}\textsf{190.2\ [179.5\ to\ 198.0]}}$ | ${\color{red}\textsf{187.9\ [174.5\ to\ 198.0]}}$ |
| power (mW) | ${\color{red}\textsf{109.3\ [96.6\ to\ 188.7]}}$ | ${\color{red}\textsf{115.3\ [91.4\ to\ 254.8]}}$ | ${\color{red}\textsf{137.4\ [91.4\ to\ 370.8]}}$ |
| static / 16-point part / added units (mW) | ${\color{red}\textsf{50.0\ /\ 33.0\ /\ 26.2}}$ | ${\color{red}\textsf{50.0\ /\ 24.0\ /\ 41.2}}$ | ${\color{red}\textsf{50.0\ /\ 20.3\ /\ 67.1}}$ |
| latency | 161 clk, ${\color{red}\textsf{835\ ns\ [813\ to\ 868]}}$ | 351 clk, ${\color{red}\textsf{1,846\ ns\ [1,773\ to\ 1,955]}}$ | 730 clk, ${\color{red}\textsf{3,885\ ns\ [3,687\ to\ 4,182]}}$ |
| energy per sample (nJ) | ${\color{red}\textsf{0.567\ [0.497\ to\ 0.963]}}$ | ${\color{red}\textsf{0.606\ [0.473\ to\ 1.302]}}$ | ${\color{red}\textsf{0.731\ [0.476\ to\ 1.893]}}$ |
| energy per transform (nJ) | ${\color{red}\textsf{18.1\ [15.9\ to\ 30.8]}}$ | ${\color{red}\textsf{38.8\ [30.3\ to\ 83.3]}}$ | ${\color{red}\textsf{93.6\ [60.9\ to\ 242.3]}}$ |
| PDP (mW × clocks) | ${\color{red}\textsf{17,590\ [15,546\ to\ 30,374]}}$ | ${\color{red}\textsf{40,453\ [32,088\ to\ 89,419]}}$ | ${\color{red}\textsf{100,322\ [66,705\ to\ 270,658]}}$ |

Other word lengths and the fine constants: [results.md](results.md#fpga).

## Sensitivity (128 points, WL = 8, one assumption at a time)

| Assumption | Value | Clock (MHz) | Power (mW) |
|---|---|---:|---:|
| nominal | | ${\color{red}\textsf{187.9}}$ | ${\color{red}\textsf{137.4}}$ |
| routing growth τ | 0 ns | ${\color{red}\textsf{198.0}}$ | ${\color{red}\textsf{142.1}}$ |
| routing growth τ | 0.25 ns | ${\color{red}\textsf{174.5}}$ | ${\color{red}\textsf{131.2}}$ |
| static power | 30 mW | ${\color{red}\textsf{187.9}}$ | ${\color{red}\textsf{168.7}}$ |
| static power | 70 mW | ${\color{red}\textsf{187.9}}$ | ${\color{red}\textsf{106.1}}$ |
| energy of a switched bit r | 10 | ${\color{red}\textsf{187.9}}$ | ${\color{red}\textsf{164.7}}$ |
| energy of a switched bit r | 50 | ${\color{red}\textsf{187.9}}$ | ${\color{red}\textsf{128.5}}$ |
| activity | uniform random samples | ${\color{red}\textsf{187.9}}$ | ${\color{red}\textsf{112.4}}$ |
| energy per unit k | from the 16-point processor | ${\color{red}\textsf{187.9}}$ | ${\color{red}\textsf{274.2}}$ |

A lower static power leaves more of the measured anchors to dynamic power, which the larger
processors scale up, so the projection rises; random samples switch more bits in the 8-point anchor
as well, so k falls and the projection with it. The energy anchor is the largest single
uncertainty: a measurement of one larger processor would fix it.

## Check by synthesis

`scripts/yosys_synth.py` maps the RTL of this repository to the cells of the same FPGA family (Yosys 0.33, before
placement, delay lines in flip-flops, no block RAM) and simulates every netlist against the models. At WL = 8 with the
paper's constants:

| | 8-point | 16-point | 32-point | 64-point | 128-point |
|---|---:|---:|---:|---:|---:|
| LUT, Yosys | 925 | 1,864 | 2,512 | 3,331 | 4,675 |
| FF, Yosys | 401 | 669 | 1,305 | 2,124 | 3,602 |
| LUTs added to the 16-point processor, Yosys | | | 648 | 1,467 | 2,811 |
| the same, projected | | | ${\color{red}\textsf{732\ [622\ to\ 842]}}$ | ${\color{red}\textsf{1,511\ [1,284\ to\ 1,738]}}$ | ${\color{red}\textsf{2,603\ [2,213\ to\ 2,993]}}$ |

* **The added units** are the part that the projection counts. With the paper's constants the cells lie inside its ±15 %
  range at every size and word length (9 of 9). With the fine constants 5 of 9 lie inside; the others (64 points at
  W = 16, 128 points at every word length) lie 17 to 29 % above the nominal count.
* **The 16-point part** is not the paper's design. The RTL here takes 1,864 LUTs, near its own inventory (1,692), where the paper
  reports 468. The projected totals are therefore those of the paper's design with the added units, and lie below the
  totals of this RTL.

Every length, word length and constant set: [results.md](results.md#fpga).

## Measuring

`scripts/vivado_synth.tcl` synthesises, places and routes a generated top out of context on the
paper's device (`-tclargs pdct128_paper 8 0 5.32`: top, W, mode, clock period in ns) and writes the
utilisation, timing and power reports to `build/`. Measured figures go into
`artifact/data/fpga_measured.json` (fields in `fpga_measured.template.json`) and replace the
projection on the results page. `scripts/yosys_synth.py` gives a second, synthesised count with
Yosys for the 7-series family (CI job `synth`).
