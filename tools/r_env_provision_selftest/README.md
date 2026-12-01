# r_env_provision_selftest

Hermetic self-test for `../r_env_provision.py`, the vintage-pinned R package library provisioner. Every fixture is
synthetic: no transcript comes from a real R run, and the test reaches
no host beyond the loopback interface. A stub `Rscript` (a shell script written into a temporary directory at test time) stands in for
R: it records the environment and arguments it was called with and prints one of the canned transcripts below, so the
python side -- manifest parsing, snapshot-index resolution, the environment the R process is given, report parsing,
exit codes, lock handling -- is proven without R. The fetched-index path of `resolve` runs against a loopback HTTP
server started by the test (`--mirror`), never the real mirror: the test binds a TCP socket on 127.0.0.1 at an
ephemeral port for the span of those checks and connects once to 127.0.0.1:1 for the unreachable-mirror refusal, so
a host that forbids binding a TCP socket on loopback ends the selftest there with the `OSError`. Every tool run is made in a clean R environment: an
`R_LIBS` / `R_LIBS_USER` / `R_LIBS_SITE` the host exports is scrubbed (and said so), since it would rank a library
ahead of the vintage library and fail the real-R checks while the tool is right; the shadow check sets `R_LIBS` on
purpose. When a real `Rscript` is on PATH, six extra checks run
`check` / `install` on base packages and on DESCRIPTION-only fake packages (no install work, no network): the vintage
library is first on `.libPaths()` under `--vanilla` through the exported `R_LIBS_USER` alone (the library is passed
through a symlink and compared by realpath, since R reports resolved paths); an `R_LIBS` in the environment (which R
ranks ahead of `R_LIBS_USER`) is reported as `STACK-SHADOWED` with exit 1; an install with nothing to install exits 0;
the transitive-dependency walk classifies host / vintage / base / ABSENT dependencies from `DESCRIPTION` files and
names the host ones on the `DEPS-UNPINNED` line without touching the verdict.

Run from anywhere:

```
python3 tools/r_env_provision.py selftest                 # without a real Rscript on PATH the checks that need one SKIP
python3 tools/r_env_provision.py selftest --fixtures DIR  # another fixtures dir
```

Expected: `selftest: PASS`, exit 0. Runs under Python
3.9 or later (the repository floor).

