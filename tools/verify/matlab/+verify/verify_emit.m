% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function verify_emit(out, line)
% VERIFY_EMIT  Append one line to the log file `out` (a path); with `out` empty the line goes to stdout.
  line = regexprep(char(line), '\n+$', '');
  if isempty(out)
    fprintf('%s\n', line);
  else
    fid = fopen(out, 'a');
    if fid < 0
      error('verify_emit: cannot open %s', out);
    end
    fprintf(fid, '%s\n', line);
    fclose(fid);
  end
end
