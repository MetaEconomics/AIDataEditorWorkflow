# repairs_selftest

Tests for `tools/repairs.py`, the shared declared-repair helper. Every fixture is
synthetic and built in a temporary directory at test time.

```
python3 -m pytest tools/repairs_selftest -q     # pytest entry
python3 tools/repairs.py selftest               # no pytest needed
```

Both run under Python 3.9 or later (the repository floor).

What is covered: the zero-match trap (a doubled-backslash regex that matches
nothing must raise `RepairNoMatch` and write nothing), an over-match against
`expect_max` (`RepairOverMatch`), a literal pattern carrying regex
metacharacters, the record's `file:line` + before/after lines + before/after
sha256, the idempotent re-run (`already-applied`) versus the strict re-run,
dry-run, the in-place refusal under an `archive/` path, CRLF and non-UTF-8
bytes preserved, a missing file, and the `--check` replay against a pristine
copy that (a) matches, (b) drifted after the record was written, (c) was
declared with a pattern that never matched -- through the library.
R5 declaration rejection, before any write (empty
pattern, a zero-width-matching pattern such as `\\?`, an invalid regex, a bad
flag letter, negative or inverted bounds, a non-integer bound, an absolute or
`..` manifest file, a record carrying an absolute path); the R4 archive guard
through `out=` under an `archive/` path, `out=` spelled as the same file, a
symlink into the archive, and `--out-dir` equal to `--root`; every declaration
defect the loader rejects exits 2 with `REPAIR FAIL` and no traceback; the BOM hint on a line-1 `^`
no-match. R4 derived from the root the caller names: a
deposit root NOT named `archive` (`deposit_original`) is never rewritten --
`apply` without `--out-dir` is refused (dry run included), `--out-dir` inside
the root / equal to it / a symlink onto it is refused, the library refuses an
in-place rewrite and an `out=` under `root=`, and `--in-place-ok` rewrites the
root only when said explicitly and is recorded; `expect_min=0` is rejected by
the library, the manifest loader, `apply` and `check`; two hits on one line
record two distinct per-hit after-lines with col / match / replaced (a
multi-line DOTALL match and group references included); `--check` drift-checks
every declaration on a file -- a wrong pin on the second fails the second alone,
a wrong pin on the first does not fail a correct second, chained replay included.
A literal pattern with `flags="I"` is written by the matcher that counted it,
so `matches` equals the substitutions the run copy carries. The `archive/`
name belt fires only when no root is named -- `--root p/deposit
--out-dir p/archive` (a run copy the root-derived guard proved outside the
deposit) is accepted through the CLI and through `apply_repair(..., root=)`,
while an `out=` under `archive/` with no `root=` is still refused; every
`REPAIR FAIL` is printed once, on stderr, at each of the three CLI failure
sites (a `2>&1` caller sees one line).

## License

MIT License. Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
Third-party components keep their own licenses (THIRD_PARTY.md).
