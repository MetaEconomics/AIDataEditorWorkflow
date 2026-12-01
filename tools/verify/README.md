# verify

The verify library: the comparison legs of the README of the companion repository
MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase) as verify scripts call
them, and the `VERIFY-CELL` / `VERIFY-NA` / `VERIFY-VERDICT` lines it prints, in Python, R, MATLAB/Octave and Stata.

Two kinds of code meet in a case folder: the case's own port, which computes the values, and this library,
which says whether a computed value meets a printed one. A verify script imports the library at the pinned
sha, reads the case's `ledger/ledger.json`, computes each cell with the case's code and calls `verify_cell`
once per cell (`verify_na` where the cell has nothing to compute); `verify_verdict` counts the lines at the
end. No per-case helper and no table of cells ships beside the script: the ledger is the record, this
library is the rule.

## Layout

| path | what it is |
|---|---|
| `verify_lib.py` | the Python module and the one oracle of the legs: every leg is decided by calling the functions of `tools/ledger/ledger_validate.py` (loaded from the file beside this package in a checkout, else from `$VERIFY_LIB/tools/ledger/ledger_validate.py`: `leg_holds`, `read_bound`, `bound_holds`, `parse_published`, `print_readings`, `port_se_for_leg`, `validate`), never by a second arithmetic, so a leg holds in a verify script exactly when the validator says it holds on the ledger |
| `__init__.py`, `__main__.py` | the package (`from tools.verify import verify_cell, ...`; `import verify` where it is installed under that name) and the command line `python3 -m tools.verify` (`python3 -m verify` from an install) the other languages call |
| `verify_lib.R` | the R module (base R only): the same functions, arguments and lines; it runs the same under a C locale as under a UTF-8 one (its glyph constants are `\u` escapes, its inputs are declared UTF-8, its lines are written byte for byte) |
| `matlab/verify_lib.m`, `matlab/+verify/` | the MATLAB/Octave module: `verify_lib()` puts the `+verify` package on the path and returns its functions as handles |
| `ado/verify_*.ado`, `ado/vfy_*.ado` | the Stata module: programs with the same option names, their results in `r()` |
| `tests/pyrepr_expect.py` | the script that prints `tests/pyrepr_expect.tsv` from the Python in use (`PYREPR-EXPECT rows=<n>`); the Python selftest asserts the file is what it prints, byte for byte, where the running Python's version line equals the file's; the file opens with the two-line legal header (the SPDX line and the copyright line), the version line (`# tokens ...`) the first line after it |
| `tests/pyrepr_expect.tsv` | the token set every language's selftest pins its `vfy_pyrepr` on, one row per token -- its code points in hex, `repr(token)` as the Python named on the file's version line writes it, a note -- covering a control, DEL, a C1 control, a format character inside and outside the token table (U+0600), a private-use code point (U+E000), an unassigned code point, the line and paragraph separators, the ideographic space, a tag character beyond the plane (`\U000e0001`), the quoting rule's characters (a backslash, each quote, both, a tab, a line feed, a carriage return), the printable characters that stay as they are (a space, a middle dot, the minus sign, U+1F600), the empty token and the refused method tokens of the fixture table; no expected repr is typed in a selftest |
| `tests/leg_fixtures.tsv` | the one fixture table every language's selftest reads: 133 rows of (port value, token, decimals, class, se, se_method, se_n) with the status, leg, parsed form, detail and the whole `VERIFY-CELL` line (under the value_id `fx`) the Python oracle returns, written by `python3 -m tools.verify fixtures --tsv tests/leg_fixtures.tsv` from the module's own calls to the validator, never by hand; what many of its rows pin is listed under *The fixture table* below |
| `tests/fixtures/case_ok/ledger/ledger.json` | a synthetic twelve-cell ledger (generic labels and magnitudes) the ledger reader's tests and the row-feeding smoke read; its rows are listed under *The fixture ledger* below |
| `tests/fixtures/case_no_notice/ledger/ledger.json` | five rows of the same ledger without its top-level `notice`: the validator's S2 refusal, whose text carries backquotes, which every language's reader hands to its error unexpanded |
| `tests/test_verify_lib.py`, `tests/test_verify_lib.R`, `tests/test_verify_lib.m`, `tests/test_verify_lib.do` | the selftests |
| `tests/smoke_ledgers.py`, `tests/smoke_ledgers.R`, `tests/smoke_ledgers.m`, `tests/smoke_ledgers.do` | the row-feeding smoke over a list of ledgers, a test set that runs where each engine is present: one `SMOKE <case> cells=<n> reproduced=<n> differs=<n> na=<n> stops=<n>` line per ledger and `SMOKE-ALL ledgers=<n> stops=<n> refused=<n>` at the end |

### The fixture table

Many rows of `tests/leg_fixtures.tsv` pin, group by group:

- **The count behind the port's own error.** The rows with an `se_n` pin the count the port-mc-3se detail names: 1,
  3, 5, 12 and 400 named as given, `400.0` as 400, `3 seeds` and `7 runs` as their leading number,
  `9007199254740993` as its digits. The row given the float 9007199254740993.0 carries `9007199254740992` in the
  table, the digits of the whole number the double holds, and names those digits. An empty count, a negative count,
  a count in digits that are not ASCII and a description without a leading number are named as `count not stated`.
  Every one of them at the error 0.002 meets the leg.

- **The article's own count.** Thirteen rows at the error 0.001 (twelve with a `paper-n` word, one `mc-se` without
  it) pin it: every one reads DIFFERS on the port's own error alone, the Database README's row. With no `paper-n`
  word (`mc-se`, se_n 400) the detail names the port's count only, `(reproduced_se_n 400)`; with the word
  (`mc-se:paper-n-100` and `mc-sd:batch-means.paper-n-100` at se_n 400, `mc-se:paper-n-100` at se_n empty) the
  detail names the article's count beside it, `(reproduced_se_n 400, paper-n 100)`. The digits name the whole number
  they spell, leading zeros dropped (`paper-n-007` names 7, `paper-n-000100` names 100, `paper-n-000` names 0); a
  word that is not a whole number of ASCII digits (`paper-n-many`, `paper-n-1.5`, `paper-n-1_000`, `paper-n-2.5e3`,
  `paper-n-٣`) and two `paper-n` words (`paper-n-5.paper-n-7`) are not named.

- **The half-unit tie on digit strings of unequal length (four rows):** 0.95 and 0.949 against `1.0`, 49 against
  `1e2`, 0.005 against `0.00`.

- **The legs at a negative decimal (six rows):** 8500000100000000 against `8e15` is printed-truncation at the place
  -15; 8.5e15 against `8e15` and against `9e15` the exact tie; 1.2300001e20 against `1.23e20`; 4.375e30 against
  `437e28` the exact tie at 10^28, the token's digits read as the nearest double; 3.5e23 against `3e23` the tie on
  the shortest digits, the double itself above it.

- **The legs at a large positive-exponent print (three rows):** 3.1e+35 against `3.1e+35` is REPRODUCED on the
  half-unit leg at -34 decimals; 1 against `3.1e+35`, at -34 decimals, and 3.1e+35 against `1`, at 0, are DIFFERS,
  meeting no leg.

- **The half-unit around a printed zero on a tiny port value (two rows):** 2^-1048, written `3.3156184e-316`, and a
  p-value of the order of 1e-299 against `0.000`.

- **The digits-only form of a whole port value (four rows):** 45, 1000, 0, and -0.0 written 0.

- **The leg order (one row):** 1234.9 against `1234` meets both relative-0.1pct and printed-truncation; the order
  names relative-0.1pct.

- **The minus glyphs (six rows):** the minus sign U+2212 read as the minus under `plain`, before a dropped leading
  zero too; an en dash U+2013 and a figure dash U+2012 under `sign-glyph`; a figure dash before a dropped zero under
  `leading-zero`; a figure dash under `plain` not read. The `printed=` field carries the glyph as the ledger wrote
  it.

- **The token rule (ten rows):** a no-break space U+00A0, a thin space U+2009, a narrow no-break space U+202F, a
  next line U+0085, an en space U+2002, a line separator U+2028, a paragraph separator U+2029, DEL and a backslash,
  each written in quotes with the escape; a middle dot U+00B7 bare.

