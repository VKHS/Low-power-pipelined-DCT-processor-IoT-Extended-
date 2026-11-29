function Y = pdct16_fixed(X, w, mode)
%PDCT16_FIXED  Bit-accurate model of the 16-point processor (python/pdct/core16.py):
%   orthonormal 16-point DCT divided by 2, F = W - 9 fraction bits.
%     stage 1    s(n) = x(n) + x(15-n), d(n) = x(n) - x(15-n)
%     stages 2-5 even part: the 8-point graph on s/2
%     stages 2-5 odd part: pi/4 butterflies, A+-, B'+-, rotation unit A
%                (pi/32, 5pi/32, -13pi/32, -pi/32), last butterflies
if nargin < 3, mode = 'paper'; end
X = double(X);
if size(X, 2) ~= 16
    error('pdct16_fixed:size', 'X must have 16 columns');
end
c = pdct_consts(mode);
Y = pdct16_internal(pdct_align(X, w - 9), c);
end
