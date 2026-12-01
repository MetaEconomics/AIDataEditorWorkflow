% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function [ok, parsed, detail] = verify_bound(port_value, printed_text)
% VERIFY_BOUND  The bound leg by the python step (the validator's read_bound and bound_holds) -> ok
% (true / false / NaN where the reader reads no bound), parsed (the operator glued to its limit), detail.
  if ~(isnumeric(port_value) && isscalar(port_value) && isreal(port_value))
    ok = false; parsed = '-'; detail = 'bound: the port value is not a number';
    return;
  end
  [st, lines] = verify.vfy_python({'bound', verify.vfy_repr(port_value), char(printed_text)});
  line = verify.vfy_py_line(st, lines, 'BOUND', 'verify_bound');
  ok = verify.vfy_py_flag(verify.vfy_line_field(line, 'ok', 'parsed'));
  parsed = verify.vfy_line_field(line, 'parsed', 'detail');
  detail = verify.vfy_line_field(line, 'detail', '');
end
