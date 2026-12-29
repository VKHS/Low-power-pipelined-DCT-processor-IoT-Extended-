/* Independent model of the pipelined DCT processor, written for the results page.
   It shares no code with python/pdct: the constants are transcribed from Table 1 of the paper,
   Fig. 6 and Section 2 (mode "paper") and from the README (mode "fine"), and the pipeline is
   described by the per-phase tables of the README.  Integers are exact in doubles below 2^53. */
const Model = (() => {
  'use strict';

  const P2 = (s) => Math.pow(2, s);
  const odd = (q) => ((q % 2) + 2) % 2 === 1;
  /* (z >> 1) | (z & 1): divide by two, OR the dropped bit into the LSB */
  function vn(z) {
    const q = Math.floor(z / 2);
    return z - 2 * q === 1 && !odd(q) ? q + 1 : q;
  }
  function rho(z, s) {                         // round half to odd
    const q = Math.floor(z / P2(s)), r = z - q * P2(s), half = P2(s - 1);
    return r > half ? q + 1 : (r === half ? (odd(q) ? q : q + 1) : q);
  }
  function rne(z, s) {                         // round half to even
    const q = Math.floor(z / P2(s)), r = z - q * P2(s), half = P2(s - 1);
    return r > half || (r === half && odd(q)) ? q + 1 : q;
  }
  const BASE = { vn, rho, rne };
  let R = BASE;                                // rounding rules in use (a replay may swap one)
  function terms(z, list, scale) {
    let acc = 0;
    for (const [sh, sg] of list) acc += sg * z * P2(scale - sh);
    return acc;
  }
  const neg = (list) => list.map(([sh, sg]) => [sh, -sg]);

  /* ---------------------------------------------------------------- constants */
  const CONST = {
    paper: {
      ss2: [[1, 1], [3, 1], [4, 1]],                          // 0.1011 binary
      rot: {
        1: { a: 10, b: -2, rsu: [[1, 1], [3, 1]], re: [[3, 1], [5, 1]], im: [[3, -1], [5, -1]] },
        2: { a: 50, b: 21, rsu: [[1, 1], [2, 1], [4, 1], [5, 1]], re: [[5, -1], [12, 1], [13, 1]], im: [[5, -1], [12, 1], [13, 1]] },
        3: { a: 50, b: 33, rsu: [[2, 1], [3, 1], [4, 1], [5, 1]], re: [[5, 1], [8, 1], [11, 1]], im: [[5, 1], [8, 1], [11, 1]] },
      },
      rot16: {
        1: { a: 10, b: 1, rsu: [[3, 1]], re: [[1, 1], [4, 1], [11, 1]], im: [[1, 1], [4, 1], [11, 1]] },
        2: { a: 50, b: 27, rsu: [[5, 1]], re: [[1, 1], [3, -1], [5, 1], [7, -1]], im: [[1, 1], [3, -1], [5, 1], [7, -1]] },
        3: { a: 3, b: -10, rsu: [[3, 1]], re: [[1, 1], [5, 1], [7, 1], [9, 1]], im: neg([[1, 1], [5, 1], [7, 1], [9, 1]]) },
        4: { a: 10, b: -1, rsu: [[3, 1]], re: [[1, 1], [4, 1], [11, 1]], im: neg([[1, 1], [4, 1], [11, 1]]) },
      },
    },
    fine: {
      ss2: [[0, 1], [2, -1], [4, -1], [6, 1], [8, 1], [14, 1]],
      rot: {
        1: { a: 191, b: -38, rsu: [[7, 1]], re: [[1, 1], [3, 1], [5, 1], [10, 1], [14, 1]], im: neg([[1, 1], [3, 1], [5, 1], [10, 1], [14, 1]]) },
        2: { a: 268, b: 111, rsu: [[8, 1]], re: [[0, -1], [2, -1], [9, 1], [15, -1]], im: [[0, -1], [2, -1], [9, 1], [15, -1]] },
        3: { a: 431, b: 288, rsu: [[9, 1]], re: [[0, 1], [6, -1], [8, 1], [11, -1], [14, -1]], im: [[0, 1], [6, -1], [8, 1], [11, -1], [14, -1]] },
      },
      rot16: {
        1: { a: 325, b: 32, rsu: [[8, 1]], re: [[1, 1], [4, 1], [7, -1], [11, -1], [13, 1]], im: [[1, 1], [4, 1], [7, -1], [11, -1], [13, 1]] },
        2: { a: 58, b: 31, rsu: [[6, 1]], re: [[0, 1], [2, -1], [4, -1], [11, 1], [13, 1]], im: [[0, 1], [2, -1], [4, -1], [11, 1], [13, 1]] },
        3: { a: 64, b: -211, rsu: [[7, 1]], re: [[1, 1], [3, -1], [5, 1], [8, 1], [12, 1], [14, 1]], im: neg([[1, 1], [3, -1], [5, 1], [8, 1], [12, 1], [14, 1]]) },
        4: { a: 325, b: -32, rsu: [[8, 1]], re: [[1, 1], [4, 1], [7, -1], [11, -1], [13, 1]], im: neg([[1, 1], [4, 1], [7, -1], [11, -1], [13, 1]]) },
      },
    },
  };
  const ANGLE = { 1: -Math.PI / 16, 2: Math.PI / 8, 3: 3 * Math.PI / 16 };
  const GAIN = { 1: 1, 2: Math.SQRT2, 3: 1 };
  const maxShift = (rots, keys) => Math.max(...Object.values(rots).flatMap((r) => keys.flatMap((k) => r[k].map((t) => t[0]))));

  /* a unit = {rot, G, E}; S2 for the sqrt(2)/2 constant */
  function unit(rots) { return { rot: rots, G: maxShift(rots, ['rsu']), E: maxShift(rots, ['re', 'im']) }; }
  function constants(mode, over) {
    const c = JSON.parse(JSON.stringify(CONST[mode]));
    if (over) over(c, mode);
    return { ss2: c.ss2, S2: Math.max(...c.ss2.map((t) => t[0])), u8: unit(c.rot), u16: unit(c.rot16) };
  }
  function rotate(p, q, r, u) {
    const P = terms(p, r.rsu, u.G), Q = terms(q, r.rsu, u.G);
    const Re = r.a * P - r.b * Q, Im = r.b * P + r.a * Q;
    return [R.rne(terms(Re, r.re, u.E), u.G + u.E), R.rne(terms(Im, r.im, u.E), u.G + u.E)];
  }
  const ss2 = (v, c, extra = 0) => R.rho(terms(v, c.ss2, c.S2), c.S2 + extra);
  const align = (x, a) => (a >= 0 ? x * P2(a) : R.vn(x));

  /* ---------------------------------------------------------------- 8-point pipeline
     Per-phase tables of the four stages (README, "Pipeline"). */
  const TABLES = {
    offset: [0, 3, 8, 11],
    s1Out: ['R2', 'R1', 'S', 'R1', 'S', 'R1', 'S', 'R1'],
    s1R1: ['hold', 'x', 'D', 'x', 'D', 'x', 'D', 'D'],
    s3Out: ['Q2', 'Q1', 'S', 'S', 'Q1', 'Z', 'Z', 'S'],
    s3Q1: { 2: 'D', 4: 'Z', 7: 'D' },
    s4Start: { 4: [2, 0], 5: [1, 3], 7: [3, 0] },
    s4Out: ['PCre', 'RE1', 'PCre', 'DL8', 'PCim', 'IM5', 'IM5', 'DL6'],
    latency: 19,
  };

  class Pipe8 {
    constructor(w, c, inAlign, tables) {
      this.w = w; this.c = c; this.al = inAlign; this.T = tables || TABLES;
      this.L7 = Array(7).fill(0); this.R1 = 0; this.R2 = 0; this.O1 = 0;
      this.F4 = Array(4).fill(0); this.O2 = 0;
      this.L2 = [0, 0]; this.Q1 = 0; this.Q2 = 0; this.O3 = 0;
      this.DL = Array(9).fill(0); this.PA = [0, 0]; this.kA = 1; this.PB = [0, 0]; this.kB = 1; this.PC = [0, 0];
      this.RE = [0, 0]; this.IM = Array(6).fill(0); this.OUT = 0; this.t = 0;
    }
    ph(s) { return (((this.t - this.T.offset[s - 1]) % 8) + 8) % 8; }
    step(xin, en = true) {
      const port = this.OUT, valid = en && this.t >= this.T.latency;
      if (!en) return [port, false];
      const T = this.T, c = this.c, u = c.u8;
      // stage 1
      const n = this.ph(1), x = align(xin, this.al);
      const A1 = n === 7 ? this.L7[6] : this.R1, S1 = A1 + x, D1 = A1 - x;
      const o1 = { R2: this.R2, R1: this.R1, S: S1 }[T.s1Out[n]];
      const r1 = { hold: this.R1, x, D: D1 }[T.s1R1[n]];
      const r2 = n === 7 ? S1 : this.R2;
      // stage 2
      const m = this.ph(2), ys = R.vn(this.O1), A2 = this.F4[3], thru = m < 4 || m === 7;
      const f4 = thru ? ys : A2 - ys, o2 = thru ? A2 : A2 + ys;
      // stage 3
      const k = this.ph(3), zs = (k === 3 || k === 7) ? ss2(this.O2, c) : R.vn(this.O2);
      const A3 = k === 7 ? this.Q1 : this.L2[1], S3 = A3 + zs, D3 = zs - A3;
      const o3 = { Q2: this.Q2, Q1: this.Q1, S: S3, Z: zs }[T.s3Out[k]];
      const q1 = T.s3Q1[k] === 'D' ? D3 : (T.s3Q1[k] === 'Z' ? zs : this.Q1);
      const q2 = k === 3 ? D3 : this.Q2;
      // stage 4
      const j = this.ph(4), wIn = this.O3;
      let pa = this.PA, ka = this.kA;
      if (T.s4Start[j]) {
        const [kk, tap] = T.s4Start[j], r = u.rot[kk];
        pa = [terms(wIn, r.rsu, u.G), terms(this.DL[tap], r.rsu, u.G)];
        ka = kk;
      }
      const ra = u.rot[this.kA], pb = [ra.a * this.PA[0] - ra.b * this.PA[1], ra.b * this.PA[0] + ra.a * this.PA[1]];
      const rb = u.rot[this.kB], pc = [R.rne(terms(this.PB[0], rb.re, u.E), u.G + u.E), R.rne(terms(this.PB[1], rb.im, u.E), u.G + u.E)];
      const src = { PCre: this.PC[0], PCim: this.PC[1], RE1: this.RE[1], IM5: this.IM[5], DL6: this.DL[6], DL8: this.DL[8] };
      const out = src[T.s4Out[j]];
      // clock edge
      this.L7 = [x, ...this.L7.slice(0, 6)]; this.R1 = r1; this.R2 = r2; this.O1 = o1;
      this.F4 = [f4, ...this.F4.slice(0, 3)]; this.O2 = o2;
      this.L2 = [zs, this.L2[0]]; this.Q1 = q1; this.Q2 = q2; this.O3 = o3;
      this.RE = [this.PC[0], this.RE[0]]; this.IM = [this.PC[1], ...this.IM.slice(0, 5)];
      this.DL = [wIn, ...this.DL.slice(0, 8)];
      this.kB = this.kA; this.PA = pa; this.kA = ka; this.PB = pb; this.PC = pc;
      this.OUT = out; this.t += 1;
      return [port, valid];
    }
  }

  /* ---------------------------------------------------------------- 8 x 8 2-D processor */
  class Pipe2D {
    constructor(w, c, tables) {
      this.row = new Pipe8(w, c, w - 9, tables);
      this.col = new Pipe8(w, c, -1, tables);
      this.mem = Array(64).fill(0); this.i = 0; this.p = 0; this.mr = 0; this.started = false;
    }
    step(x, en = true) {
      const valid = en && this.started && this.col.t >= this.col.T.latency, port = this.col.OUT;
      if (!en) return [port, false];
      const [ry, rv] = this.row.step(x, true);
      if (this.started) this.col.step(this.mr, true);
      if (rv) {
        const addr = this.p === 0 ? this.i : ((this.i & 7) << 3) | (this.i >> 3);
        const start = this.p === 1 && this.i === 0;
        this.mr = this.mem[addr]; this.mem[addr] = ry;
        this.i = (this.i + 1) % 64;
        if (this.i === 0) this.p ^= 1;
        if (start) this.started = true;
      }
      return [port, valid];
    }
  }

  /* ---------------------------------------------------------------- frame-level graphs */
  function graph8(v, c) {
    const p = [v[0] + v[7], v[1] + v[2], v[1] - v[2], v[3] + v[4], v[3] - v[4], v[5] + v[6], v[5] - v[6], v[0] - v[7]];
    const q = p.map((z) => R.vn(z));
    const s = [q[3] + q[0], q[1] + q[5], q[2] + q[6], q[3] - q[0], q[4], q[1] - q[5], q[2] - q[6], q[7]];
    const r = s.map((z) => R.vn(z));
    r[4] = ss2(s[4], c); r[7] = ss2(s[7], c);
    const t = [r[1] + r[0], r[0] - r[1], r[2] + r[4], r[3], r[4] - r[2], r[5] + r[7], r[6], r[7] - r[5]];
    const X = Array(8).fill(0);
    X[0] = t[0]; X[4] = t[1];
    [[1, 5, 2, 1, 7], [2, 3, 6, 2, 6], [3, 7, 4, 3, 5]].forEach(([k, ire, iim, ore, oim]) => {
      [X[ore], X[oim]] = rotate(t[ire], t[iim], c.u8.rot[k], c.u8);
    });
    return X;
  }
  /* the 16-point processor on internal words (no input alignment): the even half of the larger ones */
  function dct16v(v, c) {
    const s = [], d = [];
    for (let n = 0; n < 8; n++) { s.push(v[n] + v[15 - n]); d.push(v[n] - v[15 - n]); }
    const xe = graph8(s.map((z) => R.vn(z)), c);
    const e = d.map((z) => R.vn(z));
    const c34p = e[3] + e[4], c34m = e[4] - e[3], c16p = e[1] + e[6], c16m = e[6] - e[1];
    const [g0, g7, g2, g5] = [e[0], e[7], e[2], e[5]].map((z) => R.vn(z));
    const [h34p, h34m, h16p, h16m] = [c34p, c34m, c16p, c16m].map((z) => ss2(z, c, 1));
    const u = c.u16;
    const [pr, pi] = rotate(g0 + h34p, h34m - g7, u.rot[1], u);
    const [qr, qi] = rotate(g2 + h16p, h16m - g5, u.rot[2], u);
    const [pr2, pi2] = rotate(g0 - h34p, h34m + g7, u.rot[3], u);
    const [qr2, qi2] = rotate(g2 - h16p, h16m + g5, u.rot[4], u);
    const dr = pr - qr, di = pi - qi, dr2 = pr2 - qr2, di2 = pi2 - qi2;
    const y = Array(16).fill(0);
    for (let i = 0; i < 8; i++) y[2 * i] = xe[i];
    y[1] = pr + qr; y[15] = pi + qi; y[9] = ss2(dr - di, c); y[7] = ss2(dr + di, c);
    y[13] = pr2 + qr2; y[3] = pi2 + qi2; y[5] = ss2(dr2 + di2, c); y[11] = ss2(di2 - dr2, c);
    return y;
  }
  const dct16 = (x, w, c) => dct16v(x.map((z) => align(z, w - 9)), c);

  /* ---------------------------------------------------------------- 32- to 128-point processors
     Stage 1 folds x into s = x(n) + x(M-1-n) (halved, to the M/2-point processor) and
     d = x(n) - x(M-1-n) (to the DCT-IV unit of M/2 points).  A DCT-IV unit of N points:
     c_m = d(2m) - j d(N-1-2m); stage A (c/4 and the pi/4 butterfly); table unit A; two N/4-point
     FFTs (butterflies (a +- b)/2, twiddles x 1 / x j, the W8 pair unit, or a table unit);
     table unit P; Y(2l) = Re, Y(N-1-2l) = Im.  A table unit: x j^q, scale-up U, n micro-rotations
     P -+ rnd(Q >> s), Q +- rnd(P >> s), scale-down D, round half to even.  The tables (directions,
     quadrants, scale terms, FFT stages) come from the build record (EV.plans); the arithmetic is
     written here from the README. */
  let PLANS = {};
  let FX = {};                                 // faults of the replay: {plan, fftTrunc, microTrunc}
  function usePlans(list) {
    PLANS = {};
    for (const p of list) PLANS[`${p.mode}${p.N}`] = p;
  }
  const rnd = (z, s) => (s === 0 ? z : Math.floor((z + P2(s - 1)) / P2(s)));
  function trot(x, y, e, u) {
    const kind = e[0], quad = e[2], sig = e[3];
    if (kind === 'pass') return [x, y];
    if (kind === 'j') return [-y, x];
    if (quad === 1) [x, y] = [-y, x];
    else if (quad === 2) [x, y] = [-x, -y];
    let P = terms(x, u.U, u.G), Q = terms(y, u.U, u.G);
    const r = FX.microTrunc ? (z, s) => Math.floor(z / P2(s)) : rnd;
    for (let i = 0; i < u.shifts.length; i++) {
      const s = u.shifts[i];
      if (sig[i] === '+') [P, Q] = [P - r(Q, s), Q + r(P, s)];
      else [P, Q] = [P + r(Q, s), Q - r(P, s)];
    }
    return [R.rne(terms(P, u.D, u.E), u.G + u.E), R.rne(terms(Q, u.D, u.E), u.G + u.E)];
  }
  function pair(x, y, kind, c) {
    if (kind === 'pass') return [x, y];
    if (kind === 'j') return [-y, x];
    if (kind === 'w8c') return [ss2(x + y, c), ss2(y - x, c)];
    const re = ss2(x - y, c), im = ss2(x + y, c);
    return kind === 'w8' ? [re, im] : [-im, re];          // w8: e^(j pi/4); jw8: e^(j 3pi/4)
  }
  function twiddle(z, st, pos, c) {
    if (st.twiddle === 'none') return z;
    if (st.twiddle === 'triv') return st.table[pos] === 'pass' ? z : [-z[1], z[0]];
    if (st.twiddle === 'p4') return pair(z[0], z[1], st.table[pos], c);
    return trot(z[0], z[1], st.unit.entries[pos], st.unit);
  }
  function fft(block, stages, c) {
    const half = FX.fftTrunc ? (z) => Math.floor(z / 2) : (z) => R.vn(z);
    let z = block.slice();
    const Q = z.length;
    for (const st of stages) {
      const sp = st.span, L = 2 * sp, out = Array(Q);
      for (let b0 = 0; b0 < Q; b0 += L) {
        for (let i = 0; i < sp; i++) {
          const a = z[b0 + i], b = z[b0 + i + sp];
          out[b0 + i] = [half(a[0] + b[0]), half(a[1] + b[1])];
          out[b0 + i + sp] = [half(a[0] - b[0]), half(a[1] - b[1])];
        }
      }
      z = out.map((v, p) => twiddle(v, st, p % L, c));
    }
    return z;
  }
  function dct4(d, P, c) {
    const N = P.N, Q = N / 4, cr = [], ci = [];
    for (let m = 0; m < N / 2; m++) { cr.push(d[2 * m]); ci.push(-d[N - 1 - 2 * m]); }
    const a0 = [], a1 = [];
    for (let m = 0; m < Q; m++) {
      const gr = R.vn(R.vn(cr[m])), gi = R.vn(R.vn(ci[m]));
      const er = R.vn(cr[m + Q]), ei = R.vn(ci[m + Q]);
      const hr = ss2(er - ei, c, 1), hi = ss2(er + ei, c, 1);
      a0.push([gr + hr, gi + hi]);
      a1.push([gr - hr, gi - hi]);
    }
    const b = a0.concat(a1).map((z, p) => trot(z[0], z[1], P.unit_a.entries[p], P.unit_a));
    const f = fft(b.slice(0, Q), P.stages, c).concat(fft(b.slice(Q), P.stages, c));
    const y = Array(N);
    f.forEach((z, p) => {
      const [re, im] = trot(z[0], z[1], P.unit_p.entries[p], P.unit_p);
      const l = P.post_l[p];
      y[2 * l] = re;
      y[N - 1 - 2 * l] = im;
    });
    return y;
  }
  function plan(mode, N) {
    const p = PLANS[`${mode}${N}`];
    if (!p) throw new Error(`no DCT-IV tables for ${N} points (${mode})`);
    if (!FX.plan) return p;
    const q = JSON.parse(JSON.stringify(p));
    FX.plan(q);
    return q;
  }
  function dctv(v, M, c, mode) {
    if (M === 16) return dct16v(v, c);
    const N = M / 2, s = [], d = [];
    for (let n = 0; n < N; n++) { s.push(v[n] + v[M - 1 - n]); d.push(v[n] - v[M - 1 - n]); }
    const even = dctv(s.map((z) => R.vn(z)), N, c, mode), odd = dct4(d, plan(mode, N), c);
    const out = Array(M);
    for (let k = 0; k < N; k++) { out[2 * k] = even[k]; out[2 * k + 1] = odd[k]; }
    return out;
  }
  const dctM = (x, M, w, c, mode) => dctv(x.map((z) => align(z, w - 9)), M, c, mode);

  /* realised angle of every table entry against its target, recomputed from the stream position */
  function bitrev(i, bits) { let r = 0; for (let b = 0; b < bits; b++) r |= ((i >> b) & 1) << (bits - 1 - b); return r; }
  function realised(e, u) {
    if (e[0] === 'pass') return 0;
    if (e[0] === 'j') return Math.PI / 2;
    let a = e[2] * Math.PI / 2;
    for (let i = 0; i < u.shifts.length; i++) a += (e[3][i] === '+' ? 1 : -1) * Math.atan(P2(-u.shifts[i]));
    return a;
  }
  function tableCheck(p) {
    const N = p.N, Q = N / 4, qb = Math.round(Math.log2(Q)), rows = [];
    const add = (u, target) => {
      let worst = 0, ok = true;
      u.entries.forEach((e, i) => {
        const t = target(i), err = realised(e, u) - t;
        if (Math.abs(e[1] - t) > 1e-6 * Math.max(1, Math.abs(t))) ok = false;  // recorded target (7 digits)
        if (e[0] !== 'rot' && Math.abs(err) > 1e-12) ok = false;      // x 1 and x j exact
        worst = Math.max(worst, Math.abs(err));
      });
      let K = 1;
      for (const s of u.shifts) K *= Math.sqrt(1 + Math.pow(4, -s));
      const gain = terms(1, u.U, 0) * K * terms(1, u.D, 0);
      const need = u.name[0] === 'A' ? Math.SQRT2 : 1;           // unit A carries the sqrt(2) of the factorization
      rows.push({ unit: u.name, entries: u.entries.length, worst, gainErr: gain / need - 1, ok });
    };
    add(p.unit_a, (i) => (i < Q ? Math.PI * i / N : 5 * Math.PI * (i - Q) / N));
    for (const st of p.stages) {
      if (st.twiddle !== 'trot') continue;
      const L = 2 * st.span;
      add(st.unit, (i) => (i >= st.span ? 2 * Math.PI * (i - st.span) / L : 0));
    }
    add(p.unit_p, (i) => { const l2 = Math.floor(i / Q), q = i % Q; return Math.PI * (4 * (2 * bitrev(q, qb) + l2) + 1) / (4 * N); });
    return rows;
  }

  /* ---------------------------------------------------------------- vector replay */
  const sext = (u, w) => (u >= P2(w - 1) ? u - P2(w) : u);
  const lines = (t) => t.split('\n').map((l) => l.trim()).filter((l) => l.length);
  const nums = (t) => lines(t).map((l) => l.split(/\s+/).map(Number));

  /* Replays one vector set; returns {ok, words, mismatches, first, expectedFirst}.
     opts.over(c, mode) edits a copy of the constants, opts.tables replaces the phase tables,
     opts.round replaces rounding rules (vn, rho, rne), opts.ignoreEnable ties the clock enable high. */
  function replay(man, files, opts = {}) {
    const saved = R, savedFx = FX;
    R = opts.round ? { ...BASE, ...opts.round } : BASE;
    FX = { plan: opts.plan, fftTrunc: opts.fftTrunc, microTrunc: opts.microTrunc };
    try { return replay1(man, files, opts); } finally { R = saved; FX = savedFx; }
  }
  const LONG = { dct16: 16, dct32: 32, dct64: 64, dct128: 128 };
  /* 16- to 128-point sets: every frame of in.txt -> out.txt, and the streamed words: the enabled
     input words of stim.hex grouped into frames -> expect.hex, with the first output after exactly
     latency enabled clocks (the cycle-exact timing is checked by the RTL and the Python models) */
  function replayLong(man, files, c) {
    const M = LONG[man.kind], fn = (f) => (M === 16 ? dct16(f, man.w, c) : dctM(f, M, man.w, c, man.mode));
    let bad = 0, words = 0;
    if (files.in !== undefined && files.out !== undefined) {
      const xin = nums(files.in), yref = nums(files.out);
      xin.forEach((f, i) => { fn(f).forEach((v, k) => { if (v !== yref[i][k]) bad += 1; }); });
    }
    let first = null;
    if (files.stim !== undefined) {
      const stim = lines(files.stim).map((l) => parseInt(l, 16));
      const exp = lines(files.expect).map((l) => sext(parseInt(l, 16), man.w));
      const xs = [];
      let en = 0;
      stim.forEach((word, clk) => {
        if (!((word >> 8) & 1)) return;
        if (en === man.latency && first === null) first = clk;
        en += 1;
        xs.push(sext(word & 0xff, 8));
      });
      for (let f = 0; f * M < exp.length; f++) {
        fn(xs.slice(f * M, (f + 1) * M)).forEach((v, k) => { if (v !== exp[f * M + k]) bad += 1; });
        words += M;
      }
      if (exp.length !== man.frames * M) bad += 1;
    }
    return { ok: bad === 0 && first === man.first_out_clock, words, mismatches: bad, first, expectedFirst: man.first_out_clock };
  }
  function replay1(man, files, opts) {
    const c = constants(man.mode, opts.over);
    if (LONG[man.kind]) return replayLong(man, files, c);
    const pipe = man.kind === 'dct8' ? new Pipe8(man.w, c, man.w - 9, opts.tables) : new Pipe2D(man.w, c, opts.tables);
    const stim = lines(files.stim).map((l) => parseInt(l, 16));
    const exp = lines(files.expect).map((l) => sext(parseInt(l, 16), man.w));
    let n = 0, bad = 0, first = null;
    stim.forEach((word, clk) => {
      const en = (word >> 8) & 1, x = sext(word & 0xff, 8);
      const [y, v] = pipe.step(x, opts.ignoreEnable ? true : en === 1);
      const valid = v && en === 1;
      if (valid) {
        if (first === null) first = clk;
        if (n >= exp.length || y !== exp[n]) bad += 1;
        n += 1;
      }
    });
    const ok = bad === 0 && n === exp.length && first === man.first_out_clock;
    return { ok, words: n, mismatches: bad + Math.abs(n - exp.length), first, expectedFirst: man.first_out_clock };
  }

  /* realised angle and gain of every rotation (for the constants table) */
  function analyse(mode) {
    const c = constants(mode);
    return [1, 2, 3].map((k) => {
      const r = c.u8.rot[k], U = terms(1, r.rsu, 0), D = terms(1, r.re, 0);
      return { k, angle: Math.atan2(r.b, r.a), angleErr: Math.atan2(r.b, r.a) - ANGLE[k],
               gain: Math.abs(U * Math.hypot(r.a, r.b) * D), gainErr: Math.abs(U * Math.hypot(r.a, r.b) * D) / GAIN[k] - 1 };
    });
  }

  /* input words with valid = 0 before the last input word: where a pause can matter */
  function pauses(stimText) {
    const w = lines(stimText).map((l) => parseInt(l, 16));
    let last = -1;
    w.forEach((x, i) => { if ((x >> 8) & 1) last = i; });
    return w.slice(0, last + 1).filter((x) => !((x >> 8) & 1)).length;
  }

  return { CONST, TABLES, ANGLE, GAIN, constants, Pipe8, Pipe2D, graph8, dct16, dct16v, dctM, dct4, usePlans, tableCheck,
           replay, pauses, analyse, vn, rho, rne, terms, LONG };
})();
if (typeof module !== 'undefined') module.exports = Model;
