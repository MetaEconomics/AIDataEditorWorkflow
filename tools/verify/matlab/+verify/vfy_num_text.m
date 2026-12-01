% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function v = vfy_num_text(s)
% VFY_NUM_TEXT  A text as the number it states, through verify.vfy_nearest: NaN, Inf and -Inf by name, a
% decimal string (an optional sign, digits with an optional point, an optional exponent) as the nearest
% double, anything else (empty, a word, a range's JSON object) NaN.
  v = NaN;
  if isempty(s) || ~ischar(s), return; end
  s = verify.vfy_trim(s);                     % the ends stripped of the whitespace table, as the R reader strips them
  if any(strcmp(s, {'NaN', 'Inf', '-Inf', '+Inf'})), v = verify.vfy_nearest(s); return; end
  if isempty(regexp(s, '^[-+]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][-+]?[0-9]+)?$', 'once')), return; end
  v = verify.vfy_nearest(s);
end
