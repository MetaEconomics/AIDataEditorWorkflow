% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function s = vfy_se_sweep_name(se_n)
% VFY_SE_SWEEP_NAME  The count the port-mc-3se detail names for a reproduced_se_n: the whole number
% verify.vfy_se_sweep_count reads ('3 seeds' -> '3'), else the words 'count not stated'. The README of the
% companion repository MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase) sets no minimum on the
% count and nothing is refused on it.
  s = verify.vfy_se_sweep_count(se_n);
  if isempty(s)
    s = 'count not stated';
  end
end
