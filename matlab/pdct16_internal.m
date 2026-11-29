function Y = pdct16_internal(v, c)
%PDCT16_INTERNAL  The 16-point processor on internal words v (one frame per row,
%   F fraction bits): the paper's five-stage graph (python/pdct/core16.py), also
%   the 16-point part of the 32-, 64- and 128-point processors.
s = v(:, 1:8) + v(:, 16:-1:9);
d = v(:, 1:8) - v(:, 16:-1:9);
xe = pdct8_graph(pdct_rno(s, 1), c);
e = pdct_rno(d, 1);                                   % odd part, stage 2
c34p = e(:,4) + e(:,5);  c34m = e(:,5) - e(:,4);
c16p = e(:,2) + e(:,7);  c16m = e(:,7) - e(:,2);
g0 = pdct_rno(e(:,1), 1); g7 = pdct_rno(e(:,8), 1);   % stage 3
g2 = pdct_rno(e(:,3), 1); g5 = pdct_rno(e(:,6), 1);
h34p = pdct_ss2(c34p, c, 1); h34m = pdct_ss2(c34m, c, 1);
h16p = pdct_ss2(c16p, c, 1); h16m = pdct_ss2(c16m, c, 1);
[pr, pi_]  = pdct_rotate(g0 + h34p, h34m - g7, c.rot16(1), c.G16, c.E16);   % stage 4
[qr, qi]   = pdct_rotate(g2 + h16p, h16m - g5, c.rot16(2), c.G16, c.E16);
[pr2, pi2] = pdct_rotate(g0 - h34p, h34m + g7, c.rot16(3), c.G16, c.E16);
[qr2, qi2] = pdct_rotate(g2 - h16p, h16m + g5, c.rot16(4), c.G16, c.E16);
dr = pr - qr;   di = pi_ - qi;                         % stage 5
dr2 = pr2 - qr2; di2 = pi2 - qi2;
Y = zeros(size(v));
Y(:, 1:2:16) = xe;
Y(:, 2)  = pr + qr;                 Y(:, 16) = pi_ + qi;
Y(:, 10) = pdct_ss2(dr - di, c);    Y(:, 8)  = pdct_ss2(dr + di, c);
Y(:, 14) = pr2 + qr2;               Y(:, 4)  = pi2 + qi2;
Y(:, 6)  = pdct_ss2(dr2 + di2, c);  Y(:, 12) = pdct_ss2(di2 - dr2, c);
end
