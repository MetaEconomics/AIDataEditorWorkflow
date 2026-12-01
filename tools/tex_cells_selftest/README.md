# tex_cells_selftest

Synthetic-fixture self-test for `../tex_cells.py`, the reference reader for
LaTeX table bodies (the archive-side `.tex` tables of WORKFLOW.md phase 2).
Every fixture is synthetic.

Run from anywhere:

```
python3 tools/tex_cells.py selftest            # or: python3 tools/tex_cells.py --selftest
python3 tools/tex_cells.py selftest --regenerate   # rewrite *.expected.json after a deliberate change
python3 tools/tex_cells.py selftest --seeds 12     # widen the hash-seed sweep (default 6; 0 skips it)
```

Expected: `selftest: 86/86 assertions passed over 21 fixtures` / `selftest: PASS`, exit 0.
The last six assertions are the hash-seed sweep: the whole report is re-parsed in a child
interpreter under `PYTHONHASHSEED=0..5` and must match the parent's byte for byte: the report
is a function of the input only, never of the hash seed (a mixed-wrapper statistic row takes its
`kind` from column order -- see `F20_mixedwrap`).

| fixture | what it pins |
|---|---|
| `D1_terminal` | defect class D1: the cell between the last `&` and `\\` is a cell. The negative control (a splitter that reads the pieces BEFORE each `&`) must return two cells per row where the reader returns three, i.e. lose exactly one cell per row -- the whole last column. |
| `D2_bracket_rows` | defect class D2: estout's three-row stacks (estimate, `(se)`, `[p]`). The bracket rows -- randomization-inference p-values -- are censused as `bracket` cells and attached to their coefficient block; the negative control (keeps an unlabelled row only when parenthesised) must return no bracket cell. Also pins `\sym{}` stars and `\multicolumn{1}{c}{}` headers. |
| `F03_multicolumn` | `\multicolumn{2}{c}{}` panel headers expanded to grid width; `\cmidrule(lr){2-3}` stripped; a `\multicolumn` inside a data row. |
| `F04_comments` | `%` comments; `\%`, `\&`, `\_` literal inside cells; a comment between the cells and the terminator. |
| `F05_unterminated` | the final row has no `\\` before `\end{tabular}` and is still a row. |
| `F06_fragment` | an esttab `fragment` body with no environment; escaped-brace `\{x\}` cells (`brace` kind). |
| `F07_longtable` | a `longtable` with `\endfirsthead`/`\endhead`/`\endfoot` blocks, a row spanning three physical lines, `\\[2pt]`, `\\*`, `\tabularnewline`, `\addlinespace`, `\caption`/`\label`. |
| `F08_braced_newline` | `\\` inside `\multicolumn{1}{p{3cm}}{...}` and `\makecell{...}` is cell content, not a row end. |
| `F09_numerics` | numeric forms (math/unicode/en-dash minus, thousands commas, percent, e-notation, `\times 10^{-5}`, `\num{}`) and marker forms (`***`, `\sym{}`, `$^{**}$`, `\textsuperscript{a}`, `\dagger`, stars inside or outside a wrapper) the reader separates from the digits. |
| `F10_two_tables` | two environments in one file (`tabular` inside `table*`, then `tabularx` with a width argument). |
| `F11_stargazer` | stargazer's `\\[-1.8ex]` spacer rows, `@{\extracolsep{5pt}}` column spec, `$^{***}$` markers, an all-empty spacer row (dropped). |
| `F12_rules` | `\hline` glued to data lines, `\rowcolor`, a font switch, a nested `tabular` inside a cell (flattened to text). |
| `F13_mathdelim` | `\( \)` inline-math delimiters around a marker (`0.410\(^{***}\)`, the expanded body of estout's `\sym`) or a minus (`\(-\)0.120`): the cell is numeric with its marker, not text. |
| `F14_pbounds` | p-values printed as relational bounds -- `[<0.001]`, `[$<$0.001]`, `(\textless 0.01)`, `[$\leq$0.05]`, `[>0.10]`, `[\geq 0.10]` -- are numeric cells whose `printed` keeps the relation and whose `value` is the bound. |
| `F15_sbraces` | siunitx `S` columns: braced non-numeric content `{(1)}`, `{(0.010)}` and a plain group `{0.120}` print without braces (unwrapped: `paren` / `number`); only `\{x\}` is a `brace` wrapper; `12{,}345` is a thousands comma. |
| `F16_nestedenv` | `\\` and `&` inside a nested `array` / `cases` environment or a `\parbox` are cell content; the terminal cell of each row is still read. |
| `F17_stacklabel` | a bare fragment wrapped in a brace group with estout's `\def\sym` line, each coefficient's label on its own line above an unlabelled estimate row: every row is a row, and the `(se)` / `[p]` rows attach to the block headed by that label. |
| `F18_tblr` | tabularray `\begin{tblr}[outer]{inner spec}` inside `table`: the inner key=value spec is not a colspec (`ncols_spec` is None) and the rows after it split with their terminal cells. |
| `F19_unknownenv` | a body inside wrapper environments the reader does not recognise (`table`, `center`, a custom table environment): one bare body whose rows still split on `\\` -- the wrappers' `\begin`/`\end` never hide the terminators. |
| `F20_mixedwrap` | statistic rows that MIX wrappers: `[0.010] & (0.020)` (1-1 tie), `(0.011) & [0.021] & [0.031]` (majority), `(0.012) & 0.022 & \{0.032\}` (a bare number does not vote), `[..] & [..] & (..) & (..)` (2-2 tie), a three-way tie. The row's `kind` is its most frequent wrapper, a tie the wrapper printed first (leftmost column); the selftest also reverses a tied row and requires the kind to flip -- the rule depends on column order only, never on the hash seed. |
| `F21_edge_inputs` | hand-built edge inputs, pinned: `\\[2pt]` terminators, a `\midrule` glued before and after a data line, `&` inside a `\multicolumn` argument (escaped `\&` and a raw `&` at brace depth 1 -- neither splits the row), `\num{1234.5}`, `$-$0.250\sym{***}` (value, minus and three stars separated), `$-$1{,}250`, and empty cells in every position (seven rows of four cells). |

Each `*.expected.json` holds the parsed grid, the column count read from the
column spec, every numeric cell (column, kind, printed digits, value, marker),
and the estout-stack report. The selftest fails when any of them drifts.

## License

MIT License. Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
Third-party components keep their own licenses (THIRD_PARTY.md).
