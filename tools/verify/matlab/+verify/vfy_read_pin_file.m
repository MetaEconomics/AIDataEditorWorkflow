% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function pin = vfy_read_pin_file(root)
% VFY_READ_PIN_FILE  The first line of <root>/.PIN when the file exists, read as bytes up to the first line
% feed with the ASCII spaces, tabs and carriage returns (bytes 32, 9, 13) stripped at both ends and nothing
% else (not a form feed, a vertical tab, U+00A0, U+3000, a NUL or a byte order mark) -- the one rule of the four
% readers, the same under MATLAB and Octave -- validated: the full 40-hex commit or the word unpinned -> that
% text; '' where the file is absent (a directory of that name is no file) or the line is empty after the strip; an error by name (VERIFY-PIN-INVALID)
% on any other line, the bytes outside printable ASCII named as \xNN in the message.
  pin = '';
  f = fullfile(root, '.PIN');
  if exist(f, 'dir') == 7 || exist(f, 'file') ~= 2
    return;                                  % absent, or a directory of that name: no pin file
  end
  fid = fopen(f, 'r');
  if fid < 0
    return;
  end
  raw = fread(fid, Inf, 'uint8=>double');
  fclose(fid);
  raw = reshape(raw, 1, []);
  k = find(raw == 10, 1);
  if ~isempty(k)
    raw = raw(1:k - 1);
  end
  ws = raw == 32 | raw == 9 | raw == 13;
  nz = find(~ws);
  if isempty(nz)
    return;
  end
  raw = raw(nz(1):nz(end));
  if (numel(raw) == 8 && all(raw == double('unpinned'))) || (numel(raw) == 40 && all((raw >= 48 & raw <= 57) | (raw >= 97 & raw <= 102)))
    pin = char(raw);
    return;
  end
  shown = '';
  for i = 1:numel(raw)
    if raw(i) >= 32 && raw(i) <= 126
      shown = [shown char(raw(i))];
    else
      shown = [shown sprintf('\\x%02x', raw(i))];
    end
  end
  error('VERIFY-PIN-INVALID the first line of %s is ''%s'', neither the full 40-hex commit nor the word unpinned (ASCII spaces, tabs and carriage returns stripped at both ends, nothing else)', f, shown);
end
