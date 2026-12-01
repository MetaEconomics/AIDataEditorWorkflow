% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function ok = vfy_se_port_own(method)
% VFY_SE_PORT_OWN  True when a reproduced_se_method token names the port's own resampling error (the
% families the README of the companion repository MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase) names:
% mc / mc-* / mcse-*, monte-carlo, bootstrap, seed, posterior, with any :<detail>;
% a family token followed by - and a suffix whose first word is printed, regression, cluster, robust,
% delta-on-printed or t-stat is not, nor are those heads themselves). The head's ends are stripped of the module's
% whitespace table (verify.vfy_trim), as the validator's se_method_port_own strips them; the :<detail> is read as written.
  ok = false;
  if isempty(method) || ~ischar(method)
    return;
  end
  head = method;
  k = find(method == ':', 1);
  if ~isempty(k)
    head = method(1:k - 1);
  end
  head = verify.vfy_trim(head);
  excluded = {'printed', 'regression', 'cluster', 'robust', 'delta-on-printed', 't-stat'};
  if any(strcmp(head, excluded))
    return;
  end
  if any(strcmp(head, {'mc', 'monte-carlo', 'bootstrap', 'seed', 'posterior'}))
    ok = true;
    return;
  end
  fams = {'monte-carlo', 'mcse', 'mc', 'bootstrap', 'seed', 'posterior'};
  for i = 1:numel(fams)
    pre = [fams{i} '-'];
    if strncmp(head, pre, numel(pre))
      suffix = head(numel(pre) + 1:end);
      if isempty(suffix)
        return;
      end
      for j = 1:numel(excluded)
        if strcmp(suffix, excluded{j}) || strncmp(suffix, [excluded{j} '-'], numel(excluded{j}) + 1)
          return;
        end
      end
      ok = true;
      return;
    end
  end
end
