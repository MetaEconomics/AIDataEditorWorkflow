% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function status = verify_na(value_id, reason, detail, out)
% VERIFY_NA  The VERIFY-NA line -> 'NA'. The reason is one of the tokens of the README of the companion repository
% MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase) -- NOT-A-CALCULATION,
% NO-PRODUCING-CODE, OUT-OF-SCOPE, NEEDS-ORIGINAL-SOFTWARE, or NONRUNNABLE:<label> with a runnability label
% (PACKAGE-DATA-ABSENT, PACKAGE-CODE-ABSENT, COMPUTE-TOO-HIGH, SOFTWARE-UNAVAILABLE:<name> in lower
% case) -- else the call refuses by name.
  if nargin < 3, detail = ''; end
  if nargin < 4, out = ''; end
  ok = false;
  if ischar(reason) && ~isempty(reason)
    if any(strcmp(reason, {'NOT-A-CALCULATION', 'NO-PRODUCING-CODE', 'OUT-OF-SCOPE', 'NEEDS-ORIGINAL-SOFTWARE'}))
      ok = true;
    elseif strncmp(reason, 'NONRUNNABLE:', 12)
      label = reason(13:end);
      if any(strcmp(label, {'PACKAGE-DATA-ABSENT', 'PACKAGE-CODE-ABSENT', 'COMPUTE-TOO-HIGH'}))
        ok = true;
      elseif strncmp(label, 'SOFTWARE-UNAVAILABLE:', 21)
        ok = ~isempty(regexp(label(22:end), '^[a-z0-9][a-z0-9._+-]*$', 'once'));
      end
    end
  end
  if ~ok
    if ischar(reason), rs = reason; else, rs = ''; end
    error('verify_na: reason ''%s'' is not a token of the Database README: one of NOT-A-CALCULATION, NO-PRODUCING-CODE, OUT-OF-SCOPE, NEEDS-ORIGINAL-SOFTWARE, NONRUNNABLE:<label>', rs);
  end
  line = sprintf('VERIFY-NA %s reason=%s detail=%s', char(value_id), reason, verify.vfy_one_line(detail));
  fprintf('%s\n', line);
  if ~isempty(out)
    verify.verify_emit(out, line);
  end
  status = 'NA';
end
