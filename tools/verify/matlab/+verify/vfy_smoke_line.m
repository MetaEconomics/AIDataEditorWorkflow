% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function line = vfy_smoke_line(n, label)
% VFY_SMOKE_LINE  The SMOKE line from its counts (the one grammar every language prints):
% `SMOKE [<label> ]cells=<n> reproduced=<n> differs=<n> na=<n> stops=<n>`.
  if nargin < 2 || isempty(label)
    head = '';
  else
    head = [char(label) ' '];
  end
  line = sprintf('SMOKE %scells=%d reproduced=%d differs=%d na=%d stops=%d', head, n.cells, n.reproduced, n.differs, n.na, n.stops);
end
