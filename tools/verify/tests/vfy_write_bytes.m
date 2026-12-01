% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
function vfy_write_bytes(path, bytes)
% VFY_WRITE_BYTES  A helper of the selftest test_verify_lib.m: writes the bytes (a vector of 0..255) to the file,
% replacing it, so a .PIN specimen is written byte for byte under either engine.
  fid = fopen(path, 'w');
  fwrite(fid, bytes, 'uint8');
  fclose(fid);
end
