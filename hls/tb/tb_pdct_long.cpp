// ============================================================================
// tb_pdct_long.cpp -- C-simulation test bench of pdct32_top, pdct64_top and
// pdct128_top (frame functions):  tb_pdct_long <vectors dir> <set>
// Every frame of <set>_in.txt through the kernel, compared with <set>_out.txt.
// The size is the macro PDCT_M (32, 64 or 128).
// ============================================================================
#include <cstdio>
#include <string>
#include "pdct_long.h"
#include "tb_common.h"

#ifndef PDCT_M
#define PDCT_M 32
#endif
#define CAT2(a, b, c) a##b##c
#define CAT(a, b, c) CAT2(a, b, c)
#define TOP CAT(pdct, PDCT_M, _top)

int main(int argc, char **argv) {
    const std::string dir = argc > 1 ? argv[1] : "vectors";
    const std::string set = argc > 2 ? argv[2] : "p32_paper_w12";
    const std::vector<std::vector<long long> > xin = tb::read_txt(dir + "/" + set + "_in.txt");
    const std::vector<std::vector<long long> > yref = tb::read_txt(dir + "/" + set + "_out.txt");
    hls::stream<ap_int<8> > in;
    hls::stream<ap_int<PDCT_W> > out;
    for (size_t f = 0; f < xin.size(); f++)
        for (int i = 0; i < PDCT_M; i++) in.write(ap_int<8>((long long)xin[f][i]));
    TOP(in, out, (int)xin.size());
    long errors = 0;
    for (size_t f = 0; f < xin.size(); f++)
        for (int i = 0; i < PDCT_M; i++) {
            const long long y = (long long)out.read();
            if (y != yref[f][i]) {
                if (errors < 10) std::printf("MISMATCH frame %zu X%d: got %lld, expected %lld\n", f, i, y, yref[f][i]);
                errors++;
            }
        }
    if (errors == 0)
        std::printf("PASS: %s M=%d W=%d MODE=%d -- %zu frames bit-exact\n", set.c_str(), PDCT_M, PDCT_W, PDCT_MODE,
                    xin.size());
    else
        std::printf("FAIL: %s -- %ld errors\n", set.c_str(), errors);
    return errors ? 1 : 0;
}
