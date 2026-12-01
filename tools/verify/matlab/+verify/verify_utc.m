% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function s = verify_utc()
% VERIFY_UTC  The stamp YYYY-MM-DDTHH:MM:SSZ from the clock.
  if exist('OCTAVE_VERSION', 'builtin')
    s = strftime('%Y-%m-%dT%H:%M:%SZ', gmtime(time()));
  else
    s = char(datetime('now', 'TimeZone', 'UTC', 'Format', 'yyyy-MM-dd''T''HH:mm:ss''Z'''));
  end
end
