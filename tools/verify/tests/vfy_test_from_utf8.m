% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function s = vfy_test_from_utf8(bytes)
% VFY_TEST_FROM_UTF8  A helper of the selftest test_verify_lib.m: the text of a file's UTF-8 bytes (a vector of
% 0..255) as the engine holds its text. The module keeps the bytes themselves as the char under GNU Octave, one
% element per byte (the GNU Octave manual, section String encoding); under MATLAB it decodes them through
% native2unicode(bytes, 'UTF-8') into UTF-16 code units (the MATLAB documentation pages for native2unicode and
% for char), a code point above the plane as its surrogate pair. A file read this way reaches a comparison as
% verify.vfy_glyph builds the same text, whatever encoding the engine's line reader assumes.
  bytes = double(bytes(:)');
  if exist('OCTAVE_VERSION', 'builtin') == 5
    s = char(bytes);
  else
    s = native2unicode(uint8(bytes), 'UTF-8');
  end
end
