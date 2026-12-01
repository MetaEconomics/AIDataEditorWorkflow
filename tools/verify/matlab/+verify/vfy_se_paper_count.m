% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function m = vfy_se_paper_count(method)
% VFY_SE_PAPER_COUNT  The article's own replication count a reproduced_se_method token's :<detail> states as
% the word paper-n-<m>, one rule in every language: the detail's words are separated by . or _; exactly one
% of them opens with paper-n-; it is the last word, with nothing after it to the end of the detail; its
% remainder is ASCII digits and nothing else -> the digits as text, or ''. Two such words, digits that are
% not ASCII, a line break after the digits, a point, an underscore or a letter after them read as no count
% ('mc-se:paper-n-100' -> '100'; 'paper-n-007' -> '7', the leading zeros dropped; 'mc-se:paper-n-many', 'paper-n-1.5', 'paper-n-1_000', 'paper-n-2.5e3',
% 'paper-n-5.paper-n-7' -> '').
  m = '';
  if ~ischar(method) || isempty(method)
    return;
  end
  k = find(method == ':', 1);
  if isempty(k)
    return;
  end
  detail = method(k + 1:end);
  words = verify.vfy_split(strrep(detail, '_', '.'), '.');
  hits = find(cellfun(@(w) numel(w) >= 8 && strcmp(w(1:8), 'paper-n-'), words));
  if numel(hits) ~= 1 || hits ~= numel(words)
    return;
  end
  w = words{hits};
  if numel(detail) < numel(w) || ~strcmp(detail(end - numel(w) + 1:end), w)
    return;
  end
  v = w(9:end);
  if ~isempty(v) && all(v >= '0' & v <= '9')
    k = 1;
    while k < numel(v) && v(k) == '0'    % the whole number the digits spell: leading zeros dropped, '0' kept
      k = k + 1;
    end
    m = v(k:end);
  end
end
