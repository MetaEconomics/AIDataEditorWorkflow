% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function s = vfy_repr(x)
% VFY_REPR  The one serialisation of a number on every line: the shortest decimal that reads back as the
% double x (verify.vfy_shortest, the form Python's repr prints, decided on exact digits), the digits alone on
% a whole number (45, never 45.0; a zero of either sign is 0), plain digits for 1e-4 <= |x| < 1e16 and
% otherwise d.ddde+XX with the mantissa's trailing zeros dropped and the exponent two digits wide (three above
% 99); NaN, Inf and -Inf written so; a range struct as min..max.
  if verify.vfy_is_range(x)
    s = [verify.vfy_repr(x.min) '..' verify.vfy_repr(x.max)];
    return;
  end
  x = double(x);
  if isnan(x)
    s = 'NaN';
    return;
  end
  if ~isfinite(x)
    if x > 0, s = 'Inf'; else, s = '-Inf'; end
    return;
  end
  if x == 0
    s = '0';
    return;
  end
  [D, e] = verify.vfy_shortest(abs(x));
  D = regexprep(D, '0+$', '');
  if isempty(D), D = '0'; end
  nd = numel(D);
  if e >= -4 && e < 16
    if e >= 0
      if nd > e + 1
        s = [D(1:e + 1) '.' D(e + 2:end)];
      else
        s = [D repmat('0', 1, e + 1 - nd)];
      end
    else
      s = ['0.' repmat('0', 1, -e - 1) D];
    end
  else
    if nd > 1, mant = [D(1) '.' D(2:end)]; else, mant = D; end
    if e < 0, sg = '-'; else, sg = '+'; end
    s = sprintf('%se%s%02d', mant, sg, abs(e));
  end
  if x < 0
    s = ['-' s];
  end
end
