# Results page

[`index.html`](index.html) is one self-contained page: the results of the repository together
with the evidence behind each number. It needs no network access and no other file; download it
and open it in a browser. The theme follows the system setting and can be switched with the
button in the header; the charts can be shown as tables.

## What the page shows

| Section | Content | Computed by |
|---|---|---|
| Claims | 14 claims, each with its evidence, the command that reproduces it and its basis | `pdct.evidence.claims` |
| Re-run in this browser | the 20 golden vector sets are hashed (SHA-256) and replayed through a JavaScript model written for the page: the 8-point and 8 × 8 sets clock by clock (input pauses included), the 16- to 128-point sets frame by frame and word by word; eighteen deliberate faults in constants, rounding rules, the stage schedule and the table units show that the vectors can fail; every table-unit entry is recomputed against its target angle | `artifact/src/model.js`, `sha256.js` |
| Architecture | latency, output memory and rotation hardware of the 16- to 128-point processors; the leaves of the 128-point processor; word ranges; the table rotation units | `pdct.stream.timing`, `pdct.analysis.range_scan`, `table_units` |
| Accuracy | 1-D SQNR of the 8- to 128-point processors against W for both constant sets; PSNR of the photographs for every block size; SSIM beside Tables 6 and 7 of the paper; the limits of the constants | `pdct.analysis.accuracy_1d`, `photos` |
| Photographs and sizes | twelve photographs at their own sizes (heat table, every block size, both constant sets); three scenes from QCIF to 1080p; frame rates; zonal compression | `pdct.analysis.photos`, `resolution_ladder`, `compression` |
| FPGA figures | Tables 3 and 4 of the paper as quoted; the projection of the 32-, 64- and 128-point processors in red with ranges, power by part, sensitivity, assumptions, resources by unit | `pdct.projection`, `pdct.inventory` |
| 8-point core | timing of four frames through the four stages and the shared rotation unit; every register; adders; switching activity of every size | `pdct.analysis.stage_timing`, `register_inventory`, `adder_inventory`, `switching` |
| Constants | the rotation unit of both constant sets and of the 16-point processor; Fig. 6 against the gains the flow graph needs | `pdct.rotator`, `pdct.core16` |

## Basis of a number

| Label | Meaning |
|---|---|
| built | computed by `python/pdct/evidence.py` from the bit-accurate and cycle-accurate models and the golden vectors when the page is built |
| checked on the build machine | established outside Python on the machine that built the page: the RTL in the repository's Verilog simulator and in Icarus Verilog, the netlists of FPGA cells, the HLS kernels in C simulation |
| CI | established by a CI job (Icarus Verilog, Verilator, official ap_int headers, Octave) |
| paper | quoted from the paper, not re-measured here |
| projected | estimated from the paper's measurements and this repository's counts, not measured (red, with ranges) |

## Commands

```bash
python3 scripts/make_artifact.py              # recompute everything (about five minutes), write data/evidence.json and index.html
python3 scripts/make_artifact.py --assemble   # keep data/evidence.json, rebuild index.html only
python3 scripts/make_artifact.py --check      # recompute and compare with what is committed (used by CI)
node artifact/tests/selfcheck.js              # the page model, SHA-256 and the build record, without a browser
```

`--check` compares integers, text and flags exactly and floating-point values within 2·10⁻⁴
absolute or 10⁻⁶ relative; the `environment` block is not compared.

## FPGA figures of this repository

`data/fpga_measured.template.json` explains how to fill `data/fpga_measured.json` from the
reports of `scripts/vivado_synth.tcl`. Once the file exists, the FPGA section shows the measured
figures beside the projection.

## Files

| File | Role |
|---|---|
| `src/template.html`, `src/style.css`, `src/app.js` | the page |
| `src/model.js` | the page model: constants, rounding rules, the four stages, the 2-D processor, the 16-point processor, stage 1, the DCT-IV units and the table units of the larger processors |
| `src/sha256.js` | SHA-256 (FIPS 180-4) |
| `data/evidence.json` | the build record: every number of the page, the claims, the tables of the DCT-IV units, digests of the sources and vectors |
| `tests/selfcheck.js` | the page's checks under Node |
