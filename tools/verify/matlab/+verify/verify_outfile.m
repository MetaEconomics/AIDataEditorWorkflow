% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function path = verify_outfile(path)
% VERIFY_OUTFILE  The log file the caller names: its directory created, the file touched, the path returned.
  [d, ~, ~] = fileparts(path);
  if ~isempty(d) && ~exist(d, 'dir')
    mkdir(d);
  end
  fid = fopen(path, 'a');
  if fid < 0
    error('verify_outfile: cannot open %s', path);
  end
  fclose(fid);
end
