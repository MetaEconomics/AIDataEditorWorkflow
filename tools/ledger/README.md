# ledger

Tools for a case folder's `ledger/ledger.json`: the shipped record of every value checked and every runtime measured,
laid out as the `## Ledger layout` section of the README of the companion repository MetaEconomics/AIDataEditorDatabase
(https://github.com/MetaEconomics/AIDataEditorDatabase) specifies it (the vocabulary of record).
They assemble the ledger from fragments, validate it against that layout and against the case's
`card/database.md`, and derive that card and the findings Summary from the ledger alone by one chain function
(WORKFLOW.md 7.2: every card cell outside the six source/archive rows is the ledger's), so that a card cell and its
evidence never part.

The ledger holds one top-level `notice` string (the text stating the record's licence, written on every ledger: the
validator's S2 refuses a ledger without it and checks only that it is a string; `ledger_writer.py` writes it first,
the text its `--notice` option gives, empty when none is given) and three normalized tables, each a JSON array:

- `values`: one row per value stated in the article or its online appendix that a reader would expect the authors
  calculated by code, with its `status` -- `REPRODUCED`, `DIFFERS`, `NOT-REPRODUCIBLE`, `NONRUNNABLE:<label>` or
  `IN-PROGRESS` -- the leg a REPRODUCED value met (`comparison_leg`), the reason a DIFFERS value records
  (`vs_print_reason`), the port's uncertainty (`reproduced_se`, `reproduced_se_method`) and the engine columns
  (`engine`, `engine_release`, `engine_value`, `engine_se`, `engine_value_source`, `port_vs_engine_reason`);
- `appearances`: one row per printed occurrence of a value, in the total order (doc, section, page, seq);
- `alternatives`: one row per sensitivity, improvement or extension variant tried.

A secondary-analysis row whose base is not a row in `values` lives in the sibling working file
`ledger/alternatives_unanchored.json` instead (WORKFLOW.md 7.0); the validator reads there a `notice` and `rows`, each row the
alternatives fields plus `base_value_id` and `why_unanchored`, names the file when present and does not check its rows. A ledger may also carry the
optional `enumeration` array (the frozen enumeration of the article's printed values, rows of exactly `location` /
`printed` / `value_id` / `kind`, checked by S26).

The three modules carry the README's token lists, with the additions of this workflow's own that WORKFLOW.md 7.0
defines, in one `VOCABULARY` block (its source named as `Database README, section Ledger layout`, printed by the S17
message that refuses a token outside the layout; byte-identical in the three files, which the selftest checks); a key
outside its table and a vocabulary cell holding anything but a token of the layout are refused by name (S2, S17).

## Install and use

Plain Python 3, standard library only; nothing to install. Run the scripts from the repository root (or vendor the
`tools/ledger/` folder beside a case tree: `gen_database_md.py` is located beside the validator).

```
python3 tools/ledger/ledger_writer.py <case_dir> [--notice TEXT]   # assemble the ledger; its `notice` is TEXT, empty without the option
python3 tools/ledger/ledger_validate.py <case_dir>   # the gate: VALID or INVALID
python3 tools/ledger/ledger_validate.py --chain-only <case_dir>   # S20-S22 alone
python3 tools/ledger/ledger_validate.py --selftest   # 1950 chain fixtures, exit 0
python3 tools/ledger/gen_database_md.py --stdout <case_dir>      # the derived card
python3 tools/ledger/gen_database_md.py --summary <case_dir>     # the 7.1 Summary block
python3 tools/ledger/gen_database_md.py --summary tools/ledger/summary_fixtures/untested   # on a shipped fixture
python3 tools/ledger/selftest.py                     # 3146 checks, exit 0
python3 tools/ledger/bound_grid.py                   # the bound reader's oracle grid, 233015076 cells, exit 0
```

`ledger_validate.py` exits 0 iff it finds no error and prints VALID or INVALID with one line per finding (`--json`
for the machine form). Reporting VALID is part of WORKFLOW.md's final self-check (7.6): a case is not done while its
ledger fails the gate. The writer is a convenience, not a requirement; a ledger produced any other way must pass the
same validator. `gen_database_md.py` touches nothing under the case folder without `--write`.

## Modules

### `ledger_writer.py`

Assembles `<case>/ledger/ledger.json` from `<case>/work/ledger_sources/*.json` (sorted filename order, later wins by
id; `rename_values` / `drop` overlays). It writes the top-level `notice` first (the text `--notice` gives: the
record's licence statement as its publisher words it; empty by default, so the tool states no licence for anyone's
record), fills an omitted field with the README's `otherwise` value and `printed` from the first appearance,
canonicalizes the ordering, cuts a running-text excerpt in `detail` or `label` to the printed token and five words on
each side (a side of up to seven words is kept whole), and writes an alternative's `machine` as the fragment gives it.
It refuses rows carrying internal-infrastructure strings, a field outside their table, a token outside the layout in a
vocabulary cell, a free-text cell opening with the marker form (a status written as text), or no `status`, and never
replaces a populated or unreadable ledger with an empty assembly.

### `ledger_validate.py`

The gate. Options: `--chain-only`, `--selftest`, `--json`, `--quiet`.

- Schema checks S1-S17 and S23-S28:
  - S2, the README's field set in the released form of the Database ledgers: a values row carries the fields it fills, only
    `value_id` and `status` required, an order other than the README's warned once per ledger and table, null string cells
    empty, numeric strings in values rows read as numbers, any key outside the table refused by name;
  - S16, the vocabulary of record field by field: status, label, status_reason (one of NOT-A-CALCULATION,
    NO-PRODUCING-CODE, OUT-OF-SCOPE, NEEDS-ORIGINAL-SOFTWARE, on NOT-REPRODUCIBLE cells only), original_runnability,
    the uncertainty columns, leg, class, printed_parsed, printed_decimals, reason tokens, engine columns;
  - S17: a token outside the layout refused by name in a vocabulary cell, and the marker form opening a free-text cell
    (a status written as text) warned;
  - S12, the status against the print: `printed` the first appearance's string, a REPRODUCED cell's named leg holding,
    a DIFFERS cell meeting no leg;
  - types, key uniqueness, referential integrity both ways, orphan values, year-range tails, figure-reading prose in
    `published`, the optional enumeration block's rows, the range form under the indeterminacy clause S11, timing
    rules.
- Consistency checks C1-C8 against `card/database.md`: the `earliest_*` selections, the exercise champions, the print
  contract under the leg the champion row names and the tolerance fence, the extension pairing; a booked cell the
  ledger does not derive, or derives otherwise, is an error.
- The inference-chain checks S20-S22: every card cell outside the six source/archive rows derived by the chain
  function from the ledger alone -- a non-blank cell the ledger does not derive an S20 error, a cell that differs from
  its derivation or from the `findings.md` statement of record an S21 error, a statement read as the cross-check and
  never a fill -- and evidence never homed in a write-up file, S22.

### `gen_database_md.py`

The chain function. Options: `--stdout`, `--write`, `--summary`, `--summary-nodetail`, `--sidecar-dir`, `--all`, `--cases-root`.

- It derives `card/database.md` from `ledger/ledger.json` alone (`card/findings.md` read as the cross-check; the six
  source/archive rows, case metadata the ledger does not carry, read from its statements).
- It derives the findings card's 7.1 Summary: coverage over distinct reported values -- verified / failed / blocked /
  untested, each a count of statuses, a NONRUNNABLE value under a limit of this project (SOFTWARE-UNAVAILABLE:<name>,
  COMPUTE-TOO-HIGH) on a row the package does not declare not runnable counted untested and never the
  `earliest_nonrunnable` anchor, which the package-fact labels on values declared runnable set, a NOT-REPRODUCIBLE
  value under OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE (a limit of this project) on such a row counted untested too,
  open as `reproduction_status` holds it, and either row, or an IN-PROGRESS row, under `declares_runnable` no counted
  blocked, the declaration governing -- and the discrepancy tally by class.
- `reproduction_status` in the Database README's domain (complete / package-gated / incomplete), read from the
  appearance-named values rows -- the values an appearance in abstract, introduction, body or appendix names, this
  workflow's reading of the README's scope. A package-undocumented exclusion is a NONRUNNABLE:PACKAGE-DATA-ABSENT or
  NONRUNNABLE:PACKAGE-CODE-ABSENT cell or a NOT-REPRODUCIBLE cell with `status_reason` NO-PRODUCING-CODE on a row the
  package declares runnable, the same rows under `declares_runnable` no a package-documented one, an OUT-OF-SCOPE or
  NEEDS-ORIGINAL-SOFTWARE row the package does not declare not runnable open -- the chain function names no exclusion
  class for either, so the field is incomplete and the 7.1 Summary counts the row untested, not blocked; under
  `declares_runnable` no the declaration governs and the row is a package-documented exclusion, counted blocked -- and
  a NOT-A-CALCULATION row counting for nothing; an empty domain leaves it incomplete, never complete.
- `declares_runnable` from the values rows' own declarations (yes where any row is declared runnable, no where every
  row carries no: WORKFLOW.md phase 1, a declaration gating only some values leaves the package-level field yes),
  `earliest_rundifference_published_full` from the anchoring row's `logged` string, and `extension_found` /
  `extension_type` from the ledger's extension rows (the earliest row's nature, typed or not).
