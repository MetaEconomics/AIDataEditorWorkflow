% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function t = vfy_tok(s)
% VFY_TOK  A token field of a line: '-' when empty; bare when every character may stand bare -- printable
% ASCII other than the double quote and the backslash (so no space, no control character), or a non-ASCII
% character that is not in verify.vfy_token_table('escaped') (the table alone decides: a format character it
% does not list stands bare) -- else in double quotes in JSON string form (verify.vfy_json_string), the one
% rule of every language's serialiser.
  if isempty(s)
    t = '-';
    return;
  end
  s = char(s);
  cps = verify.vfy_cps(s);
  esc = verify.vfy_token_table('escaped');
  bare = (cps > 32 & cps < 127 & cps ~= 34 & cps ~= 92) | (cps >= 128 & ~ismember(cps, esc));
  if all(bare)
    t = s;
  else
    t = ['"' verify.vfy_json_string(s) '"'];
  end
end
