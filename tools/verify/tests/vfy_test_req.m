% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function [st, out] = vfy_test_req(interp, lib, src)
% VFY_TEST_REQ  The gate verify_require in a fresh engine for the selftest test_verify_lib.m: interp is the
% engine's command (`octave-cli --norc --eval` or `matlab -batch`), VERIFY_LIB is set to lib and the package
% under src is put on the path; the exit status and the trimmed output are returned. With interp empty
% (no interpreter for a subprocess) the status is -1 and the output empty.
  st = -1; out = '';
  if isempty(interp)
    return;
  end
  code = sprintf('addpath(fullfile(''%s'', ''tools'', ''verify'', ''matlab'')); V = verify_lib(); r = V.verify_require(); fprintf(''%%s\\n'', r);', src);
  [st, out] = system(sprintf('VERIFY_LIB=%s %s %s 2>/dev/null', verify.vfy_shquote(lib), interp, verify.vfy_shquote(code)));
  out = strtrim(out);
end