- The status readers and the comparison legs (`leg_holds`, `differs_consistent`, one text with the validator's twins),
  the printed-champion rule, the stated-number and label rules for print anchors, the eligibility predicate, the
  sidecar of everything kept out of a cell.

### `selftest.py`

Builds a synthetic case, assembles and validates its ledger, then runs the negative controls the validator must catch
(among them the field set, every field of the vocabulary, a vocabulary cell holding a token outside the layout, the status
against the print, S20-S22, printed champion, eligibility, baseline runtime, the 7.1 Summary emitter), the
vocabulary pins and the count-cell check against this README.

### `bound_grid.py`

The oracle grid of the bound reader: every print of operator phrase x negation x inclusion x number form x trailer,
and the symbol form x number form x trailer (233,015,076 cells, each a distinct print, a (number form, trailer) pair
whose composed text repeats an earlier pair's listed once), each with the reading it is owed computed from the rule
tables and never by the reader. It prints the cell count and the mismatches, exit 1 on any; `--stride N` reads every
N-th cell, `--shard K/N` the cells whose index is K modulo N (for N processes side by side), `--both` runs the chain
function's reader too; the selftest reads every 1009th cell.

The axes carry these forms:

- the trailers carry the forms that stand -- a citation, a year, a column, a count, a level, a footnote mark, a unit
  word -- the second numbers that refuse: a rate, a multiplier or power word, a connective of any kind before a
  number, a comma list, a range, a worded number of the stated list, a fraction or Roman numeral glyph, a second limit
  inside a citation's designator list after a comma or a conjunction under the citation rule, and a negation marker
  after the limit, and a first word outside the closed after-word list;
- the number forms carry the multiplier abbreviations that refuse, after one space and after wider runs of whitespace;
- the negation forms carry the contraction under sixteen apostrophe glyphs, under a run of four, in capitals,
  capitalised, and written apart from its stem, and the names that end in a stem;
- the trailers carry the second limits that carry a mark (the symbol categories Sm, Sc, So and Sk, the glyph list, the
  ordinal indicators), the opening brackets of the Ps class and the quotes of the Pi class, a quoted bracket, the
  colon, the final quotes, bullets, hyphen glyphs, the horizontal bar, the degree look-alikes, the dotted
  abbreviations and the introductions of any content and length before a reference label, the labels with dotted
  sub-numbers and trailing points (`Table A.1`, `Appendix B.2`, `Table IV.`, `Section 3.2.1`) after a list member and
  after the limit alone, the second numbers after any punctuation or opener, the sentence marks of the closed list
  after a list member (`!`, `?`, `。`, `，`, `：`, `﹔`, `¿`, `؟`, `】`, `»`) and the other punctuation characters there
  (`#`, `##`, `@`, `%`, `*`, `&`, `/`, `\`, a straight quote, `§`, `†`, an ellipsis, the Po look-alikes `٪`, `⁎`, `⸸`,
  `‵`, a bullet or `&` before a unit word), the Oxford comma as a join, a label's own trailing point as its sentence
  point (`3b.`, `3B.`, `A3b.`, `IV.`), a superscript or subscript digit standing apart, a bracketed year citation
  after a label, the bracketed citation and the reference phrase after a last member that read no bound, and the
  Format characters before an abbreviation.

### `summary_fixtures/`

Six synthetic ledgers in the README's shape, assembled by `ledger_writer.py` and laid out as case directories
(`blocked`, `nonrunnable`, `untested`, `resampling`, `two_step_rounding`, `unit_word`), each with the Summary block
the emitter derives from it; the first four are VALID under `ledger_validate.py`, the two class fixtures carry control
rows the validator refuses by design (S12 / S16), and the selftest pins both verdicts.

## Running the tests

Selftest: 3146 checks (python3 tools/ledger/selftest.py)

Chain fixtures: 1950 (python3 tools/ledger/ledger_validate.py --selftest)

Both exit 0 on success and print one line per check. In `ledger_validate.py`,
`--selftest` runs 1950 synthetic chain fixtures, one named condition each; the fixture tree is written under the
temporary directory and removed when the run ends. The conditions include:

- a DIFFERS value that decides a cell, a REPRODUCED value whose leg holds or does not;
- a DIFFERS value refused on each leg it meets and one standing beside it;
- refused print classes under the flagged class;
- the comparison legs over starred, middle-dot, exponent and unit-word prints;
- the bound leg under each minus glyph and its `printed_parsed` cross-check (the sign compared exactly, the magnitude
  within 1e-12 relative to the print's limit, an exact zero exactly), and under it:
  - a sign glyph followed by spaces and then the digits read as the sign, a dropped leading zero read, a comma between
    digit groups of three read as a thousands separator and a comma group with a leading zero reading nothing,
    thousands groups joined by a comma or a space read as one number, a trailing point before an exponent letter part
    of the number, a multiplier word read as part of the limit;
  - a trailer of the closed list after the limit -- a sentence's comma, point, bracket or quote, `***`, `†`, `pp`, an
    em dash used as punctuation, a citation, a count, a level, a year, a column, a footnote mark, `e.g.`, a hyphenated
    unit word -- never unreading it;
  - the word form read by its grammar -- a negation before the operator phrase, in its plain, contracted,
    auxiliary-bearing and adverb-bearing forms, reading the complement, a negation marker of the closed list the
    grammar does not consume, before or after the phrase, refusing the print, an inclusion mark before or after the
    phrase making a strict phrase inclusive;
  - an exponent or a power of ten read whole as the limit (a minus glyph in the exponent read as its sign), a run
    after the digits that the reader refuses leaving the print unread, a limit outside the double's range refused;
  - a second number anywhere after a whole limit -- a rate, a multiplier or power word, a connective of any kind
    before a number, a comma list, a range, a worded number, two limits in any mixture of word and symbol forms --
    read as no bound;
  - any character other than the README's minus glyphs, `-`, `+` and a space before the digits leaving the print
    unread;
  - and a REPRODUCED cell on the bound leg whose print the reader does not read, beside a `printed_parsed` with no
    operator and limit, refused by name -- neither text states a bound, so the leg cannot be checked -- while beside a
    recorded `<op><limit>` the recorded bound is the one checked;
- the two-step rounding;
- the tolerance fence and comparator;
- printed champions;
- eligibility;
- the inference chain from the ledger alone (a findings statement of `declares_runnable`, of an eligibility call, of
  an `earliest_*` cell or of the run-difference's full value fills no cell);
- baseline runtimes;
- the C8 extension pairing;
- S24 / S25 warnings;
- tokens outside the layout and the marker form (S17);
- the field set.

`selftest.py` ends with the count-cell check: the two rows above, the `--selftest` clause in this section, the counts
after `#` in the usage block and the cell count of `bound_grid.py` wherever this file names it must each name the
totals of the run that reads them, so a change in a suite's or the grid's size is made here in the same commit.

## Basis

The tools implement the Database README's `## Ledger layout` section (the vocabulary of record) and WORKFLOW.md phases
7.1-7.2: the per-article field table of 7.2 and the inference chain it states; the check numbers (S0-S17, S20-S28,
C0-C8) are this tool's own. Where the README leaves a reading to the tool, the module states it as its own rule in its
docstring:

- `engine_value_source` admitted as a field (the README's reason table names it);
- `printed_decimals` negative for an exponent print;
- the glyph classes read as a minus sign before the digits;
- `token-reading` read from `printed_parsed`;
- the two-step rounding searched over one intermediate precision;
- the range form admitted on an info line;
- the half-unit leg inclusive of an exact tie (a difference of exactly half a unit meets the leg);
- the relative-0.1pct leg tried on deterministic and stochastic ports alike;
- every leg readable from a DIFFERS row held against it (half-unit, printed-truncation, port-mc-3se, relative-0.1pct,
  prose-approx where the print is an approximate statement, bound, qualitative; a row no leg can be read from stands
  on an info line) except, on a cell classed `two-step-rounding`, the prose-approx leg (a two-step gap meets it by
  arithmetic; the README's own exception reaches no further than 0.1 percent of the print: within it the
  relative-0.1pct leg holds whatever the comparison's head said);
- a sign flip against the port refused on every numeric leg (the README's plain-class rule); the bound leg is met when
  the value satisfies the bound as printed, in its direction and strictness, the README's bound rule, the limit's sign
  read through the same minus glyphs as a numeric print, and the word form read by the grammar of the next section;
- the port-own heads of the port-mc-3se leg read from the README's list, which is the family tokens with their
  examples (the mc family: `mc`, `mc-se`, `mc-sd`, `mcse-*`, with `mc-sd-over-seeds` and `mc-sd:batch-means` as
  examples; `monte-carlo`; `bootstrap` with `bootstrap-se`; `seed` with `seed-sd`, `seed-draws`,
  `seed-replication-sd`, `seed-variation`, `seed-spread-sd` and the like; `posterior` with `posterior-sd`; each with
  any `:<detail>` suffix): a head is port-own when it is a family token, or a family token, `-` and a suffix whose
  first word is none of the excluded words (printed, regression, cluster, robust, delta-on-printed, t-stat) -- the
  suffix rule is the validator's reading of the README's "and the like" and of its excluded words, so
  mc-sd-over-seeds, seed-replication-sd and mc-bootstrap-cluster are port-own and mc-printed, mc-delta-on-printed,
  bootstrap-printed-se, bootstrap-cluster, mc-cluster, mc-regression and mc-t-stat are not (a cluster bootstrap is
  written `bootstrap:cluster`, the detail);
- the README's excluded heads (printed, regression, cluster, robust, delta-on-printed, t-stat, and its analytic
  examples printed-se, cluster-se, robust-se, delta) refused as whole tokens;
- the port-mc-3se leg's error read as the port's own Monte Carlo spread of the statistic compared over the
  `reproduced_se_n` seeds, replications or runs, the count named on the leg line (an integer, or a description's
  leading whole number; `count not stated` otherwise) with no minimum, as the README's rows set none;
- the article's own replication count, where the method's detail states it (the word `paper-n-<m>`: the detail's words
  split at `.` and `_`, exactly one of them starting `paper-n-`, that word the detail's last, `<m>` one or more ASCII
  digits with nothing after them, naming the whole number they spell with leading zeros dropped --
  `mc-se:paper-n-100`, `mc-sd:batch-means.paper-n-100`, `paper-n-007` names 7; `paper-n-1.5`, `paper-n-many`, digits
  that are not ASCII, a trailing line break and two `paper-n` words name none -- read from the article first and the
  package's own documentation second, never from its program code), is named on the leg line and enters no arithmetic;
- the hedges of the prose-approx leg the README's five words;
- the fields of a row written in another order than the README's table's warned once per ledger and table;
- `engine_release` checked as the form `<software> <version>` beside `engine`;
- the top-level `notice` required (S2) as a string, its wording not checked.

There is no statistical engine behind them and nothing is checked against one: correctness rests on the synthetic
selftests, in which most rules have a positive fixture and a negative control that must trip, and on the validator and
the chain function sharing one copy of most readers they both use (the selftest asserts source equality of most of the shared
functions), so that a card and its ledger are judged by one oracle.

### The bound leg's word form

One grammar reads the word form,
`[negation [to] [be | being | been] [adverb [adverb]]] [inclusion] operator-phrase [or equal to] limit`: the phrase
states `<`, `>`, `<=` or `>=`, an inclusion mark before the phrase (`at or below`, `equal to or less than`,
`equal or above`) or after it (`less than or equal to`) makes a strict operator inclusive, and a negation the grammar
consumes, not directly after `or` or a number and a conjunction, reads the complement (`not less than`, `no more than`, `does not exceed`, `isn't above`,
`could not be above`, `couldn't exceed`, `has not been above`, `not to exceed`, `not being above`,
`cannot be any greater than`, `no longer above`, `not, however, above`, `is not strictly less than`,
`not significantly greater than`; `same as or less than` is `<=`).

The negations the grammar consumes:

- `not`, `no`, `never`, `nor`, `neither`, `cannot`, `not, however,`;
- the contractions `doesn't`, `didn't`, `don't`, `can't`, `won't`, `isn't`, `wasn't`, `aren't`, `weren't`, `hasn't`,
  `haven't`, `hadn't`, `couldn't`, `shouldn't`, `wouldn't`, `mustn't`, `shan't` with any one to three characters other
  than an ASCII letter or digit between the `n` and the `t` as the apostrophe (U+0027, U+2019, U+02BC, U+2032, U+2018,
  U+00B4, U+0060, U+FF07, U+02B9, U+201B, U+02BB, U+02BD, U+02C8, U+055A, U+A78C, U+2035, U+1FBD, U+02CA, a hyphen, a
  space, a doubled or split apostrophe -- `isn''t`, `isn' t`, `isn 't` -- and every other such character alike), so
  that a contraction never reads the opposite of the print: `isnʽt above 5` is `<=5`. A run of four or more such
  characters is no contraction the grammar consumes and is a marker that refuses the print, `isn''''t above 5` reads
  no bound, never `>5`. The class is exact, read with no case folding, so U+0130 and U+212A, which fold to ASCII
  letters, are characters of it: `isnİt above 5` is `<=5`. The stem is written in lowercase or in capitals, `isn't`,
  `ISN'T`, and a capitalised word -- an ASCII capital with lowercase letters after it -- is never a contraction stem:
  `Isn't above 5`, `Shan't above 5` and `Isn t above 5` read no bound (the `n't` after it is a marker) and
  `the Shan t above 2`, `the Haven t above 2` read their operator, a name before `t`, none of them the complement;
- the same contractions written apart from their stem -- the stem, whitespace, `n`, up to three such characters, and
  `t`: `is n't above 5`, `do n't exceed 5`, `ca n't exceed 5`, `is nt above 5` read the complement, while after a word
  that is not one of the stems the separated `n't` is a marker the grammar does not consume and the print reads no
  bound, never the plain operator (`need n't exceed 5`);
- `does`, `do`, `did`, `can`, `could`, `will`, `would`, `should`, `must`, `shall`, `is`, `was`, `are`, `were`, `has`,
  `have`, `had` with `not`, followed or not by `to`, by `be`, `being` or `been`, and by up to two of `strictly`,
  `significantly`, `statistically`, `reliably`, `quite`, `even`, `ever`, `always`, `any`, `longer`.

A negation marker the grammar does not consume, standing anywhere in the clause before the phrase (from the previous
semicolon, colon, bar or sentence point, a bracketed group closed inside the clause left out: `(not shown) below 5` is
`<5`, `not (above 7)` and `not [strictly] above 7` are none) or anywhere after the limit, refuses the print
(`not much greater than 5`, `not all above 5`, `not necessarily below 5`, `hardly above 5`, `rarely above 5`,
`none exceed 5`, `none of the estimates exceeds 5`, `nothing above 5`, `nobody's estimate exceeds 5`,
`zero estimates exceed 5`, `impossible to exceed 5`, `refuses to exceed 5`, `lacks estimates above 5`,
`denies being above 5`, `fails to exceed 5`, `unlikely to exceed 5`, `doesnt exceed 5`, `needn't exceed 5`,
`between 3 and less than 5`, `exceeds 5 in no case`,
`exceeds 5 in few cases`, `exceeds 5 nowhere`, `above 5 is false`, `above 0.05 in none of the specifications`,
`above 0.05 for nobody`, `above 0.05 in nary a case` read no bound, never the plain operator): a negation word from
the stated list that the grammar does not consume refuses the print; a word outside the list is not a marker
(`only above 5`, `10 estimates above 5` are `>5`). The negation markers the grammar
does not consume:

- a negation word from the stated list, which is the closed list `not`, `no`, `none`, `never`, `nor`, `neither`,
  `hardly`, `rarely`, `scarcely`, `seldom`, `unlikely`, `fail`, `fails`, `failed`, `failing`, `unable`, `without`,
  `cannot`, `nothing`, `nowhere`, `nobody`, `zero`, `impossible`, `refuse`, `refuses`, `refused`, `declined`, `lacks`,
  `denies`, `few`, `nevermore`, `false`, `nary`, `may`, `might`, the range word `between`, the contractions written
  with no apostrophe (`doesnt`, `dont`, `didnt`, `cant`, `wont`, `isnt`, `wasnt`, `arent`, `werent`, `hasnt`,
  `havent`, `hadnt`, `couldnt`, `shouldnt`, `wouldnt`, `mustnt`, `shant`, `neednt`, `mightnt`, `aint`);
- a possessive of a listed word (`nobody's`);
- any word ending in `n`, a run of one or more characters other than an ASCII letter or digit with one of them no
  whitespace, and `t` (`needn't`, `neednʽt`, `needn''t`, `isn''''t`, `Isn't`);
- a stem of the contractions or `need`, `might`, `ai`, in lowercase or in capitals, with `n`, whitespace alone and `t`
  (`needn t`, `ain t`, `ISN T`), the same capitalised where no word stands before it in the text (`Isn t above 5`,
  `exceeds 5, Isn t it`; after another word whitespace and `t` is no contraction, so `the mean t above 2`,
  `a median t below -1.96`, `the Hansen t above 2`, `the Shan t above 2`, `the Haven t above 2` read their operator);
- the word `n` followed by a run of such characters of any length, or none, and `t` (`need n't`, `ai n't`,
  `is n''''t`);
- and a bare `0` before the phrase (`0 estimates above 5`).

One number reader reads the limit:

- its digits plain or in thousands groups of three joined by a comma, a space, a thin space, a narrow no-break space
  or a no-break space (`1,200`, `1 200`, `12 345.6`, `3,141` is 3141: a comma between digit groups of three is a
  thousands separator; a comma group with a leading zero, `0,001`, or of another length, `1,2345`, reads nothing);
- a trailing point before an exponent letter part of the number (`5.e-3` is 0.005);
- an exponent or a power of ten after the digits (`1e-13`, `1e−5` and `1E–5` with a minus glyph or an en dash as the
  exponent's sign, `10^-5`, `10^−5`, `10 ^ -5`, `10^ -5`, `10⁻⁵`, `1 × 10 ⁻⁵`, `10<sup>-5</sup>`, `3 x 10^-4`: spaces
  around a caret and before a superscript are admitted) read whole as the limit, a space between the base and a bare
  sign refused (`10 −5`);
- a multiplier word after the digits part of the limit (`1.2 million` is 1200000, `3 thousand` is 3000, `5 hundred` is
  500, `2 dozen` is 24, `2.3 hundred` is 230, the product taken in decimal arithmetic under a precision wide enough
  for the exact product -- forty digits more than the digits themselves -- and rounded once to the nearest double, at
  any length of the digits (a 70-digit significand times `hundred` reads the double nearest the exact product; a
  product rounded first at a 28-digit precision can land one ulp off): `hundred`, `thousand`, `million`, `billion`,
  `trillion`, `dozen` are the six words the reader reads, never the significand; after an exponent or a power,
  `1e3 million`, refused; `10 squared` and `10 cubed` refused).

The first word after the whole limit -- joined to it or after any run of whitespace (spaces, tabs, line breaks, a
no-break, thin, narrow no-break or figure space); letters with inner points or hyphens, `pp`, `e.g.`, `p.p.`,
`x-axis` -- or that word and the next, joined by whitespace, must be one of a closed list of words and two-word
phrases, the longest listed phrase the match (`standard errors` is listed, `standard` alone is not:
`5 standard errors` reads 5, `5 standard candles` reads no bound), else the print reads no bound, never the
significand:

- the unit words `percent`, `per cent`, `pct`, `pp`, `p.p.`, `percentage point(s)`, `basis point(s)`, `bp`, `bps`,
  `log point(s)`, `standard deviation(s)`, `standard error(s)`, `SD(s)`, `s.d.`, `SE(s)`, `s.e.`, `point(s)`,
  `unit(s)`, `level(s)`, `x-axis`, `y-axis`, `two-sided`, `one-sided`, `two-tailed`, `one-tailed`, the measure units
  `MPG`, `km`, `kg`, `g`, `mg`, `cm` (not `mm`, which read without case is the multiplier abbreviation `MM`), `kWh`,
  `kW`, `MW`, `ton(s)`, `tonne(s)`, `acre(s)`, `hectare(s)`, `mile(s)`, `metre(s)`, `meter(s)`, `litre(s)`,
  `liter(s)`, `gallon(s)`, `hour(s)`, `minute(s)`, `seconds`, `degree(s)`, `calories`, `kcal`, and an ordinal suffix
  joined to the digits, `th`, `st`, `nd`, `rd` (`<15th` is `<15`);
- the count and currency nouns of a results sentence, `observation(s)`, `obs.`, `case(s)`, `firm(s)`, `country`,
  `countries`, `individual(s)`, `household(s)`, `year(s)`, `month(s)`, `week(s)`, `day(s)`, `driver(s)`, `trade(s)`,
  `subject(s)`, `municipality`, `municipalities`, `inhabitant(s)`, `trial(s)`, `student(s)`, `worker(s)`,
  `competitor(s)`, `respondent(s)`, `participant(s)`, `patient(s)`, `employee(s)`, `person(s)`, `people`, `adult(s)`,
  `child`, `children`, `women`, `men`, `city`, `cities`, `county`, `counties`, `state(s)`, `region(s)`, `village(s)`,
  `school(s)`, `bank(s)`, `loan(s)`, `plant(s)`, `product(s)`, `transaction(s)`, `vote(s)`, `voter(s)`, `job(s)`,
  `dollar(s)`, `euro(s)`, `USD`, `EUR`, `cent(s)`, `pound(s)`, `RMB`, `yuan`, `yen`, `peso(s)`, `rupee(s)`,
  `franc(s)`, `GBP`, `CNY`, `JPY`, `INR`;
- the connectives a sentence or a trailer form opens with, `in`, `of`, `for`, `at`, `on`, `by`, `from`, `to`,
  `through`, `since`, `during`, `until`, `till`, `before`, `after`, `across`, `within`, `with`, `as`, `per`, `among`,
  `year`, `and`, `or`, `but`, `nor`, `while`, `yet`, `whereas`, `versus`, `vs.`, `instead`, `out`, `the`, `a`, `an`,
  `is`, `are`, `was`, `were`, `even`, `e.g.`, `i.e.`, `cf.`, `viz.`, `see`, `also`, `which`, `that`, `respectively`;
- and a citation form opening right there (`Table 2`, `pp. 12-14`, `p. 4`).

The Format characters of Unicode (general category Cf: U+200B, U+2060, U+FEFF, U+00AD, U+200C, U+200D among them),
invisible in a print, are stripped from the text before anything is read, so a word, a mark or a second number behind
one reads as it does without it (`1.2<U+200B>bn` reads no bound as `1.2bn` does). So every multiplier abbreviation
refuses by this rule and not by a list -- `bn`, `B`, `k`, `K`, `m`, `mn`, `mln`, `MM`, `tn`, `thou`, `lakh`, `crore`,
`score`, `gross`, `mio`, and `bln`, `bil`, `trn`, `lacs`, `cr`, `mrd` alike: `1.2bn`, `2.5B`, `5k`, `<1m`, `1.2 MM`,
`3 lakh`, `1.7 bln`, `5 cr` read no bound, and `1.7 bn` after two spaces, a tab or a no-break space alike -- and so
does any other word joined to the number (`5 mm`, `5 Kelvin`, `5 CI`, `5 e`, `5 percentage of`, `1.2 million Kelvin`
read no bound), while a word or phrase of the list leaves the limit read (`5 percent of the sample`, `5pp`,
`5 e.g. in`, `3 x-axis units`, `5 and significant`, `5 standard errors`, `2 SD`, `0.05 two-sided`, `5 observations`,
`5 among women`, `5 dollars`, `1.2 million dollars`, `0.05 level`, `47 MPG`, `1 km`, `200 trades`, `3,000 pounds`).

After a whole limit, the trailer forms are a closed list -- a citation (described below), a year after a preposition
(`in 2019`, `by 2000`; a year after `and by`, `more than 1500 and by 2000`, is a second limit), a column, a count of
items (`of the 12`; `instead of the 7` is a second limit), a level, a footnote mark, a unit word -- and they leave the
limit read, as do a sentence's comma, point, semicolon, colon, bracket or quote, `***`, `†`, `?`, `/`, `pp`, a word of
the closed list above, an em dash used as punctuation, an en dash after a space, which carry no number
(`less than 0.05 (Table 2)`, `in 3 of 4 columns`, `at the 5% level`, `in 2019`, `in the 1990s`, `in column 2`,
`in columns 2 and 3`, `in Panel B`, `0.05¹`, `[12]`, `(Smith, 2019)`, `(Appendix B.2)`, `at most 3 of the 12`,
`e.g. in`, `3 x-axis units`, `1.2 million¹`).

The citation trailer is a reference word, `table`, `figure`, `fig.`, `panel`, `column`, `col.`, `row`, `footnote`,
`note`, `fn.`, `appendix`, `section`, `equation`, `eq.`, `model`, `specification`, `spec.`, `sample`, `page`, `p.`,
`pp.`, `chapter`, `line`, `step`, `part`, `item`, `exhibit`, `lemma`, `proposition`, `theorem`, `assumption`,
`definition`, `remark`, with its designator or designator list -- a number, a letter with a number, a dotted
sub-number, a Roman numeral, each with or without a trailing point (`Table 2`, `Table A2`, `Figure 3b`,
`Section 3.2.1`, `Table A.1`, `Appendix B.2`, `Table IV.`, `Appendix B.`), the designators of a list joined by a dash,
by a comma, `and`, `&`, `or`, `to` or `through`, or by a comma followed by `and`, `&` or `or`, the Oxford comma
(`columns 2, 4 and 6`, `Tables 2 and 3`, `Tables 2, 3, and 4`, `Tables 2, 3, or 4`) -- bracketed or not, an ordinal
word before a reference word, a bracketed number list, a bracketed year citation with or without a page,
`(Smith 2019, p. 4)`.

Whether a number joined to the designator list by a comma, `and`, `&`, `or`, `to` or `through` is a designator or a
second limit is the citation rule, read on the tokens of the text after the limit: it is a second limit, and the print
reads no bound, when a citation follows it, when it carries a mark no designator carries, when it carries a letter
joined after its digits under a reference word of the singular (`Table 2 and 7k.`, `in column 2 and 2b`: a count with
a multiplier letter; under a plural one, `Tables 2 and 3B`, the letter is a label's suffix, the rule stated with its
cost below), or when anything other than its own list membership follows it, and a designator otherwise.

A citation is any text that reaches a reference label. The text between the number and the label is the introduction,
whatever it is and however long: words of any kind (`in`, `of`, `see`, `cf.`, `c.f.`, `e.g.`, `viz.`, `vid.`, `q.v.`,
`resp.`, `ref.`, `cp.`, `sc.`, `N.B.`, `esp.`, `ibid.`, `op. cit.`, `see our`, `according to`,
`as reported in the last column of`), punctuation and symbols of any kind (a comma, a semicolon, a colon, a slash, an
equals sign, a dash or hyphen of any glyph, a horizontal bar, a bullet, a middle dot, an ellipsis, `@`, `_`, a ring, a
tilde, a grave, a diaeresis, a caret, an ordinal indicator, a bracket or quote of any class, opening or closing,
nested or not); no introduction is listed and none is off a list.

A reference label is a reference word followed by a designator -- the designator token is tolerant of points: a number
of one to three digits with up to two dotted sub-numbers and an optional joined letter of either case before and/or
after the digits (`2`, `A2`, `3b`, `3B`, `A3b`, `3.2`, `3.2.1`; the letter is an ASCII letter, A-Z or a-z, and no
other character: a caseless or non-Latin letter after the digits, `7万`, `7億`, `7Β`, `7ǅ`, is no label suffix and makes
the member a second limit under any reference word), a capital letter with a dotted sub-number (`B.2`, `A.1`), the
joined letter after the digits, a capital letter or a Roman numeral with or without a trailing point (`3b`, `3B`, `B`,
`IV`, `3b.`, `3B.`, `A3b.`, `B.`, `IV.`; the point taken with the label is its sentence point), bracketed or not
(`Table 3`, `(Table 3)`, `column 2`, `Appendix B`, `Table A.1`, `Appendix B.2`, `Table IV.`, the `Table 9` of
`the last column of Table 9`) -- or an appendix word (`appendix`, `appendices`, `supplement`) right after a naming
word (`online`, `internet`, `web`, `supplementary`, `supplemental`: `the Online Appendix`); a reference word with no
label after it (`in the Appendix`) is none.

The marks no designator carries, each after any whitespace: a symbol character -- one of the Unicode general
categories Sm, the mathematical symbols (`∗`, `±`, `×`, `≤`), Sc, the currency signs (`€`, `$`, `£`, `¥`), So, the
other symbols (`°`, `℃`, `©`, `★`), or Sk, the modifier symbols (`˚`, `˜`, `` ` ``, `¨`, `^`), other than a dash glyph
(a range's join) -- an ordinal indicator (`º`, `ª`), a percent or per-mille sign (`%`, `％`, `‰`, `‱`, `﹪`), a star
(`*`), a dagger (`†`, `‡`), a section (`§`) or pilcrow (`¶`) sign, a prime (`′`, `″`, `‴`), a superscript digit or
sign (a degree-unit form, `°C`, `°F`, is read at its degree sign); a unit word of the percent and point families; an
exponent letter joined to the digits with its sign and digit.

A list member's own membership is what may follow it and keep it a designator: the end of the text, a join (a comma,
`&`, `and`, `or`, `to`, `through`, a dash glyph, or a comma followed by `and`, `&` or `or`, the Oxford comma of
`Tables 2, 3, and 4`) that another label follows, the point the label's own token carries (`3b.`, `3B.`, `A3b.`,
`IV.`, `B.`: `in Tables 2 and 3b.`, `in Tables 2 and 3B.`, `in Tables A2 and A3b.` and `in Tables II and IV. The`
leave the limit read as `in Tables 2 and 3.` does), or a sentence mark of a closed list -- a closing bracket (a
character of the Unicode punctuation category Pe: `)`, `]`, `}`, `）`, `】`), a final quote (Pf: `”`, `’`, `»`, `›`),
the ASCII point, comma, semicolon, colon, exclamation and question marks (`.`, `,`, `;`, `:`, `!`, `?`), and the other
forms of those six: the fullwidth forms (U+FF0E `．`, U+FF0C `，`, U+FF1B `；`, U+FF1A `：`, U+FF01 `！`, U+FF1F `？`), the
small forms (U+FE52 `﹒`, U+FE50 `﹐`, U+FE54 `﹔`, U+FE55 `﹕`, U+FE57 `﹗`, U+FE56 `﹖`), the ideographic full stop and
comma (U+3002 `。`, U+3001 `、`) and their halfwidth forms (U+FF61 `｡`, U+FF64 `､`), the inverted exclamation and
question marks (U+00A1 `¡`, U+00BF `¿`), the Arabic comma, semicolon and question mark (U+060C `،`, U+061B `؛`, U+061F
`؟`) and the Greek question mark (U+037E `;`).

No other character is a sentence mark -- not the Arabic percent, per-mille and per-ten-thousand signs (U+066A `٪`,
U+0609 `؉`, U+060A `؊`), the low asterisk, the two asterisks, the asterism, the Arabic star and the small and
fullwidth asterisks (U+204E `⁎`, U+2051 `⁑`, U+2042 `⁂`, U+066D `٭`, U+FE61 `﹡`, U+FF0A `＊`), the turned and guarded
daggers (U+2E38 `⸸`, U+2E36 `⸶`, U+2E37 `⸷`), the reversed primes (U+2035 `‵`, U+2036 `‶`, U+2037 `‷`), nor any other
character of the punctuation category Po (`in Tables 2 and 3٪`, `in Tables 2 and 3 ⁎`, `in Tables 2 and 3⸸ in`,
`in Table 2 and 7 • years`, `and 7 & years`, `and 7٪ in the sample` read no bound).

Anything else after the member makes it a second limit: a word of any kind, among them a unit, currency or count word
(`and 7 USD in Table 3`, `and 7 years in Table 3`, `and 7 MPG in Table 3`, `and 7 trades in Table 3`,
`and 7bn in Table 3`, `less than 5 and 7 USD in Table 3`, `and 7 USD`, `and 7 years`, `and 7 CHF`, `and 7bn`,
`and 7 dollars`, `and 7 firms`) or a connective (`and 7 in the sample`, `in Tables 2 and 3 in the Appendix`,
`in Tables 2 and 3 respectively`, `in Tables 2 and 3 and significant`), an opening bracket
(`in Tables 2 and 3 (2019)`), a dash with no label after it, a symbol, a digit, and any other punctuation character --
`#`, `@`, `%`, `&` with no label after it, `*`, `/`, `\`, a straight quote, `§`, `†`, `‰`, an ellipsis among them
(`in Tables 2 and 3 #`, `in Tables 2 and 3 ##`, `in Tables 2 and 3 @`, `in Tables 2 and 3 %`, `in Tables 2 and 3 *`,
`in Tables 2 and 3 &`, `in Tables 2 and 3 /`, `in Tables 2 and 3 §`, `in Tables 2 and 3 †` read no bound;
`in Tables 2 and 3!`, `in Tables 2 and 3?`, `in Tables 2 and 3。`, `in Tables 2 and 3，` leave the limit read).

The rule's stated cost: a bracketed citation after the last member (`in Tables 2 and 3 (Smith 2019)`: an opening
bracket is not the member's own membership) and a reference phrase after it (`in Tables 2 and 3 of Appendix B.2`: the
word `of` is not, and a member a citation follows is a second limit) read no bound, as `in Tables 2 and 3 (2019)` and
`in columns 2 and 3 of Table 1` do -- a refusal, never the first limit. A number joined by a dash is a range's end.

A letter joined after a list member's digits is a label's suffix only under a reference word of the plural (`Tables`,
`Figures`, `Figs.`, `columns`, `Panels`, `pp.`, `appendices`: every plural of the reference words ends in `s` but
`pp.`), which opens a list of labels; under a reference word of the singular the member is a count with a multiplier
letter and a second limit, whatever the letter's case and whether or not a point follows:
`less than 5 in Table 2 and 7k.`, `and 7k`, `and 7m.`, `and 7K.`, `and 7M.`, `and 7b.`, `and 7B.`,
`in Table 2 and 3b.`, `in Table 2 and 3b`, `in column 2 and 2b`, `in Table 2, 7k.`, `in Panel A and 7k.`,
`in column 2 and 7k.` read no bound (`and 7bn.`, two letters, reads none by the member-end rule above), while
`in Tables 2 and 3B`, `in Tables 2 and 3B.`, `in Tables A2 and A3b.`, `in Tables 2 and 3b.`, `in columns 2a and 2b`,
`in pp. 2 and 3b.`, `in Figs. 2 and 3b.`, `in Tables 2 and 7k.`, `in Tables 2 and 7m` and `in Tables 2 and 7b` (a list
of two labels) leave the limit read, as do a letter before the digits alone (`in Table 2 and b3`) and a lettered label
after the limit alone (`in Table 7k.`, `in Table 3B.`); the letter is an ASCII letter, so `in Tables 2 and 7万`,
`in Tables 2 and 7億.`, `in Tables 2 and 7Β`, `in Tables 2 and 7ǅ` read no bound under the plural too.

A second number after the limit that is neither the designator of a label nor a trailer form of the closed list above
(a year after a preposition, `in 2019`; a count of items, `in 3 of 4 columns`; a level, `at the 5% level`; a bracketed
year citation, `in Table 2 (2019)`; a footnote mark; a bracketed number list; a column -- each leaves the limit
read) -- a digit, a worded number, a glyph numeral, a superscript or subscript digit standing apart, a list member a
citation follows or a mark marks -- reads no bound, whatever punctuation or opener stands before it.

So these read no bound (a refusal, never the first limit):

- `less than 5 in Table 2 and 7 in Table 3`, `less than 5 in Table 2, 7 in Table 3`,
  `less than 5 in Table 2 and 7 from Table 3`, `less than 5 in Table 2 and 7 of Table 3`,
  `less than 5 in Table 2 and 7 (Table 3)`;
- `and 7 【Table 3】`, `and 7 ("Table 3")`, `and 7 "(Table 3)"`, `and 7 [Table 3]`, `and 7 {Table 3}`,
  `and 7 ⟨Table 3⟩`, `and 7 〈Table 3〉`, `and 7 《Table 3》`, `and 7 〔Table 3〕`, `and 7 ‹Table 3›`, `and 7 （Table 3）`,
  `and 7 <Table 3>`, `and 7 «Table 3»`, `and 7: Table 3`, `and 7; Table 3`, `and 7 / Table 3`, `and 7 = Table 3`,
  `and 7 (see: Table 3)`, `and 7 — Table 3`, `and 7 ― Table 3`, `and 7 ‐ Table 3`, `and 7 • Table 3`,
  `and 7 · Table 3`, `and 7 … Table 3`, `and 7 @ Table 3`, `and 7 _ Table 3`, `and 7 ˚ Table 3`, `and 7 º Table 3`,
  `and 7 ˜ Table 3`, `` and 7 ` Table 3 ``, `and 7 ¨ Table 3`, `and 7 ^ Table 3`, `and 7 ” Table 3`,
  `and 7 ’ Table 3`, `and 7 » Table 3`;
- `and 7 (cf. Table 9)`, `and 7 (c.f. Table 9)`, `and 7, e.g. in Table 3`, `and 7 cf. Fig. 9`,
  `and 7 see our Table 3`, `and 7 cf. our Table 3`, `and 7 (op. cit. Table 3)`, `and 7 (N.B. Table 3)`,
  `and 7, vid. Table 3`, `and 7 (q.v. Table 3)`, `and 7, resp. Table 3`, `and 7 ref. Table 3`, `and 7 cp. Table 3`,
  `and 7, sc. Table 3`, `and 7, esp. Table 3`, `and 7 ibid. Table 3`, `or 7 according to Table 3`,
  `and 7 whatever the words before Table 3`;
- `and 7 in Table A.1`, `and 7 (Appendix B.2)`, `and 7 in Table IV.`, `and 7 in Section 3.2.1`,
  `and 7 in Appendix B.`, `fewer than 40 in Table A.1, 8‰`, `in Table A.1 and 8 in Table A.2`;
- `and 7˚ in Table 3`, `and 7º in Table 3`, `and 7^ in Table 3`, `in Tables 2 and 3˚`, `in Tables 2 and 3 ” 8`,
  `in Tables 2 and 3 ˚ 8`, `in Tables 2 and 3 and seven`, `in Tables 2 and 3, ⑦`, `(Table 2) ― 7`, `• 7`;
- `and 17 (in Table 9)`, `and 17 in (Table 9)`, `and 17 as reported in Table 9`,
  `and 17 in the last column of Table 9`, `and 17 as seen in the second column of Table 2`,
  `and 17 as reported in the Online Appendix`, `and 17 as documented in Appendix B`,
  `and 17 in each column of Table 2`;
- `and 7% in Table 3`, `and 7 % in Table 3`, `and 7 ％ in Table 3`, `and 7.5% in Table 3`, `and 7*** in Table 3`,
  `and 7∗ in Table 3`, `and 7° in Table 3`, `and 7°C in Table 3`, `and 7′ in Table 3`, `and 7€ in Table 3`,
  `and 7¹ in Table 3`, `and 7 percent in Table 3`, `and 7e-3 in Table 3`;
- `below 10 in column 1 and 20 in column 2`, `at most 3 in Panel A and 4 in Panel B`,
  `less than 5 in columns 1-3 and 8 in column 4`, `in columns 2 and 3 of Table 1`, `in Tables 2 and 3 in Appendix B`,
  `in Tables 2 and 3 in the Appendix`, `and 7 USD in Table 3`, `and 7 years`, `and 7bn`, `and 7 in the sample`.

These leave the limit read: `in columns 2, 4 and 6`, `in Tables 2 and 3`, `in Table II and III`,
`in columns 1-3 in Table 2`, `in Tables 2 and 3.`, `in Tables 2 and 3, respectively`, `(Tables 2 and 3)`,
`in Tables 2, 3 and 4-6`, `in Table A.1`, `in Table IV.`, `in Section 3.2.1`, `in Appendix B.`,
`in Tables A.1 and A.2`, `in Tables 2, 3, and 4`, `in columns 2, 4, and 6`, `in Tables 2 and 3b.`,
`in Tables 2 and 3B.`, `in Tables A2 and A3b.`, `in Tables II and IV. The`, `(cf. Table 9)`, `(c.f. Table 9)`,
`cf. Fig. 9`, `, viz. Table 2`, `see our Table 3`, `(op. cit. Table 3)`, `【Table 3】`, `("Table 3")`,
`in the last column of Table 9`, `as seen in the second column of Table 2`, `as reported in the Online Appendix`,
`as documented in Appendix B` and `in each column of Table 2`; `according to Table 3` after the limit alone reads no
bound by the first-word rule, `according` being off the closed list.

Any second number after the limit -- a digit of any script, a fullwidth digit (U+FF10-U+FF19), a circled,
parenthesised or dotted digit glyph (U+2460-U+249B, U+24EA-U+24FF, U+2776-U+2793: `and ７`, `and ⑦`, `and ⑶`), a
subscript digit (U+2080-U+2089) after whitespace, a comma or `&` (`5 ₇`, `, ₇`, `and ₇ in Table 3`), a superscript
digit (U+00B9, U+00B2, U+00B3, U+2070-U+2079) after a connective, a comma or `&`, after a designator's digits, after
whitespace behind a multiplier word, or as a second run after the limit's own (`and ³`, `in Table 2 ¹`,
`1.2 million ¹`, `5 ³ ⁴` read no bound) -- while one superscript run with no sign right after the limit's digits,
joined or after whitespace, or joined to a multiplier word or to a designator's digits, is a footnote mark and leaves
the limit read (`0.05¹`, `0.05 ¹`, `0.05¹²`, `5 ²`, `1.2 million¹`, `Table 2¹`; after `10` with no sign it is a power,
`10 ²` is 100, and a signed run after another base, `5 ⁻²`, is refused) -- a mixed number joined to the limit -- a
fraction slash (U+2044 `⁄`, U+2215 `∕`) after the limit is a fraction's bar and a second number, and a subscript or
superscript digit joined after a slash of any form (`/`, `⁄`, `∕`) is a fraction's denominator and a number (`5⁷⁄₈`,
`5 ⁷⁄₈`, `5⁷∕₈`, `5⁷/₈`, `5⁄₈` read no bound, as `5½`, the vulgar glyph, and `5 7⁄8`, a digit, do; `0.05¹`, `0.05¹²`,
`1.2 million¹`, `0.05 ¹`, with no slash, stay footnote marks and leave the limit read), or a number word of the stated
list below -- after any connective, outside those forms refuses the print, never a part of it:

- a run joined to the limit (`1 20`, `10 −5`, `10−5`, `10 ** -5`, `10 to the -5`, `0,001`, `1.2.3`, `1/3`, `2-fold`,
  `2–fold`, `1es`);
- a power mark or exponent letter with no exponent read (`10 ^`, `3 x 10`, `1e`, `5 e-3`);
- a limit the number reader itself refuses (an exponent followed by a power mark, `10e2^-5`; a signed power of a base
  other than 10, `5⁻²`; a worded power, `10 to the minus seventh`);
- a rate (`less than 1 in 20`, `1 per 1,000`, `1 out of 20`, `5 per 100,000`);
- a multiplier or power in words (`2 times 10^-5`, `10 raised to -5`, `10 to minus 5`, `1 times 10 to the -5`,
  `10 squared`);
- a range (`5 to 10 percent`, `5 through 10`, `5 ± 1`);
- a comma list (`0.05, 0.01 and 0.001`, `0.05, 0.01`);
- a second number or operator phrase after any connective (`at least 3 and <5`, `at least 3 and at most 5`,
  `less than 0.05 and 0.01`, `less than 0.05 and 0.01, respectively`, `& 0.01`, `and/or 0.01`, `nor 0.01`,
  `plus 0.01`, `versus 0.10`, `vs. 0.10`, `to 0.10`, `through 0.10`, `while <5`, `(and <5)`, `(Table 2) and <0.01`,
  `for men and 0.10 for women`, `<0.05 while above 0.01`);
- a worded number (`above 2 and below nine`, `5 and minus three`, `5 and a half`, `below 5 percent and <3`,
  `5 and twice that`, `5 and double that`, `5 and thrice that`, `5 and a couple`, `5 and a hundredth`,
  `5 and a millionth`, `5 and a googol`, `5 and one-millionth`, `under 8 and nil`, `under 8 and a dozen`,
  `under 8 and a myriad`: the number words are the stated list `zero` to `ninety`, `hundred`, `thousand`, `million`,
  `billion`, `trillion`, the fraction words `half` to `tenth` and `hundredth` to `trillionth` with their plurals,
  `googol`, `couple`, `twice`, `double`, `thrice`, `dozen`, `nil`, `naught`, `nought`, `none`, `score`, `gross`,
  `myriad`, the plurals `dozens` to `trillions`, `couples`, `doubles`, `googols`, `nils`, `naughts`, `noughts`,
  `scores`, `grosses`, `myriads`, and no other: `under 8 and scores` reads no bound);
- a fraction glyph (`½`, U+00BC-U+00BE, U+2150-U+215E), a Roman numeral glyph (`Ⅻ`, U+2160-U+2188) or an ASCII Roman
  numeral of two or more letters, all capitals or all lowercase, after a conjunction (`5 and XII`, `5 and xii`; a word
  of Roman letters that is no numeral, `civil`, is a word);
- and `plus`, `minus`, `±`, `×`, `times`, `fold`, `squared`, `cubed`, `raised`, `power` as words.

A limit the double does not hold (an overflow, an underflow of non-zero digits) is refused; a bound phrase with no
limit beside one with a limit reads the one with the limit, a phrase followed by a worded number, signed or not, reads
none (`less than −nine while above 0.01` reads no bound, never the second phrase); and before the digits only the
README's minus glyphs, `-`, `+` and a space are admitted, any other character there leaving the bound unread.

`bound_grid.py` composes every print of these forms, 233,015,076 cells, with the reading each is owed computed from
the rule tables, and reads 0 mismatches.

## Where the detail is

- The Database README, section `## Ledger layout` -- the tables, the status values, the runnability labels, the
  reason vocabulary, the comparison legs and classes; `WORKFLOW.md` phases 7.1-7.2
  and 7.6 -- the card and Summary contracts these tools enforce.
- The module docstrings (`python3 tools/ledger/ledger_validate.py --help` prints the first line; `pydoc` or the file
  head prints the whole) -- the warning switches, the derivation rule of every card column
  (the ledger alone; the six source/archive rows from `findings.md`), and the named selftest fixture families.
- The warning switches (WORKFLOW.md 7.6): five module-level constants of `ledger_validate.py`, each `True` as
  distributed -- `C4_NO_RECORD_WARN_ONLY` (a gain above 1 or a baseline runtime with no timed row of its
  exercise), `C7_PRINT_CONTRACT_WARN_ONLY` (a numeric `_published_full` whose printed form differs from its
  `_published_rounded`), `S23_ORPHAN_WARN_ONLY` (a values row with no appearance), `S24_YEAR_TAIL_WARN_ONLY`
  (an appearance whose published is the tail of a year range) and `S25_AUDIT_PROSE_WARN_ONLY` (an appearance
  whose published is an audit description of a figure element). While a constant is `True` its check reports a
  warning, one line per class, and a ledger failing only those checks is VALID with the warnings listed; set the
  constant to `False` and the class becomes an error, nothing else changes. The phase-7.6 gate is met under the
  distributed setting.
- `summary_fixtures/` -- worked examples of ledgers (assembled by `ledger_writer.py`, in the README's field order)
  and the Summary blocks they yield; `two_step_rounding/` and `unit_word/` also hold the control rows the validator
  refuses by design.

## License

MIT License. Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
Third-party components keep their own licenses (THIRD_PARTY.md).
