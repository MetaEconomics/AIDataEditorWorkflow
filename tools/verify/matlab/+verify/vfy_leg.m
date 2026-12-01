% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function [ok, detail] = vfy_leg(leg, r, val, d, as_read, se, se_method, se_n)
% VFY_LEG  One numeric leg on a read token, the arithmetic of the ledger validator: half-unit (the
% value printed at d decimals equals the print, or the exact decimal gap of the shortest read-back
% digits is at most half a unit), printed-truncation (the digits truncated toward zero at d decimals
% equal the print), relative-0.1pct, prose-approx (within one unit of the last digit), port-mc-3se
% (within three times the port's own error: positive, below the print's magnitude, under a port-own
% token; the sweep count se_n -- the ledger's reproduced_se_n, an integer, a description, or empty --
% is named in the detail as verify.vfy_se_sweep_name reads it, nothing refused on it; the leg is the
% row of the README of the companion repository MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase), the port's
% own error alone; where the method's :<detail> carries exactly one word
% paper-n-<m>, the last word, ASCII digits and nothing after them (verify.vfy_se_paper_count) the detail
% names the count, `, paper-n <m>`, and nothing else). A sign flip against the print meets none; a port
% value that is not finite meets none.
  if nargin < 6
    se = []; se_method = '';
  end
  if nargin < 8
    se_n = [];
  end
  ok = false;
  % a NaN port value is not a number and meets no leg (it has no sign); a port value that is not finite meets no leg
  if isnan(r)
    detail = sprintf('%s: the port value NaN is not a number and meets no numeric leg', leg);
    return;
  end
  if val ~= 0 && r ~= 0 && ((r > 0) ~= (val > 0))
    detail = sprintf('%s: the port value %s is of the opposite sign to the print %s: a sign flip meets no numeric leg', leg, verify.vfy_repr(r), as_read);
    return;
  end
  fin = isfinite(r);
  switch leg
    case 'half-unit'
      ok = fin && (strcmp(verify.vfy_fixed(d, r), verify.vfy_fixed(d, val)) || verify.vfy_dec_gap_le_half(verify.vfy_repr(r), verify.vfy_repr(val), d));
      detail = sprintf('half-unit at %d decimal(s) against %s', d, as_read);
    case 'printed-truncation'
      ok = fin && strcmp(verify.vfy_trunc_str(r, d), verify.vfy_fixed(d, val));
      detail = sprintf('printed-truncation at %d decimal(s) against %s', d, as_read);
    case 'relative-0.1pct'
      if val == 0
        ok = (r == 0);
        detail = 'relative-0.1pct against a printed zero';
      else
        ok = fin && abs(r - val) / abs(val) <= 0.001;
        detail = sprintf('relative-0.1pct: |%s - %s| / |%s|', verify.vfy_repr(r), as_read, as_read);
      end
    case 'prose-approx'
      unit = 10^(-d);
      ok = fin && abs(r - val) <= unit * (1 + 1e-9);
      detail = sprintf('prose-approx: within %s of %s', verify.vfy_frepr(unit), as_read);
    case 'port-mc-3se'
      why = '';
      if ischar(se) && strcmp(se, 'pending')
        why = 'reproduced_se is pending';
      elseif ~(isnumeric(se) && isscalar(se) && ~isnan(se))
        why = 'reproduced_se is not a number';
      elseif se <= 0
        why = 'reproduced_se is zero or negative';
      elseif ~verify.vfy_se_port_own(se_method)
        why = sprintf('reproduced_se_method %s is not the port''s own resampling error', verify.vfy_pyrepr(char(se_method)));
      elseif abs(se) >= abs(val)
        why = 'reproduced_se at or above the magnitude of the printed value';
      end
      if ~isempty(why)
        detail = ['port-mc-3se refused: ' why];
        return;
      end
      m = verify.vfy_se_paper_count(se_method);
      paper = '';
      if ~isempty(m)
        paper = [', paper-n ' m];
      end
      ok = fin && abs(r - val) <= 3 * se;
      detail = sprintf('port-mc-3se: |%s - %s| <= 3 x %s (reproduced_se_n %s%s)', verify.vfy_repr(r), as_read, verify.vfy_repr(se), verify.vfy_se_sweep_name(se_n), paper);
    otherwise
      error('vfy_leg: not a leg: %s', leg);
  end
end
