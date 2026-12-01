% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function args = vfy_py_args(cmd, port_value, printed_token, decimals, cls, se, se_method, se_n)
% VFY_PY_ARGS  The arguments of a python-step subcommand (printed, mc, compare) on a value or token this
% reader does not read: the port value in its one serialisation, the token as it stands, then the options
% given.
  args = {cmd, verify.vfy_repr(port_value), char(printed_token)};
  if nargin >= 4 && ~isempty(decimals)
    args(end + 1:end + 2) = {'--decimals', sprintf('%d', decimals)};
  end
  if nargin >= 5 && ~isempty(cls)
    args(end + 1:end + 2) = {'--class', cls};
  end
  if nargin >= 6 && ~isempty(se)
    if isnumeric(se), sv = verify.vfy_repr(se); else, sv = char(se); end
    args(end + 1:end + 4) = {'--se', sv, '--se-method', char(se_method)};
  end
  if nargin >= 8 && ~isempty(se_n)
    if isnumeric(se_n)
      args(end + 1:end + 2) = {'--se-n', verify.vfy_repr(se_n)};
    else
      args(end + 1:end + 2) = {'--se-n', char(se_n)};
    end
  end
end
