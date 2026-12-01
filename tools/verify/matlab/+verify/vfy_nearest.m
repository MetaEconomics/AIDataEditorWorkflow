% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function v = vfy_nearest(s, hint)
% VFY_NEAREST  The double nearest a decimal string, decided on digit vectors alone -- the correctly rounded
% reading Python's float() gives, never the engine's reader of decimal text (str2double, sscanf): the string's
% digits D and the power of ten e of its last digit (verify.vfy_dec_norm) make the target T = D * 10^e as a
% digit vector; a candidate double is built exactly as base + m * u -- base 2^k and u = 2^(k-52) for a normal
% double with 2^k <= T < 2^(k+1), base 0 and u = 2^-1074 for a subnormal -- and compared with T through its
% exact decimal expansion (sprintf('%.*f', p, x), the one primitive; verify.vfy_digits); k is found by
% bisection over the powers of two, then the largest m with base + m * u <= T by bisection over 0 .. 2^52 (52
% steps), then the nearer of that double and the next one up, decided on T against their midpoint (the double
% plus half a unit, as digits), a tie to the even mantissa. Below half the smallest subnormal the reading is
% 0; at or above the midpoint between the largest double and 2^1024 it is Inf; a string with no nonzero
% digit is 0. NaN, Inf and -Inf by name. The range rule is applied first on the power of ten of the first
% digit, E10 = numel(D) - 1 + e, before any digit vector is built: at E10 >= 309 the target is above the
% overflow midpoint (Inf, with the sign); at E10 <= -325 it is below half the smallest subnormal (0) -- so an
% exponent far beyond the range ('1e2147483648', '1e-99999999999') reads as Python's float() reads it with no
% digit vector of that length. With hint true (the default) the bisection over m opens on a bracket of seven
% candidates around the double the first 17 digits approximate (that approximation is engine arithmetic on the
% digits, a product with a power of ten and the engine's round(), and decides nothing: the bracket's ends are
% checked by the same exact comparisons, and where they do not enclose T the bisection runs over 0 .. 2^52 as
% with hint false); the selftest pins the two paths equal.
  if nargin < 2, hint = true; end
  s = verify.vfy_trim(char(s));               % the ends stripped of the whitespace table, as the R reader strips them
  if any(strcmp(s, {'NaN', 'nan'})), v = NaN; return; end
  if any(strcmp(s, {'Inf', 'inf', '+Inf', '+inf', 'Infinity'})), v = Inf; return; end
  if any(strcmp(s, {'-Inf', '-inf', '-Infinity'})), v = -Inf; return; end
  N = verify.vfy_dec_norm(s);
  if strcmp(N.digits, '0'), v = 0; return; end
  D = N.digits - '0'; e = N.e;
  if N.neg, sg = -1; else, sg = 1; end
  E10 = numel(D) - 1 + e;                              % T lies in [10^E10, 10^(E10 + 1))
  if E10 >= 309, v = sg * Inf; return; end             % above the overflow midpoint, whatever the digits
  if E10 <= -325, v = 0; return; end                   % below half the smallest subnormal
  if e >= 0, Td = [D zeros(1, e)]; pT = 0; else, Td = D; pT = -e; end
  % the four digit vectors every reading compares against: 2^1024 - 2^970 (the overflow midpoint), 2^-1074,
  % 2^-1075 (at 1075 fractional digits) and 2^-1022
  persistent top tiny tiny_half minnorm
  if isempty(top)
    top = scaled('add', verify.vfy_digits('of', 2^1023, 0), 0, verify.vfy_digits('of', 2^1023 - 2^970, 0), 0);
    tiny = verify.vfy_digits('of', 2^-1074, 1074);
    tiny_half = verify.vfy_digits('scale', tiny, 5);
    minnorm = verify.vfy_digits('of', 2^-1022, 1022);
  end
  if scaled('cmp', Td, pT, top, 0) >= 0, v = sg * Inf; return; end
  if scaled('cmp', Td, pT, tiny, 1074) < 0            % below the smallest subnormal: 0 or 2^-1074
    if scaled('cmp', Td, pT, tiny_half, 1075) > 0, v = sg * 2^-1074; else, v = 0; end
    return;
  end
  if scaled('cmp', Td, pT, minnorm, 1022) < 0
    base = 0; u = 2^-1074; p = 1074; k = -1075;
  else
    k_lo = max(-1022, floor(E10 * log2(10)) - 1); k_hi = min(1023, floor((E10 + 1) * log2(10)) + 1);
    while k_lo < k_hi                                  % the largest k with 2^k <= T
      k = floor((k_lo + k_hi + 1) / 2);
      if scaled('cmp', Td, pT, verify.vfy_digits('of', 2^k, max(0, -k)), max(0, -k)) >= 0
        k_lo = k;
      else
        k_hi = k - 1;
      end
    end
    k = k_lo; base = 2^k; u = 2^(k - 52); p = max(0, 52 - k);
  end
  m_lo = 0; m_hi = 2^52;                               % base + m_lo * u <= T < base + m_hi * u
  if hint
    n17 = min(17, numel(D)); x0 = 0;
    for i = 1:n17, x0 = x0 * 10 + D(i); end
    x0 = x0 * 10^(e + numel(D) - n17);
    if isfinite(x0) && x0 > 0
      m0 = round((x0 - base) / u);
      a = max(0, m0 - 3); b = min(2^52, m0 + 4);
      if isfinite(m0) && a < b && scaled('cmp', Td, pT, verify.vfy_digits('of', base + a * u, p), p) >= 0 ...
          && (b == 2^52 || scaled('cmp', Td, pT, verify.vfy_digits('of', base + b * u, p), p) < 0)
        m_lo = a; m_hi = b;
      end
    end
  end
  while m_hi - m_lo > 1
    m = floor((m_lo + m_hi) / 2);
    if scaled('cmp', Td, pT, verify.vfy_digits('of', base + m * u, p), p) >= 0, m_lo = m; else, m_hi = m; end
  end
  lo = base + m_lo * u;
  if k == 1023 && m_hi == 2^52, hi = Inf; else, hi = base + m_hi * u; end
  half = verify.vfy_digits('scale', verify.vfy_digits('of', u, p + 1), 5);   % u / 2 at p + 2 fractional digits
  mid = scaled('add', verify.vfy_digits('of', lo, p), p, half, p + 2);
  c0 = scaled('cmp', Td, pT, mid, p + 2);
  if c0 > 0 || (c0 == 0 && mod(m_lo, 2) == 1), v = sg * hi; else, v = sg * lo; end
end

function out = scaled(op, a, pa, b, pb)
% a*10^-pa against b*10^-pb on digit vectors (a, b whole numbers as digits): 'cmp' -> -1 / 0 / 1, 'add' -> the
% sum at max(pa, pb) fractional digits
  p = max(pa, pb);
  a = [a zeros(1, p - pa)]; b = [b zeros(1, p - pb)];
  n = max(numel(a), numel(b));
  a = [zeros(1, n - numel(a)) a]; b = [zeros(1, n - numel(b)) b];
  out = verify.vfy_digits(op, a, b);
end
