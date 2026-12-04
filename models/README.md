# Model files

ONNX graphs and HDF5 files of every processor of this repository, written by `scripts/make_models.py` from the bit-accurate Python models (`python/pdct`) and the build record (`artifact/data/evidence.json`). What the files hold, the interface of the graphs, the layout of the HDF5 files, examples and the checks: [docs/models.md](../docs/models.md).

This index is written by the generator; `python scripts/make_models.py --check` fails when the index, a graph or an HDF5 file differs from what the current sources give.

## ONNX graphs (`onnx/`), opset 18, IR version 8, local functions in domain `pdct`

| file | graph | nodes | local functions | bytes | SHA-256 (first 16) |
|---|---|---:|---|---:|---|
| `pdct8_fine.onnx` | 8-point DCT processor, the fine constants (bit-accurate) | 195 | rne24, rno1, rno14 | 14,874 | `ec87ffe4d268c666` |
| `pdct8_paper.onnx` | 8-point DCT processor, the paper's constants (bit-accurate) | 185 | rne18, rno1, rno4 | 14,130 | `746454012ff3bf4e` |
| `pdct16_fine.onnx` | 16-point DCT processor, the fine constants (bit-accurate) | 495 | rne22, rne24, rno1, rno14, rno15 | 30,882 | `b606c443449c9ecb` |
| `pdct16_paper.onnx` | 16-point DCT processor, the paper's constants (bit-accurate) | 407 | rne16, rne18, rno1, rno4, rno5 | 26,190 | `349f2dc63b3d3a8f` |
| `pdct32_fine.onnx` | 32-point DCT processor, the fine constants (bit-accurate) | 2,275 | rnd1 … rnd15, rne22 … rne24, rno1, rno14, rno15 | 144,276 | `fe2511f4d863711a` |
| `pdct32_paper.onnx` | 32-point DCT processor, the paper's constants (bit-accurate) | 1,435 | rnd1 … rnd7, rne13, rne16, rne18, rno1, rno4, rno5 | 89,408 | `b0e5477cda876bf2` |
| `pdct64_fine.onnx` | 64-point DCT processor, the fine constants (bit-accurate) | 6,032 | rnd1 … rnd15, rne22 … rne24, rno1, rno14, rno15 | 382,371 | `1bf98f1e99dec3ee` |
| `pdct64_paper.onnx` | 64-point DCT processor, the paper's constants (bit-accurate) | 3,640 | rnd1 … rnd7, rne13, rne16, rne18, rno1, rno4, rno5 | 226,636 | `ca8ffc6274bfca21` |
| `pdct128_fine.onnx` | 128-point DCT processor, the fine constants (bit-accurate) | 14,764 | rnd1 … rnd15, rne22 … rne24, rno1, rno14, rno15 | 979,465 | `642056857987427d` |
| `pdct128_paper.onnx` | 128-point DCT processor, the paper's constants (bit-accurate) | 8,740 | rnd1 … rnd7, rne13, rne16, rne18, rno1, rno4, rno5 | 559,024 | `e67a5429d7587c68` |
| `pdct2d8_fine.onnx` | 2-D 8 x 8 DCT processor, the fine constants (bit-accurate) | 359 | rne24, rno1, rno14 | 24,294 | `3b4fe49ec13ad704` |
| `pdct2d8_paper.onnx` | 2-D 8 x 8 DCT processor, the paper's constants (bit-accurate) | 339 | rne18, rno1, rno4 | 22,922 | `c0f739eb1509e19a` |
| `pdct2d16_fine.onnx` | 2-D 16 x 16 DCT processor, the fine constants (bit-accurate) | 943 | rne22, rne24, rno1, rno14, rno15 | 54,224 | `7929ca8a22b1cd3b` |
| `pdct2d16_paper.onnx` | 2-D 16 x 16 DCT processor, the paper's constants (bit-accurate) | 767 | rne16, rne18, rno1, rno4, rno5 | 44,998 | `0966cd95d3310578` |
| `pdct2d32_fine.onnx` | 2-D 32 x 32 DCT processor, the fine constants (bit-accurate) | 4,471 | rnd1 … rnd15, rne22 … rne24, rno1, rno14, rno15 | 304,035 | `79543e28213bd462` |
| `pdct2d32_paper.onnx` | 2-D 32 x 32 DCT processor, the paper's constants (bit-accurate) | 2,791 | rnd1 … rnd7, rne13, rne16, rne18, rno1, rno4, rno5 | 186,623 | `4c075ef390637f03` |
| `pdct2d64_fine.onnx` | 2-D 64 x 64 DCT processor, the fine constants (bit-accurate) | 11,921 | rnd1 … rnd15, rne22 … rne24, rno1, rno14, rno15 | 830,560 | `a522d8ba4a14c6c2` |
| `pdct2d64_paper.onnx` | 2-D 64 x 64 DCT processor, the paper's constants (bit-accurate) | 7,137 | rnd1 … rnd7, rne13, rne16, rne18, rno1, rno4, rno5 | 484,609 | `348f7a330d943b67` |
| `pdct2d128_fine.onnx` | 2-D 128 x 128 DCT processor, the fine constants (bit-accurate) | 29,257 | rnd1 … rnd15, rne22 … rne24, rno1, rno14, rno15 | 2,155,251 | `eb396d24895b939d` |
| `pdct2d128_paper.onnx` | 2-D 128 x 128 DCT processor, the paper's constants (bit-accurate) | 17,209 | rnd1 … rnd7, rne13, rne16, rne18, rno1, rno4, rno5 | 1,230,280 | `83a68b44a5d216fe` |
| `dct8_reference.onnx` | DCT-II reference, M = 8 | 1 | - | 1,125 | `58a9e13cdc697323` |
| `dct16_reference.onnx` | DCT-II reference, M = 16 | 1 | - | 2,664 | `c909adeeeb495ca4` |
| `dct32_reference.onnx` | DCT-II reference, M = 32 | 1 | - | 8,808 | `9b02ff7fbecf374b` |
| `dct64_reference.onnx` | DCT-II reference, M = 64 | 1 | - | 33,387 | `3b8c4fda4eef713a` |
| `dct128_reference.onnx` | DCT-II reference, M = 128 | 1 | - | 131,698 | `665ffbcbf8bf89ed` |
| `dct2d8_reference.onnx` | 2-D DCT-II reference, M = 8 | 2 | - | 1,707 | `b5fd955cad411c6e` |
| `dct2d16_reference.onnx` | 2-D DCT-II reference, M = 16 | 2 | - | 4,782 | `3ac1b89c486dff33` |
| `dct2d32_reference.onnx` | 2-D DCT-II reference, M = 32 | 2 | - | 17,071 | `86f827957e84eb4f` |
| `dct2d64_reference.onnx` | 2-D DCT-II reference, M = 64 | 2 | - | 66,227 | `5db3695a5a123bdb` |
| `dct2d128_reference.onnx` | 2-D DCT-II reference, M = 128 | 2 | - | 262,846 | `c82d164bcd71c195` |

