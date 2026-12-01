% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function root = verify_require(root, do_exit)
% VERIFY_REQUIRE  The gate a verify script runs first: VERIFY_LIB (or the argument root) names the Workflow
% checkout that holds this library, this package is the one under it (tools/verify/matlab/+verify), the
% ledger validator is there, and a .PIN there (if any) reads as the full 40-hex commit or the word unpinned
% under the one rule of every language (verify.vfy_read_pin_file: ASCII spaces, tabs and carriage returns
% stripped at both ends, nothing else; empty after that is unpinned). Returns the root; otherwise prints the
% stop by name -- VERIFY-LIBRARY-MISSING or VERIFY-PIN-INVALID -- and exits with status 97 (do_exit false: an
% error carrying the name instead).
  if nargin < 1 || isempty(root)
    root = getenv('VERIFY_LIB');
  end
  if nargin < 2
    do_exit = true;
  end
  why = '';
  if isempty(root)
    why = 'VERIFY-LIBRARY-MISSING VERIFY_LIB is not set: it names the Workflow checkout root that holds tools/verify';
  elseif ~exist(root, 'dir')
    why = sprintf('VERIFY-LIBRARY-MISSING VERIFY_LIB=''%s'' is not a directory', root);
  else
    lib = fullfile(root, 'tools', 'verify', 'matlab', '+verify', 'verify_require.m');
    val = fullfile(root, 'tools', 'ledger', 'ledger_validate.py');
    here = [mfilename('fullpath') '.m'];
    if ~exist(lib, 'file')
      why = sprintf('VERIFY-LIBRARY-MISSING %s is not a file', lib);
    elseif ~exist(val, 'file')
      why = sprintf('VERIFY-LIBRARY-MISSING %s is not a file', val);
    elseif ~verify.vfy_same_file(lib, here)
      why = sprintf('VERIFY-LIBRARY-MISSING the package on the path is %s, not the library under VERIFY_LIB (%s): add the checkout''s tools/verify/matlab to the path', here, lib);
    else
      try
        verify.vfy_read_pin_file(root);
      catch err
        why = err.message;
      end
    end
  end
  if isempty(why)
    return;
  end
  fprintf('%s\n', why);
  if do_exit
    exit(97);
  end
  error(why);
end
