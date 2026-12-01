% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function ok = vfy_same_file(a, b)
% VFY_SAME_FILE  True when the two paths name the same file (their canonical forms equal).
  ca = verify.vfy_canonical(a);
  cb = verify.vfy_canonical(b);
  ok = strcmp(ca, cb);
end