### What the processor graphs contain

Nodes by what they are in the hardware: adders and subtracters (`Add`, `Sub`, `Neg`), wiring shifts (`Mul` by 2^k, named `shl<k>`), Gaussian-integer products (`Mul` by an integer constant of a rotation unit), the calls of each kind of rounding function, and the interface (input words and their alignment to W, output packing and scaling). The adders, shifts and products are those of the bit-accurate model; in hardware each product by a constant is a shift-add network with the same integer result.

| graph | nodes | adders | wiring shifts | Gaussian-integer products | rno1 | rno<s> | rne<s> | rnd<s> | interface |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `pdct8_fine` | 195 | 61 | 40 | 12 | 16 | 2 | 6 | 0 | 58 |
| `pdct8_paper` | 185 | 57 | 34 | 12 | 16 | 2 | 6 | 0 | 58 |
| `pdct16_fine` | 495 | 185 | 128 | 24 | 36 | 10 | 14 | 0 | 98 |
| `pdct16_paper` | 407 | 145 | 80 | 24 | 36 | 10 | 14 | 0 | 98 |
| `pdct32_fine` | 2,275 | 1,029 | 392 | 24 | 108 | 18 | 46 | 480 | 178 |
| `pdct32_paper` | 1,435 | 613 | 224 | 24 | 108 | 18 | 46 | 224 | 178 |
| `pdct64_fine` | 6,032 | 2,834 | 960 | 24 | 284 | 42 | 110 | 1,440 | 338 |
| `pdct64_paper` | 3,640 | 1,642 | 528 | 24 | 284 | 42 | 110 | 672 | 338 |
| `pdct128_fine` | 14,764 | 7,046 | 2,264 | 24 | 700 | 90 | 262 | 3,720 | 658 |
| `pdct128_paper` | 8,740 | 4,038 | 1,232 | 24 | 700 | 90 | 262 | 1,736 | 658 |
| `pdct2d8_fine` | 359 | 122 | 80 | 24 | 32 | 4 | 12 | 0 | 85 |
| `pdct2d8_paper` | 339 | 114 | 68 | 24 | 32 | 4 | 12 | 0 | 85 |
| `pdct2d16_fine` | 943 | 370 | 256 | 48 | 72 | 20 | 28 | 0 | 149 |
| `pdct2d16_paper` | 767 | 290 | 160 | 48 | 72 | 20 | 28 | 0 | 149 |
| `pdct2d32_fine` | 4,471 | 2,058 | 784 | 48 | 216 | 36 | 92 | 960 | 277 |
| `pdct2d32_paper` | 2,791 | 1,226 | 448 | 48 | 216 | 36 | 92 | 448 | 277 |
| `pdct2d64_fine` | 11,921 | 5,668 | 1,920 | 48 | 568 | 84 | 220 | 2,880 | 533 |
| `pdct2d64_paper` | 7,137 | 3,284 | 1,056 | 48 | 568 | 84 | 220 | 1,344 | 533 |
| `pdct2d128_fine` | 29,257 | 14,092 | 4,528 | 48 | 1,400 | 180 | 524 | 7,440 | 1,045 |
| `pdct2d128_paper` | 17,209 | 8,076 | 2,464 | 48 | 1,400 | 180 | 524 | 3,472 | 1,045 |

