% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function pin = verify_pin(root)
% VERIFY_PIN  The library's pin for the VERIFY-VERDICT line: the 40-hex output of
% `git -C <root> rev-parse HEAD` where the root is a git checkout, else the first line of the file
% <root>/.PIN when it exists, read under the one rule of every language (verify.vfy_read_pin_file: ASCII
% spaces, tabs and carriage returns stripped at both ends of the line, nothing else; an empty line after that
% is unpinned; the full 40-hex commit or the word unpinned is the pin; any other line is an error by name,
% VERIFY-PIN-INVALID), else the word 'unpinned'. The root is the argument, else VERIFY_LIB when set, else the
% repository root four directories above this package (verify.vfy_root).
  if nargin < 1 || isempty(root)
    root = verify.vfy_root();
  end
  if ispc()
    null = 'NUL';
  else
    null = '/dev/null';
  end
  [st, out] = system(sprintf('git -C %s rev-parse HEAD 2>%s', verify.vfy_shquote(root), null));
  sha = strtrim(out);
  if st == 0 && numel(sha) == 40 && all((sha >= '0' & sha <= '9') | (sha >= 'a' & sha <= 'f'))
    pin = sha;
    return;
  end
  pin = verify.vfy_read_pin_file(root);
  if isempty(pin)
    pin = 'unpinned';
  end
end
