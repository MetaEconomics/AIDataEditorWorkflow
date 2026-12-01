% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function s = vfy_join(parts, sep)
% VFY_JOIN  The elements of a cell array of char joined by a separator, by a loop: this module calls no
% engine function whose name a stand-in on the path may shadow (`join`, `strjoin`).
  s = '';
  for i = 1:numel(parts)
    if i > 1
      s = [s sep];
    end
    s = [s char(parts{i})];
  end
end