- **The whitespace at a token's ends (six rows):** an en space U+2002, a no-break space U+00A0, an ideographic space
  U+3000, a form feed and a vertical tab before `0.635` under `sign-glyph` are stripped, not read as the minus sign;
  whitespace of the table at both ends under `plain` is stripped.

- **The same strip on the compared fields (four rows):** a no-break space before the method head `mc-se` leaves the
  token port-own; a no-break space, a vertical tab and an ideographic space before a count of 12 leave it named 12.

- **The class name and the method's `:<detail>` read as written (three rows):** `sign glyph` with an inner space,
  and `sign-glyph` with one ASCII space at each end, are no class of the module: an en dash before `0.189` is not
  read under either, as under `plain`, where `sign-glyph` reads it as the minus, and each line differs from the
  class's own row in status, parsed form and detail. `mc-se:paper-n-100` with a trailing space at the error 0.002
  and se_n 400 meets port-mc-3se with the detail `(reproduced_se_n 400)` alone, the `paper-n` word followed by a
  blank being no whole-digits word. In Stata the class and the token are written with their quotes,
  `class(" sign-glyph ")`, `semethod("mc-se:paper-n-100 ")`, so the blanks reach the program.

- **The `token-reading` class on a bare call (one row):** 0.635 against `0.635` with no decimals is DIFFERS,
  `printed_parsed '' is not a number`: the value of record under that class is the recorded `printed_parsed`, never
  the print, and a bare call records none.

- **The bound leg after a numeric reading (six rows):** `<1` and `less than 1` under `sign-glyph` read -1, the
  leading glyph run as the minus, and the bound the print states is met by 0.5, the leg `bound` with parsed `-1`; 2
  against `<1` is a sign flip on every numeric leg and the bound not met, the bound's detail last; the same three
  prints under `plain`, where `<1` yields no numeric reading and the bound alone decides.

