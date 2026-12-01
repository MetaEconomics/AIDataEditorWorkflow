% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function s = vfy_glyph(cp)
% VFY_GLYPH  The character of the Unicode code point cp as the engine holds its text. The module builds the char
% from the bytes of the code point's UTF-8 form under GNU Octave (the GNU Octave manual, section String
% encoding), four bytes above the plane, and from its UTF-16 code units under MATLAB (the MATLAB documentation
% page for char): char(cp) up to U+FFFF, a surrogate pair above the plane. The module's glyph constants (the
% minus and dash glyphs, the significance marks) come from here, so that a token read from a file or a ledger
% matches them under either engine.
  if exist('OCTAVE_VERSION', 'builtin') == 5
    if cp < 128
      b = cp;
    elseif cp < 2048
      b = [192 + floor(cp / 64), 128 + mod(cp, 64)];
    elseif cp < 65536
      b = [224 + floor(cp / 4096), 128 + mod(floor(cp / 64), 64), 128 + mod(cp, 64)];
    else
      b = [240 + floor(cp / 262144), 128 + mod(floor(cp / 4096), 64), 128 + mod(floor(cp / 64), 64), 128 + mod(cp, 64)];
    end
    s = char(b);
  else
    if cp > 65535
      s = char([55296 + floor((cp - 65536) / 1024), 56320 + mod(cp - 65536, 1024)]);
    else
      s = char(cp);
    end
  end
end
