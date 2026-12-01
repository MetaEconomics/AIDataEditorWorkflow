% SPDX-License-Identifier: MIT
% Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
% The selftest of tools/verify/matlab (+verify, GNU Octave or MATLAB): every row of tests/leg_fixtures.tsv (the
% table the Python module writes from its own calls to the ledger validator) through verify_compare (status, leg,
% parsed, decimals, detail) and through verify_cell (the whole line); then the digits, the legs, the lines, the NA
% reasons, the verdict, the pin and its refusals, verify_require, the clock, the ledger reader.
%
% Run: octave-cli --norc tools/verify/tests/test_verify_lib.m      (from the repository root), or under MATLAB
% matlab -batch "run('tools/verify/tests/test_verify_lib.m')". Prints one line per check, `VERIFY-SELFCHECK PASS|FAIL
% <what>` (the count-bearing messages among them: 20,000 doubles, 3,000 decimal strings, 1,000 exact midpoints,
% 3,000 generated cases), then VERIFY-SELFTEST <engine> rows=<n> pass=<n> fail=<n> checks=<n> failed=<n> skipped=<n>,
% and exits 1 on any failure.
% The verify_require checks run the gate in a fresh engine: octave-cli under Octave, `matlab -batch` under MATLAB
% where `matlab` is on the path; where no interpreter is found those checks are printed as SKIP by name and
% counted under skipped=, never as failures. The engine is told by exist('OCTAVE_VERSION', 'builtin'). The
% script's helpers are the function files beside it (vfy_test_chk, vfy_test_chks, vfy_test_req, vfy_write_bytes, vfy_test_from_utf8, vfy_test_smoke_rows).
isoct = exist('OCTAVE_VERSION', 'builtin') == 5;
if isoct
  engine = 'octave'; interp = 'octave-cli --norc --eval';
else
  engine = 'matlab';
  [mst, ~] = system('command -v matlab >/dev/null 2>&1');
  interp = '';
  if mst == 0
    interp = 'matlab -batch';
  end
end
here = fileparts(mfilename('fullpath'));
if isempty(here) || ~exist(fullfile(here, 'leg_fixtures.tsv'), 'file')
  here = fullfile(pwd(), 'tools', 'verify', 'tests');
end
root = fileparts(fileparts(fileparts(here)));
setenv('VERIFY_LIB', root);
addpath(fullfile(root, 'tools', 'verify', 'matlab'));
addpath(here);
chk = @vfy_test_chk; chks = @vfy_test_chks; vfy_req = @vfy_test_req;
V = verify_lib();

checks = 0; failures = {}; skipped = 0;

% ---- the fixture table
fid = fopen(fullfile(here, 'leg_fixtures.tsv'), 'r');
header = {}; rows = {};
while true
  l = fgetl(fid);
  if ~ischar(l), break; end
  if isempty(l) || l(1) == '#', continue; end
  f = strsplit(l, sprintf('\t'), 'collapsedelimiters', false);
  if isempty(header), header = f; else, rows{end + 1} = f; end
end
fclose(fid);
col = @(f, name) f{find(strcmp(header, name), 1)};
rows_pass = 0; rows_fail = 0;
fxlog = [tempname() '.log'];
for i = 1:numel(rows)
  f = rows{i};
  dec = []; if ~isempty(col(f, 'decimals')), dec = verify.vfy_nearest(col(f, 'decimals')); end
  se = []; if ~isempty(col(f, 'se')), se = verify.vfy_nearest(col(f, 'se')); end
  sen = col(f, 'se_n'); if isempty(sen), sen = []; end
  [status, leg, parsed, detail, dec_out] = V.verify_compare(verify.vfy_nearest(col(f, 'port')), col(f, 'token'), dec, col(f, 'class'), se, col(f, 'se_method'), sen);
  want_dec = regexprep(col(f, 'line'), '^.* decimals=([^ ]+) detail=.*$', '$1');
  ok = strcmp(status, col(f, 'status')) && strcmp(leg, col(f, 'leg')) && strcmp(parsed, col(f, 'parsed')) && strcmp(dec_out, want_dec) && strcmp(verify.vfy_one_line(detail), col(f, 'detail'));
  if exist(fxlog, 'file'), delete(fxlog); end
  st = V.verify_cell('fx', verify.vfy_nearest(col(f, 'port')), col(f, 'token'), dec, col(f, 'class'), se, col(f, 'se_method'), fxlog, sen);
  fid = fopen(fxlog, 'r'); got = fgetl(fid); more = fgetl(fid); fclose(fid);
  ok = ok && strcmp(st, col(f, 'status')) && ischar(got) && ~ischar(more) && strcmp(got, col(f, 'line'));
  if ok
    rows_pass = rows_pass + 1;
  else
    rows_fail = rows_fail + 1;
    fprintf('FIXTURE FAIL row %d (%s): got %s %s %s %s -- %s | line: %s\n', i, col(f, 'note'), status, leg, parsed, dec_out, detail, got);
  end
end
if exist(fxlog, 'file'), delete(fxlog); end
[checks, failures] = chk(checks, failures, rows_fail == 0 && rows_pass == numel(rows) && numel(rows) == 133, 'fixture table');
alone_detail = @(count) sprintf('port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n %s)', count);
paper_detail_of = @(count, m) sprintf('port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n %s, paper-n %s)', count, m);
n_sweep = 0; n_sweep_met = 0; n_sweep_named = 0; n_count = 0; n_ws = 0;
paper_status = {}; paper_leg = {}; paper_detail = {}; paper_note = {};
for i = 1:numel(rows)
  f = rows{i};
  if ~isempty(col(f, 'se_n'))
    n_sweep = n_sweep + 1;
    n_sweep_met = n_sweep_met + (strcmp(col(f, 'status'), 'REPRODUCED') && strcmp(col(f, 'leg'), 'port-mc-3se'));
    n_sweep_named = n_sweep_named + ~isempty(strfind(col(f, 'detail'), '(reproduced_se_n '));
  end
  if strcmp(col(f, 'se_n'), '400.0')
    n_count = n_count + ~isempty(strfind(col(f, 'detail'), '(reproduced_se_n 400)'));
  elseif strcmp(col(f, 'se_n'), '-5') || strcmp(col(f, 'se_n'), [verify.vfy_glyph(1635) ' seeds'])
    n_count = n_count + ~isempty(strfind(col(f, 'detail'), '(reproduced_se_n count not stated)'));
  end
  if strcmp(col(f, 'se_method'), [verify.vfy_glyph(160) 'mc-se'])
    n_ws = n_ws + (strcmp(col(f, 'status'), 'REPRODUCED') && ~isempty(strfind(col(f, 'detail'), '(reproduced_se_n 400)')));
  elseif strcmp(col(f, 'se_n'), [verify.vfy_glyph(160) '12']) || strcmp(col(f, 'se_n'), [char(11) '12']) || strcmp(col(f, 'se_n'), [verify.vfy_glyph(12288) '12 seeds'])
    n_ws = n_ws + (strcmp(col(f, 'status'), 'REPRODUCED') && ~isempty(strfind(col(f, 'detail'), '(reproduced_se_n 12)')));
  end
  if (~isempty(strfind(col(f, 'se_method'), 'paper-n-')) || strcmp(col(f, 'se_method'), 'mc-se')) && strcmp(col(f, 'se'), '0.001')
    paper_status{end + 1} = col(f, 'status'); paper_leg{end + 1} = col(f, 'leg'); paper_detail{end + 1} = col(f, 'detail'); paper_note{end + 1} = col(f, 'note');
  end
end
[checks, failures] = chk(checks, failures, n_sweep == 32 && n_sweep_met == 20 && n_sweep_named == 32, 'the sweep rows of the table');
% below, the Database README is the README of the companion repository MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase)
[checks, failures] = chk(checks, failures, numel(paper_status) == 13 && all(strcmp(paper_status, 'DIFFERS')) && all(strcmp(paper_leg, '-')), 'the paper-n rows of the table: the Database README''s row, the port''s own error alone');
paper_want = {alone_detail('400'), paper_detail_of('400', '100'), paper_detail_of('count not stated', '100'), alone_detail('400'), paper_detail_of('400', '100'), alone_detail('400'), alone_detail('400'), alone_detail('400'), alone_detail('400'), alone_detail('400'), paper_detail_of('400', '7'), paper_detail_of('400', '100'), paper_detail_of('400', '0')};
paper_hit = numel(paper_detail) == 13;
for i = 1:min(numel(paper_detail), 13)
  paper_hit = paper_hit && ~isempty(strfind(paper_detail{i}, paper_want{i}));
end
[checks, failures] = chk(checks, failures, paper_hit, 'the paper-n rows'' details');
paper_notes = {'port-mc-3se: the port''s error alone misses, no paper-n word', 'port-mc-3se: paper-n 100 named, the port''s error alone misses', 'port-mc-3se: paper-n 100 named beside a count not stated, the port''s error alone', 'port-mc-3se: paper-n not a whole number is not named, the port''s error alone', 'port-mc-3se: paper-n 100 as a later word of the detail is named, the port''s error alone', 'port-mc-3se: paper-n-1.5 is not a whole-digits word and is not named, the port''s error alone', 'port-mc-3se: paper-n-1_000 is not a whole-digits word and is not named, the port''s error alone', 'port-mc-3se: paper-n-2.5e3 is not a whole-digits word and is not named, the port''s error alone'};
paper_notes(end + 1:end + 5) = {'port-mc-3se: two paper-n words name no count', 'port-mc-3se: a paper-n word in digits that are not ASCII names no count', 'port-mc-3se: paper-n-007 names 7, the whole number its digits spell', 'port-mc-3se: paper-n-000100 names 100, the digits without their leading zeros', 'port-mc-3se: paper-n-000 names 0'};
[checks, failures] = chk(checks, failures, numel(paper_note) == 13 && isequal(paper_note, paper_notes), 'the paper-n rows'' notes');
% the tokens with the named characters (U+0085, U+00A0, U+2002, U+2009, U+2028, U+2029, U+202F, DEL, a backslash, a
% middle dot) are rows of the table, their whole lines compared above; the escape in each printed= field here
tok_lines = {}; tok_want = {'printed="1\u00a0000"', 'printed="1\u2009000"', 'printed="1\u202f000"', 'printed="0.414\u0085"', 'printed="0.414\u2002"', 'printed="0.414\u2028"', 'printed="0.414\u2029"', 'printed="0.414\u007f"', 'printed="0.414\\"', ['printed=0.414' verify.vfy_glyph(183) ' ']};
for i = 1:numel(rows)
  f = rows{i};
  if ~isempty(regexp(col(f, 'note'), 'written in quotes with the escape|written bare', 'once')), tok_lines{end + 1} = col(f, 'line'); end
end
tok_hit = numel(tok_lines) == 10;
for i = 1:min(numel(tok_lines), 10)
  tok_hit = tok_hit && ~isempty(strfind(tok_lines{i}, tok_want{i}));
