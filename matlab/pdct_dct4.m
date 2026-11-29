function Y = pdct_dct4(d, N, c, t)
%PDCT_DCT4  DCT-IV unit of N = 16, 32, 64 points on the rows of d
%   (python/pdct/dct4.py): sqrt(2)/N times the unnormalised DCT-IV.
%     c_m = d(2m) - j d(N-1-2m); stage A (pi/4 butterflies); table unit A;
%     Q-point FFT of both halves (Q = N/4, halving butterflies, x1/xj, pi/4 or
%     table twiddles); table unit P; Y(2l) = Re, Y(N-1-2l) = Im.
Q = N / 4;
H = N / 2;
cre = d(:, 1:2:N);
cim = -d(:, N:-2:2);
are = zeros(size(cre)); aim = are;
for m = 1:Q                                           % stage A
    g_re = pdct_rno(pdct_rno(cre(:, m), 1), 1);  g_im = pdct_rno(pdct_rno(cim(:, m), 1), 1);
    e_re = pdct_rno(cre(:, m + Q), 1);           e_im = pdct_rno(cim(:, m + Q), 1);
    h_re = pdct_ss2(e_re - e_im, c, 1);          h_im = pdct_ss2(e_re + e_im, c, 1);
    are(:, m) = g_re + h_re;      aim(:, m) = g_im + h_im;
    are(:, m + Q) = g_re - h_re;  aim(:, m + Q) = g_im - h_im;
end
for p = 1:H                                           % table unit A
    [are(:, p), aim(:, p)] = pdct_trot(are(:, p), aim(:, p), t.A, p);
end
[are(:, 1:Q), aim(:, 1:Q)] = fft_block(are(:, 1:Q), aim(:, 1:Q), t, c);
[are(:, Q+1:H), aim(:, Q+1:H)] = fft_block(are(:, Q+1:H), aim(:, Q+1:H), t, c);
Y = zeros(size(d));
for p = 1:H                                           % table unit P, output order
    [ox, oy] = pdct_trot(are(:, p), aim(:, p), t.P, p);
    l = t.post_l(p);
    Y(:, 2 * l + 1) = ox;
    Y(:, N - 2 * l) = oy;
end
end

function [re, im] = fft_block(re, im, t, c)
Q = size(re, 2);
for si = 1:numel(t.stages)
    st = t.stages{si};
    sp = st.span;
    L = 2 * sp;
    ore = re; oim = im;
    for b0 = 0:L:Q - 1
        for i = 0:sp - 1
            a = b0 + i + 1;
            b = a + sp;
            ore(:, a) = pdct_rno(re(:, a) + re(:, b), 1);  oim(:, a) = pdct_rno(im(:, a) + im(:, b), 1);
            ore(:, b) = pdct_rno(re(:, a) - re(:, b), 1);  oim(:, b) = pdct_rno(im(:, a) - im(:, b), 1);
        end
    end
    for p = 1:Q
        pos = mod(p - 1, L) + 1;
        if st.type == 0
            re(:, p) = ore(:, p); im(:, p) = oim(:, p);
        elseif st.type == 3
            [re(:, p), im(:, p)] = pdct_trot(ore(:, p), oim(:, p), st.unit, pos);
        else
            [re(:, p), im(:, p)] = pdct_p4(ore(:, p), oim(:, p), st.kinds(pos), c);
        end
    end
end
end
