% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function cps = vfy_cps(s)
% VFY_CPS  The Unicode code points of a string as the engine holds its text. The module reads a char's elements
% as the bytes of UTF-8 text under GNU Octave (the GNU Octave manual, section String encoding) and as UTF-16
% code units under MATLAB (the MATLAB documentation page for char). Under GNU Octave a lead byte sets the length
% of its sequence (0xC0-0xDF two bytes, 0xE0-0xEF three, 0xF0-0xF7 four) and the bytes after it are taken as its
% continuation bytes; the module's rule for text that is not UTF-8: a byte that is no lead byte (0x80-0xBF,
% 0xF8-0xFF) and a lead byte with fewer bytes after it than its form needs each stand for their own value as one
% code point (a byte 0xA0 on its own reads as U+00A0), and the bytes after such a byte are read by the same rule; valid
% UTF-8 is read as itself. Under MATLAB a high surrogate followed by a low surrogate reads as the one code point
% above the plane the pair encodes, a surrogate on its own as its own value. The inverse of verify.vfy_glyph.
  s = double(char(s));
  if exist('OCTAVE_VERSION', 'builtin') ~= 5
    cps = zeros(1, 0); i = 1; n = numel(s);
    while i <= n
      u = s(i); k = 1;
      if u >= 55296 && u < 56320 && i + 1 <= n && s(i + 1) >= 56320 && s(i + 1) < 57344
        u = 65536 + (u - 55296) * 1024 + (s(i + 1) - 56320); k = 2;
      end
      cps(end + 1) = u; i = i + k;
    end
    return;
  end
  cps = zeros(1, 0); i = 1; n = numel(s);
  while i <= n
    b = s(i); k = 1; cp = b;
    if b >= 240 && b < 248 && i + 3 <= n
      cp = mod(b, 8) * 262144 + mod(s(i + 1), 64) * 4096 + mod(s(i + 2), 64) * 64 + mod(s(i + 3), 64); k = 4;
    elseif b >= 224 && b < 240 && i + 2 <= n
      cp = mod(b, 16) * 4096 + mod(s(i + 1), 64) * 64 + mod(s(i + 2), 64); k = 3;
    elseif b >= 192 && b < 224 && i + 1 <= n
      cp = mod(b, 32) * 64 + mod(s(i + 1), 64); k = 2;
    end
    cps(end + 1) = cp; i = i + k;
  end
end