end
[checks, failures] = chk(checks, failures, tok_hit, 'the token rows of the table carry the escapes');
[checks, failures] = chk(checks, failures, n_count == 3, 'the count rows: 400.0 names 400, a negative count and digits that are not ASCII name none');
[checks, failures] = chk(checks, failures, n_ws == 4, 'the whitespace rows: the ends of the method head and of the count stripped of the table, the count named 12');
% ---- the decimal arithmetic
% the pinned doubles are built as a whole significand M (below 2^53, digits a reader accumulates exactly) times
% an exact power of two, never as decimal literals, so the pin is the printer's output string against the expected
% string on every build (the module calls no reader of decimal text in the printer, so a build whose reader is off
% near 1e300 or 1e-300 cannot move the pin: the pin checks the printer alone)
bits = @(M, e) M * 2^e;
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_repr(bits(2116691824864133, -54)), '0.1175') && strcmp(verify.vfy_repr(bits(5902958103587057, -69)), '1e-05') && strcmp(verify.vfy_repr(100), '100') && strcmp(verify.vfy_repr(-bits(1, -2)), '-0.25') && strcmp(verify.vfy_repr(45.0), '45') && strcmp(verify.vfy_repr(1000), '1000') && strcmp(verify.vfy_repr(0), '0'), 'repr: the digits alone on a whole number');
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_repr(NaN), 'NaN') && strcmp(verify.vfy_repr(Inf), 'Inf') && strcmp(verify.vfy_repr(-Inf), '-Inf') && strcmp(verify.vfy_repr(struct('min', 0.41, 'max', 0.42)), '0.41..0.42') && strcmp(verify.vfy_repr(1e16), '1e+16') && strcmp(verify.vfy_repr(123456789012345), '123456789012345'), 'repr: NaN, the infinities, a range, the exponent form');
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_frepr(1), '1.0') && strcmp(verify.vfy_frepr(0.1), '0.1') && strcmp(verify.vfy_frepr(100), '100.0'), 'the validator''s float form of the prose-approx unit');
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_fixed(2, -0.001), '0.00') && strcmp(verify.vfy_fixed(3, 0.4137), '0.414'), 'fixed');
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_repr(-0), '0') && strcmp(verify.vfy_repr(0.1 + 0.2), '0.30000000000000004') && strcmp(verify.vfy_repr(bits(1351079888211149, -52)), '0.30000000000000004') && strcmp(verify.vfy_repr(bits(1, 53)), '9007199254740992') && strcmp(verify.vfy_repr(bits(7716049313271605, 4)), '1.2345678901234568e+17') && strcmp(verify.vfy_repr(bits(2384185791015625, 22)), '1e+22') && strcmp(verify.vfy_repr(bits(7378697629483821, -66)), '0.0001') && strcmp(verify.vfy_repr(bits(1844674407370955, -64)), '9.999999999999999e-05') && strcmp(verify.vfy_repr(bits(1, -1074)), '5e-324') && strcmp(verify.vfy_repr(bits(1, -1022)), '2.2250738585072014e-308') && strcmp(verify.vfy_repr(bits(9007199254740991, 971)), '1.7976931348623157e+308') && strcmp(verify.vfy_repr(bits(1681218273811815, 946)), '1e+300') && strcmp(verify.vfy_repr(bits(30517578125, 15)), '1000000000000000') && strcmp(verify.vfy_repr(bits(4503599627370497, -2)), '1125899906842624.2'), 'repr: a zero of either sign is 0, the shortest round-trip form, the exponent form');
% the band near 1e-300 and the subnormal edge: 1.3 x 2^-997 is 9.705941632433477e-301 (a PASS against 0.000 at the
% half-unit), 2^-1074 is 5e-324 and 2^-1070 is 8e-323; the module requires sprintf('%.*f') to write the exact
% decimal expansion of a double at the asked precision (the one primitive the printer and the reader rest on),
% checked here on 2^-1074 at 1074 fractional digits (the expansion ends in 265625) and by the 20,000-double pin
s1074 = sprintf('%.1074f', bits(1, -1074));
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_repr(bits(5854679515581645, -1049)), '9.705941632433477e-301') && strcmp(verify.vfy_repr(bits(1, -1074)), '5e-324') && strcmp(verify.vfy_repr(bits(1, -1070)), '8e-323') && numel(s1074) == 1076 && strcmp(s1074(end - 5:end), '265625'), 'repr: the band near 1e-300, the subnormal edge, the exact expansion of 2^-1074');
[checks, failures] = chk(checks, failures, strcmp(V.verify_cell('x', bits(5854679515581645, -1049), '0.000'), 'REPRODUCED'), 'a cell whose port value is 1.3 x 2^-997 against 0.000 is REPRODUCED');
% the shortest round-trip form against Python's repr on 20,000 doubles (one python step, `repr`): 5,000 of
% ordinary magnitude, 5,000 random bit patterns across the whole range, 5,000 in the band 2^-1000 .. 2^-983 and
% 5,000 subnormals (random significands below 2^52 at 2^-1074)
rand('twister', 22);
n_q = 5000;
sgn = @() 1 - 2 * (rand(1, n_q) < 0.5);
ordinary = sgn() .* 10 .^ (-4 + 19 * rand(1, n_q));
mant = floor(rand(1, n_q) * 2^26) * 2^27 + floor(rand(1, n_q) * 2^27);
mant(mant == 0) = 1;
patterns = sgn() .* mant .* 2 .^ floor(-1074 + 2046 * rand(1, n_q));
mant2 = floor(rand(1, n_q) * 2^26) * 2^27 + floor(rand(1, n_q) * 2^27);
mant2(mant2 < 2^52) = mant2(mant2 < 2^52) + 2^52;
band = sgn() .* mant2 .* 2 .^ floor(-1052 + 17 * rand(1, n_q));
mant3 = floor(rand(1, n_q) * 2^25) * 2^27 + floor(rand(1, n_q) * 2^27);
mant3(mant3 == 0) = 1;
subn = sgn() .* mant3 .* 2^-1074;
xs = [ordinary patterns band subn];
args = cell(1, numel(xs) + 1); args{1} = 'repr';
for i = 1:numel(xs), args{i + 1} = sprintf('%.17g', xs(i)); end
[pst, plines] = verify.vfy_python(args);
plines = plines(strncmp(plines, 'REPR ', 5));
want = regexprep(plines, '^REPR .* num=', '');
n_differ = 0;
for i = 1:min(numel(xs), numel(want))
  if ~strcmp(verify.vfy_repr(xs(i)), want{i}), n_differ = n_differ + 1; end
end
[checks, failures] = chk(checks, failures, pst == 0 && numel(want) == 20000 && n_differ == 0, sprintf('repr: 20,000 doubles against Python''s repr (%d differ)', n_differ));
[checks, failures] = chk(checks, failures, min(abs(band)) >= 2^-1000 && max(abs(band)) < 2^-983 && all(abs(subn) < 2^-1022), 'repr: the band and the subnormals lie where the test says');
% the validator's fixed() at a negative decimal: the exact decimal digits rounded half to even, the nearest double
% printed (8e15 at the place -15 is 8000000000000000, never 7999999999999999)
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_fixed(-15, 8e15), '8000000000000000') && strcmp(verify.vfy_fixed(-15, 8500000100000000), '9000000000000000') && strcmp(verify.vfy_fixed(-15, 8.5e15), '8000000000000000') && strcmp(verify.vfy_fixed(-15, 9.5e15), '10000000000000000') && strcmp(verify.vfy_fixed(-21, 5.25e22), '52999999999999997902848') && strcmp(verify.vfy_fixed(-15, -4e14), '0') && strcmp(verify.vfy_fixed(-12, 8.5e12 + 0.3), '9000000000000') && strcmp(verify.vfy_fixed(-1, 25), '20') && strcmp(verify.vfy_fixed(-1, 35), '40'), 'fixed at a negative decimal');
[status, leg, parsed, detail] = V.verify_compare(8500000100000000, '8e15'); [checks, failures] = chk(checks, failures, strcmp(status, 'REPRODUCED') && strcmp(leg, 'printed-truncation') && strcmp(parsed, '8000000000000000') && strcmp(detail, 'printed-truncation at -15 decimal(s) against 8e15'), 'compare: 8500000100000000 against 8e15 is REPRODUCED printed-truncation');
% exponent prints 1e12 .. 1e22 at the half-unit boundary: 200 generated cases, every status, leg, parsed form and
% detail equal to the python step's
grid_bad = 0; grid_n = 0;
for k = 12:22
  for m = [1 5 8 9]
    for off = [0 0.5 0.5 + 1e-9 0.4999 0.75]
      if grid_n >= 200, break; end
      grid_n = grid_n + 1;
      xv = (m + off) * 10^k; tok = sprintf('%de%d', m, k);
      [st1, lg1, pa1, dt1, dc1] = V.verify_compare(xv, tok);
      [pst, plines] = verify.vfy_python(verify.vfy_py_args('compare', xv, tok, [], 'plain'));
      pl = verify.vfy_py_line(pst, plines, 'COMPARE', 'test');
      same = strcmp(st1, verify.vfy_line_field(pl, 'status', 'leg')) && strcmp(lg1, verify.vfy_line_field(pl, 'leg', 'parsed')) && strcmp(pa1, verify.vfy_line_field(pl, 'parsed', 'decimals')) && strcmp(dc1, verify.vfy_line_field(pl, 'decimals', 'detail')) && strcmp(dt1, verify.vfy_line_field(pl, 'detail', ''));
      if ~same, grid_bad = grid_bad + 1; end
    end
  end
end
[checks, failures] = chk(checks, failures, grid_n == 200 && grid_bad == 0, sprintf('exponent prints at the half-unit boundary against the python step (%d of %d differ)', grid_bad, grid_n));
% ---- the reader of decimal text: verify.vfy_nearest against Python's float on 3,000 decimal strings (one python
% step, `repr`: num= is the shortest form of float(x), equal to vfy_repr(vfy_nearest(x)) iff the doubles are equal) --
% 2,000 random digit strings of 1 to 25 digits with a point at a random place, a sign on some, and an exponent in
% -60..60; 1,000 exact midpoints between two adjacent doubles (a random significand M at 2^e2; the midpoint
% (2M + 1) 2^(e2 - 1) written as the exact sum of the doubles M 2^e2 and 2^(e2 - 1) on digit vectors), which read as
% the neighbour with the even significand -- and the hinted bracket equal to the plain bisection on every third string
rand('twister', 23);
n_r = 2000;
strs = cell(1, n_r);
for i = 1:n_r
  nd = floor(1 + 25 * rand()); ex = floor(-60 + 121 * rand());
  d = char(floor(10 * rand(1, nd)) + '0');
  pt = floor((nd + 1) * rand());
  if pt > 0 && pt < nd, d = [d(1:pt) '.' d(pt + 1:end)]; end
  if rand() < 0.3, sg = '-'; else, sg = ''; end
  strs{i} = sprintf('%s%se%d', sg, d, ex);
end
n_m = 1000;
mids = cell(1, n_m); evens = zeros(1, n_m);
for i = 1:n_m
  M = floor(rand() * 2^52) + 2^52; e2 = floor(-1073 + 2044 * rand());
  x = M * 2^e2; h = 2^(e2 - 1); p = max(0, 1 - e2);
  a = verify.vfy_digits('of', x, p); b = verify.vfy_digits('of', h, p);
  n = max(numel(a), numel(b)); a = [zeros(1, n - numel(a)) a]; b = [zeros(1, n - numel(b)) b];
  d = char(verify.vfy_digits('add', a, b) + '0');
  if p > 0, d = [d(1:end - p) '.' d(end - p + 1:end)]; end
  mids{i} = d;
  if mod(M, 2) == 0, evens(i) = x; else, evens(i) = (M + 1) * 2^e2; end
end
[pst, plines] = verify.vfy_python([{'repr'} strs mids]);
plines = plines(strncmp(plines, 'REPR ', 5));
want_r = regexprep(plines, '^REPR .* num=', '');
all_s = [strs mids];
n_read_differ = 0; n_hint_differ = 0; n_mid_wrong = 0;
for i = 1:numel(all_s)
  v = verify.vfy_nearest(all_s{i});
  if i > numel(want_r) || ~strcmp(verify.vfy_repr(v), want_r{i}), n_read_differ = n_read_differ + 1; end
  if mod(i, 3) == 1 && ~isequal(v, verify.vfy_nearest(all_s{i}, false)), n_hint_differ = n_hint_differ + 1; end
  if i > n_r && v ~= evens(i - n_r), n_mid_wrong = n_mid_wrong + 1; end
