// ============================================================================
// pdct_long.h -- the 32-, 64- and 128-point processors as frame functions
// ----------------------------------------------------------------------------
// Bit-exact with python/pdct/scalable.py (and with the streaming RTL,
// rtl/gen/pdct<M>_<mode>.v, word for word):
//
//   M-point  = stage 1 (s = x(n) + x(M-1-n), d = x(n) - x(M-1-n))
//            + the M/2-point processor on s/2 (down to the paper's 16-point one)
//            + the DCT-IV unit of M/2 points on d: stage A (pi/4 butterflies),
//              table unit A, a Q-point FFT (Q = M/8) with halving butterflies and
//              x1/xj, pi/4 or table twiddles, table unit P, output order
//
// Table units: scale-up, n micro-rotations by 2^s +- j (directions from the
// table), scale-down, one round-half-even (pdct_tables.h, generated).  Every
// product is exact in 64-bit integers.
// ============================================================================
#ifndef PDCT_LONG_H
#define PDCT_LONG_H

#include "pdct_hls.h"
#include "pdct_tables.h"

namespace pdct {

inline int64_t pow2mul(int64_t z, int k) {
#pragma HLS INLINE
    return z * ((int64_t)1 << k);
}

// z * value(t) * 2^scale (exact; every shift of t is at most scale)
inline int64_t terms(int64_t z, const TermList &t, int scale) {
#pragma HLS INLINE
    int64_t acc = 0;
    for (int i = 0; i < 8; i++) {
#pragma HLS UNROLL
        if (i < t.n) {
            const int64_t v = pow2mul(z, scale - t.sh[i]);
            acc += (t.sg[i] > 0) ? v : -v;
        }
    }
    return acc;
}

inline int64_t rnd(int64_t z, int s) {          // round half up: (z >> s) + z[s-1]
#pragma HLS INLINE
    return (s == 0) ? z : ((z + ((int64_t)1 << (s - 1))) >> s);
}

// entry k of a table unit on x + jy
inline void trot(const TrotTab &u, int k, int64_t x, int64_t y, int64_t &ox, int64_t &oy) {
#pragma HLS INLINE
    if (u.kind[k] == 1) { ox = x; oy = y; return; }
    if (u.kind[k] == 2) { ox = -y; oy = x; return; }
    if (u.quad[k] == 1) { const int64_t t = x; x = -y; y = t; }
    else if (u.quad[k] == 2) { x = -x; y = -y; }
    int64_t P = terms(x, u.U, u.G), Q = terms(y, u.U, u.G);
    for (int i = 0; i < 16; i++) {
#pragma HLS UNROLL
        if (i < u.n) {
            const int64_t rq = rnd(Q, i), rp = rnd(P, i);
            if ((u.sigma[k] >> i) & 1u) { P = P - rq; Q = Q + rp; }
            else                        { P = P + rq; Q = Q - rp; }
        }
    }
    ox = rne(terms(P, u.D, u.E), u.G + u.E);
    oy = rne(terms(Q, u.D, u.E), u.G + u.E);
}

// fixed twiddles: 0 x1, 1 xj, 2 e^(j pi/4), 3 e^(j 3pi/4), 4 e^(-j pi/4)
template <int MODE>
inline void p4(int kind, int64_t x, int64_t y, int64_t &ox, int64_t &oy) {
#pragma HLS INLINE
    switch (kind) {
        case 0: ox = x; oy = y; break;
        case 1: ox = -y; oy = x; break;
        case 2: ox = ss2<MODE>(x - y); oy = ss2<MODE>(x + y); break;
        case 3: ox = -ss2<MODE>(x + y); oy = ss2<MODE>(x - y); break;
        default: ox = ss2<MODE>(x + y); oy = ss2<MODE>(y - x); break;
    }
}

// stage A of a DCT-IV unit: c (H = 2Q pairs) -> A0 (first Q) and A1 (next Q)
template <int MODE>
inline void stage_a(int Q, const int64_t cre[], const int64_t cim[], int64_t are[], int64_t aim[]) {
    const int S2 = K<MODE>::S2;
    for (int m = 0; m < Q; m++) {
        const int64_t g_re = vn1(vn1(cre[m])), g_im = vn1(vn1(cim[m]));
        const int64_t e_re = vn1(cre[m + Q]), e_im = vn1(cim[m + Q]);
        const int64_t h_re = rho(K<MODE>::ss2_num(e_re - e_im), S2 + 1);
        const int64_t h_im = rho(K<MODE>::ss2_num(e_re + e_im), S2 + 1);
        are[m] = g_re + h_re;      aim[m] = g_im + h_im;
        are[m + Q] = g_re - h_re;  aim[m + Q] = g_im - h_im;
    }
}

// Q-point radix-2 DIF FFT (inverse kernel), output in bit-reversed order
template <int N, int MODE>
inline void fft_block(int64_t re[], int64_t im[]) {
    const int Q = Plan<N, MODE>::Q;
    for (int s = 0; s < Plan<N, MODE>::NST; s++) {
        const StageTab &st = Plan<N, MODE>::S(s);
        const int sp = st.span, L = 2 * sp;
        int64_t ore[Q], oim[Q];
        for (int b0 = 0; b0 < Q; b0 += L)
            for (int i = 0; i < sp; i++) {
                const int a = b0 + i, b = a + sp;
                ore[a] = vn1(re[a] + re[b]);  oim[a] = vn1(im[a] + im[b]);
                ore[b] = vn1(re[a] - re[b]);  oim[b] = vn1(im[a] - im[b]);
            }
        for (int p = 0; p < Q; p++) {
            const int pos = p % L;
            int64_t ox, oy;
            if (st.type == 0) { ox = ore[p]; oy = oim[p]; }
            else if (st.type == 3) trot(*st.unit, pos, ore[p], oim[p], ox, oy);
            else p4<MODE>(st.kinds[pos], ore[p], oim[p], ox, oy);
            re[p] = ox;
            im[p] = oy;
        }
    }
}

// DCT-IV unit of N >= 16 points: sqrt2/N times the unnormalised DCT-IV of d
template <int N, int MODE>
inline void dct4(const int64_t d[N], int64_t Y[N]) {
    const int Q = N / 4, H = N / 2;
    int64_t cre[H], cim[H], are[H], aim[H];
    for (int m = 0; m < H; m++) { cre[m] = d[2 * m]; cim[m] = -d[N - 1 - 2 * m]; }
    stage_a<MODE>(Q, cre, cim, are, aim);
    for (int p = 0; p < H; p++) {
        int64_t ox, oy;
        trot(Plan<N, MODE>::A(), p, are[p], aim[p], ox, oy);
        are[p] = ox;
        aim[p] = oy;
    }
    fft_block<N, MODE>(are, aim);
    fft_block<N, MODE>(are + Q, aim + Q);
    for (int p = 0; p < H; p++) {
        int64_t ox, oy;
        trot(Plan<N, MODE>::P(), p, are[p], aim[p], ox, oy);
        const int l = Plan<N, MODE>::post_l(p);
        Y[2 * l] = ox;
        Y[N - 1 - 2 * l] = oy;
    }
}

// M-point processor on M internal words
template <int M, int MODE> struct Dct {
    static void run(const int64_t v[M], int64_t X[M]) {
        const int N = M / 2;
        int64_t e[N], d[N], ev[N], od[N];
        for (int n = 0; n < N; n++) {
            e[n] = vn1(v[n] + v[M - 1 - n]);       // s / 2 to the even half
            d[n] = v[n] - v[M - 1 - n];
        }
        Dct<N, MODE>::run(e, ev);
        dct4<N, MODE>(d, od);
        for (int k = 0; k < N; k++) {
            X[2 * k] = ev[k];
            X[2 * k + 1] = od[k];
        }
    }
};
template <int MODE> struct Dct<16, MODE> {
    static void run(const int64_t v[16], int64_t X[16]) { dct16_internal<MODE>(v, X); }
};

// one frame of 8-bit samples -> M coefficients (orthonormal DCT / sqrt(M/4), F = W - 9)
template <int M, int W, int MODE>
void dct_frame(const int x[M], ap_int<W> y[M]) {
    int64_t v[M], X[M];
    for (int i = 0; i < M; i++) v[i] = align(x[i], W - 9);
    Dct<M, MODE>::run(v, X);
    for (int i = 0; i < M; i++) y[i] = X[i];
}

}  // namespace pdct

void pdct32_top(hls::stream<ap_int<8> > &in, hls::stream<ap_int<PDCT_W> > &out, int n_frames);
void pdct64_top(hls::stream<ap_int<8> > &in, hls::stream<ap_int<PDCT_W> > &out, int n_frames);
void pdct128_top(hls::stream<ap_int<8> > &in, hls::stream<ap_int<PDCT_W> > &out, int n_frames);

#endif