- **A refused `reproduced_se_method` token quoted as Python's repr writes it (six rows):** `printed-se:it's` in
  double quotes, `printed\se` with the backslash doubled, a no-break space U+00A0 as `\xa0`, U+0001 as `\x01`, the
  Arabic number sign U+0600 (a format character outside the token table) as `\u0600`, the private-use code point
  U+E000 as `\ue000`.

### The fixture ledger

`tests/fixtures/case_ok/ledger/ledger.json` holds, in order:

- five rows with a recorded `printed_parsed`: a number, a range-valued port value, a bound `<20.0`, numeric strings,
  an approximate print;

- five rows, all but the second with an empty `printed_parsed`, which leaves their reading to the print: a
  REPRODUCED count `1,013` under `flag:convention-reading` (the class the validator keeps `printed_parsed` empty on;
  the print reads as 1013), a REPRODUCED slope printed with the minus sign U+2212 and `printed_parsed` `-0.189`
  under `plain`, a DIFFERS cell whose `printed` is empty (the validator's S12 warning; `vs_print_reason` BUG,
  `status_reason` empty as on every status but NOT-REPRODUCIBLE), a NOT-REPRODUCIBLE prose print (`status_reason`
  NOT-A-CALCULATION, `reproduced` null), and a DIFFERS cell printed with the minus sign U+2212 and no
  `printed_parsed`;

- two rows whose texts carry double quotes, which every reader carries as written (the validator admits a quote in
  `reproduced_se_n` and in `printed`, in no class name and in no method token): a REPRODUCED cell on the port-mc-3se
  leg (`mc-se`, the error 0.002) whose `reproduced_se_n` is `"3" seeds`, a count the leg's detail names as
  `count not stated` (the first word `"3"` is no whole number; `3 seeds` would name 3), and a DIFFERS cell whose
  `printed` is `"0.25"` with its quotes, which yields no numeric reading under `plain` (`0.25` would read), and
  whose `reproduced_se_n` is `a "x"' b`, an odd quote and the pair `"'`.

Each row has its appearances row (`published` the print; the empty print's appearance carries the page's string).

## Functions (Python signatures; R and MATLAB take the same positional arguments; Stata as programs with the same option names)

| function | what it returns |
|---|---|
| `verify_require(root=None)` | the gate a verify script runs before anything else: `VERIFY_LIB` (or `root`) names the Workflow checkout that holds this library, the module imported is the one under it (`tools/verify/verify_lib.py`; R: `verify_lib.R` as sourced; MATLAB: the `+verify` package on the path; Stata: `verify_require.ado` on the adopath), `tools/ledger/ledger_validate.py` is there, and a `.PIN` there (if any) reads as the full 40-hex commit or the word `unpinned` under the one rule of every language (the `verify_pin` row); returns the root as the variable (or `root`) gives it, not normalised -- a symlinked path comes back as written, so a caller comparing it with a resolved path resolves both; Stata returns it with every backslash turned into a forward slash (`r(root)`), nothing else changed; otherwise prints the stop by name -- `VERIFY-LIBRARY-MISSING` (the variable unset, no such directory, no library or validator under it, or a different copy imported: a site-packages install is refused so) or `VERIFY-PIN-INVALID` -- and exits 97 (Python `exit=False`, R `quit = FALSE`, MATLAB `do_exit` false: an error carrying the name instead; Stata: `exit 97` after the display) |
| `verify_read_cells(ledger_path, ids=None, exhibit=None, section=None)` | the ledger's values as `Cell`s (`value_id`, `printed`, `printed_parsed`, `printed_decimals`, `comparison_class`, `reproduced`, `reproduced_se`, `reproduced_se_method`, `se_n` -- the ledger's `reproduced_se_n` -- `status`, `exhibit`, `location`, `appearance_index`), in the ledger's order with each value's first appearance in the validator's reading order; the file is validated first and a ledger failing the validator's structural checks (S0 unreadable, S1 top level, S2 fields, S26 enumeration) is refused by name; `ids` keeps the named values, `exhibit` the values with an appearance in that element, `section` the values with an appearance in that section |
| `verify_printed(port_value, printed_token, decimals=None, cls="plain")` | `(ok, leg, detail)`: the numeric legs in the Database README's order -- half-unit (the bound inclusive: an exact decimal tie is within), relative-0.1pct, printed-truncation, prose-approx (an approximate print only: a hedge in the token, or the class) -- and the first met, the same order `verify_compare` walks; a sign flip meets no leg; the decimals of the half-unit are the token's unless given; in R, MATLAB and Stata a range-valued port value or a token the native reader does not read goes to the Python module (`python3 -m tools.verify printed`), so `verify_printed(0.05, "5%", cls="percent-as-fraction")` reads in every language |
| `verify_bound(port_value, printed_text)` | `(ok, parsed, detail)`: the bound leg by the validator's `read_bound` and `bound_holds`; `ok` is `None` (R: `NA`; MATLAB: `NaN`; Stata: `.`) where the reader reads no bound in the print, and the verify script then declares NA or records the bound as it reads it |
| `verify_mc(port_value, printed_token, se, se_method, se_n=None)` | `(ok, "port-mc-3se", detail)`: within three times the port's own resampling error; the error must be a number above zero and below the magnitude of the print, under a token naming the port's own error (the Database README's families `mc`, `monte-carlo`, `bootstrap`, `seed`, `posterior` with their suffixes and `:<detail>`; `printed-se`, `cluster-se`, `bootstrap-cluster` and the like are refused, the detail quoting the token as Python's repr writes it); `se_n` is the ledger's `reproduced_se_n`, which the detail names; the leg is the Database README's row, the port's own error alone (the validator's `port_se_for_leg`); the quoting, the count and the article's count are set out under *The resampling leg* below |
| `verify_compare(port_value, printed_token, decimals=None, cls="plain", se=None, se_method=None, se_n=None)` | `(status, leg, parsed, detail)`: the legs in the Database README's order -- half-unit, port-mc-3se (where `se` is given; `se_n` as in `verify_mc`), relative-0.1pct, printed-truncation, prose-approx, bound (where the print states one) -- and the first met; `DIFFERS` with leg `-` when none is; the bound leg is the last, asked of the validator's bound reader only where the print can state one: a token of number characters alone (digits, the point, the comma, plus, hyphen-minus, the minus and dash glyphs of the token rule, the whitespace of the table, percent, per mille, round and square brackets, a slash) names no operator phrase and reads no bound, so R, MATLAB and Stata skip the python step on it (this module's own rule, the same in the three; the validator's bound reader returns none on every such token); `parsed` is the number read from the token, the bound's operator glued to its limit (`<20`), or `-`; a port value that is NaN, `Inf` or `-Inf` meets no leg and is DIFFERS, never a stop (in Stata a NaN or a missing value, the extended missing values `.a` to `.z` among them, is the kind `nan` and reads as the fixture table's NaN row does, the detail naming it; the text `Inf` or `-Inf`, which the Stata module holds as no number, is the kind `none`: `DIFFERS` with the detail `the port value is not a number`); a range-valued port value (Python `{"min": a, "max": b}`, R `list(min = a, max = b)`, MATLAB a struct with `min` and `max`, Stata `port(a..b)`) is compared by the validator's range rule, R, MATLAB and Stata handing it to the Python module |
| `verify_cell(value_id, port_value, printed_token, decimals=None, cls="plain", se=None, se_method=None, out=None, se_n=None)` | the status (`REPRODUCED` / `DIFFERS`), after printing the `VERIFY-CELL` line to stdout and to `out` when given; a `Cell` from `verify_read_cells` may stand first in place of `(value_id, printed_token, decimals, cls)`: its recorded `printed_parsed` and `printed_decimals` are then the number of record (the validator's rule: the legs are checked against `printed_parsed`), its `reproduced_se`, `reproduced_se_method` and `se_n` the error where none is given; its recorded `status` is not compared; where the recorded `printed_parsed` is empty (every cell but a REPRODUCED one, and a REPRODUCED cell under a flag class) the print is read under the cell's class, an empty print or a prose print yielding no reading (DIFFERS on the line, never a stop) |
| `verify_na(value_id, reason, detail="", out=None)` | `"NA"`, after printing the `VERIFY-NA` line; the reason is one of the Database README's tokens -- `NOT-A-CALCULATION`, `NO-PRODUCING-CODE`, `OUT-OF-SCOPE`, `NEEDS-ORIGINAL-SOFTWARE`, or `NONRUNNABLE:<label>` with a runnability label -- else the call refuses by name |
| `verify_verdict(lines_or_cells, out=None)` | `(reproduced, differs, na)` after printing the `VERIFY-VERDICT` line with the library's pin (`verify_pin`) and the clock's stamp; this library's `VERIFY-CELL` lines count by their status, the `VERIFY-NA` lines under `na=`, a scaffold's pin lines (`CONFIRMED` / `CONTRADICTED`, `status=pin`) under `pin=` and in none of the three; the argument is a list of lines or of statuses as `verify_cell` / `verify_na` return them, or the path of the log file |
| `verify_smoke(ledger_path, port_value=1.0, out=None, label=None)` | the row-feeding smoke: `verify_read_cells`, then `verify_cell(cell, port_value, out=out)` on every cell in the ledger's order with the one stand-in value, every exception caught, printed as `SMOKE-STOP <value_id> <name>: <text>` and counted, then `SMOKE [<label> ]cells=<n> reproduced=<n> differs=<n> na=<n> stops=<n>` -> `{refused, cells, reproduced, differs, na, stops}`; a refused ledger prints `REFUSED [<label> ]<why>` (refused true, no SMOKE line); a reader failing on a ledger that is not refused is one stop under the value_id `-`. R: `verify_smoke(ledger, port = 1, out = NULL, label = NULL)` over `cells[i, ]` with `tryCatch`; MATLAB/Octave: `verify.verify_smoke(ledger, port, out, label)` over `cells(i)` with `try`; Stata: `verify_smoke, ledger() [port() out() label()]` over `obs(k)` for `k` in `1/_N` under `capture`, the stop named by its code (`SMOKE-STOP <value_id> r(<rc>)`), the counts in `r(cells)`, `r(reproduced)`, `r(differs)`, `r(na)`, `r(stops)`, `r(refused)` and the line in `r(line)`. The statuses on a stand-in value carry no verdict: the smoke tests that the library stops on no row of a ledger the validator accepts |
| `verify_pin(root=None)` | the library's pin: the 40-hex output of `git -C "$VERIFY_LIB" rev-parse HEAD` when `VERIFY_LIB` names a git checkout (Python: subprocess with a 10 s timeout; R: `system2`; Octave: `system`; Stata: `shell` into a tempfile), else the first line of the file `$VERIFY_LIB/.PIN` when it exists (a directory of that name is no file and reads as absent; the name is checked before any read), read under the one rule of the four readers -- the line is read as bytes up to the first line feed, with ASCII spaces, tabs and carriage returns stripped at both ends and nothing else (not a form feed, a vertical tab, U+00A0, U+3000, a NUL or a byte order mark); an empty line after that reads as `unpinned`; what remains must be the full 40-hex commit or the word `unpinned`, and any other line (`abc`, `v1.2.3`, a short form, upper case, a sha or the word behind a form feed, a no-break space or a byte order mark) stops by name, `VERIFY-PIN-INVALID` (Python `PinInvalid`; R `stop`; MATLAB `error`; Stata `exit 97`) -- else the word `unpinned`; the library's own repository root is used when `VERIFY_LIB` is unset, the same three steps (Stata: `verify_pin, [root()]` -> `r(pin)`) |
| `verify_emit(out, line)`, `verify_outfile(path)` | the log writer: `verify_outfile` creates the directory and the file the caller names and returns the path; `verify_emit` appends one line (UTF-8) |
| `verify_utc()` | the stamp `YYYY-MM-DDTHH:MM:SSZ` from the clock |
| `vfy_rel(a, b)` | `\|a - b\| / max(\|b\|, tiny)`, tiny the smallest positive normal double |

A port value (and `se`) is a number or a range of numbers: in Python an `int` or a `float`, or any other
`numbers.Real` -- a numpy scalar (`np.float64`, `np.float32`, `np.int64`) is read at the entry as the int or
float it holds, so the oracle's `is_num` admits it and the line writes its digits (`port=0.4137`, never a repr
such as `np.float64(0.4137)`), and a 0-d numpy array (`np.array(0.4137)`, shape `()`) as its one element read so; a 0-d masked array
(`numpy.ma`) whose element is masked (`np.ma.masked_array(0.4137, mask=True)`, the constant `np.ma.masked`) holds
no value and is not a number: the mask is never looked through to the data under it (`DIFFERS`, `the port value
masked_array(data=--, ...) is not a number`), and one whose element is not masked reads as that element;
a `bool` (Python's or numpy's, a 0-d bool array too), a `decimal.Decimal` (the script hands `float(d)` where that
is what it means), an array of any other shape, a string and `None` are not numbers (`DIFFERS`,
`the port value ... is not a number`, the value named by its repr); `se` and `se_n` are read the same way. The validator's own `is_num` admits a Python `int` or `float`
alone: the read happens in this module, where the value enters; the validator reads ledgers, in whose JSON no
numpy scalar occurs. In R a numeric of length one, in MATLAB a double, in Stata a number the scalar holds. The detail every
function returns is on one line, the same text that stands on the `VERIFY-CELL` line: every run of whitespace in
it, ASCII or the table's below, is one space.

Classes of a printed token (`cls`): `plain` (the validator's plain reader: a sign, a currency mark, grouping
commas, a decimal or leading-dot fraction, plain scientific notation, a percent sign, significance marks, a
bracket wrapper; the minus sign U+2212 is read as the minus, the dash glyphs are not), `sign-glyph` (the print's
leading non-digit glyph run read as the minus sign; the validator's `jpe-sign-glyph`), `leading-zero` (a dropped
leading zero restored before a bare decimal point, and the validator's dash glyphs -- U+2013, U+2014, U+2012,
U+2212, U+02D7, U+FE63, U+FF0D -- read as the minus; the validator's print_glyph_normal), `prose-approx` (a leading hedge -- about, roughly, around, approximately, nearly -- dropped and
the prose-approx leg admitted); a token that opens with such a hedge under `plain` is read as `prose-approx`.

Before any class reader looks at the token's first character, its ends are stripped of the whitespace table
(ASCII whitespace, the information separators U+001C to U+001F, the Unicode whitespace below), the set Python's
`str.strip()` strips, in every language (R `vfy_trim`, MATLAB/Octave `verify.vfy_trim`, Stata the table's
character class): under `sign-glyph` a space of the table before the digits is no sign. The same strip is applied
to every other field the readers compare whose Python reader strips it -- the head of a `reproduced_se_method`
token (the text before any `:`) and the text of a `reproduced_se_n` -- and to nothing else: the method's
`:<detail>` and the class name are read as written (a class with a space at either end is no class of this
module, and the print is read plainly as under any class the module does not name).

Every reader matches the glyphs byte for byte, whatever the session's locale (R: `gsub(fixed = TRUE, useBytes =
TRUE)`; MATLAB/Octave: `verify.vfy_glyph`, the code point as the engine holds a character -- UTF-8 bytes under
Octave, `char(cp)` under MATLAB; Stata: the glyphs from their code points, Mata's `uchar()`, [M-5] uchar()).

The validator's own class names (`en-dash`, `en-dash-minus`, `jpe-sign-glyph`, `percent-as-fraction`,
`unit-word-stripped`) are accepted by the Python module; the R, MATLAB and Stata readers hand a token they do
not read to the Python module, in `verify_printed`, `verify_mc` and `verify_compare` alike. The classes they do
not read include `percent-as-fraction`, `unit-word-stripped`, the `flag:` and `reason:` classes, and
`token-reading`: under `token-reading` the value of record is the recorded `printed_parsed`, never the print
(the Database README's Ledger layout; the validator's `leg_holds`), so a bare call under it, which records no
`printed_parsed`, is DIFFERS (`token-reading: printed_parsed '' is not a number`) in every language, while a
`Cell` of that class is read from its recorded `printed_parsed` under `plain` (the `verify_cell` row).

### The resampling leg (`verify_mc`)

A refused method token is quoted in the detail as Python's repr writes it --
`reproduced_se_method 'printed-se' is not the port's own resampling error`: in single quotes, or in double quotes
where the token holds a single quote and no double quote; a backslash doubled; a tab, a line feed and a carriage
return as `\t`, `\n`, `\r`; a single quote inside single quotes as `\'`; every other code point the running
Python's repr escapes as `\xhh` below U+0100, `\uhhhh` below U+10000 and `\Uhhhhhhhh` above, lower-case hex; every
other character as it is. The escaped code points are those whose `str.isprintable()` is false,
the categories Cc, Cf, Cs, Co, Cn, Zl, Zp and Zs other than U+0020. Python quotes through `repr`; R, MATLAB and
Stata quote through `vfy_pyrepr`, which asks the python step for the ranges of those code points once a session
(`python3 -m tools.verify escaped`, the line `ESCAPED unicodedata=<version> n=<k> ranges=<start>-<end>,...`).

