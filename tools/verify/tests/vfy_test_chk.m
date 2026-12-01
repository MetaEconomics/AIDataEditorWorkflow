% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function [checks, failures] = vfy_test_chk(checks, failures, cond, what)
% VFY_TEST_CHK  One check of the selftest test_verify_lib.m: the count is raised; a condition that is not a
% true logical scalar adds the check's name to the failures; one line is printed per check, `VERIFY-SELFCHECK
% PASS|FAIL <what>`, so the count-bearing messages (20,000 doubles, 3,000 decimal strings, 1,000 exact
% midpoints, 3,000 generated cases) are printed on a pass as on a failure.
  checks = checks + 1;
  ok = islogical(cond) && isscalar(cond) && cond;
  if ~ok
    failures{end + 1} = what;
  end
  if ok
    fprintf('VERIFY-SELFCHECK PASS %s\n', what);
  else
    fprintf('VERIFY-SELFCHECK FAIL %s\n', what);
  end
end
