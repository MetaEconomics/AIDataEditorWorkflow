% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function out = vfy_pyrepr(s)
% VFY_PYREPR  A string as Python's repr writes it (the ledger validator's %r of a refused reproduced_se_method
% token): in single quotes, or in double quotes where the text holds a single quote and no double quote; a
% backslash doubled; a tab, a line feed and a carriage return as \t, \n, \r; a single quote inside single quotes
% as \'; every other code point the running Python's repr escapes (the inclusive ranges the python step prints,
% `python3 -m tools.verify escaped`: the code points whose str.isprintable() is false in the Python the step runs
% -- the controls, DEL, the C1 controls, the format, private-use and unassigned code points, the separators other
% than the space -- asked once, on the first call, and kept for the session) as
% \xhh below U+0100, \uhhhh below U+10000 and \Uhhhhhhhh above, lower-case hex; every other character as it is
% (verify.vfy_glyph).
  persistent tab
  if isempty(tab)
    tab = ask_table();
  end
  if isempty(s)
    cps = zeros(1, 0);
  else
    cps = verify.vfy_cps(char(s));
  end
  if any(cps == 39) && ~any(cps == 34)
    q = '"';
  else
    q = '''';
  end
  out = '';
  for i = 1:numel(cps)
    c = cps(i);
    if c == 92
      out = [out '\\'];
    elseif c == 10
      out = [out '\n'];
    elseif c == 13
      out = [out '\r'];
    elseif c == 9
      out = [out '\t'];
    elseif c == 39 && q == ''''
      out = [out '\'''];
    elseif any(tab(:, 1) <= c & c <= tab(:, 2))
      if c < 256
        out = [out sprintf('\\x%02x', c)];
      elseif c < 65536
        out = [out sprintf('\\u%04x', c)];
      else
        out = [out sprintf('\\U%08x', c)];
      end
    else
      out = [out verify.vfy_glyph(c)];
    end
  end
  out = [q out q];
end

function tab = ask_table()
% the ranges of the line `ESCAPED unicodedata=<version> n=<k> ranges=<start>-<end>,...` the python step prints, hex,
% as a two-column matrix (start, end)
  [st, lines] = verify.vfy_python({'escaped'});
  line = verify.vfy_py_line(st, lines, 'ESCAPED', 'vfy_pyrepr');
  k = strfind(line, ' ranges=');
  tab = zeros(0, 2);
  if ~isempty(k)
    v = sscanf(line(k(1) + 8:end), '%x-%x,');
    if ~isempty(v) && mod(numel(v), 2) == 0
      tab = reshape(v, 2, [])';
    end
  end
  if isempty(tab) || any(tab(:, 1) > tab(:, 2))
    error('verify:pyrepr', 'vfy_pyrepr: the python step printed no ranges <start>-<end> in hex: %s', line(1:min(80, numel(line))));
  end
end