So a control character, DEL, a C1 control, a format character inside or outside the token table (U+0600), a
private-use code point (U+E000), an unassigned code point and a tag character beyond the plane are written the same
way in every language: the set of escaped code points is the running Python's in each. A
Python with another Unicode database escapes a different set of code points -- the difference is code points unassigned, Cn,
in one database and assigned in the other -- and every token of `tests/pyrepr_expect.tsv` and of the fixture table
is chosen inside the set the databases agree on, so the selftests read the same under each.

`se_n` is the ledger's `reproduced_se_n`, the seeds, replications or runs behind the error: a whole number of one or
more, a description, or empty. The Database README sets no minimum on it and nothing is refused on it. The detail
names it as every language's count reader reads it,
`port-mc-3se: |<port> - <parsed>| <= 3 x <se> (reproduced_se_n <n>)`, with `<n>` the whole number -- a string of
ASCII digits carried as its digits (`400`, and `9007199254740993` above 2^53), a float or a numeric string with a
fraction or an exponent (400.0, `"400.0"`, `"4e2"`) as the digits of the whole number the double holds (the float
9007199254740993.0 names 9007199254740992) -- a description's leading run of ASCII digits (`3 seeds` -> 3), or the
words `count not stated` (empty, a description without a leading count, a negative or zero count, a fraction, digits
that are not ASCII; R: `se_n = NULL`; MATLAB: the trailing argument; Stata: `sen()`).

Where the method token's `:<detail>` carries the word `paper-n-<m>` by the one rule of every language, the detail
also names the article's count. The rule: the detail's words split at `.` and `_`, exactly one of them opens with
`paper-n-`, it is the last word with nothing after it to the end of the detail, and its remainder is ASCII digits
and nothing else (`mc-se:paper-n-1000`, `mc-sd:batch-means.paper-n-100`). The digits name the whole number they
spell, leading zeros dropped: `paper-n-007` names 7, `paper-n-000` names 0. `paper-n-1.5`, `paper-n-1_000`,
`paper-n-2.5e3`, `paper-n-many`, a count in digits that are not ASCII, a line break after the digits, a space inside
the word and two `paper-n` words name none. The count is read from the article or the package's own documentation,
never from program code, and the detail names the count and nothing else:
`port-mc-3se: |<port> - <parsed>| <= 3 x <se> (reproduced_se_n <n>, paper-n <m>)`.

## Output lines (one grammar in every language)

```
VERIFY-CELL <value_id> PASS|FAIL status=REPRODUCED|DIFFERS leg=<leg|-> port=<number> printed=<token|-> parsed=<number|op+limit|-> decimals=<n|-> detail=<text>
VERIFY-NA   <value_id> reason=<token> detail=<text>
VERIFY-VERDICT reproduced=<n> differs=<n> na=<n> total=<n> [pin=<n>] lib=<sha|unpinned> at=<utc>
```

One meaning per mark: `PASS` says the port's value meets the print (the status `REPRODUCED`), `FAIL` that it does
not (`DIFFERS`), with or without a `Cell`; the status follows the mark in `status=`, and the fields are the same
under either mark. A scaffold's pin line carries the same fields with its own marks, `CONFIRMED` | `CONTRADICTED`,
and `status=pin`; `parse_verify_line` (Python) reads the two kinds apart (a mark of one kind beside the status of
the other is no line of either), and `verify_verdict` counts only this library's lines under `reproduced=` and
`differs=`, the pin lines under `pin=` (written only when such lines are present). `VERIFY-NA` carries a reason
token of the Database README (`NOT-A-CALCULATION` | `NO-PRODUCING-CODE` | `OUT-OF-SCOPE` |
`NEEDS-ORIGINAL-SOFTWARE` | `NONRUNNABLE:<label>`). `VERIFY-VERDICT`'s `lib=<sha>` is the pin: the 40-hex output of `git -C "$VERIFY_LIB"
rev-parse HEAD` when `VERIFY_LIB` names a git checkout, else the first line of the file `$VERIFY_LIB/.PIN` when it
exists (read as bytes up to the first line feed, ASCII spaces, tabs and carriage returns stripped at both ends and
nothing else; an empty line after that reads as `unpinned`; the full 40-hex commit, never a short form, or the word
`unpinned`; anything else stops by name, `VERIFY-PIN-INVALID`), else the word `unpinned` (the library's own module
path root when `VERIFY_LIB` is unset, the same three steps).

Every number on a line has one serialisation in every language: the shortest decimal that reads
back as the value (the form Python's `repr` prints: in R and MATLAB/Octave decided on the exact decimal digits
of the double alone -- the candidates are the double's exact significant digits rounded half to even to 1 .. 17
digits on the digit vector, the rounding interval the exact digits of the double's half-units on one scale, the
shortest candidate inside it taken by bisection -- never by the engine's reader of decimal text (`as.numeric`,
`str2double`) at any step: the module's rule, so the printed form rests on nothing the reader does; the one
primitive is `sprintf('%.*f')`, which the module requires to write the exact decimal expansion of a double at
the asked precision (correctly rounded at that precision), a requirement the selftests check on 2^-1074 at 1074
fractional digits and on 20,000 doubles pinned against Python's `repr` in each selftest, the band 2^-1000 ..
2^-983 and the subnormals among them), the digits alone on a whole number (`45`, `1000`, `0`, never `45.0`), `0` for a zero of either sign,
`NaN`, `Inf` and `-Inf` for the non-finite doubles, a range as `min..max`, a bound's parsed form as the operator
glued to its limit (`<20`); the prose-approx unit inside a detail is written as the validator writes a float
(`1.0` at zero decimals).

A printed token is written bare only when every character is printable ASCII other
than `"` and `\` (so no space, no control character, no DEL) or a non-ASCII character outside the one table of
every module -- the Unicode whitespace of the Basic Multilingual Plane (U+0085, U+00A0, U+1680, U+2000-U+200A,
U+2028, U+2029, U+202F, U+205F, U+3000) and the format characters of the plane it lists (U+00AD, U+061C, U+180E,
U+200B-U+200F, U+202A-U+202E, U+2060-U+2064, U+2066-U+206F, U+FEFF, U+FFF9-U+FFFB); otherwise it is written in
double quotes in JSON string form -- `\\`, `\"`, `\t`, `\n`, `\r`, `\b`, `\f` by name, `\u00XX` for the other
control characters and DEL, `\uXXXX` for every character of the table, the other characters as they are. The
table alone decides: the plane's other format characters (the Arabic number signs U+0600-U+0605, U+06DD, U+070F,
U+0890, U+0891, U+08E2) and every character beyond the plane, the tag characters among them, are outside the table
and stand bare -- so the line stays one line and
`parse_verify_line` reads the token back; a `detail=` is the last field and runs to the end of the line, every
run of whitespace in it (ASCII or the table's) one space. The selftest of every language compares the whole line
of every fixture row against the table, the ten token rows among them.

## How each language reaches the oracle

- **Python** calls the validator's functions directly (`verify_lib.lv` is the module loaded from
  `tools/ledger/ledger_validate.py` beside the package, else from under `VERIFY_LIB`; it loads on first use, so
  `import verify` and the clock, the log writer, the pin and `verify_require` need no validator, and a leg call
  without one stops by name, `VERIFY-LIBRARY-MISSING`); nothing is re-implemented. A whole port value is handed to
  the validator as an integer, so its details carry the digits alone as the other languages write them.