end
[checks, failures] = chk(checks, failures, pst == 0 && numel(want_r) == n_r + n_m && n_read_differ == 0, sprintf('the reader: 3,000 decimal strings (2,000 random digit strings and 1,000 exact midpoints) against Python''s float (%d differ)', n_read_differ));
[checks, failures] = chk(checks, failures, n_mid_wrong == 0, sprintf('the reader: the 1,000 exact midpoints read as the even neighbour (%d do not)', n_mid_wrong));
% an exponent beyond the integer range reads as Python's float() reads it, Inf or 0 by the sign of the exponent (the
% range rule on the power of ten of the first digit, before any digit vector is built)
[checks, failures] = chk(checks, failures, verify.vfy_nearest('1e2147483648') == Inf && verify.vfy_nearest('-1e2147483648') == -Inf && verify.vfy_nearest('1e-2147483649') == 0 && verify.vfy_nearest('1e99999999999') == Inf && verify.vfy_nearest('-1e-99999999999') == 0 && verify.vfy_nearest('0.5e999999999999999999') == Inf && verify.vfy_nearest('1e309') == Inf && verify.vfy_nearest('0.1e309') == bits(5010420900022432, 971) && verify.vfy_nearest('1e-324') == 0 && verify.vfy_nearest('2.5e-324') == 2^-1074, 'the reader: an exponent beyond the integer range reads as Inf or 0 by its sign, as Python''s float() does');
[checks, failures] = chk(checks, failures, n_hint_differ == 0, sprintf('the reader: the hinted bracket equals the plain bisection on %d strings (%d differ)', numel(1:3:numel(all_s)), n_hint_differ));
[checks, failures] = chk(checks, failures, verify.vfy_nearest('437e28') == bits(7762679388179095, 49) && verify.vfy_nearest('1e400') == Inf && verify.vfy_nearest('-1e400') == -Inf && verify.vfy_nearest('2.4703282292062327e-324') == 0 && verify.vfy_nearest('2.4703282292062328e-324') == 2^-1074 && verify.vfy_nearest('1.797693134862315807e308') == 2^1023 * (2 - 2^-52) && verify.vfy_nearest('1.797693134862315808e308') == Inf && verify.vfy_nearest('9007199254740993') == 2^53 && verify.vfy_nearest('-0.000') == 0 && verify.vfy_nearest('.5e1') == 5 && isnan(verify.vfy_nearest('NaN')), 'the reader at the edges: the overflow midpoint, half the smallest subnormal, a tie at 2^53, a signed zero');
[checks, failures] = chk(checks, failures, isnan(verify.vfy_num_text('pending')) && isnan(verify.vfy_num_text('')) && isnan(verify.vfy_num_text('{"min": 0.41, "max": 0.42}')) && verify.vfy_num_text(' 0.414 ') == bits(7457960982925541, -54) && verify.vfy_num_text('-Inf') == -Inf && verify.vfy_num_text('1e2') == 100, 'a text as a number: a word, an empty text and a range''s JSON object are NaN');
% the number readers strip the whitespace table at a text's ends (verify.vfy_trim, as the R readers do): a no-break
% space U+00A0, an ideographic space U+3000 or a form feed around the digits is stripped, not read
trim_norm = verify.vfy_dec_norm([verify.vfy_glyph(160) '-1.50']);
[checks, failures] = chk(checks, failures, verify.vfy_num_text([verify.vfy_glyph(160) '1.5' verify.vfy_glyph(160)]) == bits(6755399441055744, -52) && verify.vfy_nearest([verify.vfy_glyph(12288) '0.414' char(12)]) == bits(7457960982925541, -54) && strcmp(trim_norm.digits, '150') && trim_norm.neg && verify.vfy_num_text([char(12) '1e2' char(11)]) == 100 && isnan(verify.vfy_num_text([verify.vfy_glyph(8203) '12'])), 'the number readers strip the whitespace table at both ends (verify.vfy_trim): U+00A0, U+3000, a form feed, a vertical tab, not a zero-width space');
% the python oracle on many cases in one step: a script run by the interpreter of the python step with the root on
% its path, reading tab-separated cases from a file -- `fixed <dec> <x>` prints the validator's fixed(dec, x), `compare
% <port> <token>` the five fields of verify_compare
oracle_py = [tempname() '.py'];
fid = fopen(oracle_py, 'w');
fprintf(fid, '%s\n', 'import sys', 'sys.path.insert(0, sys.argv[1])', 'from tools.verify import verify_lib as V', ...
  'for ln in open(sys.argv[3], encoding=''utf-8''):', '    f = ln.rstrip(''\n'').split(''\t'')', '    if sys.argv[2] == ''fixed'':', ...
  '        print(V.lv.fixed(int(f[0]), float(f[1])))', '    else:', '        st, leg, parsed, detail = V.verify_compare(float(f[0]), f[1])', ...
  '        d = V._decimals_of(V._readings(f[1], ''plain''), None)', '        print(''\t''.join([st, leg or ''-'', parsed, ''-'' if d is None else str(d), V._one_line(detail)]))');
fclose(fid);
py = getenv('VERIFY_PYTHON'); if isempty(py), py = 'python3'; end
oracle_cmd = @(mode, cases_file) sprintf('%s %s %s %s %s', py, verify.vfy_shquote(oracle_py), verify.vfy_shquote(root), mode, verify.vfy_shquote(cases_file));
% the fixed form at a negative decimal against the validator's on 20,000 random values in 1e12 .. 1e23 at the
% decimals -1 .. -12 (the place of the last digit of an exponent print): 0 differ
rand('twister', 25);
n_f = 20000;
x_f = 10 .^ (12 + 11 * rand(1, n_f)); d_f = -floor(1 + 12 * rand(1, n_f));
cases_f = [tempname() '.tsv'];
fid = fopen(cases_f, 'w');
got_f = cell(1, n_f);
for i = 1:n_f
  got_f{i} = verify.vfy_fixed(d_f(i), x_f(i));
  fprintf(fid, '%d\t%.17g\n', d_f(i), x_f(i));
end
fclose(fid);
[ost, oout] = system(oracle_cmd('fixed', cases_f)); delete(cases_f);
want_f = verify.vfy_split(oout, sprintf('\n')); want_f = want_f(~cellfun(@isempty, want_f));
n_fixed_differ = n_f;
if numel(want_f) == n_f, n_fixed_differ = sum(~strcmp(got_f, want_f)); end
[checks, failures] = chk(checks, failures, n_fixed_differ == 0, sprintf('fixed at a negative decimal: 20,000 values in 1e12 .. 1e23 against the validator''s fixed (%d differ)', n_fixed_differ));
% verify_compare against the python oracle on 3,000 generated (port value, token) cases: a token of 1 to 17 digits
% with a point at a random place and an exponent in -60..60; the port value the double nearest the token's digits
% continued by a tail at the next places (the exact tie `5`, just below it `4999`, just above it `5000000000000001`,
% nothing, `2` or `7`, the digits one less with `5`, `5001` or `4999` after them), on three in ten the next double
% up or down; the status, leg, parsed form, decimals and detail equal on every case
rand('twister', 26);
n_c = 3000;
tails = {'5', '4999', '5000000000000001', '', '2', '7', '-5', '-5001', '-4999'};
tok_c = cell(1, n_c); port_c = zeros(1, n_c);
cases_c = [tempname() '.tsv'];
fid = fopen(cases_c, 'w');
for i = 1:n_c
  nd = floor(1 + 17 * rand()); ex = floor(-60 + 121 * rand());
  d = [char(floor(1 + 9 * rand()) + '0') char(floor(10 * rand(1, nd - 1)) + '0')];
  pt = floor(nd * rand());
  if pt > 0, mant = [d(1:nd - pt) '.' d(nd - pt + 1:end)]; else, mant = d; end
  tok_c{i} = sprintf('%se%d', mant, ex);
  tl = tails{floor(1 + numel(tails) * rand())};
  if ~isempty(tl) && tl(1) == '-', d = verify.vfy_big('sub', d, '1'); tl = tl(2:end); end
  x = verify.vfy_nearest(sprintf('%s%se%d', d, tl, ex - pt - numel(tl)));
  if rand() < 0.3, if rand() < 0.5, x = x * (1 - 2^-52); else, x = x * (1 + 2^-52); end, end
  port_c(i) = x;
  fprintf(fid, '%s\t%s\n', verify.vfy_repr(x), tok_c{i});
end
fclose(fid);
[ost, oout] = system(oracle_cmd('compare', cases_c)); delete(cases_c);
want_c = verify.vfy_split(oout, sprintf('\n')); want_c = want_c(~cellfun(@isempty, want_c));
n_case_differ = 0; n_case_flip = 0; shown = 0;
for i = 1:n_c
  [st1, lg1, pa1, dt1, dc1] = V.verify_compare(port_c(i), tok_c{i});
  got = sprintf('%s\t%s\t%s\t%s\t%s', st1, lg1, pa1, dc1, verify.vfy_one_line(dt1));
  if i > numel(want_c) || ~strcmp(got, want_c{i})
    n_case_differ = n_case_differ + 1;
    if i <= numel(want_c) && ~strncmp(want_c{i}, st1, numel(st1)), n_case_flip = n_case_flip + 1; end
    if shown < 5
      shown = shown + 1;
      if i <= numel(want_c), w = want_c{i}; else, w = '(no line)'; end
      fprintf('CASE DIFFERS port=%s token=%s\n  octave: %s\n  py:     %s\n', verify.vfy_repr(port_c(i)), tok_c{i}, got, w);
    end
  end
end
[checks, failures] = chk(checks, failures, numel(want_c) == n_c && n_case_differ == 0, sprintf('verify_compare against the python oracle on 3,000 generated cases at exponents -60..60 (%d differ, %d status flips)', n_case_differ, n_case_flip));
delete(oracle_py);
[checks, failures] = chk(checks, failures, verify.vfy_dec_gap_le_half('0.1175', '0.118', 3) && verify.vfy_dec_gap_le_half('0.11751', '0.118', 3) && ~verify.vfy_dec_gap_le_half('0.11749', '0.118', 3), 'exact half-unit tie');
[checks, failures] = chk(checks, failures, verify.vfy_dec_gap_le_half('-0.1175', '-0.118', 3) && ~verify.vfy_dec_gap_le_half('0.1175', '-0.118', 3), 'tie with signs');
[checks, failures] = chk(checks, failures, verify.vfy_dec_gap_le_half('12345.678901234567', '12345.6789012345675', 12) && ~verify.vfy_dec_gap_le_half('12345.678901234567', '12345.6789012345675', 13), 'tie on long digits');
[checks, failures] = chk(checks, failures, verify.vfy_dec_gap_le_half('0.95', '1', 1) && ~verify.vfy_dec_gap_le_half('0.949', '1', 1) && verify.vfy_dec_gap_le_half('0.005', '0', 2) && ~verify.vfy_dec_gap_le_half('49', '100', -2) && strcmp(verify.vfy_big('sub', '100', '95'), '5') && strcmp(verify.vfy_big('add', '5', '100'), '105'), 'the tie on operands of unequal length');
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_trunc_str(-1.4500650, 2), '-1.45') && strcmp(verify.vfy_trunc_str(-0.0037, 2), '0.00') && strcmp(verify.vfy_trunc_str(0.1189, 3), '0.118'), 'truncation toward zero');
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_trunc_str(123456, -5), '100000') && strcmp(verify.vfy_trunc_str(2.26e-05, 7), '0.0000226'), 'truncation at a power of ten and on an exponent');

% the values the readers return are compared with doubles built as bits(M, e), a whole significand times an exact
% power of two, never with a decimal literal of the engine (the pin is the reader's digits, not the engine's reader)
% ---- reading tokens
p = verify.vfy_parse_token('(0.123)', 'plain'); [checks, failures] = chk(checks, failures, ~isempty(p) && p.val == bits(553942754166571, -52) && p.dec == 3, 'bracket wrapper');
p = verify.vfy_parse_token('2.26E-05', 'plain'); [checks, failures] = chk(checks, failures, ~isempty(p) && p.dec == 7, 'exponent decimals');
p = verify.vfy_parse_token('1e5', 'plain'); [checks, failures] = chk(checks, failures, ~isempty(p) && p.dec == -5 && p.val == bits(3125, 5), 'exponent without a point');
p = verify.vfy_parse_token('45%', 'plain'); [checks, failures] = chk(checks, failures, ~isempty(p) && p.val == 45 && p.dec == 0, 'percent sign');
p = verify.vfy_parse_token('12,345.6', 'plain'); [checks, failures] = chk(checks, failures, ~isempty(p) && p.val == bits(6787065375935693, -39) && p.dec == 1, 'grouping commas');
p = verify.vfy_parse_token('0.41***', 'plain'); [checks, failures] = chk(checks, failures, ~isempty(p) && p.val == bits(7385903388887613, -54), 'significance marks');
p = verify.vfy_parse_token(['0.41' verify.vfy_glyph(8224)], 'plain'); [checks, failures] = chk(checks, failures, ~isempty(p) && p.val == bits(7385903388887613, -54), 'a dagger mark');
endash = verify.vfy_glyph(8211);
[checks, failures] = chk(checks, failures, isempty(verify.vfy_parse_token([endash '0.25'], 'plain')), 'an en dash is not read plainly');
p = verify.vfy_parse_token([endash '0.25'], 'sign-glyph'); [checks, failures] = chk(checks, failures, ~isempty(p) && p.val == bits(-1, -2), 'sign-glyph');
% the minus glyphs: U+2212 is the minus under plain (the validator's plain reader); the dash forms (U+2013, U+2012,
% U+2014, U+02D7, U+FE63, U+FF0D) are the minus under sign-glyph and leading-zero, as this engine holds them (vfy_glyph)
minus = verify.vfy_glyph(8722); figdash = verify.vfy_glyph(8210);
p = verify.vfy_parse_token([minus '0.189'], 'plain'); [checks, failures] = chk(checks, failures, ~isempty(p) && p.val == bits(-3404721318292095, -54) && p.dec == 3, 'the minus sign U+2212 is read plainly');
[status, leg, parsed, ~] = V.verify_compare(-0.189, [minus '0.189']); [checks, failures] = chk(checks, failures, strcmp(status, 'REPRODUCED') && strcmp(leg, 'half-unit') && strcmp(parsed, '-0.189'), 'compare: the minus sign U+2212');
[status, leg, parsed, ~] = V.verify_compare(-0.189, [minus '.189']); [checks, failures] = chk(checks, failures, strcmp(status, 'REPRODUCED') && strcmp(leg, 'half-unit') && strcmp(parsed, '-0.189'), 'compare: the minus sign U+2212 before a dropped leading zero');
[status, leg, parsed, ~] = V.verify_compare(-0.189, [endash '0.189'], [], 'sign-glyph'); [checks, failures] = chk(checks, failures, strcmp(status, 'REPRODUCED') && strcmp(leg, 'half-unit') && strcmp(parsed, '-0.189'), 'compare: an en dash U+2013 under sign-glyph');
[status, leg, parsed, ~] = V.verify_compare(-0.189, [figdash '0.189'], [], 'sign-glyph'); [checks, failures] = chk(checks, failures, strcmp(status, 'REPRODUCED') && strcmp(leg, 'half-unit') && strcmp(parsed, '-0.189'), 'compare: a figure dash U+2012 under sign-glyph');
[status, leg, parsed, ~] = V.verify_compare(-0.189, [figdash '.189'], [], 'leading-zero'); [checks, failures] = chk(checks, failures, strcmp(status, 'REPRODUCED') && strcmp(leg, 'half-unit') && strcmp(parsed, '-0.189'), 'compare: a figure dash U+2012 under leading-zero, the leading zero restored');
[status, leg, parsed, ~] = V.verify_compare(-0.189, [figdash '0.189']); [checks, failures] = chk(checks, failures, strcmp(status, 'DIFFERS') && strcmp(leg, '-') && strcmp(parsed, '-'), 'compare: a figure dash is not read plainly');
dashes_ok = true;
for cp = [8211 8212 8210 8722 727 65123 65293]
  [status, ~, parsed, ~] = V.verify_compare(-0.189, [verify.vfy_glyph(cp) '0.189'], [], 'leading-zero'); dashes_ok = dashes_ok && strcmp(status, 'REPRODUCED') && strcmp(parsed, '-0.189');
end
[checks, failures] = chk(checks, failures, dashes_ok, 'every dash glyph of the validator''s list is the minus under leading-zero');
p = verify.vfy_parse_token('about 0.5', 'plain'); [checks, failures] = chk(checks, failures, ~isempty(p) && strcmp(p.cls, 'prose-approx') && p.val == bits(1, -1), 'a hedge');
[checks, failures] = chk(checks, failures, isempty(verify.vfy_parse_token('n.s.', 'plain')) && isempty(verify.vfy_parse_token('less than 20 percent', 'plain')), 'no reading');
% token-reading: the value of record is the recorded printed_parsed, never the print, so this reader reads none and the
% python step decides: a bare call records no printed_parsed (DIFFERS), the decimals given record the first reading
[checks, failures] = chk(checks, failures, isempty(verify.vfy_parse_token('0.635', 'token-reading')), 'token-reading is not read locally');
[ok, leg, detail] = V.verify_printed(bits(2859785763380265, -52), '0.635', [], 'token-reading'); [checks, failures] = chk(checks, failures, ~ok && isempty(leg) && strncmp(detail, 'token-reading: printed_parsed '''' is not a number', 48), 'printed: token-reading on a bare call is not met');
[ok, leg, detail] = V.verify_printed(bits(2859785763380265, -52), '0.635', 3, 'token-reading'); [checks, failures] = chk(checks, failures, ok && strcmp(leg, 'half-unit') && strcmp(detail, 'half-unit at 3 decimal(s) against 0.635'), 'printed: token-reading at the given decimals');
[checks, failures] = chk(checks, failures, isempty(verify.vfy_parse_token('45%', 'percent-as-fraction')), 'a class this reader leaves to the python step');

% ---- the legs
[ok, leg, detail] = V.verify_printed(0.4137, '0.414'); [checks, failures] = chk(checks, failures, ok && strcmp(leg, 'half-unit'), 'printed: half-unit');
[ok, leg, detail] = V.verify_printed(0.1175, '0.118'); [checks, failures] = chk(checks, failures, ok && strcmp(leg, 'half-unit'), 'printed: the tie');
[ok, leg, detail] = V.verify_printed(0.1189, '0.118'); [checks, failures] = chk(checks, failures, ok && strcmp(leg, 'printed-truncation'), 'printed: truncation, the relative leg not met');
[ok, leg, detail] = V.verify_printed(1234.9, '1234'); [status, leg2, ~, ~] = V.verify_compare(1234.9, '1234'); [checks, failures] = chk(checks, failures, ok && strcmp(leg, 'relative-0.1pct') && strcmp(leg2, 'relative-0.1pct'), 'printed: relative before truncation where both are met, as verify_compare');
[ok, leg, detail] = V.verify_printed(1233.4, '1234'); [checks, failures] = chk(checks, failures, ok && strcmp(leg, 'relative-0.1pct'), 'printed: relative');
[ok, leg, detail] = V.verify_printed(0.42, 'about 0.5'); [checks, failures] = chk(checks, failures, ok && strcmp(leg, 'prose-approx'), 'printed: prose-approx');
[ok, leg, detail] = V.verify_printed(0.42, '0.5'); [checks, failures] = chk(checks, failures, ~ok && isempty(leg) && isempty(strfind(detail, 'prose-approx')), 'printed: no hedge');
[ok, leg, detail] = V.verify_printed(-0.414, '0.414'); [checks, failures] = chk(checks, failures, ~ok && ~isempty(strfind(detail, 'sign flip')), 'printed: sign flip');
[ok, leg, detail] = V.verify_printed(0.4151, '0.414', 2); [checks, failures] = chk(checks, failures, ok && strcmp(leg, 'half-unit') && strcmp(detail, 'half-unit at 2 decimal(s) against 0.414 (printed_parsed, read as recorded)'), 'printed: given decimals, the detail of the oracle');
[ok, leg, detail] = V.verify_printed('0.41', '0.414'); [checks, failures] = chk(checks, failures, ~ok && ~isempty(strfind(detail, 'not a number')), 'printed: port not a number');
[ok, leg, detail] = V.verify_printed(0.05, '5%', [], 'percent-as-fraction'); [checks, failures] = chk(checks, failures, ok && strcmp(leg, 'half-unit') && strcmp(detail, 'half-unit at 2 decimal(s) against 5%'), 'printed: percent-as-fraction through the python step');
[ok, leg, detail] = V.verify_printed(0.06, '5%', [], 'percent-as-fraction'); [checks, failures] = chk(checks, failures, ~ok && isempty(leg) && ~isempty(strfind(detail, 'half-unit at 2 decimal')), 'printed: percent-as-fraction not met through the python step');
[ok, leg, detail] = V.verify_printed(struct('min', 0.41, 'max', 0.42), '0.414'); [checks, failures] = chk(checks, failures, ok && strcmp(leg, 'half-unit'), 'printed: a range through the python step');
[ok1, leg1, ~] = V.verify_printed(0.95, '1.0'); [ok2, ~, ~] = V.verify_printed(0.949, '1.0'); [ok3, ~, ~] = V.verify_printed(49, '1e2'); [ok4, leg4, ~] = V.verify_printed(0.005, '0.00');
[checks, failures] = chk(checks, failures, ok1 && strcmp(leg1, 'half-unit') && ~ok2 && ~ok3 && ok4 && strcmp(leg4, 'half-unit'), 'printed: the tie at one decimal, an exponent print, a printed zero');
nonfin = {Inf, -Inf, NaN};
for i = 1:3
  [ok, leg, ~] = V.verify_printed(nonfin{i}, '0.414'); [status, leg2, parsed, ~] = V.verify_compare(nonfin{i}, '0.414');
  [checks, failures] = chk(checks, failures, ~ok && isempty(leg) && strcmp(status, 'DIFFERS') && strcmp(leg2, '-') && strcmp(parsed, '0.414'), ['printed and compare on ' verify.vfy_repr(nonfin{i})]);
end
[~, ~, ~, detail] = V.verify_compare(Inf, '0.414'); [checks, failures] = chk(checks, failures, strcmp(detail, 'half-unit at 3 decimal(s) against 0.414; relative-0.1pct: |Inf - 0.414| / |0.414|; printed-truncation at 3 decimal(s) against 0.414'), 'compare on Inf: the detail of the oracle');
[~, ~, ~, detail] = V.verify_compare(NaN, '0.414'); [checks, failures] = chk(checks, failures, strncmp(detail, 'half-unit: the port value NaN is not a number and meets no numeric leg; relative-0.1pct: the port value NaN', 107), 'compare on NaN: the detail of the oracle');
[status, leg, parsed, detail, dec_out] = V.verify_compare(struct('min', 0.41, 'max', 0.42), '0.414'); [checks, failures] = chk(checks, failures, strcmp(status, 'REPRODUCED') && strcmp(leg, 'half-unit') && strcmp(parsed, '0.414') && strcmp(dec_out, '3'), 'compare on a range through the python step');
[status, ~, ~, detail] = V.verify_compare(struct('min', 0.42, 'max', 0.41), '0.414'); [checks, failures] = chk(checks, failures, strcmp(status, 'DIFFERS') && strcmp(detail, 'the port value is not a number'), 'a range whose ends are out of order is not a port value');
[ok, parsed, detail] = V.verify_bound(12.5, 'less than 20 percent'); [checks, failures] = chk(checks, failures, islogical(ok) && ok && strcmp(parsed, '<20') && strcmp(detail, 'bound: 12.5 <20'), 'bound met');
[ok, parsed, detail] = V.verify_bound(25, 'less than 20 percent'); [checks, failures] = chk(checks, failures, islogical(ok) && ~ok && strcmp(parsed, '<20'), 'bound not met');
[ok, parsed, detail] = V.verify_bound(0.5, '0.5'); [checks, failures] = chk(checks, failures, isnan(ok) && strcmp(parsed, '-'), 'no bound read');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.002, 'mc-se'); [checks, failures] = chk(checks, failures, ok && strcmp(leg, 'port-mc-3se'), 'mc met');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.002, 'printed-se'); [checks, failures] = chk(checks, failures, ~ok && ~isempty(strfind(detail, 'not the port''s own')), 'mc refused by method');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0, 'mc-se'); [checks, failures] = chk(checks, failures, ~ok && ~isempty(strfind(detail, 'zero')), 'mc refused at zero');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 'pending', 'mc-se'); [checks, failures] = chk(checks, failures, ~ok && ~isempty(strfind(detail, 'pending')), 'mc refused pending');
[ok, leg, detail] = V.verify_mc(0.41, ['0.414' verify.vfy_glyph(183)], 0.002, 'mc-se', 12); [checks, failures] = chk(checks, failures, ~ok && strcmp(leg, 'port-mc-3se') && ~isempty(strfind(detail, 'no numeric reading')), 'mc: a token this reader does not read goes to the python step');
mc_detail = @(count) sprintf('port-mc-3se: |0.41 - 0.414| <= 3 x 0.002 (reproduced_se_n %s)', count);
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.002, 'mc-se', 3); [checks, failures] = chk(checks, failures, ok && strcmp(detail, mc_detail('3')), 'mc: a sweep of 3, the count named');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.002, 'mc-se', 1); [checks, failures] = chk(checks, failures, ok && strcmp(detail, mc_detail('1')), 'mc: a sweep of 1');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.002, 'mc-se', '400'); [checks, failures] = chk(checks, failures, ok && strcmp(detail, mc_detail('400')), 'mc: a count given as text');
[~, ~, d1] = V.verify_mc(0.41, '0.414', 0.002, 'mc-se', 400.0); [~, ~, d2] = V.verify_mc(0.41, '0.414', 0.002, 'mc-se', '400.0'); [checks, failures] = chk(checks, failures, strcmp(d1, mc_detail('400')) && strcmp(d2, mc_detail('400')), 'mc: 400.0 as a number and as text name 400');
[~, ~, d1] = V.verify_mc(0.41, '0.414', 0.002, 'mc-se', -5); [~, ~, d2] = V.verify_mc(0.41, '0.414', 0.002, 'mc-se', '-5'); [checks, failures] = chk(checks, failures, strcmp(d1, mc_detail('count not stated')) && strcmp(d2, mc_detail('count not stated')), 'mc: a negative count is no count');
[~, ~, d1] = V.verify_mc(0.41, '0.414', 0.002, 'mc-se', [verify.vfy_glyph(1635) ' seeds']); [~, ~, d2] = V.verify_mc(0.41, '0.414', 0.002, 'mc-se', verify.vfy_glyph(1635)); [checks, failures] = chk(checks, failures, strcmp(d1, mc_detail('count not stated')) && strcmp(d2, mc_detail('count not stated')), 'mc: digits that are not ASCII are no count');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.002, 'mc-se', '3 seeds'); [checks, failures] = chk(checks, failures, ok && strcmp(detail, mc_detail('3')), 'mc: a count in words names its leading number');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.002, 'bootstrap-se', 'the bootstrap draws'); [checks, failures] = chk(checks, failures, ok && strcmp(detail, mc_detail('count not stated')), 'mc: a description without a count, the count not stated');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.002, 'mc-se'); [checks, failures] = chk(checks, failures, ok && strcmp(detail, mc_detail('count not stated')), 'mc: no count, the count not stated');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.002, 'mc-se', 2.5); [checks, failures] = chk(checks, failures, ok && strcmp(detail, mc_detail('count not stated')), 'mc: a count that is not whole is not stated');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.001, 'mc-se', 3); [checks, failures] = chk(checks, failures, ~ok && strcmp(detail, 'port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n 3)'), 'mc: beyond three errors names the count too');
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_se_sweep_count('3 seeds'), '3') && isempty(verify.vfy_se_sweep_count('the bootstrap draws')) && isempty(verify.vfy_se_sweep_count([])) && isempty(verify.vfy_se_sweep_count('')) && strcmp(verify.vfy_se_sweep_count(12), '12') && isempty(verify.vfy_se_sweep_count(2.5)), 'sweep count');
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_se_sweep_count(400.0), '400') && strcmp(verify.vfy_se_sweep_count('400.0'), '400') && isempty(verify.vfy_se_sweep_count(-5)) && isempty(verify.vfy_se_sweep_count('-5')) && isempty(verify.vfy_se_sweep_count(0)) && isempty(verify.vfy_se_sweep_count(verify.vfy_glyph(1635))) && isempty(verify.vfy_se_sweep_count('2.5')) && isempty(verify.vfy_se_sweep_count(NaN)), 'sweep count: whole and positive, ASCII digits');
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_se_sweep_name('3 seeds'), '3') && strcmp(verify.vfy_se_sweep_name(''), 'count not stated') && strcmp(verify.vfy_se_sweep_name([]), 'count not stated') && strcmp(verify.vfy_se_sweep_name(400), '400'), 'sweep count named');
% a count above 2^53: a string of digits is carried as its digits, a float as the whole number the double holds
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_se_sweep_name('9007199254740993'), '9007199254740993') && strcmp(verify.vfy_se_sweep_name(9007199254740993), '9007199254740992') && strcmp(verify.vfy_se_sweep_name('0400'), '400') && strcmp(verify.vfy_se_sweep_name('0'), 'count not stated') && strcmp(verify.vfy_se_sweep_name(1e16), '10000000000000000') && strcmp(verify.vfy_se_sweep_name('1e16'), '10000000000000000'), 'sweep count: the digits of the field, the whole number a double holds');
[~, ~, d1] = V.verify_mc(0.41, '0.414', 0.002, 'mc-se', '9007199254740993'); [~, ~, d2] = V.verify_mc(0.41, '0.414', 0.002, 'mc-se', 9007199254740993);
[checks, failures] = chk(checks, failures, strcmp(d1, mc_detail('9007199254740993')) && strcmp(d2, mc_detail('9007199254740992')), 'mc: a count above 2^53 as digits and as a float');
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_se_paper_count('mc-se:paper-n-100'), '100') && strcmp(verify.vfy_se_paper_count('mc-sd:batch-means.paper-n-100'), '100') && strcmp(verify.vfy_se_paper_count('mc-se:x_paper-n-7'), '7'), 'paper count');
% the one rule: exactly one paper-n word, the last, ASCII digits, nothing after -- two words, a line break after the
% digits and digits that are not ASCII name none; the digits above 2^53 are carried as text
[checks, failures] = chk(checks, failures, isempty(verify.vfy_se_paper_count('mc-se:paper-n-5.paper-n-7')) && isempty(verify.vfy_se_paper_count(['mc-se:paper-n-100' char(10)])) && isempty(verify.vfy_se_paper_count('mc-se:paper-n-100_paper-n-100')) && isempty(verify.vfy_se_paper_count(['mc-se:paper-n-' verify.vfy_glyph(1635)])) && strcmp(verify.vfy_se_paper_count('mc-se:paper-n-9007199254740993'), '9007199254740993') && strcmp(verify.vfy_se_paper_count('mc-se:paper-n-007'), '7') && strcmp(verify.vfy_se_paper_count('mc-se:paper-n-000100'), '100') && strcmp(verify.vfy_se_paper_count('mc-se:paper-n-000'), '0'), 'paper count: one word, the last, ASCII digits');
pwords = {'paper-n-5.paper-n-7', ['paper-n-100' char(10)], ['paper-n-' verify.vfy_glyph(1635)]};
for i = 1:numel(pwords)
  [ok, ~, detail] = V.verify_mc(0.41, '0.414', 0.001, ['mc-se:' pwords{i}], 400); [checks, failures] = chk(checks, failures, ~ok && strcmp(detail, alone_detail('400')), sprintf('mc: no count named for paper-n word %d', i));
end
[checks, failures] = chk(checks, failures, isempty(verify.vfy_se_paper_count('mc-se:paper-n-many')) && isempty(verify.vfy_se_paper_count('mc-se')) && isempty(verify.vfy_se_paper_count('mc-se:batch-means')) && isempty(verify.vfy_se_paper_count([])) && isempty(verify.vfy_se_paper_count('')), 'no paper count');
[checks, failures] = chk(checks, failures, isempty(verify.vfy_se_paper_count('mc-se:paper-n-1.5')) && isempty(verify.vfy_se_paper_count('mc-se:paper-n-1_000')) && isempty(verify.vfy_se_paper_count('mc-se:paper-n-2.5e3')) && isempty(verify.vfy_se_paper_count('mc-se:paper-n-100.batch-means')), 'paper count: a whole number of ASCII digits with nothing after it, else none');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.001, 'mc-se', 400); [checks, failures] = chk(checks, failures, ~ok && strcmp(detail, alone_detail('400')), 'mc: the port''s error alone misses');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.001, 'mc-se:paper-n-100', 400); [checks, failures] = chk(checks, failures, ~ok && strcmp(leg, 'port-mc-3se') && strcmp(detail, paper_detail_of('400', '100')), 'mc: paper-n 100 named, the port''s error alone misses');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.001, 'mc-sd:batch-means.paper-n-100', '400 runs'); [checks, failures] = chk(checks, failures, ~ok && strcmp(detail, paper_detail_of('400', '100')), 'mc: paper-n as a later word of the detail, the port''s count in words');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.001, 'mc-se:paper-n-100'); [checks, failures] = chk(checks, failures, ~ok && strcmp(detail, paper_detail_of('count not stated', '100')), 'mc: paper-n stated, the port''s count not');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.001, 'mc-se:paper-n-100', 'the runs'); [checks, failures] = chk(checks, failures, ~ok && strcmp(detail, paper_detail_of('count not stated', '100')), 'mc: paper-n stated, the port''s count a description');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.001, 'mc-se:paper-n-many', 400); [checks, failures] = chk(checks, failures, ~ok && strcmp(detail, alone_detail('400')), 'mc: paper-n not a whole number is not named');
[~, ~, d1] = V.verify_mc(0.41, '0.414', 0.001, 'mc-se:paper-n-1.5', 400); [~, ~, d2] = V.verify_mc(0.41, '0.414', 0.001, 'mc-se:paper-n-1_000', 400); [~, ~, d3] = V.verify_mc(0.41, '0.414', 0.001, 'mc-se:paper-n-2.5e3', 400);
[checks, failures] = chk(checks, failures, strcmp(d1, alone_detail('400')) && strcmp(d2, alone_detail('400')) && strcmp(d3, alone_detail('400')), 'mc: paper-n-1.5, paper-n-1_000 and paper-n-2.5e3 name no count');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.001, 'mc-se:paper-n-0', 400); [checks, failures] = chk(checks, failures, ~ok && strcmp(detail, paper_detail_of('400', '0')), 'mc: paper-n zero is named');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.001, 'mc-se:paper-n-1600', 400); [checks, failures] = chk(checks, failures, ~ok && strcmp(detail, paper_detail_of('400', '1600')), 'mc: paper-n 1600 named, the port''s error alone');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.003, 'mc-se:paper-n-100', 400); [checks, failures] = chk(checks, failures, ok && strcmp(detail, 'port-mc-3se: |0.41 - 0.414| <= 3 x 0.003 (reproduced_se_n 400, paper-n 100)'), 'mc: met on the port''s own error, paper-n named');
[ok, leg, detail] = V.verify_mc(0.41, '0.414', 0.001, 'printed-se:paper-n-100', 400); [checks, failures] = chk(checks, failures, ~ok && strncmp(detail, 'port-mc-3se refused: ', 21), 'mc: paper-n under a token that is not the port''s own');
[status, leg, parsed, detail] = V.verify_compare(0.41, '0.414', [], 'plain', 0.001, 'mc-se:paper-n-100', 400); [checks, failures] = chk(checks, failures, strcmp(status, 'DIFFERS') && strcmp(leg, '-') && strcmp(detail, ['half-unit at 3 decimal(s) against 0.414; ' paper_detail_of('400', '100') '; relative-0.1pct: |0.41 - 0.414| / |0.414|; printed-truncation at 3 decimal(s) against 0.414']), 'compare: the port''s own error alone, paper-n named');
[status, leg, parsed, detail] = V.verify_compare(0.41, '0.414', [], 'plain', 0.001, 'mc-se:paper-n-100', ''); [checks, failures] = chk(checks, failures, strcmp(status, 'DIFFERS') && strcmp(leg, '-'), 'compare: the port''s count empty');
[status, leg, parsed, detail] = V.verify_compare(0.404, '41%', [], 'percent-as-fraction', 0.001, 'mc-se:paper-n-100', 400); [checks, failures] = chk(checks, failures, strcmp(status, 'DIFFERS') && strcmp(leg, '-') && ~isempty(strfind(detail, '3 x 0.001 (reproduced_se_n 400, paper-n 100)')), 'the port''s own error alone through the python step');
[checks, failures] = chk(checks, failures, strcmp(V.verify_cell('x9', 0.41, '0.414', [], 'plain', 0.001, 'mc-se:paper-n-100', '', 400), 'DIFFERS') && strcmp(V.verify_cell('x9', 0.41, '0.414', [], 'plain', 0.003, 'mc-se:paper-n-100', '', 400), 'REPRODUCED'), 'verify_cell with paper-n named');
[status, leg, parsed, detail] = V.verify_compare(0.404, '41%', [], 'percent-as-fraction', 0.002, 'mc-se', 12); [checks, failures] = chk(checks, failures, strcmp(status, 'REPRODUCED') && strcmp(leg, 'port-mc-3se') && ~isempty(strfind(detail, '(reproduced_se_n 12)')), 'se_n through the python step');
[status, leg, parsed, detail] = V.verify_compare(0.404, '41%', [], 'percent-as-fraction', 0.002, 'mc-se', '3 seeds'); [checks, failures] = chk(checks, failures, strcmp(status, 'REPRODUCED') && ~isempty(strfind(detail, '(reproduced_se_n 3)')), 'se_n in words through the python step');
[checks, failures] = chk(checks, failures, strcmp(V.verify_cell('x8', 0.41, '0.414', [], 'plain', 0.002, 'mc-se', '', 3), 'REPRODUCED') && strcmp(V.verify_cell('x8', 0.41, '0.414', [], 'plain', 0.001, 'mc-se', '', 12), 'DIFFERS'), 'verify_cell with se_n');
[checks, failures] = chk(checks, failures, verify.vfy_se_port_own('mc-sd-over-seeds') && verify.vfy_se_port_own('bootstrap:cluster') && verify.vfy_se_port_own('seed') && verify.vfy_se_port_own('mcse-x'), 'port-own heads');
[checks, failures] = chk(checks, failures, ~verify.vfy_se_port_own('bootstrap-cluster') && ~verify.vfy_se_port_own('mc-printed') && ~verify.vfy_se_port_own('mcse') && ~verify.vfy_se_port_own('bootstrapped') && ~verify.vfy_se_port_own('mc-') && ~verify.vfy_se_port_own('se'), 'heads that are not the port''s own');
[status, leg, parsed, detail] = V.verify_compare(0.45, '45%', [], 'percent-as-fraction'); [checks, failures] = chk(checks, failures, strcmp(status, 'REPRODUCED') && strcmp(leg, 'half-unit'), 'percent-as-fraction through python');

% ---- the lines
tabtok = ['0.414' char(9) '(a)' char(10) '"b" \c'];
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_tok('0.414'), '0.414') && strcmp(verify.vfy_tok(''), '-') && strcmp(verify.vfy_tok('less than 20 percent'), '"less than 20 percent"'), 'tokens bare and quoted');
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_tok(tabtok), '"0.414\t(a)\n\"b\" \\c"') && strcmp(verify.vfy_tok(['a' char(13) 'b']), '"a\rb"') && strcmp(verify.vfy_tok(['a' char(1) 'b']), '"a\u0001b"'), 'tokens with control characters in JSON form');
% the one rule of every language's serialiser: bare only when every character is printable ASCII other than the
% double quote and the backslash or a non-ASCII character that is neither whitespace nor a format character; else
% JSON form with \uXXXX for every such character and DEL
tok_ok = true;
for cp = [133 160 8194 8201 8232 8233 8239 8203 65279 12288 173]
  tok_ok = tok_ok && strcmp(verify.vfy_tok(['a' verify.vfy_glyph(cp) 'b']), sprintf('"a\\u%04xb"', cp));
end
[checks, failures] = chk(checks, failures, tok_ok && strcmp(verify.vfy_tok(['a' char(127) 'b']), '"a\u007fb"') && strcmp(verify.vfy_tok('a\b'), '"a\\b"') && strcmp(verify.vfy_tok('a"b'), '"a\"b"') && strcmp(verify.vfy_tok('a b'), '"a b"') && strcmp(verify.vfy_tok([endash '0.25']), [endash '0.25']) && strcmp(verify.vfy_tok(['0.414' verify.vfy_glyph(183)]), ['0.414' verify.vfy_glyph(183)]) && strcmp(verify.vfy_tok([minus '0.189']), [minus '0.189']), 'tokens: the whitespace and format characters and DEL quoted with the escape, other non-ASCII characters bare');
[checks, failures] = chk(checks, failures, strcmp(verify.vfy_one_line(['  a' verify.vfy_glyph(160) verify.vfy_glyph(8232) 'b ' char(9) ' c  ']), 'a b c') && strcmp(verify.vfy_one_line(['a' verify.vfy_glyph(8203) 'b']), ['a' verify.vfy_glyph(8203) 'b']) && strcmp(verify.vfy_one_line('   '), '') && strcmp(verify.vfy_one_line(['x' verify.vfy_glyph(133) 'y']), 'x y'), 'one line: a run of whitespace, ASCII or Unicode, is one space');
% vfy_pyrepr against Python's repr on the token set of tests/pyrepr_expect.tsv (written by tests/pyrepr_expect.py from
% the Python named on its version line, the first line opening '# tokens' after the legal header; the tokens built
% from their code points, the expected repr read from the file,
% none typed here): the quoting rule and every escape form -- \xhh, \uhhhh, \Uhhhhhhhh -- on a control, DEL, a C1
% control, a format character inside and outside the token rule's table (U+0600), a private-use code point (U+E000),
% an unassigned code point, the line and paragraph separators, the ideographic space, a tag character beyond the
% plane, and the printable characters that stay as they are (a space, a middle dot, the minus sign, an emoji)
% the file is read as bytes (fread) and turned into text by vfy_test_from_utf8: under GNU Octave the bytes are kept as
% the char (no decoding; the module's readers, verify.vfy_cps, read UTF-8 bytes), under MATLAB native2unicode, the
% engine's function, decodes them; so a code point above the plane reaches the comparison as verify.vfy_glyph builds
% it (two code units under MATLAB, four bytes under Octave), whatever encoding the engine's line reader assumes
fid = fopen(fullfile(here, 'pyrepr_expect.tsv'), 'r'); pe_bytes = fread(fid, '*uint8')'; fclose(fid);
pe_lines = strsplit(vfy_test_from_utf8(pe_bytes), sprintf('\n'), 'collapsedelimiters', false);
pe_first = ''; pe_header = false; pr_n = 0; pr_bad = {};
for li = 1:numel(pe_lines)
  l = pe_lines{li};
  if isempty(pe_first) && strncmp(l, '# tokens and Python''s repr of each; ', 36), pe_first = l; end
  if isempty(l) || l(1) == '#', continue; end
  if ~pe_header, pe_header = true; continue; end
  f = strsplit(l, sprintf('\t'), 'collapsedelimiters', false);
  tok = '';
  if ~isempty(f{1})
    hs = strsplit(f{1}, ' ');
    for k = 1:numel(hs), tok = [tok verify.vfy_glyph(hex2dec(hs{k}))]; end
  end
  got = verify.vfy_pyrepr(tok); pr_n = pr_n + 1;
  if ~strcmp(got, f{2}), pr_bad{end + 1} = [f{1} ': ' got]; end
end
pr_msg = '';
if ~isempty(pr_bad), pr_msg = [': ' strjoin(pr_bad(1:min(5, numel(pr_bad))), '; ')]; end
[checks, failures] = chk(checks, failures, pr_n >= 40 && isempty(pr_bad) && strncmp(pe_first, '# tokens and Python''s repr of each; unicodedata ', 48), sprintf('pyrepr: %d tokens of tests/pyrepr_expect.tsv against Python''s repr (%d differ%s)', pr_n, numel(pr_bad), pr_msg));
% the ranges the python step prints (`python3 -m tools.verify escaped`), the ones verify.vfy_pyrepr reads: sorted
% disjoint ranges from U+0000-U+001F to U+10FFFF, the space outside them, as many as the line's n= counts
[esc_st, esc_lines] = verify.vfy_python({'escaped'});
esc_line = verify.vfy_py_line(esc_st, esc_lines, 'ESCAPED', 'selftest');
esc_k = strfind(esc_line, ' ranges=');
tab = reshape(sscanf(esc_line(esc_k(1) + 8:end), '%x-%x,'), 2, [])';
[checks, failures] = chk(checks, failures, strncmp(esc_line, 'ESCAPED unicodedata=', 20) && ~isempty(strfind(esc_line, sprintf(' n=%d ranges=', size(tab, 1)))) && size(tab, 1) > 0 && all(tab(:, 1) <= tab(:, 2)) && all(tab(2:end, 1) > tab(1:end - 1, 2)) && tab(1, 1) == 0 && tab(1, 2) == 31 && tab(end, 2) == 1114111 && ~any(tab(:, 1) <= 32 & 32 <= tab(:, 2)), 'pyrepr: the code points Python''s repr escapes, as the python step prints them, read as sorted disjoint ranges from U+0000-U+001F to U+10FFFF, the space outside them');

% the detail every leg function returns is on one line, as it stands on the VERIFY-CELL line: a run of whitespace
% in it, ASCII or the token table's, is one space, whether this reader or the python step read the token (the tab in
% '45\t %' is read here; the thin space U+2009 goes to the python step)
thin = verify.vfy_glyph(8201); nbsp = verify.vfy_glyph(160);
[ol_st, ol_lg, ol_pa, ol_dt] = V.verify_compare(1000.2, ['45' thin '%']);
[~, ~, dt2] = V.verify_printed(45.2, ['45' thin '%']);
[~, ~, dt3] = V.verify_mc(45.2, ['45' thin '%'], 0.1, 'mc-se');
[~, ~, dt4] = V.verify_bound(19, ['less' thin 'than' nbsp '20']);
[~, ~, ~, dt5] = V.verify_compare(45.2, ['45' nbsp '%']);
[checks, failures] = chk(checks, failures, strcmp(ol_st, 'DIFFERS') && strcmp(ol_lg, '-') && strcmp(ol_pa, '45') && strcmp(ol_dt, 'half-unit at 0 decimal(s) against 45 %; relative-0.1pct: |1000.2 - 45 %| / |45 %|; printed-truncation at 0 decimal(s) against 45 %') && strcmp(dt5, 'half-unit at 0 decimal(s) against 45 %') && strcmp(dt2, 'half-unit at 0 decimal(s) against 45 %') && isempty(strfind(dt3, thin)) && strcmp(dt4, ['bound: the reader reads no bound in ''less' char(92) 'u2009than' char(92) 'xa020''']), 'the detail is one line: the python step''s tokens');
ol_tab = sprintf('45\t %%');
[ol_st, ol_lg, ol_pa, ol_dt] = V.verify_compare(1000.2, ol_tab);
[~, ~, dt2] = V.verify_printed(45.2, ol_tab);
[~, ~, dt3] = V.verify_mc(45.2, ol_tab, 0.1, 'mc:400');
[checks, failures] = chk(checks, failures, strcmp(ol_st, 'DIFFERS') && strcmp(ol_lg, '-') && strcmp(ol_pa, '45') && strcmp(ol_dt, 'half-unit at 0 decimal(s) against 45 %; relative-0.1pct: |1000.2 - 45 %| / |45 %|; printed-truncation at 0 decimal(s) against 45 %') && strcmp(dt2, 'half-unit at 0 decimal(s) against 45 %') && strcmp(dt3, 'port-mc-3se: |45.2 - 45 %| <= 3 x 0.1 (reproduced_se_n count not stated)'), 'the detail is one line: a tab and a space in a token this reader reads');
ol_ok = true;
ol_toks = {1.0, ['1' thin '000']; 1.0, sprintf('1 \t 000'); 45.2, ['45' thin '%']; 45.2, ol_tab};
for ol_i = 1:size(ol_toks, 1)
  [~, ~, ~, ol_d1] = V.verify_compare(ol_toks{ol_i, 1}, ol_toks{ol_i, 2});
  [~, ~, ol_d2] = V.verify_printed(ol_toks{ol_i, 1}, ol_toks{ol_i, 2});
  [~, ~, ol_d3] = V.verify_mc(ol_toks{ol_i, 1}, ol_toks{ol_i, 2}, 0.1, 'mc-se');
  for ol_d = {ol_d1, ol_d2, ol_d3}
    ol_c = verify.vfy_cps(ol_d{1});
    ol_ws = (ol_c >= 9 & ol_c <= 13) | (ol_c >= 28 & ol_c <= 32) | ismember(ol_c, verify.vfy_token_table('whitespace'));
    ol_ok = ol_ok && all(ol_c(ol_ws) == 32) && isempty(strfind(ol_d{1}, '  '));
  end
end
[checks, failures] = chk(checks, failures, ol_ok, 'the detail is one line: no whitespace but a single space in any of the three functions'' details');
logf = V.verify_outfile(fullfile(tempname(), 'verify.log')); [checks, failures] = chk(checks, failures, exist(logf, 'file') == 2, 'outfile');
s = {V.verify_cell('x1', 0.4137, '0.414', [], 'plain', [], '', logf), V.verify_cell('x2', 12.5, 'less than 20 percent', [], 'plain', [], '', logf), ...
     V.verify_cell('x4', 0.1194, '0.118', [], 'plain', [], '', logf), V.verify_cell('x5', 1, 'n.s.', [], 'plain', [], '', logf), ...
     V.verify_cell('x6', -0.25, [endash '0.25'], [], 'sign-glyph', [], '', logf), ...
     V.verify_na('x7', 'NONRUNNABLE:SOFTWARE-UNAVAILABLE:toolname', 'the routine''s software', logf), ...
     V.verify_cell('x8', 45, '45%', [], 'plain', [], '', logf), V.verify_cell('x9', 1000, '1,000', [], 'plain', [], '', logf), V.verify_cell('x10', 0, '0', [], 'plain', [], '', logf), ...
     V.verify_cell('x11', NaN, '0.414', [], 'plain', [], '', logf), V.verify_cell('x12', Inf, '0.414', [], 'plain', [], '', logf), V.verify_cell('x13', -Inf, '0.414', [], 'plain', [], '', logf), ...
     V.verify_cell('x14', 0.4137, tabtok, [], 'plain', [], '', logf), V.verify_cell('x15', struct('min', 0.41, 'max', 0.42), '0.414', [], 'plain', [], '', logf)};
[checks, failures] = chk(checks, failures, isequal(s, {'REPRODUCED', 'REPRODUCED', 'DIFFERS', 'DIFFERS', 'REPRODUCED', 'NA', 'REPRODUCED', 'REPRODUCED', 'REPRODUCED', 'DIFFERS', 'DIFFERS', 'DIFFERS', 'DIFFERS', 'REPRODUCED'}), 'cell statuses');
fid = fopen(logf, 'r'); lines = {};
while true
  l = fgetl(fid);
  if ~ischar(l), break; end
  lines{end + 1} = l;
end
fclose(fid);
starts = @(l, p) strncmp(l, p, numel(p));
[checks, failures] = chk(checks, failures, strcmp(lines{1}, 'VERIFY-CELL x1 PASS status=REPRODUCED leg=half-unit port=0.4137 printed=0.414 parsed=0.414 decimals=3 detail=half-unit at 3 decimal(s) against 0.414'), 'line 1');
[checks, failures] = chk(checks, failures, starts(lines{2}, 'VERIFY-CELL x2 PASS status=REPRODUCED leg=bound port=12.5 printed="less than 20 percent" parsed=<20 decimals=- detail=bound: 12.5 <20'), 'line 2');
[checks, failures] = chk(checks, failures, starts(lines{3}, 'VERIFY-CELL x4 FAIL status=DIFFERS leg=- port=0.1194 printed=0.118 parsed=0.118 decimals=3 detail='), 'line 3');
[checks, failures] = chk(checks, failures, starts(lines{4}, 'VERIFY-CELL x5 FAIL status=DIFFERS leg=- port=1 printed=n.s. parsed=- decimals=- detail='), 'line 4');
[checks, failures] = chk(checks, failures, starts(lines{5}, ['VERIFY-CELL x6 PASS status=REPRODUCED leg=half-unit port=-0.25 printed=' endash '0.25 parsed=-0.25 decimals=2 detail=']), 'line 5');
[checks, failures] = chk(checks, failures, ~any(cellfun(@(l) ~isempty(strfind(l, ' REPRODUCED ')) || ~isempty(strfind(l, ' DIFFERS ')), lines)), 'the cell lines carry PASS or FAIL only');
[checks, failures] = chk(checks, failures, strcmp(lines{6}, 'VERIFY-NA x7 reason=NONRUNNABLE:SOFTWARE-UNAVAILABLE:toolname detail=the routine''s software'), 'line 6');
[checks, failures] = chk(checks, failures, starts(lines{7}, 'VERIFY-CELL x8 PASS status=REPRODUCED leg=half-unit port=45 printed=45% parsed=45 decimals=0 ') && starts(lines{8}, 'VERIFY-CELL x9 PASS status=REPRODUCED leg=half-unit port=1000 printed=1,000 parsed=1000 decimals=0 ') && starts(lines{9}, 'VERIFY-CELL x10 PASS status=REPRODUCED leg=half-unit port=0 printed=0 parsed=0 decimals=0 '), 'whole numbers written as their digits');
[checks, failures] = chk(checks, failures, starts(lines{10}, 'VERIFY-CELL x11 FAIL status=DIFFERS leg=- port=NaN printed=0.414 parsed=0.414 decimals=3 ') && starts(lines{11}, 'VERIFY-CELL x12 FAIL status=DIFFERS leg=- port=Inf printed=0.414 parsed=0.414 decimals=3 ') && starts(lines{12}, 'VERIFY-CELL x13 FAIL status=DIFFERS leg=- port=-Inf printed=0.414 '), 'NaN, Inf and -Inf written so');
[checks, failures] = chk(checks, failures, starts(lines{13}, 'VERIFY-CELL x14 FAIL status=DIFFERS leg=- port=0.4137 printed="0.414\t(a)\n\"b\" \\c" parsed=- decimals=- detail=the print ''0.414\t(a)\n"b" \\c'' yields no numeric reading') && ~any(lines{13} == char(9)), 'a token with control characters stays one line');
[checks, failures] = chk(checks, failures, starts(lines{14}, 'VERIFY-CELL x15 PASS status=REPRODUCED leg=half-unit port=0.41..0.42 printed=0.414 parsed=0.414 decimals=3 '), 'a range port value written min..max');
zl = [tempname() '.log']; V.verify_cell('x16', -0, '0', [], 'plain', [], '', zl); V.verify_cell('x17', 0.4137, ['0.414' verify.vfy_glyph(160)], [], 'plain', [], '', zl);
fid = fopen(zl, 'r'); z1 = fgetl(fid); z2 = fgetl(fid); fclose(fid); delete(zl);
[checks, failures] = chk(checks, failures, starts(z1, 'VERIFY-CELL x16 PASS status=REPRODUCED leg=half-unit port=0 printed=0 parsed=0 decimals=0 ') && starts(z2, 'VERIFY-CELL x17 PASS status=REPRODUCED leg=half-unit port=0.4137 printed="0.414\u00a0" parsed=0.414 decimals=3 '), 'a zero of either sign is written 0; a no-break space in a token is quoted with its escape');
refused = false;
try
  V.verify_na('x', 'WHATEVER');
catch err
  refused = ~isempty(strfind(err.message, 'not a token of the Database README'));
end
[checks, failures] = chk(checks, failures, refused, 'verify_na refuses');
good = {'NOT-A-CALCULATION', 'NO-PRODUCING-CODE', 'OUT-OF-SCOPE', 'NONRUNNABLE:PACKAGE-DATA-ABSENT'};
for i = 1:numel(good)
  [checks, failures] = chk(checks, failures, strcmp(V.verify_na('x', good{i}), 'NA'), ['reason ' good{i}]);
end
bad = {'NONRUNNABLE', 'NONRUNNABLE:Other', 'DIFFERS', '', 'NONRUNNABLE:SOFTWARE-UNAVAILABLE:Upper', 'UNLISTED-REASON'};
for i = 1:numel(bad)
  r = false;
  try
    V.verify_na('x', bad{i});
  catch
    r = true;
  end
  [checks, failures] = chk(checks, failures, r, ['refused reason ' bad{i}]);
end
n = V.verify_verdict(logf, logf); [checks, failures] = chk(checks, failures, isequal(n, [7 6 1]), 'verdict from the file');
[checks, failures] = chk(checks, failures, isequal(V.verify_verdict(s), [7 6 1]) && isequal(V.verify_verdict(lines), [7 6 1]), 'verdict from statuses and lines');
fid = fopen(logf, 'r'); last = '';
while true
  l = fgetl(fid);
  if ~ischar(l), break; end
  last = l;
end
fclose(fid);
[checks, failures] = chk(checks, failures, ~isempty(regexp(last, '^VERIFY-VERDICT reproduced=7 differs=6 na=1 total=14 lib=([0-9a-f]{40}|unpinned) at=[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$', 'once')), 'verdict line');
t = regexp(last, ' lib=(\S+) at=', 'tokens', 'once'); [checks, failures] = chk(checks, failures, ~isempty(t) && strcmp(t{1}, V.verify_pin()), 'the verdict line carries the pin');
[checks, failures] = chk(checks, failures, isequal(V.verify_verdict({'VERIFY-CELL a REPRODUCED status=REPRODUCED leg=- port=1 printed=- parsed=- decimals=- detail=', 'VERIFY-CELL a FAIL leg=- port=1 printed=- parsed=- decimals=- detail=', 'VERIFY-CELL a PASS status=DIFFERS leg=- port=1 printed=- parsed=- decimals=- detail=', 'VERIFY-CELL a FAIL status=DIFFERS leg=- port=1 printed=- parsed=- decimals=- detail='}), [0 1 0]), 'the verdict reads the one grammar only');
% one meaning per mark: PASS is REPRODUCED and FAIL is DIFFERS, with or without a cell struct (its recorded status is not compared)
cellrow = struct('value_id', 'c1', 'printed', '0.414', 'printed_parsed', '0.414', 'printed_decimals', '3', 'comparison_class', 'plain', 'reproduced', '0.4137', 'reproduced_se', '', 'reproduced_se_method', '', 'se_n', '', 'status', 'DIFFERS');
mlog = [tempname() '.log'];
V.verify_cell(cellrow, 0.5, [], [], 'plain', [], '', mlog); V.verify_cell(cellrow, 0.4137, [], [], 'plain', [], '', mlog);
cellrow.status = 'REPRODUCED'; V.verify_cell(cellrow, 0.4137, [], [], 'plain', [], '', mlog); V.verify_cell(cellrow, 0.5, [], [], 'plain', [], '', mlog);
fid = fopen(mlog, 'r'); ml = {};
while true
  l = fgetl(fid);
  if ~ischar(l), break; end
  ml{end + 1} = l;
end
fclose(fid);
[checks, failures] = chk(checks, failures, starts(ml{1}, 'VERIFY-CELL c1 FAIL status=DIFFERS ') && starts(ml{2}, 'VERIFY-CELL c1 PASS status=REPRODUCED ') && starts(ml{3}, 'VERIFY-CELL c1 PASS status=REPRODUCED ') && starts(ml{4}, 'VERIFY-CELL c1 FAIL status=DIFFERS '), 'PASS for REPRODUCED and FAIL for DIFFERS whatever the cell struct''s recorded status');
pins = {'VERIFY-CELL t1 CONFIRMED status=pin leg=pin:differs port=0.36 printed=0.414 parsed=0.36 decimals=3 detail=pin=1', 'VERIFY-CELL t2 CONTRADICTED status=pin leg=pin:reproduced port=0.5 printed=0.414 parsed=0.414 decimals=3 detail=pin=0'};
plog = [tempname() '.log']; n = V.verify_verdict([ml pins], plog);
fid = fopen(plog, 'r'); pl = fgetl(fid); fclose(fid);
[checks, failures] = chk(checks, failures, isequal(n, [2 2 0]) && ~isempty(strfind(pl, ' total=4 pin=2 lib=')), 'a scaffold''s pin lines are counted under pin= and in none of the three');
x = verify.vfy_line_read(pins{1}); [checks, failures] = chk(checks, failures, isstruct(x) && strcmp(x.kind, 'PIN') && strcmp(x.mark, 'CONFIRMED') && isempty(verify.vfy_line_read('VERIFY-CELL t1 CONFIRMED status=REPRODUCED leg=half-unit port=0.4137 printed=0.414 parsed=0.414 decimals=3 detail=x')) && isempty(verify.vfy_line_read('VERIFY-CELL t1 PASS status=pin leg=pin:differs port=0.36 printed=0.414 parsed=0.36 decimals=3 detail=x')), 'the two kinds of line are read apart');
pin = V.verify_pin(root);
[gst, gout] = system(sprintf('git -C %s rev-parse HEAD 2>/dev/null', verify.vfy_shquote(root)));
gsha = strtrim(gout);
if gst == 0 && ~isempty(regexp(gsha, '^[0-9a-f]{40}$', 'once'))
  [checks, failures] = chk(checks, failures, strcmp(pin, gsha), 'the pin is the checkout''s head');
else
  [checks, failures] = chk(checks, failures, strcmp(pin, 'unpinned') || exist(fullfile(root, '.PIN'), 'file') == 2, 'the pin without a checkout');
end
plain = tempname(); mkdir(plain);
[checks, failures] = chk(checks, failures, strcmp(V.verify_pin(plain), 'unpinned'), 'pin: unpinned');
pindir = tempname(); mkdir(pindir); mkdir(fullfile(pindir, '.PIN'));
[checks, failures] = chk(checks, failures, strcmp(V.verify_pin(pindir), 'unpinned'), 'pin: a directory named .PIN is no pin file and reads unpinned');
full = '0123456789abcdef0123456789abcdef01234567';
fid = fopen(fullfile(plain, '.PIN'), 'w'); fprintf(fid, '%s\nsecond line\n', full); fclose(fid);
[checks, failures] = chk(checks, failures, strcmp(V.verify_pin(plain), full), 'pin: the first line of .PIN');
setenv('VERIFY_LIB', plain); [checks, failures] = chk(checks, failures, strcmp(V.verify_pin(), full), 'pin: VERIFY_LIB names the root');
fid = fopen(fullfile(plain, '.PIN'), 'w'); fprintf(fid, 'unpinned\n'); fclose(fid);
[checks, failures] = chk(checks, failures, strcmp(V.verify_pin(), 'unpinned'), 'pin: the word unpinned');
% the one rule of the four readers: ASCII spaces, tabs and carriage returns (bytes 32, 9, 13) are stripped at both
% ends of the first line and nothing else; an empty line after that reads as unpinned; the file is read as bytes
pin_bytes = @(b) vfy_write_bytes(fullfile(plain, '.PIN'), b);
pin_bytes([32 double(full) 32 9 10]); p1 = V.verify_pin();
pin_bytes([double(full) 13 10]); p2 = V.verify_pin();
pin_bytes([9 9 10]); p3 = V.verify_pin();
pin_bytes([13 10]); p4 = V.verify_pin();
pin_bytes([32 double('unpinned') 10]); p5 = V.verify_pin();
pin_bytes(double(full)); p6 = V.verify_pin();
[checks, failures] = chk(checks, failures, strcmp(p1, full) && strcmp(p2, full) && strcmp(p3, 'unpinned') && strcmp(p4, 'unpinned') && strcmp(p5, 'unpinned') && strcmp(p6, full), 'pin: a line '' <sha> \t'' reads the sha, ''\t\t'' and '' unpinned'' read unpinned');
badbytes = {[12 double(full)], [239 187 191 double(full)], [11 double(full)], [194 160 double(full)], [227 128 128 double(full)], [0 double(full)], [194 160 double('unpinned')], 12, 11, [194 160], [227 128 128], 0, [239 187 191]};
for i = 1:numel(badbytes)
  pin_bytes([badbytes{i} 10]);
  r1 = '';
  try
    V.verify_pin();
  catch err
    r1 = err.message;
  end
  [checks, failures] = chk(checks, failures, starts(r1, 'VERIFY-PIN-INVALID '), ['pin refused by name: a line of bytes ' sprintf('%02x ', badbytes{i})]);
end
badpins = {'abc', 'v1.2.3', full(1:12), upper(full)};
for i = 1:numel(badpins)
  fid = fopen(fullfile(plain, '.PIN'), 'w'); fprintf(fid, '%s\n', badpins{i}); fclose(fid);
  r1 = ''; r2 = '';
  try
    V.verify_pin();
  catch err
    r1 = err.message;
  end
  try
    V.verify_verdict({});
  catch err
    r2 = err.message;
  end
  [checks, failures] = chk(checks, failures, starts(r1, 'VERIFY-PIN-INVALID ') && starts(r2, 'VERIFY-PIN-INVALID '), ['pin refused: ' badpins{i}]);
end
setenv('VERIFY_LIB', root);
% verify_require: the gate, in a fresh engine under each condition (the stop is printed by name, the status is 97);
% with no interpreter for the subprocess (MATLAB with no `matlab` on the path) each of these checks is a SKIP by name
ran = ~isempty(interp);
[st, out] = vfy_req(interp, root, root); [checks, failures, skipped] = chks(checks, failures, skipped, ran, st == 0 && strcmp(out, root), 'verify_require: the checkout');
[st, out] = vfy_req(interp, '', root); [checks, failures, skipped] = chks(checks, failures, skipped, ran, st == 97 && starts(out, 'VERIFY-LIBRARY-MISSING VERIFY_LIB is not set'), 'verify_require: VERIFY_LIB unset');
[st, out] = vfy_req(interp, fullfile(tempdir(), 'verify_none_m'), root); [checks, failures, skipped] = chks(checks, failures, skipped, ran, st == 97 && starts(out, 'VERIFY-LIBRARY-MISSING ') && ~isempty(strfind(out, 'not a directory')), 'verify_require: no directory');
[st, out] = vfy_req(interp, tempdir(), root); [checks, failures, skipped] = chks(checks, failures, skipped, ran, st == 97 && starts(out, 'VERIFY-LIBRARY-MISSING ') && ~isempty(strfind(out, 'verify_require.m is not a file')), 'verify_require: no library there');
co = fullfile(tempdir(), 'verify_co_m');
if exist(co, 'dir')
  if exist('confirm_recursive_rmdir', 'builtin'), confirm_recursive_rmdir(false, 'local'); end
  rmdir(co, 's');
end
mkdir(fullfile(co, 'tools', 'verify', 'matlab')); mkdir(fullfile(co, 'tools', 'ledger'));
copyfile(fullfile(root, 'tools', 'verify', 'matlab', 'verify_lib.m'), fullfile(co, 'tools', 'verify', 'matlab'));
copyfile(fullfile(root, 'tools', 'verify', 'matlab', '+verify'), fullfile(co, 'tools', 'verify', 'matlab', '+verify'));
copyfile(fullfile(root, 'tools', 'ledger', 'ledger_validate.py'), fullfile(co, 'tools', 'ledger'));
[st, out] = vfy_req(interp, co, co); [checks, failures, skipped] = chks(checks, failures, skipped, ran, st == 0 && strcmp(out, co), 'verify_require: a copy of the checkout');
[st, out] = vfy_req(interp, co, root); [checks, failures, skipped] = chks(checks, failures, skipped, ran, st == 97 && starts(out, 'VERIFY-LIBRARY-MISSING the package on the path is '), 'verify_require: the package on the path is not the one under VERIFY_LIB');
fid = fopen(fullfile(co, '.PIN'), 'w'); fprintf(fid, 'v1.2.3\n'); fclose(fid);
[st, out] = vfy_req(interp, co, co); [checks, failures, skipped] = chks(checks, failures, skipped, ran, st == 97 && starts(out, 'VERIFY-PIN-INVALID ') && ~isempty(strfind(out, 'v1.2.3')), 'verify_require: a .PIN that is not the full commit');
fid = fopen(fullfile(co, '.PIN'), 'w'); fprintf(fid, 'abc\n'); fclose(fid);
[st, out] = vfy_req(interp, co, co); [checks, failures, skipped] = chks(checks, failures, skipped, ran, st == 97 && starts(out, 'VERIFY-PIN-INVALID '), 'verify_require: a .PIN of abc');
fid = fopen(fullfile(co, '.PIN'), 'w'); fprintf(fid, 'unpinned\n'); fclose(fid);
[st, out] = vfy_req(interp, co, co); [checks, failures, skipped] = chks(checks, failures, skipped, ran, st == 0, 'verify_require: a .PIN of unpinned');
vfy_write_bytes(fullfile(co, '.PIN'), [9 9 10]);
[st, out] = vfy_req(interp, co, co); [checks, failures, skipped] = chks(checks, failures, skipped, ran, st == 0, 'verify_require: a .PIN of tabs alone reads unpinned');
vfy_write_bytes(fullfile(co, '.PIN'), [239 187 191 double('unpinned') 10]);
[st, out] = vfy_req(interp, co, co); [checks, failures, skipped] = chks(checks, failures, skipped, ran, st == 97 && starts(out, 'VERIFY-PIN-INVALID '), 'verify_require: a byte order mark before unpinned is refused');
r1 = '';
try
  V.verify_require(tempdir(), false);
catch err
  r1 = err.message;
end
[checks, failures] = chk(checks, failures, starts(r1, 'VERIFY-LIBRARY-MISSING '), 'verify_require without exiting errors by name');
[checks, failures] = chk(checks, failures, strcmp(V.verify_require(root, false), root), 'verify_require returns the root');
u = V.verify_utc(); [checks, failures] = chk(checks, failures, ~isempty(regexp(u, '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$', 'once')), 'utc stamp');
[checks, failures] = chk(checks, failures, abs(V.vfy_rel(1.001, 1) - 0.001) < 1e-12 && V.vfy_rel(2, -4) == 1.5 && V.vfy_rel(0, 0) == 0 && V.vfy_rel(1, 0) > 1e300, 'vfy_rel');

% ---- the ledger
ledger = fullfile(here, 'fixtures', 'case_ok', 'ledger', 'ledger.json');
cells = V.verify_read_cells(ledger);
case_ok_ids = {'t1_c1', 't1_c2', 'txt_share', 't2_c1', 'fig_a', 't3_c1', 't3_c2', 't3_c3', 't3_txt', 't3_c4', 't4_c1', 't4_c2'};
[checks, failures] = chk(checks, failures, isequal({cells.value_id}, case_ok_ids), 'read_cells ids');
[checks, failures] = chk(checks, failures, isequal({cells.exhibit}, {'Table 1', 'Table 1', 'text', 'Table 2', 'Figure 1', 'Table 3', 'Table 3', 'Table 3', 'text', 'Table 3', 'Table 4', 'Table 4'}) && isequal([cells.appearance_index], [1:4 12 5:11]), 'read_cells appearances');
[checks, failures] = chk(checks, failures, strcmp(cells(3).location, 'article:body:p5') && cells(4).printed_decimals == 2 && cells(4).reproduced == bits(2769713770832855, -51) && isnan(cells(2).reproduced) && ~isempty(strfind(cells(2).reproduced_text, 'min')), 'read_cells fields');
[checks, failures] = chk(checks, failures, isfield(cells, 'se_n') && all(cellfun(@isempty, {cells(1:10).se_n})), 'read_cells carries se_n');
mc_cells = V.verify_read_cells(fullfile(root, 'tools', 'ledger', 'summary_fixtures', 'resampling', 'ledger', 'ledger.json'), {'tab1_mc'});
[checks, failures] = chk(checks, failures, numel(mc_cells) == 1 && strcmp(mc_cells(1).se_n, '400') && strcmp(mc_cells(1).reproduced_se_method, 'mc-se'), 'read_cells se_n from the ledger');
[checks, failures] = chk(checks, failures, strcmp(V.verify_cell(mc_cells(1), 0.4137), 'REPRODUCED') && strcmp(V.verify_cell(mc_cells(1), 0.4137, [], [], 'plain', [], '', '', 3), 'REPRODUCED'), 'a cell''s se_n through verify_cell');
[status, leg, parsed, detail] = V.verify_compare(0.41, '0.414', [], 'plain', verify.vfy_num_text(mc_cells(1).reproduced_se), mc_cells(1).reproduced_se_method, mc_cells(1).se_n); [checks, failures] = chk(checks, failures, strcmp(status, 'REPRODUCED') && ~isempty(strfind(detail, '(reproduced_se_n 400)')), 'a cell''s se_n named in the detail');
[checks, failures] = chk(checks, failures, numel(V.verify_read_cells(ledger, {'t1_c1', 'fig_a'})) == 2 && numel(V.verify_read_cells(ledger, {}, 'Table 2')) == 1 && numel(V.verify_read_cells(ledger, {}, '', 'appendix')) == 1, 'read_cells filters');
[checks, failures] = chk(checks, failures, strcmp(V.verify_cell(cells(1), 0.4137), 'REPRODUCED') && strcmp(V.verify_cell(cells(3), 12.5), 'REPRODUCED') && strcmp(V.verify_cell(cells(4), 1.2349), 'REPRODUCED') && strcmp(V.verify_cell(cells(5), 0.42), 'REPRODUCED') && strcmp(V.verify_cell(cells(1), 0.5), 'DIFFERS'), 'cells through verify_cell');
r = '';
try
  V.verify_read_cells(fullfile(here, 'leg_fixtures.tsv'));
catch err
  r = err.message;
end
[checks, failures] = chk(checks, failures, ~isempty(strfind(r, 'S0')), 'a refused ledger is named');
% the rows with an empty printed_parsed read their print: `1,013` as 1013 (the flag class, through the python
% step), the U+2212 print as its negative number; the empty print and the prose print yield no reading (DIFFERS,
% never a stop); the NOT-REPRODUCIBLE row compares all the same
minus = verify.vfy_glyph(8722);              % U+2212 as this engine holds it
[checks, failures] = chk(checks, failures, strcmp(cells(6).printed, '1,013') && isempty(cells(6).printed_parsed) && strcmp(V.verify_cell(cells(6), 1013), 'REPRODUCED') && strcmp(V.verify_cell(cells(6), 1), 'DIFFERS'), 'a cell with an empty printed_parsed reads its print');
[checks, failures] = chk(checks, failures, strcmp(cells(7).printed, [minus '0.189']) && strcmp(cells(7).printed_parsed, '-0.189') && strcmp(V.verify_cell(cells(7), -0.189), 'REPRODUCED') && strcmp(V.verify_cell(cells(7), 0.189), 'DIFFERS'), 'a cell printed with the minus sign U+2212');
[checks, failures] = chk(checks, failures, isempty(cells(8).printed) && strcmp(cells(8).status, 'DIFFERS') && strcmp(V.verify_cell(cells(8), 0.3), 'DIFFERS'), 'a cell with an empty print');
[checks, failures] = chk(checks, failures, isempty(cells(9).printed_parsed) && strcmp(cells(9).status, 'NOT-REPRODUCIBLE') && isnan(cells(9).reproduced) && strcmp(V.verify_cell(cells(9), 0.33), 'DIFFERS'), 'a prose print with an empty printed_parsed');
[checks, failures] = chk(checks, failures, strcmp(cells(10).printed, [minus '0.25']) && isempty(cells(10).printed_parsed) && strcmp(V.verify_cell(cells(10), -0.25), 'REPRODUCED') && strcmp(V.verify_cell(cells(10), 0.31), 'DIFFERS'), 'a U+2212 print read with an empty printed_parsed');
% the two rows whose texts carry double quotes are read as written (the tab-separated file carries every text raw
% and unquoted; the reader splits each line at its tabs): the count `"3" seeds` names no count where `3 seeds` would
% name 3; the print `"0.25"` with its quotes yields no reading where `0.25` would read; the count `a "x"' b` (an odd
% quote, the pair "') is carried as written (the quotes from their codes, char(34) and char(39))
dq = char(34);
sq = char(39);
[checks, failures] = chk(checks, failures, strcmp(cells(11).printed, '0.520') && strcmp(cells(11).printed_parsed, '0.520') && strcmp(cells(11).reproduced_se_method, 'mc-se') && strcmp(cells(11).se_n, [dq '3' dq ' seeds']) && strcmp(V.verify_cell(cells(11), 0.5213), 'REPRODUCED') && strcmp(V.verify_cell(cells(11), 1), 'DIFFERS'), 'a cell whose count text carries double quotes');
[qs1, ql1, qp1, qd1] = V.verify_compare(0.5213, cells(11).printed_parsed, 3, 'plain', verify.vfy_num_text(cells(11).reproduced_se), cells(11).reproduced_se_method, cells(11).se_n);
[qs2, ql2, qp2, qd2] = V.verify_compare(0.5213, cells(11).printed_parsed, 3, 'plain', verify.vfy_num_text(cells(11).reproduced_se), cells(11).reproduced_se_method, '3 seeds');
[checks, failures] = chk(checks, failures, ~isempty(regexp(qd1, '\(reproduced_se_n count not stated\)$', 'once')) && ~isempty(regexp(qd2, '\(reproduced_se_n 3\)$', 'once')), 'the quoted count names no count, the bare one names 3');
[qs3, ql3, qp3, qd3] = V.verify_compare(0.25, cells(12).printed);
[qs4, ql4, qp4, qd4] = V.verify_compare(0.25, '0.25');
[checks, failures] = chk(checks, failures, strcmp(cells(12).printed, [dq '0.25' dq]) && isempty(cells(12).printed_parsed) && strcmp(cells(12).status, 'DIFFERS') && strcmp(cells(12).se_n, ['a ' dq 'x' dq sq ' b']) && strcmp(V.verify_cell(cells(12), 0.25), 'DIFFERS') && strcmp(V.verify_cell(cells(12), 0.31), 'DIFFERS') && strcmp(qs3, 'DIFFERS') && strcmp(qs4, 'REPRODUCED'), 'a print carrying double quotes yields no reading; the bare one reads');

