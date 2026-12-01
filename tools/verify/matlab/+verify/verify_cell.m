% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function status = verify_cell(value_id, port_value, printed_token, decimals, cls, se, se_method, out, se_n)
% VERIFY_CELL  verify_compare, then the VERIFY-CELL line to stdout (and appended to the log `out` when
% given) -> the status; the line carries PASS where the status is REPRODUCED (the port's value meets the
% print) and FAIL where it is DIFFERS, the status itself in status= after the mark. A cell struct from
% verify_read_cells (a field value_id) may stand first in place of the id and the token: its recorded
% printed_parsed and printed_decimals are then the number of record, its reproduced_se,
% reproduced_se_method and se_n the error where none is given; its recorded status is not compared. se_n
% (the ledger's reproduced_se_n, a count or a description) is the trailing argument.
  if nargin < 3, printed_token = []; end
  if nargin < 4, decimals = []; end
  if nargin < 5 || isempty(cls), cls = 'plain'; end
  if nargin < 6, se = []; end
  if nargin < 7, se_method = ''; end
  if nargin < 8, out = ''; end
  if nargin < 9, se_n = []; end
  if isstruct(value_id)
    c = value_id;
    pp = verify.vfy_field(c, 'printed_parsed');
    ccls = verify.vfy_field(c, 'comparison_class');
    if isempty(ccls), ccls = 'plain'; end
    if ~isempty(verify.vfy_parse_token(pp, 'plain'))
      token = pp;
      if strcmp(ccls, 'prose-approx'), kls = 'prose-approx'; else, kls = 'plain'; end
    else
      token = verify.vfy_field(c, 'printed');
      if ~isempty(pp)
        [bok, ~, ~] = verify.verify_bound(0, pp);
        if ~isnan(bok), token = pp; end
      end
      if any(strcmp(ccls, {'bound', 'token-reading', 'two-step-rounding'})), kls = 'plain'; else, kls = ccls; end
    end
    if ~isempty(printed_token)
      token = printed_token; kls = cls;
    end
    if isempty(decimals)
      pd = verify.vfy_num_text(verify.vfy_field(c, 'printed_decimals'));
      if ~isnan(pd), decimals = pd; end
    end
    if isempty(se)
      cse = verify.vfy_num_text(verify.vfy_field(c, 'reproduced_se'));
      if ~isnan(cse)
        se = cse;
        if isempty(se_method), se_method = verify.vfy_field(c, 'reproduced_se_method'); end
        if isempty(se_n), se_n = verify.vfy_field(c, 'se_n'); end
      end
    end
    value_id = verify.vfy_field(c, 'value_id');
    printed_token = token; cls = kls;
  end
  [status, leg, parsed, detail, dec_out] = verify.verify_compare(port_value, printed_token, decimals, cls, se, se_method, se_n);
  if verify.vfy_port_ok(port_value)
    pr = verify.vfy_repr(port_value);
  else
    pr = '-';
  end
  if strcmp(status, 'REPRODUCED')
    mark = 'PASS';
  else
    mark = 'FAIL';
  end
  line = sprintf('VERIFY-CELL %s %s status=%s leg=%s port=%s printed=%s parsed=%s decimals=%s detail=%s', char(value_id), mark, status, leg, pr, verify.vfy_tok(printed_token), parsed, dec_out, verify.vfy_one_line(detail));
  fprintf('%s\n', line);
  if ~isempty(out)
    verify.verify_emit(out, line);
  end
end
