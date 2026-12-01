% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function s = vfy_as_read(p, decimals)
% VFY_AS_READ  The print as the validator names it in a detail: the token's text; with the decimals given,
% the number of record at the token's own decimals, marked (printed_parsed, read as recorded).
  if isempty(decimals)
    s = p.text;
  else
    s = [verify.vfy_fixed(p.dec, p.val) ' (printed_parsed, read as recorded)'];
  end
end
