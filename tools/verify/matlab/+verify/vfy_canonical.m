% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function p = vfy_canonical(path)
% VFY_CANONICAL  A path in its canonical form (symbolic links and . / .. resolved) where the engine resolves
% it, else as given with the separators normalised.
  p = char(path);
  if exist('OCTAVE_VERSION', 'builtin')
    [r, err] = canonicalize_file_name(p);
    if isempty(err) && ~isempty(r)
      p = r;
    end
  else
    f = java.io.File(p);
    p = char(f.getCanonicalPath());
  end
end
