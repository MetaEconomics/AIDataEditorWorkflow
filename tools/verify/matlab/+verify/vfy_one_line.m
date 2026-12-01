% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function s = vfy_one_line(x)
% VFY_ONE_LINE  The text on one line: every run of whitespace -- ASCII whitespace (the tab to the carriage
% return, the information separators U+001C to U+001F, the space) and verify.vfy_token_table('whitespace') --
% is one space, the ends trimmed.
  cps = verify.vfy_cps(char(x));
  if isempty(cps)
    s = '';
    return;
  end
  ws = (cps >= 9 & cps <= 13) | (cps >= 28 & cps <= 32) | ismember(cps, verify.vfy_token_table('whitespace'));
  cps(ws) = 32;
  keep = ~ws | [true ~ws(1:end - 1)];      % a run of whitespace keeps its first character
  cps = cps(keep);
  while ~isempty(cps) && cps(1) == 32, cps = cps(2:end); end
  while ~isempty(cps) && cps(end) == 32, cps = cps(1:end - 1); end
  s = '';
  for i = 1:numel(cps)
    s = [s verify.vfy_glyph(cps(i))];
  end
end
