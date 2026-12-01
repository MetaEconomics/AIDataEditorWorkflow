% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function [ok, leg, detail] = verify_mc(port_value, printed_token, se, se_method, se_n)
% VERIFY_MC  The port-mc-3se leg: within three times the port's own resampling error; se_n (the
% ledger's reproduced_se_n, a count or a description; [] when unstated) is the sweep count behind
% the error, named in the detail (the README of the companion repository MetaEconomics/AIDataEditorDatabase
% (https://github.com/MetaEconomics/AIDataEditorDatabase) sets no minimum on it) -> ok, 'port-mc-3se', detail.
% A range-valued port value or a token this reader does not read goes to the python step (verify_mc there).
  leg = 'port-mc-3se'; ok = false;
  if nargin < 5
    se_n = [];
  end
  if ~verify.vfy_port_ok(port_value)
    detail = 'the port value is not a number';
    return;
  end
  if verify.vfy_is_range(port_value)
    p = [];
  else
    p = verify.vfy_parse_token(printed_token, 'plain');
  end
  if isempty(p)
    [st, lines] = verify.vfy_python(verify.vfy_py_args('mc', port_value, printed_token, [], '', se, se_method, se_n));
    line = verify.vfy_py_line(st, lines, 'MC', 'verify_mc');
    ok = verify.vfy_py_flag(verify.vfy_line_field(line, 'ok', 'leg'));
    ok = islogical(ok) && ok;
    detail = verify.vfy_line_field(line, 'detail', '');
    return;
  end
  [ok, detail] = verify.vfy_leg('port-mc-3se', port_value, p.val, p.dec, p.text, se, se_method, se_n);
  detail = verify.vfy_one_line(detail);
end