## HDF5 files (`h5/`)

| file | processor | groups | vector sets | content SHA-256 (first 16) |
|---|---|---|---|---|
| `pdct8_fine.h5` | 8-point DCT processor, the fine constants | transform, architecture, timing, operations, resources, fpga, accuracy, vectors, onnx | d2_fine_w16, p8_fine_w12, p8_fine_w16 | `a17636217454cfa9` |
| `pdct8_paper.h5` | 8-point DCT processor, the paper's constants | transform, architecture, timing, operations, resources, fpga, accuracy, vectors, onnx | d2_paper_w12, p8_paper_w8, p8_paper_w10, p8_paper_w12, p8_paper_w16 | `8a143fc41823ecb7` |
| `pdct16_fine.h5` | 16-point DCT processor, the fine constants | transform, architecture, timing, operations, resources, fpga, accuracy, vectors, onnx | p16_fine_w16 | `a7fd85bf6f668644` |
| `pdct16_paper.h5` | 16-point DCT processor, the paper's constants | transform, architecture, timing, operations, resources, fpga, accuracy, vectors, onnx | p16_paper_w8, p16_paper_w12 | `0017dddb7ee24fc9` |
| `pdct32_fine.h5` | 32-point DCT processor, the fine constants | transform, architecture, timing, operations, resources, fpga, accuracy, vectors, onnx | p32_fine_w16 | `654c0d1343950f2e` |
| `pdct32_paper.h5` | 32-point DCT processor, the paper's constants | transform, architecture, timing, operations, resources, fpga, accuracy, vectors, onnx | p32_paper_w8, p32_paper_w12 | `79014eff41fdedad` |
| `pdct64_fine.h5` | 64-point DCT processor, the fine constants | transform, architecture, timing, operations, resources, fpga, accuracy, vectors, onnx | p64_fine_w16 | `0cd7ca452ad83b90` |
| `pdct64_paper.h5` | 64-point DCT processor, the paper's constants | transform, architecture, timing, operations, resources, fpga, accuracy, vectors, onnx | p64_paper_w8, p64_paper_w12 | `5a66f0be722b4146` |
| `pdct128_fine.h5` | 128-point DCT processor, the fine constants | transform, architecture, timing, operations, resources, fpga, accuracy, vectors, onnx | p128_fine_w16 | `40012d1d32352149` |
| `pdct128_paper.h5` | 128-point DCT processor, the paper's constants | transform, architecture, timing, operations, resources, fpga, accuracy, vectors, onnx | p128_paper_w8, p128_paper_w12 | `ecec7c1a32c95f95` |