% ---- the row-feeding smoke: every row of case_ok through verify_cell with the stand-in value, no stop, the
% statuses and parsed forms pinned (the bound holds at 1, every other row differs), the SMOKE line last in the
% log; every fixture ledger of the validator; a refused ledger
smoke_log = [tempname() '.log'];
n = V.verify_smoke(ledger, 1, smoke_log, 'case_ok');
[checks, failures] = chk(checks, failures, isequal(n, struct('refused', false, 'cells', 12, 'reproduced', 1, 'differs', 11, 'na', 0, 'stops', 0)), 'smoke over case_ok: the counts');
[sids, sstatus, sparsed, slines] = vfy_test_smoke_rows(smoke_log);
[checks, failures] = chk(checks, failures, isequal(sids, case_ok_ids) && isequal(sstatus, [{'DIFFERS', 'DIFFERS', 'REPRODUCED'} repmat({'DIFFERS'}, 1, 9)]) && isequal(sparsed, {'0.414', '0.414', '<20', '1.23', '0.5', '1013', '-0.189', '-', '-', '-0.25', '0.52', '-'}), 'smoke over case_ok: the statuses and parsed forms');
[checks, failures] = chk(checks, failures, strcmp(slines{end}, 'SMOKE case_ok cells=12 reproduced=1 differs=11 na=0 stops=0') && strcmp(verify.vfy_smoke_line(n), 'SMOKE cells=12 reproduced=1 differs=11 na=0 stops=0') && numel(slines) == 13, 'smoke over case_ok: the SMOKE line');
[checks, failures] = chk(checks, failures, any(~cellfun(@isempty, strfind(slines, ['printed=' dq '\' dq '0.25\' dq dq ' parsed=- decimals=- detail=the print ' sq dq '0.25' dq sq ' yields no numeric reading']))) && any(~cellfun(@isempty, strfind(slines, '<= 3 x 0.002 (reproduced_se_n count not stated)'))), 'smoke over case_ok: the quoted print and the quoted count on the lines');
[checks, failures] = chk(checks, failures, any(~cellfun(@isempty, strfind(slines, ['printed=' minus '0.25 parsed=-0.25']))) && any(~cellfun(@isempty, strfind(slines, 'printed=1,013 parsed=1013 decimals=0'))), 'smoke over case_ok: the U+2212 print and the thousands comma on the lines');
delete(smoke_log);
fx_dirs = dir(fullfile(root, 'tools', 'ledger', 'summary_fixtures'));
for i = 1:numel(fx_dirs)
  lf = fullfile(root, 'tools', 'ledger', 'summary_fixtures', fx_dirs(i).name, 'ledger', 'ledger.json');
  if ~fx_dirs(i).isdir || strncmp(fx_dirs(i).name, '.', 1) || ~exist(lf, 'file'), continue; end
  fl = [tempname() '.log'];
  n = V.verify_smoke(lf, 1, fl);
  [fids, ~, ~, flines] = vfy_test_smoke_rows(fl);
  delete(fl);
  [checks, failures] = chk(checks, failures, n.stops == 0 && ~n.refused && n.cells == numel(fids) && n.cells == n.reproduced + n.differs + n.na && strcmp(flines{end}, verify.vfy_smoke_line(n)), ['smoke over the fixture ledger ' fx_dirs(i).name]);
end
rl = [tempname() '.log'];
n = V.verify_smoke(fullfile(here, 'fixtures', 'case_no_notice', 'ledger', 'ledger.json'), 1, rl, 'nn');
[~, ~, ~, rlines] = vfy_test_smoke_rows(rl);
delete(rl);
[checks, failures] = chk(checks, failures, n.refused && n.cells == 0 && numel(rlines) == 1 && starts(rlines{1}, 'REFUSED nn the ledger validator refuses '), 'smoke over a refused ledger');


fprintf('VERIFY-SELFTEST %s rows=%d pass=%d fail=%d checks=%d failed=%d skipped=%d\n', engine, numel(rows), rows_pass, rows_fail, checks, numel(failures), skipped);
if ~isempty(failures)
  fprintf('FAILED: %s\n', verify.vfy_join(failures, '; '));
  exit(1);
end
