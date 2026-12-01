% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function parts = vfy_split(s, delim)
% VFY_SPLIT  The fields of a char row split at every occurrence of a one-character delimiter, empty fields kept,
% by a loop: this module calls no engine function whose name a stand-in on the path may shadow (`strsplit`).
  s = char(s);
  idx = find(s == delim);
  parts = cell(1, numel(idx) + 1);
  start = 1;
  for i = 1:numel(idx)
    parts{i} = s(start:idx(i) - 1);
    start = idx(i) + 1;
  end
  parts{end} = s(start:end);
end
