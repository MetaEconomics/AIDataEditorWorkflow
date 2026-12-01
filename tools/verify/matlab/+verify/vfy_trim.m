% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function s = vfy_trim(x)
% VFY_TRIM  A text's ends stripped of the module's whitespace table -- ASCII whitespace (the tab to the
% carriage return, the information separators U+001C to U+001F, the space) and
% verify.vfy_token_table('whitespace'), the set Python's str.strip() strips -- on every field the readers
% compare: a printed token before any class reader looks at its first character (the sign-glyph class reads
% the leading non-digit run as the minus sign: a space of the table before the digits is no sign), the head of
% a reproduced_se_method token (vfy_se_port_own) and the text of a reproduced_se_n (vfy_se_sweep_count); the
% method's :<detail> and the class name are read as written. Decided on code points (verify.vfy_cps), the
% same in both engines.
  cps = verify.vfy_cps(char(x));
  s = '';
  if isempty(cps)
    return;
  end
  ws = (cps >= 9 & cps <= 13) | (cps >= 28 & cps <= 32) | ismember(cps, verify.vfy_token_table('whitespace'));
  keep = find(~ws);
  if isempty(keep)
    return;
  end
  cps = cps(keep(1):keep(end));
  if all(cps < 128)
    s = char(cps);                            % ASCII: the code points are the characters in both engines
    return;
  end
  for i = 1:numel(cps)
    s = [s verify.vfy_glyph(cps(i))];
  end
end
