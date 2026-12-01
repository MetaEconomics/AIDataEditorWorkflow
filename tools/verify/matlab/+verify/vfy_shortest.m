% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function [digits, e10] = vfy_shortest(a)
% VFY_SHORTEST  The shortest decimal that reads back as the positive double a: its significant digits as text
% and the power of ten of the first digit. The reading-back is decided exactly, on digit vectors alone, never by
% str2double or any reader of decimal text: a decimal reads back as a iff it lies in a's rounding interval
% (a - h_lo, a + h_hi) -- h_hi half the unit in the last place of a, h_lo the same, or a quarter of the unit
% where a is a power of two (the interval below is then half as wide) -- the ends included iff a's significand
% is even. The candidates are a's exact significant digits rounded half to even to d digits on the digit vector
% (round_sig below) for d = 1 .. 17, the least d with a candidate inside the interval taken, by bisection (below
% a power of two the next d-digit decimal up is tried as well; every double lies in the interval of its
% 17-digit rounding). Every quantity is scaled by 4 (by 1/4 above 2^1021) so that the half units are doubles down to
% the smallest subnormal, then written as exact digit vectors on one scale (verify.vfy_digits). The one
% primitive under all of it is sprintf('%.*f', p, x), which the module requires to write the exact decimal
% expansion of the double x at the asked precision p (correctly rounded at that precision; the same expansion
% the module's fixed-form printer rests on): the selftest checks it on 2^-1074 at 1074 fractional digits (the
% expansion ends 265625) and on the 20,000 doubles whose shortest forms it pins against Python's repr, so a
% build whose reader of decimal text is off near 1e-300 or 1e300 does not move the pin, the reader being called
% nowhere in it. This is the form Python's repr prints: the shortest, and the nearest among the shortest.
  e2 = floor(log2(a));
  if 2^e2 > a
    e2 = e2 - 1;
  elseif 2^(e2 + 1) <= a
    e2 = e2 + 1;
  end
  normal = a >= 2^-1022;
  if normal, j_ulp = e2 - 52; else, j_ulp = -1074; end
  M = a / 2^j_ulp;                          % the significand, a whole number below 2^53
  even = mod(M, 2) == 0;
  pow2 = normal && M == 2^52;
  up = a < 2^1021;                          % the scale: 4, else 1/4
  if up, j_hi = j_ulp + 1; A = a * 4; else, j_hi = j_ulp - 3; A = a * 0.25; end
  if pow2, j_lo = j_hi - 1; else, j_lo = j_hi; end
  p = max(0, -j_lo);
  dA = verify.vfy_digits('of', A, p); dH = verify.vfy_digits('of', 2^j_hi, p); dL = verify.vfy_digits('of', 2^j_lo, p);
  n = max([numel(dA) numel(dH) numel(dL)]);
  dA = [zeros(1, n - numel(dA)) dA]; dH = [zeros(1, n - numel(dH)) dH]; dL = [zeros(1, n - numel(dL)) dL];
  hi = verify.vfy_digits('add', dA, dH); lo = verify.vfy_digits('sub', dA, dL);
  n = max([numel(hi) numel(lo) numel(dA)]);
  hi = [zeros(1, n - numel(hi)) hi]; lo = [zeros(1, n - numel(lo)) lo]; dA = [zeros(1, n - numel(dA)) dA];
  nint = n - p;                             % the digits above the point in the three vectors
  [sd, se10] = sig_digits(a, max(0, -j_ulp));   % a's exact significant digits
  st = struct('sd', sd, 'se10', se10, 'pow2', pow2, 'up', up, 'even', even, 'p', p, 'n', n, 'nint', nint, 'lo', lo, 'hi', hi, 'dA', dA);
  % a d-digit decimal inside the interval exists for every d from the least such d on (a d-digit decimal is a
  % (d+1)-digit one), so the least d is found by bisection over 1..17
  d_lo = 1; d_hi = 17; found = false;
  while d_lo < d_hi
    d = floor((d_lo + d_hi) / 2);
    [ok, fd, fe] = at(st, d);
    if ok, d_hi = d; found = true; digits = fd; e10 = fe; else, d_lo = d + 1; end
  end
  if ~found
    [found, digits, e10] = at(st, d_lo);
  end
  if ~found
    error('vfy_shortest: no decimal of 17 digits lies in the rounding interval of %.17e', a);
  end
end

function [ok, digits, e10] = at(st, d)
% the d-digit candidate inside the interval (ok true, its digits as text, the power of ten of the first), else
% ok false: a's digits rounded to d and, below a power of two, the next d-digit decimal up where the rounding
% fell below a
  ok = false; digits = ''; e10 = 0;
  [D, e_add] = round_sig(st.sd, d);
  E = st.se10 + e_add;                      % the candidate and the power of ten of its first digit
  q = E - d + 1;                            % the place of the candidate's last digit
  p = st.p; n = st.n; nint = st.nint;
  for step = 0:1
    if step == 1 && ~st.pow2, break; end
    if step == 1
      Dc = verify.vfy_digits('add', D, [zeros(1, numel(D) - 1) 1]);
    else
      Dc = D;
    end
    if st.up, cs = verify.vfy_digits('scale', Dc, 4); qs = q; else, cs = verify.vfy_digits('scale', Dc, 25); qs = q - 2; end
    m = numel(cs);
    % the candidate placed on the common scale, the vectors widened where it reaches beyond them
    fb = max(0, -qs - p); ff = max(0, qs + m - nint);
    L = n + fb + ff;
    cv = zeros(1, L);
    last = L - (p + fb) - qs;
    cv(last - m + 1:last) = cs;
    wlo = [zeros(1, ff) st.lo zeros(1, fb)]; whi = [zeros(1, ff) st.hi zeros(1, fb)]; wA = [zeros(1, ff) st.dA zeros(1, fb)];
    c1 = verify.vfy_digits('cmp', cv, wlo); c2 = verify.vfy_digits('cmp', cv, whi);
    if st.even, in = c1 >= 0 && c2 <= 0; else, in = c1 > 0 && c2 < 0; end
    if in
      ok = true; digits = char(Dc + 48); e10 = E + (numel(Dc) - numel(D));
      return;
    end
    if step == 0 && verify.vfy_digits('cmp', cv, wA) >= 0, break; end
  end
end

function [d, e10] = sig_digits(a, p)
% the significant digits of the positive double a, exact: the digits of sprintf('%.*f', p, a) at p = the fractional
% digits a holds (a is a whole multiple of 2^-p), the leading zeros dropped; e10 = the power of ten of the first
  d = verify.vfy_digits('of', a, p);
  k = find(d ~= 0, 1);
  e10 = (numel(d) - p) - k;
  d = d(k:end);
end

function [d, e_add] = round_sig(d, n)
% the significant digits d (the first nonzero) rounded to n digits on the digit vector, half to even: the digits
% after the n-th read as a fraction of a unit of the n-th (above a half up, a half to the even digit, below down);
% e_add = 1 where the rounding carries into a new first digit (999 -> 100 one place higher)
  e_add = 0;
  if numel(d) <= n
    d = [d zeros(1, n - numel(d))];
    return;
  end
  head = d(1:n); rest = d(n + 1:end);
  up = rest(1) > 5 || (rest(1) == 5 && (any(rest(2:end) ~= 0) || mod(head(n), 2) == 1));
  if up
    head = verify.vfy_digits('add', head, [zeros(1, n - 1) 1]);
    if numel(head) > n
      d = head(1:n); e_add = 1;
      return;
    end
  end
  d = head;
end