- **R, MATLAB/Octave and Stata** compute the numeric legs themselves from the Database README's definitions with the
  validator's arithmetic, as follows:

  - *The half-unit leg* by the value printed at the printed decimals (`sprintf` / `%f`: the module requires the
    engine's fixed-point display of a double to be exact at the asked width, and each selftest checks it on the
    listed doubles). In Stata that requirement is placed on doubles below 2^53 in magnitude only: at or above 2^53
    the value is a whole number and its digits are formed from the double's binary decomposition, Mata
    `vfy_dec_whole` -- the double is M * 2^e with M a whole number below 2^53, M's `%21.0f` display doubled e times
    by the digit-string addition, a point and the printed zeros after them; no `%w.0f` display of a double at or
    above 2^53 is read, and the Stata selftest pins the digits of 1e25, 1e26, 3.1e35, 2^53, 2^60 and 1e300 against
    Python's `int(float(x))`. The tie is decided by the exact decimal gap between the shortest read-back digits of
    the two numbers, at or below half a unit of the last printed digit (digit-string arithmetic, the shorter string
    padded with zeros, so no binary double decides a tie: 0.1175 against 0.118 is within, 0.95 against 1.0 is
    within).

  - *The truncation, relative and approximate legs:* the truncation on those digits toward zero; the relative leg at
    0.1 percent; the approximate leg within one unit of the last digit.

  - *The resampling leg* within three times the port's own error under a port-own token, the count behind it
    (`reproduced_se_n`) named in the detail by each language's own reader (R `vfy_se_sweep_name`, Octave
    `verify.vfy_se_sweep_name`, Stata `vfy_se_sweep`). The count is read as every language's reader reads it -- the
    field's ends stripped of the whitespace table above, as the validator's `str.strip()` strips them, then a text
    of ASCII digits carried as its digits, a number or a numeric text with a fraction or an exponent as the digits
    of the whole number the double holds, or a description's leading run of ASCII digits -- else `count not stated`;
    no minimum is applied, none being set by the Database README.

  - *The method token and the class name.* The method token is port-own by its head, the text before any `:`, its
    ends stripped of the same table (the validator's `se_method_port_own` strips the head so; R `vfy_se_port_own`,
    Octave `verify.vfy_se_port_own`, Stata `vfy_se_port_own`); the `:<detail>` and the class name are read as
    written, their ends not stripped, in every language. The fixture rows `sign-glyph` between two ASCII spaces,
    which reads DIFFERS as under no class, and `mc-se:paper-n-100` with a trailing space, whose detail names the
    port's count alone, pin it. A double quote inside a class, a method token or a count is a character of the text
    in every language: the rows with the class `"plain"` written with its quotes, no class of the module, the method
    tokens `printed-se:"x"` and `it's "x"`, refused and quoted as Python's repr writes them, and the count
    `"3" seeds`, which names no count, pin it. A dollar sign, a backtick and the pair `"'` are characters of the
    text in every language too: the rows with the method tokens `printed-se:$S_DATE`, refused and quoted as Python's
    repr writes it, and `` mc-se` ``, port-own by its head, the count `a "x"' b`, which names no count, and the
    class `sign-glyph"'`, no class of the module, pin it.

  - *These texts in Stata.* The Stata programs take `class()`, `semethod()` and `sen()` as typed, [P] syntax's
    `asis`, and drop one pair of outer double quotes themselves, `vfy_asis`, only where the pair encloses the whole
    text as one quoted string, so `class(" sign-glyph ")` is the class with its blanks, `class(plain)` is `plain`,
    `` class(`""plain""') `` is `"plain"` with its quotes and `class("a" b "c")` is `"a" b "c"` as written. The
    user's own option is the one quoted expression such a text is ever part of (`vfy_asis` re-reads that option as
    typed, `macval`, the one text of the one line), and a record's text is read from the data in Mata (`st_sdata`).
    From there on the texts, the details and the lines are read, tested, joined, displayed, written and returned in
    Mata, handed from one program to the next through globals set and read in Mata (`VERIFY_ARG_TOKEN`,
    `VERIFY_ARG_CLASS`, `VERIFY_ARG_SEMETHOD`, `VERIFY_ARG_SEN`, `VERIFY_ARG_ASREAD`, `VERIFY_ARG_TEXT`,
    `VERIFY_ARG_METHOD`, `VERIFY_ARG_ARG`: the callee's `fromglobals` option reads and clears them), and never
    written into a quoted expression of a command line, Mata's st_local and st_global reading and setting a macro's
    contents as they are, [M-5] st_local(), [M-5] st_global().

  - *The article's count.* The resampling leg is the Database README's row, the port's own error alone. Where the
    method token's `:<detail>` carries the word `paper-n-<m>` by the one rule (the detail's words split at `.` and
    `_` and at nothing else, exactly one such word, the last word of the detail, ASCII digits and nothing after
    them, the digits naming the whole number they spell with leading zeros dropped, `paper-n-007` 7; R
    `vfy_se_paper_count`, Octave `verify.vfy_se_paper_count`, Stata `vfy_se_paper_count` (the split in Mata, byte by
    byte) and the validator's `se_paper_count` read it so), the article's own replication count (read from the
    article or the package's own documentation, never from program code), the detail names the count,
    `, paper-n <m>`, and nothing else.

  - *Negative decimals.* At a negative decimal -- the place of the last digit of an exponent print, `8e15` at -15 --
    the value printed at the decimals is the validator's `fixed()` (Python's `round(x, -k)`, which rounds the
    double's exact decimal value half to even and returns the nearest double, then `"%.0f"`), and R, MATLAB/Octave
    and Stata compute the same three steps on the decimal digits (R `vfy_round_pow10`, Octave
    `verify.vfy_round_pow10`, Stata's Mata `vfy_dec_round_pow10`): the whole part of |x| by the engine's `floor()`
    on the double (exact: the whole part of a double is a double), written as digits by the engine's fixed-point
    display under the same requirement (in Stata by `vfy_dec_whole`: the display below 2^53, the binary
    decomposition at or above it, and the rounded double's digits the same way); the digits below the place compared
    against 5 and zeros on digit strings, a fractional part counting above zero, a tie to the even digit; the
    rounded digits followed by zeros read as the nearest double -- in R and Octave by `vfy_nearest`, decided on
    digit vectors, in Stata by Mata's `strtoreal` -- and that double printed with no decimals. The digit comparisons
    decide every step in the three; the engine's `round()` enters in one place in R and Octave, the hint of
    `vfy_nearest`, where it proposes a bracket for the mantissa search that the same digit comparisons check before
    it is used (below).

  - *Reading decimal text.* In R and MATLAB/Octave every reading of decimal text -- a token's digits, a
    `reproduced_se` or `reproduced_se_n` text, the ledger's `reproduced` field, the rounded digits above -- is
    `vfy_nearest` (R) / `verify.vfy_nearest` (Octave): the double nearest the digits, found by bisection over the
    powers of two and over the 52 mantissa bits with every candidate compared to the digits through its exact
    decimal expansion (`sprintf("%.*f")`, the one primitive the printer rests on too), a tie to the even mantissa.
    `as.numeric`, `str2double` and `sscanf` are not called on any of it, and the selftests pin the reader to
    Python's `float()` on 3,000 decimal strings (2,000 random digit strings and 1,000 exact midpoints). An exponent
    beyond the range of a double (`1e2147483648`, `1e-99999999999`) reads as Python's `float()` reads it, `Inf` or 0
    by the sign of the exponent (the range rule on the power of ten of the first digit, applied before any digit
    vector is built).

  - *NaN and the infinities.* A port value that is NaN, `Inf` or `-Inf` meets no numeric leg: a NaN has no sign and
    is named so in the detail (`the port value NaN is not a number and meets no numeric leg`, as the validator names
    it); an infinity of the print's sign fails every leg's arithmetic, one of the opposite sign is a sign flip
    (`the port value -Inf is of the opposite sign to the print 0.414: a sign flip meets no numeric leg`). Where the
    decimals are given, the detail names the number of record at the token's own decimals as the validator does
    (`0.414 (printed_parsed, read as recorded)`).

  - *The python step.* The bound leg (in `verify_compare` the last leg, checked after the numeric legs on a token
    the native reader reads as well: `<1` under `sign-glyph` reads -1 and states a bound), the ledger's JSON, a
    range-valued port value, any token their reader does not read and the code points Python's repr escapes
    (`vfy_pyrepr`) go to the Python module in one shell step --
    `python3 -m tools.verify @<argsfile>` with the repository root on `PYTHONPATH` (R, Octave) or as the working
    directory (Stata), the arguments written one per line to a temporary file (UTF-8; a backslash, a newline and a
    carriage return in an argument as `\\`, `\n` and `\r`), so no token passes through a shell -- whose one output
    line (`BOUND ...`, `PRINTED ...`, `MC ...`, `COMPARE ...`, `ESCAPED ...`, or `CELLS n=<k> tsv=<path>` with a temporary
    tab-separated file) is read back. The root is `VERIFY_LIB` when set, else the repository root found from the
    module's own file path (R: two directories above `verify_lib.R`; Octave: four above the `+verify` package;
    Stata: three above the ado file); the interpreter is `VERIFY_PYTHON` when set, else `python3`.

- **The Stata module's own rules**, stated in its files and pinned by `tests/test_verify_lib.do`:

  - the engine's `round()` is not called on the binary double (`ado/vfy_dec.ado` compares the `%f` display of the
    value with the print and, where that differs, the exact decimal gap of the two digit strings; at a negative
    decimal it rounds the decimal digits in Mata, half to even, the whole part by `floor()`, reads the rounded
    digits with `strtoreal` and displays that double with no decimals);

  - the shortest form of a double is found by widening a `%w.0g` display until `real()` of the display equals the
    value held in the scalar, so `real()` -- the engine's reader of decimal text -- decides the read-back at every
    width, and a token's digits are read by `real()` too (`vfy_parse_token`);

  - every double a leg compares is held in a scalar from the moment it is read (`vfy_dec`, `vfy_leg`,
    `verify_compare`);

  - a loop body sets flags and the verdict is read after the loop (`vfy_se_port_own`, `vfy_se_paper_count`, whose
    words are split at `.` and `_` alone in Mata, byte by byte);

  - the `.PIN` line is read as bytes in Mata (`fread`) and stripped under the one rule;

  - the stamp is taken through the python step from the one clock function every language uses (`verify_utc`);

  - the python step's arguments go through a file, never through shell quoting (`vfy_argfile`, `vfy_python`);

  - the text options `class()`, `semethod()` and `sen()` are taken as typed ([P] syntax's `asis`) and one pair of
    outer double quotes is dropped by the module itself (`vfy_asis`) where the pair encloses the whole text as one
    quoted string (a plain pair with no double quote inside, a compound pair with no `"'` inside), so the content
    reaches the readers as written, its outer blanks and its own quotes included, and the strips above are the only
    strips;

  - a text that may hold a double quote, a backtick, a dollar sign or the pair `"'` -- a printed token, a class, a
    method token, a count, the print as a detail names it, the repr of a refused token, a detail, a `VERIFY-CELL`
    line, a `SMOKE` label, a line of the python step -- stands on the user's own option only, read as typed and
    re-read once by `vfy_asis` in the same `macval` form, the one text of the one line (or on none, read from a
    record in Mata, `st_sdata`), and is never written into a quoted expression of a command line after it. A text on
    a line is macro-expanded as a step of the line's execution (the technical note of [U] 18.3.7 Macro increment and
    decrement functions) and the pair `"'` closes a compound double quote wherever it falls ([U] 18.3.5), so such a
    text is read from its macro and set in Mata (`st_local`, `st_global`: [M-5] st_local(), [M-5] st_global()),
    tested and joined there, returned from Mata (`st_global("r(name)", ...)` after `st_rclear()`, then `return add`,
    [P] return), handed from one program to the next through the globals `VERIFY_ARG_TOKEN`, `VERIFY_ARG_CLASS`,
    `VERIFY_ARG_SEMETHOD`, `VERIFY_ARG_SEN`, `VERIFY_ARG_ASREAD`, `VERIFY_ARG_TEXT`, `VERIFY_ARG_METHOD` and
    `VERIFY_ARG_ARG`, passed from `vfy_pyline` to `vfy_field` and from the line builders to `verify_emit` through a
    global (`VERIFY_PYLINE`, `VERIFY_LINE`), and written to the log with Mata's `fput` ([M-5] fopen()).

    The caller sets those eight globals in Mata; the callee's `fromglobals` option, internal to the module, reads
    each in Mata and clears it, and each of the eight public programs that hand a text on through these globals
    (`verify_cell`, `verify_compare`, `verify_printed`, `verify_mc`, `verify_bound`, `verify_read_cells`,
    `verify_smoke`, `verify_na`) clears all eight at its entry while every internal program clears each of the eight
    it reads, so a callee reads what its caller set and nothing an earlier call left: `verify_cell` to
    `verify_compare`, `vfy_parse_token`, `verify_bound` and `vfy_tok`; `verify_compare` to `vfy_parse_token`,
    `vfy_pyargs`, `vfy_as_read`, `vfy_argfile`, `vfy_leg` and `vfy_pyrepr`; `verify_printed` to `vfy_parse_token`,
    `vfy_pyargs`, `vfy_as_read` and `vfy_leg`; `verify_mc` to `vfy_parse_token`, `vfy_pyargs` and `vfy_leg`;
    `vfy_leg` to `vfy_se_port_own`, `vfy_pyrepr`, `vfy_se_sweep` and `vfy_se_paper_count`; `vfy_pyargs`,
    `verify_bound` and `verify_read_cells` to `vfy_argfile`.

    The tests of emptiness and equality on such a text are Mata's (`strlen`, `==`), the reading of a printed token
    under a class (its ends stripped, the hedge, the glyphs, the pattern of a number) is Mata's too
    (`vfy_parse_token`), and the one macro-to-macro copy is `local x : copy local y` ([P] macro);

  - every line and every stop the module displays is displayed as written: the lines through Mata's `printf` after
    `displayas` ([M-5] printf(), [M-5] displayas(); `verify_emit`), whose output is read as SMCL, with the line's
    braces written as the directives that display a brace (`{c -(}`, `{c )-}`, [P] smcl), so a brace in a printed
    token, a detail, a reason or a refusal text displays as a brace and no run of the line is read as a directive;
    the other stops with `display as error _asis`; and the `.PIN` stop's text (Mata's `errprintf`, [M-5] printf()
    after `displayas("error")`, [M-5] errprintf()), which [M-5] printf() displays with its SMCL directives rendered
    (the entry's example displays `{c |}` and `{hline}` as the rule characters; the display it names as not
    honouring SMCL is the unassigned-expression display), is written with its braces as the directives that display
    a brace (`{c -(}`, `{c )-}`), so a brace in the line or in the path displays as a brace;

  - a recorded `printed_decimals` or `reproduced_se` text is taken only where `real()` of it is not a missing value
    (`missing()`, which holds for the extended missing values `.a` to `.z` too), the port text `.` or `NaN` is the
    kind `nan` (the `verify_compare` row).

  The claim covers the texts listed above; the other options are outside it -- the integer options `decimals()` and
  `obs()`, the word options `id()` and `exhibit()` and the path options are read as Stata reads such options -- and
  the remaining four as follows: `se()` is declared `string` and the module evaluates the text itself as an
  expression (`vfy_leg`), so `se(1/500)` reads 0.002 in Stata where the python step, handed the text `1/500`,
  refuses it as no number; `port()` is read as the number or range text `vfy_port` reads; `ids()` and `section()`
  are read as the words of the option.

