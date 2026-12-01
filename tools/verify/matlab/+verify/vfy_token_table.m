% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function out = vfy_token_table(which)
% VFY_TOKEN_TABLE  The one table of every language's serialiser, as code points. 'whitespace': the Unicode
% whitespace characters outside ASCII (the Basic Multilingual Plane's: NEL, the no-break space, the Ogham
% space mark, the en quad to the hair space, the line and paragraph separators, the narrow no-break space,
% the medium mathematical space, the ideographic space) -- a run of them is one space in a detail, as a run
% of ASCII whitespace is, and a printed token that carries one is quoted with \uXXXX. 'escaped': every
% character a bare token may not carry beyond those, the control characters, the double quote, the
% backslash and DEL -- the format characters of the plane listed here (the soft hyphen, the Arabic letter
% mark, the Mongolian vowel separator, the zero-width and directional marks, the word joiner and its
% neighbours, the byte order mark, the interlinear annotation characters); the plane's other format characters
% (the Arabic number signs U+0600-U+0605, U+06DD, U+070F, U+0890, U+0891, U+08E2) and every character beyond
% the plane, the tag characters among them, are outside the table and stand bare.
  ws = [133 160 5760 8192:8202 8232 8233 8239 8287 12288];
  switch which
    case 'whitespace'
      out = ws;
    case 'escaped'
      out = [ws 173 1564 6158 8203:8207 8234:8238 8288:8292 8294:8303 65279 65529:65531];
    otherwise
      error('vfy_token_table: no such table %s', which);
  end
end