The content SHA-256 is the root attribute `content_sha256` of each file: a digest of the names, types, shapes and values of every group, dataset and attribute, independent of chunking, compression and the HDF5 library version (`scripts/modelfiles/hdf5.py`).

## Golden vector sets replayed through the graphs

Before it writes anything the generator runs every set through the graphs in ONNX Runtime and in the repository's NumPy interpreter of the graphs (`scripts/modelfiles/evaluate.py`) and requires every output word to equal the golden file.

| vector set | graph | W | frames | output words |
|---|---|---:|---:|---:|
| `p8_paper_w8` | `pdct8_paper.onnx` | 8 | 96 | 768 |
| `p8_paper_w10` | `pdct8_paper.onnx` | 10 | 96 | 768 |
| `p8_paper_w12` | `pdct8_paper.onnx` | 12 | 96 | 768 |
| `p8_paper_w16` | `pdct8_paper.onnx` | 16 | 96 | 768 |
| `p8_fine_w12` | `pdct8_fine.onnx` | 12 | 96 | 768 |
| `p8_fine_w16` | `pdct8_fine.onnx` | 16 | 96 | 768 |
| `d2_paper_w12` | `pdct2d8_paper.onnx` | 12 | 12 | 768 |
| `d2_fine_w16` | `pdct2d8_fine.onnx` | 16 | 12 | 768 |
| `p16_paper_w8` | `pdct16_paper.onnx` | 8 | 96 | 1,536 |
| `p16_paper_w12` | `pdct16_paper.onnx` | 12 | 96 | 1,536 |
| `p16_fine_w16` | `pdct16_fine.onnx` | 16 | 96 | 1,536 |
| `p32_paper_w8` | `pdct32_paper.onnx` | 8 | 40 | 1,280 |
| `p32_paper_w12` | `pdct32_paper.onnx` | 12 | 40 | 1,280 |
| `p32_fine_w16` | `pdct32_fine.onnx` | 16 | 40 | 1,280 |
| `p64_paper_w8` | `pdct64_paper.onnx` | 8 | 40 | 2,560 |
| `p64_paper_w12` | `pdct64_paper.onnx` | 12 | 40 | 2,560 |
| `p64_fine_w16` | `pdct64_fine.onnx` | 16 | 40 | 2,560 |
| `p128_paper_w8` | `pdct128_paper.onnx` | 8 | 40 | 5,120 |
| `p128_paper_w12` | `pdct128_paper.onnx` | 12 | 40 | 5,120 |
| `p128_fine_w16` | `pdct128_fine.onnx` | 16 | 40 | 5,120 |
| **total** | | | 1,248 | 37,632 |

## Layout of `h5/pdct128_paper.h5`

Groups end in `/`; datasets show their type and shape; `@` lists the attributes of the group above. The other files have the same layout with the parts that exist for their size.

