function Y = pdct_fixed(X, M, w, mode)
%PDCT_FIXED  Bit-accurate model of the M-point processor, M = 8, 16, 32, 64, 128
%   (python/pdct/scalable.py): every row of X (8-bit samples) -> the orthonormal
%   M-point DCT divided by sqrt(M/4), F = W - 9 fraction bits, as the streaming
%   RTL (rtl/gen/pdct<M>_<mode>.v) produces it.
%     M >= 32: stage 1 s(n) = x(n) + x(M-1-n), d(n) = x(n) - x(M-1-n);
%              even outputs: the M/2-point processor on s/2;
%              odd outputs:  the DCT-IV unit of M/2 points on d (pdct_dct4).
if nargin < 4, mode = 'paper'; end
X = double(X);
if size(X, 2) ~= M
    error('pdct_fixed:size', 'X must have %d columns', M);
end
if M == 8
    Y = pdct8_fixed(X, w, mode);
    return;
end
c = pdct_consts(mode);
Y = rec_dct(pdct_align(X, w - 9), M, c, mode);
end

function X = rec_dct(v, M, c, mode)
if M == 16
    X = pdct16_internal(v, c);
    return;
end
N = M / 2;
s = v(:, 1:N) + v(:, M:-1:N + 1);
d = v(:, 1:N) - v(:, M:-1:N + 1);
X = zeros(size(v));
X(:, 1:2:M) = rec_dct(pdct_rno(s, 1), N, c, mode);
X(:, 2:2:M) = pdct_dct4(d, N, c, pdct_tables(mode, N));
end
