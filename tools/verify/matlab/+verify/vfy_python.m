% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function [status, lines] = vfy_python(args)
% VFY_PYTHON  One shell step `python3 -m tools.verify @<argsfile>` with the repository root on PYTHONPATH
% (on Windows: run from the root): args is a cell array of strings, written one per line (UTF-8; a
% backslash, a newline and a carriage return in an argument as \\, \n and \r) to a temporary file the
% python step reads, so no argument passes through the shell. Returns the exit status and the output
% lines (a cell array).
  root = verify.vfy_root();
  py = getenv('VERIFY_PYTHON');
  if isempty(py)
    py = 'python3';
  end
  af = [tempname() '.txt'];
  fid = fopen(af, 'w');
  if fid < 0
    error('vfy_python: cannot write %s', af);
  end
  for i = 1:numel(args)
    a = char(args{i});
    a = strrep(a, '\', '\\');
    a = strrep(a, char(10), '\n');
    a = strrep(a, char(13), '\r');
    fprintf(fid, '%s\n', a);
  end
  fclose(fid);
  if ispc()
    cmd = sprintf('cd /d "%s" && %s -m tools.verify @%s', root, py, af);
  else
    cmd = sprintf('PYTHONPATH=%s %s -m tools.verify @%s', verify.vfy_shquote(root), py, verify.vfy_shquote(af));
  end
  [status, out] = system(cmd);
  delete(af);
  lines = verify.vfy_split(out, sprintf('\n'));
  lines = lines(~cellfun(@isempty, lines));
end
