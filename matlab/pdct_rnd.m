function q = pdct_rnd(z, s)
%PDCT_RND  Round-half-up arithmetic right shift by s bits: (z >> s) + z(s-1), the
%   shifted-out MSB entering the adder of a micro-rotation as its carry.
if s == 0
    q = z;
    return;
end
q = floor((z + 2^(s - 1)) / 2^s);
end
