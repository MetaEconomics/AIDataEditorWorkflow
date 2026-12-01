# stata_runner_selftest

Synthetic-fixture self-test for `../stata_runner_contract.py` (the S1-S6
Stata batch-run failure contract). Seven of the eight fixtures model these
failure modes, among them a log whose last `r(#);` line is nonzero beside a
zero exit status.

Run from anywhere (the fixtures directory defaults to `fixtures/` in this one, resolved beside
the script; `--fixtures-dir DIR` names another):

```
python3 tools/stata_runner_contract.py selftest
```

Expected: `selftest: 8/8 assertions passed` / `selftest: PASS`, exit 0.

## License

MIT License. Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
Third-party components keep their own licenses (THIRD_PARTY.md).
