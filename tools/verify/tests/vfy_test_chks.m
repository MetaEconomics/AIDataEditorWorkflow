% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function [checks, failures, skipped] = vfy_test_chks(checks, failures, skipped, ran, cond, what)
% VFY_TEST_CHKS  A check of the selftest test_verify_lib.m whose condition needs a subprocess: counted as a
% check (vfy_test_chk) where one ran; else printed as a SKIP by name and counted under skipped, never failed.
  if ran
    [checks, failures] = vfy_test_chk(checks, failures, cond, what);
  else
    fprintf('SKIP %s: no interpreter for a subprocess check\n', what);
    skipped = skipped + 1;
  end
end