```
@ base_repository, constant_set, contents, doi, generator, license, onnx_files, output_gain, paper
  repository, source_sha256, title, transform_size, word_format
transform/
    @ description, max_abs_error, processor_gain, sqnr_limit_db
    dct                          float64 [128 x 128]
    effective                    float64 [128 x 128]
    error                        float64 [128 x 128]
architecture/
    @ description
    pipeline8/
        @ rows
        stage                        int64 [4]
        starts                       int64 [4]
        output_order                 string [4]
        latency                      int64 [4]
        storage                      string [4]
    registers8/
        paper_w8/
            @ rows
            stage                        int64 [23]
            name                         string [23]
            role                         string [23]
            count                        int64 [23]
            bits                         int64 [23]
            total_bits                   int64 [23]
        paper_w12/
            @ rows
            stage                        int64 [23]
            name                         string [23]
            role                         string [23]
            count                        int64 [23]
            bits                         int64 [23]
            total_bits                   int64 [23]
        paper_w16/
            @ rows
            stage                        int64 [23]
            name                         string [23]
            role                         string [23]
            count                        int64 [23]
            bits                         int64 [23]
            total_bits                   int64 [23]
    adders8/
        @ rows
        stage                        int64 [10]
        unit                         string [10]
        adders                       int64 [10]
        note                         string [10]
    rotation_units8/
        @ E, G, S2, description, ss2_terms, ss2_value
        COR.1/
            @ D_im, D_re, U, a, angle_deg, angle_err_rad, b, gain, gain_err, gain_err_im, gain_needed
              inputs, k, name, outputs, radius, realised_deg, rot_terms, rsd_terms, rsu_terms
            rsu_terms                    int64 [2 x 2]
            rsd_re_terms                 int64 [2 x 2]
            rsd_im_terms                 int64 [2 x 2]
        COR.2/
            @ D_im, D_re, U, a, angle_deg, angle_err_rad, b, gain, gain_err, gain_err_im, gain_needed
              inputs, k, name, outputs, radius, realised_deg, rot_terms, rsd_terms, rsu_terms
            rsu_terms                    int64 [4 x 2]
            rsd_re_terms                 int64 [3 x 2]
            rsd_im_terms                 int64 [3 x 2]
        COR.3/
            @ D_im, D_re, U, a, angle_deg, angle_err_rad, b, gain, gain_err, gain_err_im, gain_needed
              inputs, k, name, outputs, radius, realised_deg, rot_terms, rsd_terms, rsu_terms
            rsu_terms                    int64 [4 x 2]
            rsd_re_terms                 int64 [3 x 2]
            rsd_im_terms                 int64 [3 x 2]
    units16/
        @ description
        unit_A/
            @ E, G, S2
            ss2_terms                    int64 [3 x 2]
            O1/
                @ a, angle, b, gain_needed, realised_angle, realised_gain_im, realised_gain_re
                rsu_terms                    int64 [1 x 2]
                rsd_re_terms                 int64 [3 x 2]
                rsd_im_terms                 int64 [3 x 2]
            O2/
                @ a, angle, b, gain_needed, realised_angle, realised_gain_im, realised_gain_re
                rsu_terms                    int64 [1 x 2]
                rsd_re_terms                 int64 [4 x 2]
                rsd_im_terms                 int64 [4 x 2]
            O3/
                @ a, angle, b, gain_needed, realised_angle, realised_gain_im, realised_gain_re
                rsu_terms                    int64 [1 x 2]
                rsd_re_terms                 int64 [4 x 2]
                rsd_im_terms                 int64 [4 x 2]
            O4/
                @ a, angle, b, gain_needed, realised_angle, realised_gain_im, realised_gain_re
                rsu_terms                    int64 [1 x 2]
                rsd_re_terms                 int64 [3 x 2]
                rsd_im_terms                 int64 [3 x 2]
        unit_B/
            @ E, G, S2
            ss2_terms                    int64 [3 x 2]
            COR.1/
                @ a, angle, b, gain_needed, realised_angle, realised_gain_im, realised_gain_re
                rsu_terms                    int64 [2 x 2]
                rsd_re_terms                 int64 [2 x 2]
                rsd_im_terms                 int64 [2 x 2]
            COR.2/
                @ a, angle, b, gain_needed, realised_angle, realised_gain_im, realised_gain_re
                rsu_terms                    int64 [4 x 2]
                rsd_re_terms                 int64 [3 x 2]
                rsd_im_terms                 int64 [3 x 2]
            COR.3/
                @ a, angle, b, gain_needed, realised_angle, realised_gain_im, realised_gain_re
                rsu_terms                    int64 [4 x 2]
                rsd_re_terms                 int64 [3 x 2]
                rsd_im_terms                 int64 [3 x 2]
    dct4_64/
        @ description, post_l
        A64/
            @ D, E, G, U, description, gain, gain_err, max_angle_err, n, name, rms_angle_err, rom_bits
              rotations, shifts
            kind                         string [32]
            angle                        float64 [32]
            quadrant                     int8 [32]
            sigma                        int8 [32 x 8]
            U_terms                      int64 [2 x 2]
            D_terms                      int64 [3 x 2]
        P64/
            @ D, E, G, U, description, gain, gain_err, max_angle_err, n, name, rms_angle_err, rom_bits
              rotations, shifts
            kind                         string [32]
            angle                        float64 [32]
            quadrant                     int8 [32]
            sigma                        int8 [32 x 8]
            U_terms                      int64 [2 x 2]
            D_terms                      int64 [3 x 2]
        T64.16/
            @ D, E, G, U, description, gain, gain_err, max_angle_err, n, name, rms_angle_err, rom_bits
              rotations, shifts
            kind                         string [16]
            angle                        float64 [16]
            quadrant                     int8 [16]
            sigma                        int8 [16 x 8]
            U_terms                      int64 [2 x 2]
            D_terms                      int64 [3 x 2]
        fft/
            @ description
            span                         int64 [4]
            twiddle                      string [4]
            table_1                      string [8]
            table_2                      string [4]
    dct4_32/
        @ description, post_l
        A32/
            @ D, E, G, U, description, gain, gain_err, max_angle_err, n, name, rms_angle_err, rom_bits
              rotations, shifts
            kind                         string [16]
            angle                        float64 [16]
            quadrant                     int8 [16]
            sigma                        int8 [16 x 8]
            U_terms                      int64 [2 x 2]
            D_terms                      int64 [3 x 2]
        P32/
            @ D, E, G, U, description, gain, gain_err, max_angle_err, n, name, rms_angle_err, rom_bits
              rotations, shifts
            kind                         string [16]
            angle                        float64 [16]
            quadrant                     int8 [16]
            sigma                        int8 [16 x 8]
            U_terms                      int64 [2 x 2]
            D_terms                      int64 [3 x 2]
        fft/
            @ description
            span                         int64 [3]
            twiddle                      string [3]
            table_0                      string [8]
            table_1                      string [4]
    dct4_16/
        @ description, post_l
        A16/
            @ D, E, G, U, description, gain, gain_err, max_angle_err, n, name, rms_angle_err, rom_bits
              rotations, shifts
            kind                         string [8]
            angle                        float64 [8]
            quadrant                     int8 [8]
            sigma                        int8 [8 x 8]
            U_terms                      int64 [2 x 2]
            D_terms                      int64 [3 x 2]
        P16/
            @ D, E, G, U, description, gain, gain_err, max_angle_err, n, name, rms_angle_err, rom_bits
              rotations, shifts
            kind                         string [8]
            angle                        float64 [8]
            quadrant                     int8 [8]
            sigma                        int8 [8 x 8]
            U_terms                      int64 [2 x 2]
            D_terms                      int64 [3 x 2]
        fft/
            @ description
            span                         int64 [2]
            twiddle                      string [2]
            table_0                      string [4]
    stage1_address_maps/
        @ description
        K128                         int64 [2 x 64]
        K64                          int64 [2 x 32]
        K32                          int64 [2 x 16]
timing/
    @ description, latency_clocks, output_memory_frames
    leaves/
        @ rows
        leaf                         string [5]
        latency                      int64 [5]
        start                        int64 [5]
        frame                        int64 [5]
        base                         int64 [5]
        stride                       int64 [5]
    schedule/
        @ description
        leaf_names                   string [5]
        leaf_per_clock               int8 [256]
operations/
    @ description, rows
    scope                        string [278]
    operation                    string [278]
    count                        int64 [278]
resources/
    inventory/
        @ description, rows
        M                            int64 [3]
        mode                         string [3]
        w                            int64 [3]
        lut_logic                    int64 [3]
        lut_mem                      int64 [3]
        lut                          int64 [3]
        ff                           int64 [3]
        carry4                       int64 [3]
        bram18                       float64 [3]
        adders                       int64 [3]
        adder_bits                   int64 [3]
        mem_bits                     int64 [3]
    units_w8/
        @ rows
        unit                         string [49]
        part                         string [49]
        lut                          float64 [49]
        lut_mem                      float64 [49]
        ff                           float64 [49]
        adders                       int64 [49]
fpga/
    @ device, status
    projection/
        @ rows
        M                            int64 [3]
        mode                         string [3]
        w                            int64 [3]
        lut                          float64 [3]
        lut_logic                    float64 [3]
        lut_mem                      float64 [3]
        ff                           float64 [3]
        bram18                       float64 [3]
        dsp                          int64 [3]
        mhz                          float64 [3]
        msps                         float64 [3]
        latency                      int64 [3]
        latency_ns                   float64 [3]
        mw                           float64 [3]
        pdp                          float64 [3]
        nj_per_sample                float64 [3]
        nj_per_transform             float64 [3]
        transforms_per_s             float64 [3]
        lut_pct                      float64 [3]
        ff_pct                       float64 [3]
        lut_16part                   float64 [3]
        ff_16part                    float64 [3]
        lut_new                      float64 [3]
        ff_new                       float64 [3]
        inventory_lut                float64 [3]
        inventory_ff                 float64 [3]
        mhz_low                      float64 [3]
        mw_low                       float64 [3]
        latency_ns_low               float64 [3]
        pdp_low                      float64 [3]
        nj_per_sample_low            float64 [3]
        nj_per_transform_low         float64 [3]
        lut_low                      float64 [3]
        ff_low                       float64 [3]
        mhz_high                     float64 [3]
        mw_high                      float64 [3]
        latency_ns_high              float64 [3]
        pdp_high                     float64 [3]
        nj_per_sample_high           float64 [3]
        nj_per_transform_high        float64 [3]
        lut_high                     float64 [3]
        ff_high                      float64 [3]
    power_parts/
        @ rows
        M                            int64 [1]
        mode                         string [1]
        static                       float64 [1]
        p16part                      float64 [1]
        new                          float64 [1]
        gamma                        float64 [1]
        e_new                        float64 [1]
        total                        float64 [1]
accuracy/
    sqnr_1d/
        @ description, rows
        n                            int64 [10]
        mode                         string [10]
        w                            int64 [10]
        sqnr                         float64 [10]
        rms                          float64 [10]
        max_err                      float64 [10]
    photographs/
        @ description, rows
        image                        string [108]
        shape                        string [108]
        n                            int64 [108]
        mode                         string [108]
        w                            int64 [108]
        psnr                         float64 [108]
        exact                        int8 [108]
        ssim                         float64 [108]
        coef_err_rms                 float64 [108]
    compression/
        @ description, rows
        image                        string [12]
        n                            int64 [12]
        keep                         int64 [12]
        ratio                        string [12]
        psnr_float                   float64 [12]
        ssim_float                   float64 [12]
        psnr_w12                     float64 [12]
        ssim_w12                     float64 [12]
        psnr_w16                     float64 [12]
        ssim_w16                     float64 [12]
    ladder/
        @ rows
        source                       string [45]
        size                         string [45]
        shape                        string [45]
        scale                        float64 [45]
        n                            int64 [45]
        w                            int64 [45]
        mode                         string [45]
        psnr                         float64 [45]
        exact                        int8 [45]
        ssim                         float64 [45]
        coef_err_rms                 float64 [45]
        padded                       string [45]
        blocks                       int64 [45]
        pad_fraction                 float64 [45]
        clocks_per_frame             int64 [45]
        first_coefficient_clock      int64 [45]
    switching/
        @ rows
        input                        string [6]
        mode                         string [6]
        w                            int64 [6]
        n                            int64 [6]
        reg                          float64 [6]
        srl                          float64 [6]
        ram                          float64 [6]
        out                          float64 [6]
        p16                          float64 [6]
        new                          float64 [6]
    range_scan/
        @ rows
        n                            int64 [4]
        mode                         string [4]
        w                            int64 [4]
        inputs                       int64 [4]
        node_groups                  int64 [4]
        words                        int64 [4]
        max_fill                     float64 [4]
        max_node                     string [4]
        fill_by_class                string [4]
        overflow                     int8 [4]
vectors/
    p128_paper_w8/
        @ F, b_in, banks, clocks, description, f_in, first_out_clock, frames, kind, latency, mode
          mode_id, n, outputs, sha256_expect.hex, sha256_in.txt, sha256_out.txt, sha256_stim.hex, top, w
        x                            int16 [40 x 128]
        X                            int32 [40 x 128]
        stim                         uint16 [6343]
        expect                       int32 [5120]
    p128_paper_w12/
        @ F, b_in, banks, clocks, description, f_in, first_out_clock, frames, kind, latency, mode
          mode_id, n, outputs, sha256_expect.hex, sha256_in.txt, sha256_out.txt, sha256_stim.hex, top, w
        x                            int16 [40 x 128]
        X                            int32 [40 x 128]
        stim                         uint16 [6359]
        expect                       int32 [5120]
onnx/
    @ description, file_1d, file_2d, functions, ir_version, nodes_1d, nodes_2d, opset, sha256_1d
      sha256_2d
    model_1d                     uint8 [559024]
    model_2d                     uint8 [1230280]
```
