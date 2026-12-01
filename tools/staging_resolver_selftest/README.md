# staging_resolver selftest

Synthetic fixture trees for `tools/staging_resolver.py`, built in a temporary
directory by `staging_resolver.build_fixtures()` (no fixture is checked in):

| tree | what it exercises |
|---|---|
| `stata_case` | a master whose `global datapath` is declared ONE LEVEL SHORT of where the `use` targets live (the root-offset class, `offset=short`); a second master whose `global path` is a copy-paste slip (`offset=elsewhere`, keyed per entry); `...` placeholder paths; `cd "$macro"` chains through `do`; `forvalues` enumeration; `#delimit ;` and CRLF; a letter-case mismatch (rename proposal); a file produced by another script; an absent file (the `--check` failure) |
| `r_case` | a foreign absolute root literal (`offset=foreign`) proposed from `file.path()` / `paste0()` / `sprintf()` read targets; `setwd()` + `source()`; `here::here()`; a produced `.rds`; a confidential input (unresolved); an unshipped output directory (mkdir proposal) |
| `matlab_case` | a Windows root literal; `cd([direc '/...'])` + `run()`; `load('...')` call form and `load name` command form (implied `.mat`); `[a '/b']` and `fullfile()` builders; a case mismatch; `addpath(genpath(...))`; `fopen(..., 'w')` into an unshipped directory |
| `misc_case` | python (`ast` path: `os.path.join(dirname(__file__), ...)`, f-strings; python-2 line fallback), julia (`joinpath(@__DIR__, ...)`, `"$ROOT/..."`, file-relative `include`), Fortran (`open(file=..., status=...)` input / output / ambiguous), C (`fopen` modes, `#include "..."`) |
| scan-gap probes (built inline) | plans the tool did not read to the end and must not clear, covering every SCAN-GAP class: a master over `MAX_SCRIPT_BYTES` naming an unshipped `.dta` (`skipped-script`); a deposit with no recognised script, and `--engines` that exclude every shipped script (`no-scripts`); a scanner patched to raise `RecursionError` / `ValueError` (`scan-error`, the other scripts still scanned); events past `MAX_EVENTS_PER_FILE` with the unshipped file named last (`truncated-scan`); `forvalues 1/100` over 64 shipped files (`enumeration-capped`); the exit-code contract 0 / 1 / 2; `--apply` refused on each blocker with nothing written, `--partial` recorded in `APPLY.json`; then `missing-script`, `walk-truncated`, `scan-degraded`, `walk-error` and the `archive/` write guard: an `--index` manifest naming a script absent on disk and a dangling symlink (`missing-script`, the other script still scanned), `--max-depth` stopping above a script that names an unshipped input, through the archive walk and a `--scripts` walk (`walk-truncated`, the directories named), a malformed notebook and JSON without cells (`scan-error`) beside well-formed nbformat 4 / 3 notebooks that are read; a Python-2 script whose unshipped input sits in a call split across lines, invisible to the line scanner the parser fell back to (`scan-degraded`, the parser error named; the same script in Python-3 syntax parses and its input is unresolved); a staging dir under a sibling `archive_copy/` written while one inside `archive/`, `archive/` itself, one symlinked into it and a `staging/roots` symlinked into it stay refused; a directory the walk cannot list (`os.scandir` patched to deny, then a real chmod-000 directory) through the archive walk and a `--scripts` walk (`walk-error`, the other script still scanned; listable again, its script's absent input is unresolved); a `staging/mkdirs` symlink into `archive/` and a planted `staging.json` / `APPLY.json` symlink to an archive file refused with `archive/` unchanged, the same plan applied into a sibling `archive_copy/` |

Run:

    python3 tools/staging_resolver.py selftest          # must-fail controls and scan-gap probes included
    python3 -m pytest tools/staging_resolver_selftest -q

## License

MIT License. Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
Third-party components keep their own licenses (THIRD_PARTY.md).
