% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function n = vfy_se_sweep_count(se_n)
% VFY_SE_SWEEP_COUNT  The sweep count a reproduced_se_n states, as the text the port-mc-3se detail names -> a
% whole number of one or more, or '': a string of ASCII digits ('400', '9007199254740993') is carried as its
% digits (leading zeros dropped: the whole number of the digits, above 2^53 too); a number or a numeric
% string with a fraction or an exponent (400, 400.0, '400.0', '4e2') is the digits of the whole number the
% double holds; a string's first word is the count when it is a run of ASCII digits ('3 seeds' -> '3');
% empty, a description without a leading count ('the 400 bootstrap draws'), a negative or zero count, a
% fraction and digits that are not ASCII are ''. The field's ends are stripped of the module's whitespace table
% (verify.vfy_trim), as the validator's count readers strip them.
  n = '';
  if isempty(se_n) || islogical(se_n)
    return;
  end
  if isnumeric(se_n)
    if isscalar(se_n) && isfinite(se_n) && se_n == floor(se_n) && se_n >= 1
      n = sprintf('%.0f', se_n);
    end
    return;
  end
  if ~ischar(se_n)
    return;
  end
  s = verify.vfy_trim(se_n);
  if isempty(s)
    return;
  end
  if all(s >= '0' & s <= '9')
    n = verify.vfy_big('strip', s);
    if strcmp(n, '0'), n = ''; end
    return;
  end
  if ~isempty(regexp(s, '^[-+]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][-+]?[0-9]+)?$', 'once'))
    v = verify.vfy_nearest(s);
    if isfinite(v) && v == floor(v) && v >= 1
      n = sprintf('%.0f', v);
    end
    return;
  end
  k = find(s == ' ', 1);
  if isempty(k)
    first = s;
  else
    first = s(1:k - 1);
  end
  if ~isempty(first) && all(first >= '0' & first <= '9')
    n = verify.vfy_big('strip', first);
    if strcmp(n, '0'), n = ''; end
  end
end
