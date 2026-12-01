% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function out = vfy_json_string(s)
% VFY_JSON_STRING  The characters of s with the JSON string escapes (no quotes around): \\ \" \n \t \r \b \f by
% name, the other control characters and DEL as \u00XX, every character of
% verify.vfy_token_table('escaped') as \uXXXX, every other character as it is (verify.vfy_glyph).
  cps = verify.vfy_cps(s);
  esc = verify.vfy_token_table('escaped');
  out = '';
  for i = 1:numel(cps)
    c = cps(i);
    switch c
      case 92
        out = [out '\\'];
      case 34
        out = [out '\"'];
      case 10
        out = [out '\n'];
      case 9
        out = [out '\t'];
      case 13
        out = [out '\r'];
      case 8
        out = [out '\b'];
      case 12
        out = [out '\f'];
      otherwise
        if c < 32 || c == 127 || any(c == esc)
          out = [out sprintf('\\u%04x', c)];
        else
          out = [out verify.vfy_glyph(c)];
        end
    end
  end
end
