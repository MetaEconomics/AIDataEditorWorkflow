% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function [ok, leg, detail] = verify_printed(port_value, printed_token, decimals, cls)
% VERIFY_PRINTED  The numeric legs in the order of the README of the companion repository
% MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase) -- half-unit, relative-0.1pct,
% printed-truncation, prose-approx (an approximate print only) -> ok, the leg met ('' when none), detail.
% A range-valued port value or a token this reader does not read goes to the python step (verify_printed
% there), whose PRINTED line decides.
  if nargin < 3
    decimals = [];
  end
  if nargin < 4 || isempty(cls)
    cls = 'plain';
  end
  ok = false; leg = '';
  if ~verify.vfy_port_ok(port_value)
    detail = 'the port value is not a number';
    return;
  end
  if verify.vfy_is_range(port_value)
    p = [];
  else
    p = verify.vfy_parse_token(printed_token, cls);
  end
  if isempty(p)
    [st, lines] = verify.vfy_python(verify.vfy_py_args('printed', port_value, printed_token, decimals, cls));
    line = verify.vfy_py_line(st, lines, 'PRINTED', 'verify_printed');
    ok = verify.vfy_py_flag(verify.vfy_line_field(line, 'ok', 'leg'));
    ok = islogical(ok) && ok;
    leg = verify.vfy_line_field(line, 'leg', 'detail');
    if strcmp(leg, '-'), leg = ''; end
    detail = verify.vfy_line_field(line, 'detail', '');
    return;
  end
  if isempty(decimals)
    d = p.dec;
  else
    d = decimals;
  end
  as_read = verify.vfy_as_read(p, decimals);
  legs = {'half-unit', 'relative-0.1pct', 'printed-truncation', 'prose-approx'};
  details = {};
  for i = 1:numel(legs)
    if strcmp(legs{i}, 'prose-approx') && ~strcmp(p.cls, 'prose-approx')
      continue;
    end
    [hit, dt] = verify.vfy_leg(legs{i}, port_value, p.val, d, as_read);
    if hit
      ok = true; leg = legs{i}; detail = verify.vfy_one_line(dt);
      return;
    end
    details{end + 1} = dt;
  end
  detail = verify.vfy_one_line(verify.vfy_join(details, '; '));
end