| fixture | what it pins |
|---|---|
| `PACKAGES_synthetic` | a CRAN `src/contrib/PACKAGES` index in DCF form: six packages, one listed twice with two versions (the higher one must win), a continuation line inside `Imports` (folded), `NeedsCompilation` read. Also served by the loopback mirror for the fetched-index checks. |
| `manifest_synthetic.tsv` | a manifest with every source class: a `snapshot` row with a blank version (resolved from the index), a pinned snapshot row equal to the index, an `archive` row with a version and a dependency, a `base` row (never resolved or installed), a snapshot row absent from the index (`resolve` must fail on it), a row whose index record has the continuation line. |
| `manifest_resolved.tsv` | the same manifest fully resolved, minus the absent package; the CLI stub tests run `install`, `check` and `--only` on it. |
| `stub_install.out` | an `install` transcript: `LIBPATHS`, `MISSING-BEFORE`, `INSTALL` (snapshot, archive with its dependency), `PINNED-ALREADY` (a pin already satisfied by a host library is not reinstalled), one `PKG` line per manifest row (found version, pin, status, library, load result), `DEP` lines (a vintage, a host and a base dependency) and `DEPS-UNPINNED` naming the host one, `INSTALLED` / `STILL-MISSING`, `SUMMARY`, the R version line. Parsed into the report; the CLI must exit 0 and carry `deps_unpinned=1` on its verdict line. On one run the stub also creates a `00LOCK-<pkg>` directory while it runs and exits normally with it still there: that lock is another installer's (R removes its own on exit) and must be kept, reported `LOCK-PRESENT`. |
| `stub_check_drift.out` | a `check` transcript with one DRIFT (a newer host version shadows the pin), one ABSENT, one CONFORM-but-LOAD-FAIL (a dependency missing at load time), a `DEP` line for that ABSENT dependency -- the CLI must exit 1 and print the five counts. |
| `stub_dies.out` | R stopping before its `SUMMARY` line (an error mid-run): the CLI must exit 2 (refusal), never report a verdict; no `DEPS-UNPINNED` line, so the report's `deps_unpinned` is `null` (not reported), distinct from `[]` (reported, none). |
| `stub_hang.out` | the same transcript behind a 5 s sleep: with `--timeout 1` the CLI must kill its own R child, print `TIMEOUT after 1s`, record it in the `--log` transcript (written line by line, so a long install can be followed while it runs) and exit 2. |
| `stub_silent.out` | never printed: on this name the stub forks a 30 s sleeper into its own process group, records the pid, and stalls with NO output. With `--timeout 1` the CLI must still return in under 4 s (the deadline is wall-clock, not per line) and the recorded sleeper must be gone (the kill reaches the R child's subprocesses -- make, the compiler -- through the process group the tool created, nothing else); liveness is asked of the OS (`os.kill(pid, 0)`), and the probe is proven live on the machine first. A second run makes the sleeper LEAVE the process group (`setsid`) while it keeps R's output pipe: the group kill cannot reach it by design, so the tool must still return on its deadline, say `PIPE-HELD`, and leave it alone (it is recorded live afterwards). Under `install`, the stub announces a package the way `R CMD INSTALL` does (`* installing *source* package 'X' ...`), creates `00LOCK-X` and, beside it, a `00LOCK-<other>` for a package it never announced, then stalls: after the kill the tool must clear `00LOCK-X` (its own R's, in progress by its transcript) and keep the other, reported `LOCK-PRESENT`. |
| `stub_check_shadow.out` | a `check` transcript where every non-base package CONFORMs but `LIBPATHS` starts with another library and R printed `STACK-SHADOWED`: the CLI must exit 1 and say so -- the chain would load from that library, not the pinned one. Carries `DEPS-UNPINNED 0:` (reported, none). |

Also pinned in code (no fixture file): R version ordering (`1.2-10` > `1.2-9`; `0.9_40` == `0.9-40`; `5.2.3` <
`5.2.3.1`), manifest refusals (archive row without a version, unknown `source`, duplicate package, malformed package
name, a header with no package rows), `PIN-MISMATCH` when a manifest pin disagrees with the snapshot, `resolve --write`
round-trip, `resolve` without `--packages-file` against the loopback mirror (a date it does not serve = HTTP 404, a
mirror nobody listens on, a 200 that is not a PACKAGES index: each a one-line refusal with exit 2 and no traceback; the
served date resolves from the fetched index; a non-http `--mirror` refused), malformed `--snapshot` refused, `--only`
naming a package the manifest lacks refused, `check` on a `--lib` that does not exist refused (R would silently drop it
from `R_LIBS_USER`), a `--libs-extra` entry that is not a directory refused by name on `check` and `install` (the same
silent drop), `install` on a `--lib` that is an existing file or a path under one refused (exit 2, never a traceback),
`00LOCK-<pkg>` handling (a lock the tool did not create is reported `LOCK-PRESENT` and left in place -- a plain
`R CMD INSTALL` may hold it; a lock is the tool's own only for the package its R's transcript reports in progress:
the one a dead earlier run of the tool recorded as in progress in the library's state file is cleared while a lock
that run merely saw appear is kept; after the tool's own R is killed the in-progress package's lock is cleared and a
neighbour's is kept; `--clear-locks` removes every lock; the attribution rule itself is pinned on synthetic transcript
lines), the library lock held by another process (`LOCK-WAIT` said at once, refused at `--timeout`, never a silent
wait), the environment the R process receives (`R_LIBS_USER` = vintage lib first then `--libs-extra`; `MAKEFLAGS=-j1`;
single-thread BLAS; `--vanilla`; the snapshot repository URL as the third argument), and the lock file created in the
library directory.

## License

MIT License. Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
Third-party components keep their own licenses (THIRD_PARTY.md).
