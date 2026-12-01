% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function ok = vfy_dec_gap_le_half(sa, sb, dec)
% VFY_DEC_GAP_LE_HALF  |A - B| <= 5 * 10^-(dec + 1), exactly, on the decimal strings sa and sb (the
% half-unit tie of the README of the companion repository MetaEconomics/AIDataEditorDatabase
% (https://github.com/MetaEconomics/AIDataEditorDatabase), read on the decimal digits so that the binary double decides no tie).
  A = verify.vfy_dec_norm(sa); B = verify.vfy_dec_norm(sb);
  e0 = min([A.e, B.e, -(dec + 1)]);
  da = [A.digits repmat('0', 1, A.e - e0)];
  db = [B.digits repmat('0', 1, B.e - e0)];
  thr = ['5' repmat('0', 1, -(dec + 1) - e0)];
  if A.neg == B.neg
    if verify.vfy_big('cmp', da, db) >= 0
      mag = verify.vfy_big('sub', da, db);
    else
      mag = verify.vfy_big('sub', db, da);
    end
  else
    mag = verify.vfy_big('add', da, db);
  end
  ok = verify.vfy_big('cmp', mag, thr) <= 0;
end
