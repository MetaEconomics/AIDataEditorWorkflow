% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function [status, leg, parsed, detail, decimals_out] = verify_compare(port_value, printed_token, decimals, cls, se, se_method, se_n)
% VERIFY_COMPARE  The legs in the order of the README of the companion repository
% MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase) -- half-unit, port-mc-3se (where se is given; se_n
% the sweep count behind the error, verify_mc), relative-0.1pct, printed-truncation, prose-approx (an
% approximate print), bound (where the print states one) -- and the first met -> status ('REPRODUCED'
% / 'DIFFERS'), leg ('-' when none), parsed (the number read, the bound's operator and limit, or '-'),
% detail, and the decimals as text. A range-valued port value (a struct with min and max) or a token
% this reader does not read goes to the python step, whose COMPARE line decides.
  if nargin < 3
    decimals = [];
  end
  if nargin < 4 || isempty(cls)
    cls = 'plain';
  end
  if nargin < 5
    se = [];
  end
  if nargin < 6
    se_method = '';
  end
  if nargin < 7
    se_n = [];
  end
  status = 'DIFFERS'; leg = '-'; parsed = '-'; decimals_out = '-';
  if ~verify.vfy_port_ok(port_value)
    detail = 'the port value is not a number';
    return;
  end
  if verify.vfy_is_range(port_value)
    p = [];
  else
    p = verify.vfy_parse_token(printed_token, cls);
  end
  if isempty(p)   % a range, a bound, or a print this reader does not read: the python oracle decides
    [st, lines] = verify.vfy_python(verify.vfy_py_args('compare', port_value, printed_token, decimals, cls, se, se_method, se_n));
    line = verify.vfy_py_line(st, lines, 'COMPARE', 'verify_compare');
    status = verify.vfy_line_field(line, 'status', 'leg');
    leg = verify.vfy_line_field(line, 'leg', 'parsed');
    parsed = verify.vfy_line_field(line, 'parsed', 'decimals');
    decimals_out = verify.vfy_line_field(line, 'decimals', 'detail');
    detail = verify.vfy_line_field(line, 'detail', '');
    return;
  end
  if isempty(decimals)
    d = p.dec;
  else
    d = decimals;
  end
  decimals_out = sprintf('%d', d);
  parsed = verify.vfy_repr(p.val);
  as_read = verify.vfy_as_read(p, decimals);
  legs = {'half-unit', 'port-mc-3se', 'relative-0.1pct', 'printed-truncation', 'prose-approx', 'bound'};
  details = {};
  for i = 1:numel(legs)
    if strcmp(legs{i}, 'bound')
      % the last leg, after every numeric leg on the number read: the bound the print states (the python step's
      % read_bound), skipped where the print states none -- a token read as a number under sign-glyph ('<1' as -1)
      % can state one
      % the python step is asked only where the print can state one: a token of number characters alone reads no
      % bound (verify.vfy_bound_possible)
      if ~verify.vfy_bound_possible(printed_token)
        continue;
      end
      [bok, bparsed, dt] = verify.verify_bound(port_value, printed_token);
      if isnan(bok)
        continue;
      end
      if bok
        status = 'REPRODUCED'; leg = legs{i}; detail = verify.vfy_one_line(dt);
        return;
      end
      details{end + 1} = dt;
      continue;
    end
    if strcmp(legs{i}, 'port-mc-3se') && isempty(se)
      continue;
    end
    if strcmp(legs{i}, 'prose-approx') && ~strcmp(p.cls, 'prose-approx')
      continue;
    end
    [hit, dt] = verify.vfy_leg(legs{i}, port_value, p.val, d, as_read, se, se_method, se_n);
    if hit
      status = 'REPRODUCED'; leg = legs{i}; detail = verify.vfy_one_line(dt);
      return;
    end
    details{end + 1} = dt;
  end
  detail = verify.vfy_one_line(verify.vfy_join(details, '; '));
end