- The fixture table `tests/leg_fixtures.tsv` is written by the Python module and read by every selftest, so the R,
  MATLAB and Stata modules are pinned to the oracle row by row -- status, leg, parsed form, decimals, detail and the
  whole `VERIFY-CELL` line; a change of the validator's legs shows there first (the Python test asserts the shipped
  table equals the one the module writes).

## Command line

```
python3 -m tools.verify read-cells <ledger.json> [--ids ID ...] [--exhibit E] [--section S] --tsv <out>
python3 -m tools.verify smoke <ledger.json> [--port <v>] [--out <log>] [--label <name>]
python3 -m tools.verify bound <port_value> "<print>"
python3 -m tools.verify printed <port_value> "<token>" [--decimals n] [--class c]
python3 -m tools.verify mc <port_value> "<token>" --se x --se-method m [--se-n n]
python3 -m tools.verify compare <port_value> "<token>" [--decimals n] [--class c] [--se x --se-method m [--se-n n]]
python3 -m tools.verify utc
python3 -m tools.verify repr <x> [<x> ...]
python3 -m tools.verify escaped
python3 -m tools.verify fixtures --tsv <out>
python3 -m tools.verify @<file>
```

`smoke` is the row-feeding smoke (`verify_smoke`): every cell of the ledger through `verify_cell` with the stand-in
port value (`1.0` unless `--port` gives one; a number or a range), the `VERIFY-CELL` lines on stdout (and appended
to `--out`), every exception caught, printed as `SMOKE-STOP <value_id> <name>: <text>` and counted, then the line
`SMOKE [<name> ]cells=<n> reproduced=<n> differs=<n> na=<n> stops=<n>`; the exit status is 1 where a stop was
counted, 2 on a refused ledger (`REFUSED [<name> ]<why>`), else 0. A library in order prints `stops=0` on every
ledger the validator accepts, whatever the statuses say: the pre-flight of a verify script that is about to feed
the ledger's rows through the library.

