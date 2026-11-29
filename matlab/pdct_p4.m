function [ox, oy] = pdct_p4(x, y, kind, c)
%PDCT_P4  Fixed twiddles of the W_8 stages: kind 0 x 1, 1 x j, 2 e^(j pi/4),
%   3 e^(j 3pi/4), 4 e^(-j pi/4); sqrt(2)/2 is the constant of the mode.
switch kind
    case 0
        ox = x; oy = y;
    case 1
        ox = -y; oy = x;
    case 2
        ox = pdct_ss2(x - y, c); oy = pdct_ss2(x + y, c);
    case 3
        ox = -pdct_ss2(x + y, c); oy = pdct_ss2(x - y, c);
    otherwise
        ox = pdct_ss2(x + y, c); oy = pdct_ss2(y - x, c);
end
end
