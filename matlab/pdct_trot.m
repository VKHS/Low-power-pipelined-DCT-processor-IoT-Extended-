function [ox, oy] = pdct_trot(x, y, u, k)
%PDCT_TROT  Entry k of a table unit (python/pdct/trot.py) on x + jy:
%   x j^q, scale-up U (G guard bits), n micro-rotations
%   P <- P - s rnd(Q, i), Q <- Q + s rnd(P, i) (s = sigma(k, i+1), shift i),
%   scale-down D and one round-half-to-even.  Kinds 1 and 2 are x 1 and x j.
switch u.kind(k)
    case 1
        ox = x; oy = y; return;
    case 2
        ox = -y; oy = x; return;
end
switch u.quad(k)
    case 1
        t = x; x = -y; y = t;
    case 2
        x = -x; y = -y;
end
P = pdct_terms(x, u.U, u.G);
Q = pdct_terms(y, u.U, u.G);
for i = 1:u.n
    rq = pdct_rnd(Q, i - 1);
    rp = pdct_rnd(P, i - 1);
    if u.sigma(k, i) > 0
        P = P - rq; Q = Q + rp;
    else
        P = P + rq; Q = Q - rp;
    end
end
ox = pdct_rne(pdct_terms(P, u.D, u.E), u.G + u.E);
oy = pdct_rne(pdct_terms(Q, u.D, u.E), u.G + u.E);
end