A `<port_value>` is a number (`0.4137`, `NaN`, `Inf`, `-Inf`) or a range `min..max`; the two values after
`bound`, `printed`, `mc` and `compare`, and every value after `repr`, are taken as they stand, never read as
options; the value after an option that takes one (`--port`, `--se`, `--se-n`, `--se-method`, `--class`,
`--decimals`, `--out`, `--label`, `--exhibit`, `--section`, `--tsv`) is that option's value whatever its first
character, so `--port -2e-5` and `--se-method -x` read as `--port=-2e-5` and `--se-method=-x` (`--ids` takes a
list and is read by argparse as written). `repr` prints one line per value, `REPR <x> repr=<repr(float(x))> num=<the number as this module writes
it>`: the R and Octave selftests pin their own `vfy_repr` against it on 20,000 doubles. `escaped` prints the line
`ESCAPED unicodedata=<version> n=<k> ranges=<start>-<end>,...`, the inclusive ranges, in lower-case hex, of the code
points whose `str.isprintable()` is false in the running Python, which `vfy_pyrepr` of the other languages reads. `@<file>` reads the
arguments from the file, one per line (the three escapes above), the form the other languages use. Run from the
repository root, with the root on `PYTHONPATH`, as `python3 -m verify` where the package is installed under that
name, or as `python3 <root>/tools/verify/__main__.py`; the program name the help prints follows the form invoked.

## Use in a verify script

One variable finds the library: `VERIFY_LIB`, the Workflow checkout root at the pinned sha (the directory that
holds `tools/`), and nothing else -- never `tools/verify` or the ado directory, and never a relative path. The
runner sets it; a verify script reads it, checks before any import that it names the library (so that an unset
variable stops by name, `VERIFY-LIBRARY-MISSING`, and not with the language's own error on the import line),
imports from under it, and calls `verify_require()` before anything else runs: where the variable is unset or
names no library the stop `VERIFY-LIBRARY-MISSING` is printed and the process exits 97, and where the `.PIN`
there is neither the full commit, the word `unpinned` nor empty (its first line read under the rule of the
`verify_pin` row), `VERIFY-PIN-INVALID`. The library's own python step reads the same variable (the
root it runs `python3 -m tools.verify` from), else the root found from its own file path. The opening lines --
the guard, then the import:

```python
import os, sys                                                                           # Python
lib = os.environ.get("VERIFY_LIB", "")
if not os.path.isfile(os.path.join(lib, "tools", "verify", "verify_lib.py")):
    print("VERIFY-LIBRARY-MISSING VERIFY_LIB=%r names no checkout holding tools/verify/verify_lib.py" % lib); sys.exit(97)
sys.path.insert(0, lib)
from tools.verify import verify_require, verify_read_cells, verify_cell, verify_na, verify_verdict, verify_outfile
verify_require()
```

```r
lib <- Sys.getenv("VERIFY_LIB")                                                          # R
if (!file.exists(file.path(lib, "tools", "verify", "verify_lib.R"))) {
  cat(sprintf("VERIFY-LIBRARY-MISSING VERIFY_LIB='%s' names no checkout holding tools/verify/verify_lib.R\n", lib)); quit(save = "no", status = 97)
}
source(file.path(lib, "tools", "verify", "verify_lib.R")); verify_require()
```

```matlab
lib = getenv('VERIFY_LIB');                                                              % MATLAB/Octave
if ~exist(fullfile(lib, 'tools', 'verify', 'matlab', 'verify_lib.m'), 'file')
  fprintf('VERIFY-LIBRARY-MISSING VERIFY_LIB=''%s'' names no checkout holding tools/verify/matlab/verify_lib.m\n', lib); exit(97);
end
addpath(fullfile(lib, 'tools', 'verify', 'matlab')); V = verify_lib(); V.verify_require();
```

```stata
local vlib : environment VERIFY_LIB                                                   // Stata
capture confirm file "`vlib'/tools/verify/ado/verify_require.ado"
if _rc {
    display as error "VERIFY-LIBRARY-MISSING VERIFY_LIB='`vlib'' names no checkout holding tools/verify/ado/verify_require.ado"
    exit 97
}
adopath ++ "`vlib'/tools/verify/ado"
verify_require
```

The cells, then one call per cell (Python; R: `cells` is a data.frame and `cells[i, ]` a cell; MATLAB/Octave:
`cells(i)` a struct; Stata: `verify_read_cells, ledger(...) clear`, then `verify_cell, obs(#) port(...)` per
observation):

```python
out = verify_outfile("port/verify.log")
for cell in verify_read_cells("ledger/ledger.json"):
    value = compute(cell.value_id)             # the case's own code
    if value is None:
        verify_na(cell.value_id, "NO-PRODUCING-CODE", out=out)
    else:
        verify_cell(cell, value, out=out)
verify_verdict(out, out=out)
```

For Stata user packages, `tools/package_preflight.py` lists the
community-contributed commands a case's scripts invoke and checks the host for them before a run.

Installed beside an interpreter (`pip install .` from the repository root installs `tools/verify` as the package
`verify`, with its R, MATLAB, ado and tests files), the package serves `import verify` for the clock, the log
writer and the pin, and `python -m verify` as the command line; the legs load the validator from the checkout
`VERIFY_LIB` names, and `verify_require()` refuses the installed copy by name: the library runs from the
checkout.

## Selftests

```
python3 -m pytest -q tools/verify/tests          # 217 passed on Python 3.12.3 (the Python `tests/pyrepr_expect.tsv` names); on another Python 216 passed, 1 skipped by name (the expect file's byte comparison)
Rscript tools/verify/tests/test_verify_lib.R     # VERIFY-SELFTEST R rows=133 pass=133 fail=0 checks=258 failed=0 (the same under LC_ALL=C)
octave-cli --norc tools/verify/tests/test_verify_lib.m   # VERIFY-SELFTEST octave rows=133 pass=133 fail=0 checks=242 failed=0 skipped=0
matlab -batch "run('tools/verify/tests/test_verify_lib.m')"   # where MATLAB is present: VERIFY-SELFTEST matlab rows=133 ... (the subprocess checks skipped by name where no interpreter spawns); no result recorded
stata -b do tools/verify/tests/test_verify_lib.do        # where Stata is present: VERIFY-SELFTEST stata rows=133 ...; no result recorded
```

The results above are those of the Python, R and Octave runs. No result of the MATLAB or the Stata selftest is
recorded: the `ado/` module and the MATLAB-only code paths of the MATLAB/Octave module
are not executed by the Python, R or Octave tests, and the Stata do-file, the pin of the `ado/` module, runs only
where Stata is present.

The MATLAB/Octave selftest is one script for both engines (the engine is told by
`exist('OCTAVE_VERSION', 'builtin')`); its `verify_require` checks run the gate in a fresh engine, `octave-cli`
under Octave and `matlab -batch` under MATLAB where `matlab` is on the path -- where no interpreter is found, each
of those checks is printed as `SKIP <name>: no interpreter for a subprocess check` and counted under `skipped=` on
the `VERIFY-SELFTEST` line, never as a failure. The R, MATLAB/Octave and Stata selftests print one line per check,
`VERIFY-SELFCHECK PASS|FAIL <what>` (a tag of the selftests alone: the scaffold's `VERIFY-CHECK` line is another
grammar), so the count-bearing messages (20,000 doubles, 3,000 decimal strings, 1,000 exact midpoints, 3,000
generated cases, each with the number that differ) are printed on a pass as on a failure.

Every selftest reads the same `tests/leg_fixtures.tsv` and asserts, for each of its 133 rows, the status, leg,
parsed form, decimals and detail of `verify_compare` and the whole `VERIFY-CELL` line of `verify_cell`; then:

- the digit arithmetic. The R and Octave selftests pin `vfy_repr` against Python's `repr` on 20,000 doubles -- 5,000
  of ordinary magnitude, 5,000 random bit patterns across the whole range, 5,000 in the band 2^-1000 .. 2^-983,
  5,000 subnormals -- through the python step's `repr`, the pinned doubles built as a whole significand times a
  power of two rather than read from decimal literals -- as is every double a selftest compares with a reader's
  result (`vfy_parse_token`, `vfy_nearest`), in R, MATLAB and Stata: `tests/test_pin_literals.py` reads the three
  selftests and asserts that no decimal literal with a fraction or an exponent stands as the other operand of a
  comparison with a reader's result, printing the count -- and `verify_compare` against the python step on 200
  exponent prints from 1e12 to 1e22 at the half-unit boundary. They pin the reader `vfy_nearest` against Python's
  `float()` through the python step's `repr` on 3,000 decimal strings -- 2,000 random digit strings of 1 to 25
  digits with a point, a sign and an exponent in -60..60, 1,000 exact midpoints between adjacent doubles, which read
  as the even neighbour -- and the hinted bracket of its mantissa search equal to the plain bisection; the fixed
  form at the decimals -1 .. -12 against the validator's `fixed` on 20,000 values in 1e12 .. 1e23; and
  `verify_compare` against the Python module on 3,000 generated (port value, token) cases at exponents -60..60, the
  port value at or beside the half-unit tie of the token's digits, the status, leg, parsed form, decimals and detail
  equal on every case -- the last two through a script the selftest writes and the python step's interpreter runs,
  one process for all the cases;

- the token reader, and each leg function on its own cases (the leg order, the python-step classes, ranges, NaN and
  the infinities, the count readers, the `paper-n` word);

- the lines and their serialisation (the token rule's characters; `vfy_pyrepr` against Python's `repr` on every
  token of `tests/pyrepr_expect.tsv`, the tokens built from their code points and the expected forms read from the
  file, and the ranges the python step prints for `vfy_pyrepr`, sorted and disjoint from U+0000-U+001F to U+10FFFF);

- the NA reasons, the verdict count and the shape of the verdict line;

- the pin's three steps, its whitespace rule (a line ` <sha> \t` reads the sha, `\t\t` and ` unpinned` read
  `unpinned`) and its refusals (`abc`, `v1.2.3`, a short form, upper case, a form feed, a vertical tab, U+00A0,
  U+3000 or a byte order mark before the sha or the word, a NUL; in Stata also a compound-quote closer `"'`, a
  backtick macro form and a line above 4,096 bytes, the line read, stripped and compared in Mata and never expanded
  in a Stata expression, and the sha behind 4,100 spaces read whole);

- `verify_require` under each of its conditions, and the clock stamp;

- the ledger reader on `tests/fixtures/case_ok`: every row through `verify_cell`, the rows with an empty
  `printed_parsed` reading their print -- `1,013` as 1013, the U+2212 print as its negative number -- and the empty
  print and the prose print yielding no reading, DIFFERS and never a stop; the two rows with double quotes in their
  texts read as written -- the count `"3" seeds` reaches the leg's detail as `count not stated`, the print `"0.25"`
  with its quotes yields no reading -- in Python from the ledger itself, in R and MATLAB/Octave from the python
  step's tab-separated file, which carries every text raw and unquoted, and in Stata from the same file imported
  with `bindquotes(nobind) stripquotes(no)`, [D] import delimited, so that no double quote of a text is taken as
  binding a field or stripped from it;

- the row-feeding smoke: `verify_smoke` over `case_ok` with the stand-in value 1 gives
  `SMOKE cells=12 reproduced=1 differs=11 na=0 stops=0` (the bound `<20.0` holds, every other row differs; the
  statuses and parsed forms of the twelve lines are pinned, the log is the output), over every fixture ledger of the
  validator (`tools/ledger/summary_fixtures/*/ledger/ledger.json`) `stops=0` with one line per cell, over
  `case_no_notice` the `REFUSED` line. The Python and R selftests also raise a stop in `verify_cell` and assert it
  is named on a `SMOKE-STOP` line and counted while the loop goes on, and the Python selftest runs the command line
  and `tests/smoke_ledgers.py` over a list.

The R selftest runs the fixture table twice, in the session's locale and under the C locale.

The test set over a list of ledgers: a list file of lines `<case><TAB><ledger path>` (a relative path against the
list's directory; blank lines and `#` lines skipped), then

```
python3 tools/verify/tests/smoke_ledgers.py <list.tsv> [--port <v>] [--out <log>]
Rscript tools/verify/tests/smoke_ledgers.R <list.tsv> [<port>] [<log>]
octave-cli --norc --eval "addpath('tools/verify/tests'); smoke_ledgers('<list.tsv>')"      # or matlab -batch "..."
stata -b do tools/verify/tests/smoke_ledgers.do <list.tsv> [<port>] [<log>]
```

each printing, per ledger, the `VERIFY-CELL` lines and one `SMOKE <case> cells=<n> reproduced=<n> differs=<n>
na=<n> stops=<n>` line (a refused ledger `REFUSED <case> <why>`), then `SMOKE-ALL ledgers=<n> stops=<n>
refused=<n>`, and ending with status 1 where a stop was counted. The four scripts print the same lines over the same
list.

## Rules the module obeys

Public text only: the legs are the Database README's definitions, the Python oracle is the validator's own
code, and the other languages state their arithmetic in their own files. Each of the four modules has a selftest
that pins every row of the one fixture table and exercises every function the module exports. No case material
is in the tree: the fixtures are synthetic magnitudes with generic labels. A verify script imports
the library at the sha of the head that ships it.

## License

MIT License. Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
Third-party components keep their own licenses (THIRD_PARTY.md).
