#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""repairs.py -- the shared DECLARED-REPAIR helper for run copies of deposit code.

Every automated repair a port applies to a shipped program (a path re-point, a
`parfor` -> `for` rewrite, a removed `addpath`, an unshipped-function rename) is
a SUBSTITUTION that the runner declares and this module applies. The contract:

  R1  a declared repair ASSERTS ITS MATCH COUNT. The default is at least one
      match (`expect_min=1`); an upper bound (`expect_max`) is optional. Zero
      matches raises `RepairNoMatch`, more than `expect_max` raises
      `RepairOverMatch`. Nothing is written when any repair of a file fails;
      the caller's run FAILS instead of booking a silent no-op. `expect_min`
      is at least 1: a declaration that may match zero times is that no-op
      and is rejected (R5); a re-run on an already-repaired copy is
      `idempotent=True`.
  R2  every applied repair is RECORDED: one `repairs[]` entry carrying the
      file, the pattern and replacement, the expected and observed counts,
      each hit as file:line with the line before and after -- per HIT: the
      1-based `col`, the matched text, what that hit became, and the line(s)
      it spans with that hit alone substituted, so two hits on one line
      record two distinct after-lines -- and the sha256 of the file before
      and after the write (`RepairLog` -> JSON).
  R3  the record is REPLAYABLE. `--check` replays every declared repair
      read-only against the pristine archive: the pattern must match within
      the declared bounds on the pristine bytes, and when a declaration
      carries `sha256_before` / `sha256_pristine` the pristine file must
      still hash to it -- checked for EVERY declaration, a mismatch fails
      that declaration alone (a repair declared against one deposit vintage
      does not silently apply to another). `--check` writes nothing and
      launches no engine, so the proof is available BEFORE a long run starts.
  R4  received programs are never edited in place (WORKFLOW.md phase 3,
      execution discipline 4). Every apply writes a RUN COPY: an in-place
      rewrite (`out=` omitted, or resolving to the file) is refused unless
      `in_place_ok=True` / `--in-place-ok` says so explicitly, whatever the
      directory is called; a run copy that resolves to or under the deposit
      root (`root=` / `--root`, realpath on both ends, so a symlink counts)
      is refused the same way, and the CLI requires `--out-dir` outside
      `--root`. The guard is derived from the ROOT the caller names, not
      from a directory name: a target the root proved outside the deposit
      is accepted whatever it is called (`--root p/deposit --out-dir
      p/archive` is a run copy). The `archive/` name belt fires ONLY when
      no root is passed (a library caller's fallback). The guard runs
      before the file is read and applies to dry runs; the opt-in is
      recorded on every repair (`in_place_ok`).
  R5  a declaration is REJECTED before anything is matched when it cannot be
      a repair: an empty pattern, a pattern that matches the empty string
      (`\\?`, `x*`: it matches everywhere and rewrites the whole file), an
      invalid regex or flag letter, negative or inverted bounds, a manifest
      `file` that is absolute or escapes the root with `..`.
      `RepairDeclaration` (a `RepairError` and a `ValueError`) is raised and
      nothing is written.

Library use (a case `port/run_all.py`, or a per-run runner it calls)
----------------------------------------------------------------------
    from repairs import apply_repair, RepairLog, RepairError

    log = RepairLog(os.path.join(CASE, "logs", "repairs_%s.log" % UTCSTAMP))
    try:
        apply_repair(src, r"parfor\\s+i\\s*=", "for i=",
                     out=run_copy, root=DEPOSIT, expect_min=1, expect_max=1,
                     desc="serial loop: the pool is not needed", log=log)
        apply_repair(src2, "addpath('author-machine-folder')", "",
                     literal=True, out=run_copy2, root=DEPOSIT, log=log,
                     desc="author addpath removed")
    except RepairError as e:        # RepairNoMatch / RepairOverMatch / ...
        print("REPAIR FAIL (nothing written, nothing booked): %s" % e)
        sys.exit(2)
    log.write()                     # logs/repairs_<UTCstamp>.log: {"repairs": [...]} (JSON text)

  apply_repair(file, pattern, replacement, expect_min=1, expect_max=None, *,
               out=None, literal=False, flags=0, desc="", repair_id=None,
               log=None, dry_run=False, idempotent=False, in_place_ok=False,
               record_file=None, pristine_sha256=None, chained=False,
               root=None)
      -> the record dict (also appended to `log`)

  `out=` is the run copy (R4: omitted or equal to `file` is an in-place
  rewrite and needs `in_place_ok=True`); pass `root=` (the deposit root) so a
  run copy under the root is refused too. Pass `record_file=` (the path
  RELATIVE to the deposit root) whenever `file` is absolute: the record is
  replayed by `--check --root <deposit root>`, and a record carrying an
  absolute path is rejected at load (it names a host, not a deposit). When
  `file` is the output of an earlier repair, pass the pristine file's hash as
  `pristine_sha256=` and `chained=True` (rewriting that run copy in place is
  an `in_place_ok=True` call: the run copy is yours, the root is not).

  `pattern` is a regular expression (Python `re`; `flags` are passed through,
  `re.MULTILINE` is a common one) unless `literal=True`, in which case both
  `pattern` and `replacement` are plain strings and need no escaping -- which
  is what `literal` is for, since a pattern written with doubled backslashes
  matches zero times as a regex. Text is decoded as UTF-8 with
  `surrogateescape` and written back the same way, so bytes outside UTF-8 and
  CRLF line ends survive untouched; a `\\r` before `\\n` is part of the line as
  far as `$` is concerned.

  `idempotent=True` lets a runner re-run on an already-repaired copy: when the
  pattern matches zero times but the replacement text (a non-empty string with
  no group references) is present at least `expect_min` times, the record is
  booked `state="already-applied"` and nothing is raised or written.

  `subn_guarded(text, pattern, replacement, ...)` is the in-memory core for
  runners that build variants without touching disk; it returns
  `(new_text, n, hits)` and raises the same exceptions.

Declarative use (a JSON manifest, replayed by `--check`)
--------------------------------------------------------
    {"repairs": [
      {"id": "R1", "file": "code/collect.m", "literal": true,
       "pattern": "results\\\\", "replacement": "", "expect_min": 1,
       "expect_max": 2, "desc": "'results\\\\' load prefix -> local cwd"},
      {"id": "R2", "file": "code/main.m",
       "pattern": "^parfor\\\\b", "replacement": "for", "flags": "M",
       "expect_min": 1, "expect_max": 1, "desc": "serial loop"}]}

    python3 tools/repairs.py apply --manifest port/repairs.json --root ROOT \\
            --out-dir SCRATCH --record logs/repairs_<UTCstamp>.log
    python3 tools/repairs.py check --manifest logs/repairs_<UTCstamp>.log --root ROOT
    python3 tools/repairs.py --check --manifest port/repairs.json --root ROOT

  The declaration lives under `port/` (`port/repairs.json`); the record `apply` writes is a run
  product of the step, so under `logs/` it takes the `<step>_<UTCstamp>.log`
  name the logs contract (WORKFLOW.md, "The logs contract") gives a step's
  run products -- a JSON document under a `.log` name; `check` reads it
  by content, whatever the name.

  `--root` is the pristine (or staged) deposit root every `file` is relative
  to; `--out-dir` mirrors the relative paths for the run copies and is
  REQUIRED for `apply` (dry runs included) unless `--in-place-ok` is the
  explicit opt-in; an `--out-dir` that resolves to or under `--root` is
  refused the same way (rc 2, `REPAIR FAIL`, nothing written). Repairs
  declared against the same file CHAIN under `apply` (the second reads the
  first's output and rewrites that run copy; its record says `chained` +
  `in_place` and pins `sha256_pristine`). `check` accepts either a
  declaration manifest or a record written by `RepairLog`; the pristine file
  must still hash to every declaration's recorded `sha256_pristine`
  (`sha256_before` for a hand-written declaration). By default a declaration
  is matched repair-by-repair against the pristine bytes and a record is
  replayed as a chain (`--chain` / `--no-chain` override). Output is one line
  per repair,

      REPAIR-CHECK <id> PASS|FAIL <file>:<lines> matches=<n> expected=[min,max]

  then `REPAIRS CHECK: OK|FAIL (<k> declared, ...)`; exit 0 iff OK. `apply`
  prints `REPAIR APPLY <id> ...` per repair and exits 2 on the first
  failure with nothing written for that file.

Selftest
--------
    python3 tools/repairs.py selftest        (or --selftest)
    python3 -m pytest tools/repairs_selftest -q

  Synthetic fixtures built in a temporary directory: the zero-match trap, an
  over-match, a literal pattern with regex metacharacters, a CRLF file, the
  idempotent re-run, dry-run, the in-place refusal, the record's file:line and
  hashes, `--check` against a pristine copy that (a) matches, (b) drifted,
  (c) never matched; the root-derived guard on a deposit root NOT named
  archive (in place, `--out-dir` inside it, a symlink onto it, `out=` under
  `root=`, dry run), `expect_min=0` rejected, two hits on one line, a wrong
  pin on the second of two declarations, `--root p/deposit --out-dir
  p/archive` accepted (the name belt fires only without a root), `REPAIR
  FAIL` once, on stderr, at each CLI failure site.
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import os
import re
import sys
import time

__version__ = "0.1.0"

_FLAG_LETTERS = {"I": re.IGNORECASE, "M": re.MULTILINE, "S": re.DOTALL,
                 "X": re.VERBOSE, "A": re.ASCII}


# --------------------------------------------------------------------------- errors
class RepairError(RuntimeError):
    """Base class: a declared repair could not be applied as declared."""


class RepairNoMatch(RepairError):
    """A declared repair matched zero times (fewer than `expect_min`)."""


class RepairOverMatch(RepairError):
    """A declared repair matched more than `expect_max` times."""


class RepairFileMissing(RepairError):
    """The file a repair is declared against does not exist."""


class RepairInPlace(RepairError):
    """Refused without `in_place_ok`: an in-place rewrite, or a run copy under the deposit
    root (under an `archive/` path when no root is named)."""


class RepairDrift(RepairError):
    """`--check`: the pristine file no longer hashes to the record's sha256_before."""


class RepairDeclaration(RepairError, ValueError):
    """The declaration itself cannot be a repair: empty or zero-width pattern, invalid
    regex or flag letter, negative / inverted bounds, an absolute or `..` manifest file."""


class RepairEmptyMatch(RepairDeclaration):
    """The pattern matched the empty string (a zero-width match rewrites nothing it names)."""


# --------------------------------------------------------------------------- helpers
def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _decode(b: bytes) -> str:
    return b.decode("utf-8", errors="surrogateescape")


def _encode(s: str) -> bytes:
    return s.encode("utf-8", errors="surrogateescape")


def _compile(pattern, literal: bool, flags):
    if not isinstance(pattern, str) or pattern == "":
        raise RepairDeclaration("a declared repair needs a non-empty pattern string (got %r)"
                                % (pattern,))
    if isinstance(flags, str):
        f = 0
        for ch in flags:
            if ch not in _FLAG_LETTERS:
                raise RepairDeclaration("unknown regex flag letter %r (use I M S X A)" % ch)
            f |= _FLAG_LETTERS[ch]
        flags = f
    elif flags is not None and not isinstance(flags, int):
        raise RepairDeclaration("flags must be an int or a string of letters, got %r" % (flags,))
    try:
        if literal:
            return re.compile(re.escape(pattern), flags or 0)
        return re.compile(pattern, flags or 0)
    except re.error as e:
        raise RepairDeclaration("invalid regular expression %r: %s" % (pattern, e))


def _as_bound(v, name: str):
    if v is None:
        return None
    try:
        if isinstance(v, bool):
            raise TypeError
        return int(v)
    except (TypeError, ValueError):
        raise RepairDeclaration("%s must be an integer or null, got %r" % (name, v))


def _check_bounds(expect_min, expect_max):
    if expect_min < 1:
        # a repair that may match zero times IS the silent no-op R1 refuses; a
        # re-run on an already-repaired copy is `idempotent=True`, and an absence
        # assertion is not a repair
        raise RepairDeclaration("expect_min must be >= 1 (got %r): a declared repair asserts at "
                                "least one match -- expect_min=0 is the silent no-op this tool "
                                "refuses (re-runs on a repaired copy use idempotent=True)"
                                % (expect_min,))
    if expect_max is not None and expect_max < expect_min:
        raise RepairDeclaration("expect_max (%r) < expect_min (%r)" % (expect_max, expect_min))


def _check_rel_file(f, i: int) -> str:
    if not isinstance(f, str) or not f:
        raise RepairDeclaration("repair #%d: `file` must be a non-empty relative path" % i)
    if os.path.isabs(f) or (os.altsep and f.startswith(os.altsep)):
        raise RepairDeclaration("repair #%d: `file` must be relative to --root, got absolute %r "
                                "(a record is written with record_file=<path relative to the "
                                "deposit root>)" % (i, f))
    parts = os.path.normpath(f).replace(os.sep, "/").split("/")
    if ".." in parts:
        raise RepairDeclaration("repair #%d: `file` escapes --root with '..': %r" % (i, f))
    return f


def _has_group_refs(replacement: str) -> bool:
    return bool(re.search(r"\\(?:\d|g<)", replacement))


def _line_starts(text: str):
    starts = [0]
    for m in re.finditer(r"\n", text):
        starts.append(m.end())
    return starts


def _line_of(starts, pos: int) -> int:
    return bisect.bisect_right(starts, pos)      # 1-based


def _is_archive_path(path: str) -> bool:
    # the NAME belt (secondary): a symlink outside archive/ that points into it is still
    # the archive. The primary guard is `_is_under(target, root)` -- derived from the
    # deposit root the caller names, whatever that directory is called.
    parts = os.path.normpath(os.path.realpath(path)).split(os.sep)
    return "archive" in parts


def _same_path(a: str, b: str) -> bool:
    return os.path.realpath(a) == os.path.realpath(b)


def _is_under(path: str, root: str) -> bool:
    """True iff `path` resolves to `root` or to something inside it (realpath on both)."""
    p = os.path.realpath(path)
    r = os.path.realpath(root)
    try:
        return os.path.commonpath([p, r]) == r
    except ValueError:              # different drives (Windows): not under
        return False


def _guard_target(file: str, target: str, in_place: bool, root, in_place_ok: bool):
    """R4. Raise RepairInPlace unless the write is allowed:
    - an in-place rewrite (no `out=`, or `out=` resolving to `file`) needs the explicit
      `in_place_ok=True`, whatever the directory is called;
    - with a `root`: a run copy that resolves under it (the deposit root the caller names)
      needs it too -- and that is the whole guard: a target the root proved outside the
      deposit is accepted whatever it is called (`.../archive/` included);
    - with NO `root`: a run copy under any `archive/` component (the name belt) needs it
      too. The belt is the fallback for a caller that named no root, never a second
      refusal on top of the root-derived guard."""
    if in_place_ok:
        return
    if in_place:
        raise RepairInPlace("%s: refusing to rewrite the file in place -- every apply writes "
                            "a run copy (out=...); in_place_ok=True is the explicit opt-in"
                            % file)
    if root is not None:
        if _is_under(target, root):
            raise RepairInPlace("%s: refusing to write the run copy %s under the deposit root "
                                "%s; choose an out= outside the root or pass in_place_ok=True"
                                % (file, target, root))
    elif _is_archive_path(target):
        raise RepairInPlace("%s: refusing to write a run copy under an archive/ path (%s) with "
                            "no root= named; pass root=<deposit root> (the guard is then derived "
                            "from it), choose an out= outside the archive, or pass "
                            "in_place_ok=True" % (file, target))


# --------------------------------------------------------------------------- core
def subn_guarded(text: str, pattern, replacement: str, expect_min: int = 1,
                 expect_max=None, *, literal: bool = False, flags=0,
                 idempotent: bool = False, where: str = "<text>"):
    """Substitute with a match-count assertion. Returns (new_text, n, hits) where
    hits = [{"line", "col", "match", "replaced", "before", "after"}] in source
    order (empty when already-applied): `line`/`col` are 1-based, `match` is the
    matched text, `replaced` what THIS hit became, `before` the line(s) the hit
    spans as read and `after` those lines with THIS hit alone substituted -- two
    hits on one line record two distinct after-lines. Raises
    RepairNoMatch / RepairOverMatch / RepairDeclaration (empty or zero-width
    pattern, invalid regex, bad bounds; expect_min must be >= 1)."""
    expect_min = _as_bound(expect_min, "expect_min")
    expect_max = _as_bound(expect_max, "expect_max")
    if expect_min is None:
        expect_min = 1
    _check_bounds(expect_min, expect_max)
    rx = _compile(pattern, literal, flags)
    starts = _line_starts(text)
    hits = []
    for m in rx.finditer(text):
        ln = _line_of(starts, m.start())
        if m.end() == m.start():
            raise RepairEmptyMatch("%s: declared repair matches the EMPTY STRING at line %d "
                                   "(a zero-width match rewrites nothing it names; the pattern "
                                   "is not a repair): %s"
                                   % (where, ln, pattern if literal else "/%s/" % pattern))
        ln_end = _line_of(starts, m.end() - 1)          # line of the match's last character
        a = starts[ln - 1]
        b = starts[ln_end] if ln_end < len(starts) else len(text)
        span = text[a:b]                                # the line(s) this hit spans, as read
        replaced = replacement if literal else m.expand(replacement)
        after = span[:m.start() - a] + replaced + span[m.end() - a:]
        hits.append({"line": ln, "col": m.start() - a + 1, "match": m.group(0),
                     "replaced": replaced, "before": span.strip(), "after": after.strip()})
    n = len(hits)
    if n < expect_min:
        if idempotent and n == 0 and replacement and \
                (literal or not _has_group_refs(replacement)) and \
                text.count(replacement) >= expect_min:
            return text, 0, []          # already applied on this copy
        hint = ""
        if text.startswith("\ufeff"):
            hint = " (the file starts with a UTF-8 BOM: a `^` start-of-line match on line 1 lands after it)"
        raise RepairNoMatch("%s: declared repair matched %d time(s), expected at least %d: %s%s"
                            % (where, n, expect_min,
                               pattern if literal else "/%s/" % pattern, hint))
    if expect_max is not None and n > expect_max:
        raise RepairOverMatch("%s: declared repair matched %d time(s), expected at most %d "
                              "(lines %s): %s"
                              % (where, n, expect_max, ",".join(str(h["line"]) for h in hits),
                                 pattern if literal else "/%s/" % pattern))
    # the WRITE uses the same compiled matcher that produced the count, so `matches` and the
    # substitutions written agree under every flag (a literal pattern with flags="I" counted
    # case-insensitively by the matcher but rewritten by a case-sensitive str.replace would
    # record a hit the run copy does not carry -- the record must describe the write)
    new = rx.sub((lambda m: replacement) if literal else replacement, text)
    return new, n, hits


class RepairLog:
    """Collects `repairs[]` records; `write()` emits {"version", "written_utc", "repairs"}."""

    def __init__(self, path=None):
        self.path = path
        self.repairs = []

    def add(self, rec: dict):
        self.repairs.append(rec)
        return rec

    def as_dict(self) -> dict:
        return {"format": "repairs-record", "version": __version__,
                "written_utc": _utc(), "repairs": list(self.repairs)}

    def write(self, path=None) -> str:
        path = path or self.path
        if not path:
            raise ValueError("RepairLog.write: no path")
        os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.as_dict(), fh, indent=1)
            fh.write("\n")
        return path


def apply_repair(file: str, pattern, replacement: str, expect_min: int = 1,
                 expect_max=None, *, out=None, literal: bool = False, flags=0,
                 desc: str = "", repair_id=None, log=None, dry_run: bool = False,
                 idempotent: bool = False, in_place_ok: bool = False,
                 record_file=None, pristine_sha256=None, chained: bool = False,
                 root=None) -> dict:
    """Apply one declared repair to `file`, writing the result to `out` (a run
    copy). Returns the record dict (also appended to `log`).

    R4: an in-place rewrite (`out` omitted, or resolving to `file`) is refused
    unless `in_place_ok=True` says so explicitly, whatever the directory is
    called; pass `root=` (the deposit root) and a run copy resolving under it is
    refused the same way -- the guard is derived from the root, not from a
    directory name, and a target outside the root is accepted whatever it is
    called. Only when NO root is passed does an `archive/` component in the
    target refuse (the name belt, a fallback). The guard runs before the file
    is read and applies to dry runs, so a dry run reports what apply would do.

    Raises RepairFileMissing, RepairNoMatch, RepairOverMatch, RepairInPlace,
    RepairDeclaration. `record_file` overrides the `file` string stored in the
    record (e.g. a path relative to the deposit root when `file` is absolute).
    When `file` is itself the output of an earlier repair (a chain), pass the
    pristine file's hash as `pristine_sha256` and `chained=True` so `--check`
    can replay the chain in order and still pin the pristine bytes."""
    if not os.path.isfile(file):
        raise RepairFileMissing("%s: no such file (declared repair %s)"
                                % (file, repair_id or desc or pattern))
    target = out or file
    in_place = out is None or _same_path(target, file)
    _guard_target(file, target, in_place, root, in_place_ok)
    with open(file, "rb") as fh:
        raw = fh.read()
    text = _decode(raw)
    new, n, hits = subn_guarded(text, pattern, replacement, expect_min, expect_max,
                                literal=literal, flags=flags, idempotent=idempotent,
                                where=file)
    state = "applied" if n else "already-applied"
    rec = {
        "id": repair_id,
        "desc": desc,
        "file": record_file or file,
        "out": target,
        "pattern": pattern,
        "literal": bool(literal),
        "flags": flags if isinstance(flags, str) else int(flags or 0),
        "replacement": replacement,
        "expect_min": expect_min,
        "expect_max": expect_max,
        "matches": n,
        "lines": hits,
        "at": ["%s:%d" % (record_file or file, h["line"]) for h in hits],
        "sha256_before": sha256_bytes(raw),
        "sha256_after": sha256_bytes(_encode(new)) if n else sha256_bytes(raw),
        "sha256_pristine": pristine_sha256 or sha256_bytes(raw),
        "chained": bool(chained),
        "state": state,
        "written": False,
        "in_place": in_place,
        "in_place_ok": bool(in_place_ok),
        "stamp_utc": _utc(),
    }
    if dry_run:
        rec["state"] = "dry-run:" + state
    elif n:
        os.makedirs(os.path.dirname(os.path.abspath(target)) or ".", exist_ok=True)
        with open(target, "wb") as fh:
            fh.write(_encode(new))
        rec["written"] = True
    elif not in_place:
        # already applied and a separate run copy requested: copy the bytes through
        os.makedirs(os.path.dirname(os.path.abspath(target)) or ".", exist_ok=True)
        with open(target, "wb") as fh:
            fh.write(raw)
        rec["written"] = True
    if log is not None:
        log.add(rec)
    return rec


# --------------------------------------------------------------------------- declarative
def _norm_decl(d: dict, i: int) -> dict:
    if not isinstance(d, dict) or "file" not in d or "pattern" not in d or "replacement" not in d:
        raise RepairDeclaration("repair #%d: needs file, pattern, replacement" % i)
    if not isinstance(d["pattern"], str) or not isinstance(d["replacement"], str):
        raise RepairDeclaration("repair #%d: pattern and replacement must be strings" % i)
    expect_min = _as_bound(d.get("expect_min", 1), "repair #%d expect_min" % i)
    expect_max = _as_bound(d.get("expect_max"), "repair #%d expect_max" % i)
    if expect_min is None:
        expect_min = 1
    _check_bounds(expect_min, expect_max)
    # compile now: an invalid regex / flag letter / empty pattern is rejected at load time,
    # before any file is read, for `apply` and `check` alike
    _compile(d["pattern"], bool(d.get("literal", False)), d.get("flags", 0))
    return {
        "id": d.get("id") or "R%d" % (i + 1),
        "file": _check_rel_file(d["file"], i),
        "pattern": d["pattern"],
        "replacement": d["replacement"],
        "literal": bool(d.get("literal", False)),
        "flags": d.get("flags", 0),
        "expect_min": expect_min,
        "expect_max": expect_max,
        "desc": d.get("desc", ""),
        # a record pins the PRISTINE bytes (a chained record's sha256_before is the
        # previous repair's output); a hand-written declaration may pin either
        "sha256_before": d.get("sha256_pristine") or d.get("sha256_before"),
        "chained": bool(d.get("chained", False)),
        "idempotent": bool(d.get("idempotent", False)),
    }


def load_manifest(path: str):
    with open(path, encoding="utf-8") as fh:
        m = json.load(fh)
    if isinstance(m, list):
        items = m
    else:
        items = m.get("repairs", [])
    return [_norm_decl(d, i) for i, d in enumerate(items)]


def guard_out_dir(root, out_dir, in_place_ok: bool = False):
    """R4 for a manifest apply: `out_dir` is required (a run-copy directory outside
    `root`) unless `in_place_ok` is the explicit opt-in; an `out_dir` that resolves
    to or under `root` is refused the same way. The guard is derived from `root`:
    an `out_dir` outside it is accepted whatever it is called (`--root p/deposit
    --out-dir p/archive` is a run copy outside the deposit). The `archive/` name
    belt fires only when `root` is None (a library caller that named no root).
    Raises RepairInPlace; returns None."""
    if in_place_ok:
        return
    if out_dir is None:
        raise RepairInPlace("apply needs --out-dir (a run-copy directory outside --root %s); "
                            "--in-place-ok is the explicit opt-in to rewrite under the root"
                            % root)
    if root is not None:
        if _is_under(out_dir, root):
            raise RepairInPlace("--out-dir %s resolves to or under --root %s; choose a run-copy "
                                "directory outside the root or pass --in-place-ok"
                                % (out_dir, root))
    elif _is_archive_path(out_dir):
        raise RepairInPlace("out_dir %s resolves under an archive/ path and no root is named; "
                            "pass root=<deposit root>, choose a run-copy directory outside the "
                            "archive, or pass in_place_ok" % out_dir)


def apply_all(declared, root: str, out_dir=None, log=None, dry_run=False,
              in_place_ok=False):
    """Apply every declared repair, `file` relative to `root`; run copies land under
    `out_dir` at the same relative path. `out_dir` is required unless `in_place_ok`
    (see `guard_out_dir`; checked before any file is read, dry run included).
    Repairs declared against the same file CHAIN: the second reads the first's
    output and rewrites that run copy (the record says `chained` + `in_place` on the
    run copy, never on `root`, and pins the pristine hash). Stops at the first
    failure (nothing of that file written). Returns the list of records."""
    guard_out_dir(root, out_dir, in_place_ok)
    recs = []
    produced = {}          # relfile -> {"out": path written, "pristine": sha256}
    for d in declared:
        dst = os.path.join(out_dir, d["file"]) if out_dir else None
        prev = produced.get(d["file"]) if not dry_run else None
        if prev:
            src, pristine, chained = prev["out"], prev["pristine"], True
        else:
            src, pristine, chained = os.path.join(root, d["file"]), None, False
        rec = apply_repair(src, d["pattern"], d["replacement"], d["expect_min"],
                           d["expect_max"], out=dst, literal=d["literal"],
                           flags=d["flags"], desc=d["desc"], repair_id=d["id"], log=log,
                           dry_run=dry_run, idempotent=d["idempotent"],
                           # a chained step rewrites the run copy the previous step wrote
                           # under out_dir (already proven outside root); that is the one
                           # in-place write apply_all makes on its own authority
                           in_place_ok=in_place_ok or chained, record_file=d["file"],
                           pristine_sha256=pristine, chained=chained, root=root)
        if not dry_run:
            produced[d["file"]] = {"out": rec["out"], "pristine": rec["sha256_pristine"]}
        recs.append(rec)
        print("REPAIR %s %s %s matches=%d expected=[%s,%s] %s -> %s%s"
              % ("DRY-RUN" if dry_run else "APPLY", rec["id"], rec["state"], rec["matches"],
                 d["expect_min"], "inf" if d["expect_max"] is None else d["expect_max"],
                 ",".join(rec["at"]) or d["file"], rec["out"],
                 (" -- " + d["desc"]) if d["desc"] else ""))
    return recs


def check_all(declared, root: str, chain=None):
    """Replay every declared repair READ-ONLY against `root`. Returns (ok, rows).

    Each file is read once; EVERY declaration's `sha256_before` / `sha256_pristine`
    is checked against the file's pristine hash (drift = FAIL for that
    declaration alone: the check is per declaration, not per file). With
    `chain=False` every repair is matched against the pristine text;
    with `chain=True` repairs on the same file are replayed in declaration order
    on an in-memory copy, so a repair that only matches after an earlier one is
    checked the way it was applied. `chain=None` chains iff any declaration says
    `chained` (a RepairLog record)."""
    if chain is None:
        chain = any(d.get("chained") for d in declared)
    rows = []
    ok = True
    cache = {}             # relfile -> {"text": current text, "sha256_pristine", "missing"}
    for d in declared:
        p = os.path.join(root, d["file"])
        row = {"id": d["id"], "file": d["file"], "expect_min": d["expect_min"],
               "expect_max": d["expect_max"], "matches": None, "at": [], "pass": False,
               "why": "", "against": "chained" if chain else "pristine"}
        if d["file"] not in cache:
            entry = {"text": None, "sha256_pristine": None, "missing": ""}
            if not os.path.isfile(p):
                entry["missing"] = "file missing under root"
            else:
                with open(p, "rb") as fh:
                    raw = fh.read()
                entry["sha256_pristine"] = sha256_bytes(raw)
                entry["text"] = _decode(raw)
            cache[d["file"]] = entry
        entry = cache[d["file"]]
        row["sha256_pristine"] = entry["sha256_pristine"]
        pinned = d.get("sha256_before")
        if entry["missing"]:
            row["why"] = entry["missing"]
        elif pinned and pinned != entry["sha256_pristine"]:
            row["why"] = ("pristine sha256 %s != recorded sha256 %s (drift)"
                          % (entry["sha256_pristine"][:16], pinned[:16]))
        else:
            try:
                new, n, hits = subn_guarded(entry["text"], d["pattern"], d["replacement"],
                                            d["expect_min"], d["expect_max"],
                                            literal=d["literal"], flags=d["flags"],
                                            idempotent=False, where=d["file"])
                row["matches"] = n
                row["at"] = ["%s:%d" % (d["file"], h["line"]) for h in hits]
                row["lines"] = hits
                row["pass"] = True
                if chain:
                    entry["text"] = new
            except RepairError as e:
                row["why"] = str(e)
                m = re.search(r"matched (\d+) time", str(e))
                if m:
                    row["matches"] = int(m.group(1))
        ok = ok and row["pass"]
        rows.append(row)
        print("REPAIR-CHECK %s %s %s matches=%s expected=[%s,%s] against=%s%s"
              % (row["id"], "PASS" if row["pass"] else "FAIL",
                 ",".join(row["at"]) or d["file"],
                 "-" if row["matches"] is None else row["matches"],
                 d["expect_min"], "inf" if d["expect_max"] is None else d["expect_max"],
                 row["against"], (" -- " + row["why"]) if row["why"] else ""))
    print("REPAIRS CHECK: %s (%d declared, %s)"
          % ("OK" if ok else "FAIL", len(declared),
             "chained replay" if chain else "each against the pristine bytes"))
    return ok, rows


# --------------------------------------------------------------------------- selftest
def selftest(verbose=True) -> int:
    import shutil
    import subprocess
    import tempfile

    results = []

    def check(name, cond, detail=""):
        results.append(bool(cond))
        if verbose:
            print("REPAIRS-SELFTEST %-40s %s%s" % (name, "PASS" if cond else "FAIL",
                                                   (" -- " + detail) if detail else ""))

    work = tempfile.mkdtemp(prefix="repairs_selftest_")
    try:
        arch = os.path.join(work, "archive", "code")
        os.makedirs(arch)
        prog = os.path.join(arch, "prog.m")
        body = ("% synthetic program\n"
                "addpath('author-folder\\lib')\n"
                "load('results\\state_a.mat')\n"
                "parfor i = 1:10\n"
                "  x(i) = i;\n"
                "end\n"
                "load('results\\state_b.mat')\n")
        with open(prog, "wb") as fh:
            fh.write(body.encode())
        sha_prog = sha256_file(prog)
        outdir = os.path.join(work, "run")
        log = RepairLog(os.path.join(work, "logs", "repairs.json"))

        # 1. literal with regex metacharacters and a backslash: 2 matches, bounded
        rec = apply_repair(prog, "results\\", "", expect_min=1, expect_max=2, literal=True,
                           out=os.path.join(outdir, "prog.m"), desc="load prefix -> cwd",
                           repair_id="R1", log=log, record_file="code/prog.m")
        check("literal backslash matches twice", rec["matches"] == 2 and rec["written"])
        check("record carries file:line", rec["at"] == ["code/prog.m:3", "code/prog.m:7"],
              str(rec["at"]))
        check("record before/after lines",
              rec["lines"][0]["before"] == "load('results\\state_a.mat')"
              and rec["lines"][0]["after"] == "load('state_a.mat')"
              and rec["lines"][0]["col"] == 7 and rec["lines"][0]["match"] == "results\\"
              and rec["lines"][0]["replaced"] == "")
        check("record hashes", rec["sha256_before"] == sha_prog
              and rec["sha256_after"] == sha256_file(os.path.join(outdir, "prog.m"))
              and rec["sha256_after"] != rec["sha256_before"])
        check("pristine untouched", sha256_file(prog) == sha_prog)

        # 2. the zero-match trap: doubled backslashes in an r-string
        try:
            apply_repair(prog, r"results\\\\", "", literal=False,
                         out=os.path.join(outdir, "prog2.m"), repair_id="R0")
            check("zero-match raises RepairNoMatch", False)
        except RepairNoMatch as e:
            check("zero-match raises RepairNoMatch", "matched 0 time" in str(e))
        check("zero-match wrote nothing", not os.path.exists(os.path.join(outdir, "prog2.m")))

        # 3. over-match
        try:
            apply_repair(prog, "results\\", "", expect_max=1, literal=True,
                         out=os.path.join(outdir, "prog3.m"), repair_id="R2")
            check("over-match raises RepairOverMatch", False)
        except RepairOverMatch as e:
            check("over-match raises RepairOverMatch", "matched 2 time" in str(e)
                  and "lines 3,7" in str(e))
        check("over-match wrote nothing", not os.path.exists(os.path.join(outdir, "prog3.m")))

        # 4. regex on the run copy: parfor -> for, exactly one, MULTILINE flag letter.
        #    An in-place rewrite -- even of a run copy in a directory not named archive --
        #    needs the explicit in_place_ok=True.
        run1 = os.path.join(outdir, "prog.m")
        sha_run1 = sha256_file(run1)
        try:
            apply_repair(run1, r"^parfor\b", "for", flags="M", repair_id="R3")
            check("in-place on a run copy without in_place_ok refused", False, "written")
        except RepairInPlace:
            check("in-place on a run copy without in_place_ok refused",
                  sha256_file(run1) == sha_run1)
        rec = apply_repair(run1, r"^parfor\b", "for", expect_min=1, expect_max=1, flags="M",
                           repair_id="R3", log=log, desc="serial loop", record_file="code/prog.m",
                           pristine_sha256=sha_prog, chained=True, in_place_ok=True)
        check("regex repair in place on the run copy (opt-in)", rec["matches"] == 1
              and rec["lines"][0]["line"] == 4 and rec["lines"][0]["after"] == "for i = 1:10"
              and rec["in_place"] and rec["in_place_ok"])
        with open(run1, "rb") as fh:
            got = fh.read().decode()
        check("run copy carries both repairs", "parfor" not in got and "results\\" not in got
              and "load('state_b.mat')" in got)

        # 5. idempotent re-run: zero matches but the replacement is present
        rec = apply_repair(run1, r"^parfor\b", "for", flags="M", idempotent=True,
                           repair_id="R3b", log=log, record_file="code/prog.m",
                           pristine_sha256=sha_prog, chained=True, in_place_ok=True)
        check("idempotent re-run -> already-applied", rec["state"] == "already-applied"
              and rec["matches"] == 0 and not rec["written"])
        try:
            apply_repair(run1, r"^parfor\b", "for", flags="M", repair_id="R3c", in_place_ok=True)
            check("strict re-run raises", False)
        except RepairNoMatch:
            check("strict re-run raises", True)

        # 6. dry run writes nothing
        rec = apply_repair(prog, "addpath('author-folder\\lib')\n", "", literal=True,
                           out=os.path.join(outdir, "dry.m"), dry_run=True, repair_id="R4")
        check("dry-run records, writes nothing", rec["state"] == "dry-run:applied"
              and rec["matches"] == 1 and not os.path.exists(os.path.join(outdir, "dry.m")))

        # 7. in-place refusal under archive/
        try:
            apply_repair(prog, "parfor", "for", literal=True)
            check("in-place under archive refused", False)
        except RepairInPlace:
            check("in-place under archive refused", True)
        check("refusal left pristine bytes", sha256_file(prog) == sha_prog)
        rec = apply_repair(prog, "parfor", "for", literal=True, in_place_ok=True, dry_run=True)
        check("in_place_ok opt-in accepted (dry)", rec["in_place"] and rec["matches"] == 1)

        # 8. CRLF preserved, surrogateescape bytes preserved
        crlf = os.path.join(arch, "crlf.do")
        with open(crlf, "wb") as fh:
            fh.write(b"cd \"C:\\old\\path\"\r\nuse data.dta\r\n\xff\r\n")
        rec = apply_repair(crlf, r'^cd "[^"]*"', 'cd "."', flags="M", expect_max=1,
                           out=os.path.join(outdir, "crlf.do"), repair_id="R5", log=log,
                           record_file="code/crlf.do")
        with open(os.path.join(outdir, "crlf.do"), "rb") as fh:
            got = fh.read()
        check("CRLF and non-UTF-8 bytes preserved",
              got == b"cd \".\"\r\nuse data.dta\r\n\xff\r\n", repr(got))

        # 9. missing file
        try:
            apply_repair(os.path.join(arch, "nope.m"), "x", "y", out=os.path.join(outdir, "n.m"))
            check("missing file raises", False)
        except RepairFileMissing:
            check("missing file raises", True)

        # 10. record file + --check replay (library)
        p = log.write()
        with open(p, encoding="utf-8") as fh:
            rec_doc = json.load(fh)
        check("record written with repairs[]", rec_doc.get("format") == "repairs-record"
              and len(rec_doc["repairs"]) == 4
              and all("sha256_before" in r and "at" in r for r in rec_doc["repairs"]))
        decl = [d for d in load_manifest(p) if d["id"] in ("R1", "R5")]
        ok, rows = check_all(decl, os.path.join(work, "archive"))
        check("--check replay against pristine OK", ok and rows[0]["matches"] == 2
              and rows[0]["at"] == ["code/prog.m:3", "code/prog.m:7"]
              and rows[1]["at"] == ["code/crlf.do:1"])
        # a record whose `file` is absolute is not replayable against --root: rejected at load
        with open(p, encoding="utf-8") as fh:
            absrec = json.load(fh)
        absrec["repairs"][0]["file"] = prog
        pabs = os.path.join(work, "logs", "abs_record.json")
        with open(pabs, "w", encoding="utf-8") as fh:
            json.dump(absrec, fh)
        try:
            load_manifest(pabs)
            check("record with an absolute file rejected at load", False, "accepted")
        except RepairDeclaration as e:
            check("record with an absolute file rejected at load", "relative" in str(e))
        # drift: pristine edited after the record
        with open(prog, "ab") as fh:
            fh.write(b"% appended\n")
        ok, rows = check_all(decl, os.path.join(work, "archive"))
        check("--check catches pristine drift", not ok and "drift" in rows[0]["why"])
        with open(prog, "wb") as fh:
            fh.write(body.encode())
        # a declaration that never matched
        bad = [{"id": "B1", "file": "code/prog.m", "pattern": r"results\\\\",
                "replacement": "", "expect_min": 1}]
        ok, rows = check_all([_norm_decl(bad[0], 0)], os.path.join(work, "archive"))
        check("--check catches zero-match declaration", not ok and rows[0]["matches"] == 0)
        # expect_max violated on the pristine
        bad2 = _norm_decl({"id": "B2", "file": "code/prog.m", "pattern": "results\\",
                           "literal": True, "replacement": "", "expect_max": 1}, 0)
        ok, rows = check_all([bad2], os.path.join(work, "archive"))
        check("--check catches over-match declaration", not ok and rows[0]["matches"] == 2)

        # 11. CLI end to end: apply -> check (record) -> check (manifest) -> tamper
        man = os.path.join(work, "decl.json")
        with open(man, "w", encoding="utf-8") as fh:
            json.dump({"repairs": [
                {"id": "R1", "file": "code/prog.m", "literal": True, "pattern": "results\\",
                 "replacement": "", "expect_min": 1, "expect_max": 2, "desc": "prefix"},
                {"id": "R3", "file": "code/prog.m", "pattern": "^parfor\\b",
                 "replacement": "for", "flags": "M", "expect_max": 1}]}, fh)
        me = os.path.abspath(__file__)
        out2 = os.path.join(work, "run2")
        recp = os.path.join(work, "logs", "cli_repairs.json")
        r = subprocess.run([sys.executable, me, "apply", "--manifest", man, "--root",
                            os.path.join(work, "archive"), "--out-dir", out2, "--record", recp],
                           capture_output=True, text=True)
        check("CLI apply rc 0", r.returncode == 0, r.stdout + r.stderr)
        with open(os.path.join(out2, "code", "prog.m"), "rb") as fh:
            got = fh.read().decode()
        check("CLI apply chained both repairs into one run copy",
              "parfor" not in got and "results\\" not in got and "for i = 1:10" in got)
        r = subprocess.run([sys.executable, me, "check", "--manifest", recp, "--root",
                            os.path.join(work, "archive")], capture_output=True, text=True)
        check("CLI check (record) rc 0, chained replay", r.returncode == 0
              and "REPAIRS CHECK: OK (2 declared, chained replay)" in r.stdout
              and "against=chained" in r.stdout, r.stdout + r.stderr)
        r = subprocess.run([sys.executable, me, "--check", "--manifest", man, "--root",
                            os.path.join(work, "archive")], capture_output=True, text=True)
        check("CLI --check (manifest) rc 0", r.returncode == 0, r.stdout + r.stderr)
        with open(man, "w", encoding="utf-8") as fh:
            json.dump({"repairs": [{"id": "X", "file": "code/prog.m",
                                    "pattern": "results\\\\\\\\", "replacement": ""}]}, fh)
        r = subprocess.run([sys.executable, me, "check", "--manifest", man, "--root",
                            os.path.join(work, "archive")], capture_output=True, text=True)
        check("CLI check FAIL rc 1 on the zero-match trap", r.returncode == 1
              and "REPAIRS CHECK: FAIL" in r.stdout, r.stdout + r.stderr)
        r = subprocess.run([sys.executable, me, "apply", "--manifest", man, "--root",
                            os.path.join(work, "archive"), "--out-dir", out2],
                           capture_output=True, text=True)
        check("CLI apply rc 2 on the zero-match trap, nothing written",
              r.returncode == 2 and "REPAIR FAIL" in r.stdout + r.stderr)
        r = subprocess.run([sys.executable, me, "apply", "--manifest", man, "--root",
                            os.path.join(work, "archive")], capture_output=True, text=True)
        check("CLI apply without --out-dir refuses in place", r.returncode == 2)
        check("pristine still untouched after the CLI runs", sha256_file(prog) == sha_prog)

        # 12. R5 declaration rejection: empty / zero-width pattern, invalid regex, bad flag
        #     letter, bad bounds -- RepairDeclaration (a RepairError AND a ValueError), no write
        for name, kw in (("empty pattern", dict(pattern="", replacement="X")),
                         ("empty literal pattern", dict(pattern="", replacement="X", literal=True)),
                         ("zero-width pattern (optional backslash)",
                          dict(pattern=r"\\?", replacement="")),
                         ("invalid regex", dict(pattern="[", replacement="")),
                         ("bad flag letter", dict(pattern="parfor", replacement="for", flags="m")),
                         ("negative expect_min", dict(pattern="parfor", replacement="for",
                                                      expect_min=-1)),
                         ("expect_max < expect_min", dict(pattern="parfor", replacement="for",
                                                          expect_min=2, expect_max=1)),
                         ("expect_max not an integer", dict(pattern="parfor", replacement="for",
                                                            expect_max="one"))):
            dst = os.path.join(outdir, "decl.m")
            try:
                apply_repair(prog, kw.pop("pattern"), kw.pop("replacement"), out=dst, **kw)
                check("R5 rejects: " + name, False, "accepted")
            except RepairDeclaration as e:
                check("R5 rejects: " + name, isinstance(e, ValueError) and not os.path.exists(dst))
        check("R5: manifest expect_max '2' (string) is cast",
              _norm_decl({"file": "code/prog.m", "pattern": "x", "replacement": "",
                          "expect_max": "2"}, 0)["expect_max"] == 2)
        for name, f in (("absolute manifest file", prog), ("'..' manifest file", "../outside.m")):
            try:
                _norm_decl({"file": f, "pattern": "x", "replacement": ""}, 0)
                check("R5 rejects: " + name, False, "accepted")
            except RepairDeclaration:
                check("R5 rejects: " + name, True)

        # 13. R4 archive guard through out= / --out-dir == root / symlink
        for name, o in (("out= under archive/", os.path.join(arch, "copy.m")),
                        ("out= same path as file", os.path.join(arch, ".", "prog.m"))):
            try:
                apply_repair(prog, "parfor", "for", literal=True, out=o)
                check("R4 refuses " + name, False, "written")
            except RepairInPlace:
                check("R4 refuses " + name, sha256_file(prog) == sha_prog)
        link = os.path.join(work, "link.m")
        os.symlink(prog, link)
        try:
            apply_repair(link, "parfor", "for", literal=True)
            check("R4 refuses a symlink into archive/ in place", False, "written")
        except RepairInPlace:
            check("R4 refuses a symlink into archive/ in place", sha256_file(prog) == sha_prog)
        with open(man, "w", encoding="utf-8") as fh:
            json.dump({"repairs": [{"id": "A", "file": "code/prog.m", "pattern": "parfor",
                                    "replacement": "for", "literal": True}]}, fh)
        r = subprocess.run([sys.executable, me, "apply", "--manifest", man, "--root",
                            os.path.join(work, "archive"), "--out-dir", os.path.join(work, "archive")],
                           capture_output=True, text=True)
        check("CLI --out-dir == --root refused (rc 2, pristine intact)",
              r.returncode == 2 and sha256_file(prog) == sha_prog, r.stdout + r.stderr)
        with open(man, "w", encoding="utf-8") as fh:
            json.dump({"repairs": [{"id": "X", "file": "code/prog.m", "pattern": "[",
                                    "replacement": ""}]}, fh)
        r = subprocess.run([sys.executable, me, "apply", "--manifest", man, "--root",
                            os.path.join(work, "archive"), "--out-dir", out2],
                           capture_output=True, text=True)
        check("CLI invalid regex -> REPAIR FAIL rc 2, no traceback",
              r.returncode == 2 and "REPAIR FAIL" in r.stderr and "Traceback" not in r.stderr)
        with open(man, "w", encoding="utf-8") as fh:
            json.dump({"repairs": [{"id": "T", "file": "../outside.m", "pattern": "x",
                                    "replacement": ""}]}, fh)
        r = subprocess.run([sys.executable, me, "check", "--manifest", man, "--root",
                            os.path.join(work, "archive")], capture_output=True, text=True)
        check("CLI check rejects a '..' manifest file (rc 2, no traceback)",
              r.returncode == 2 and "Traceback" not in r.stderr)

        # 14. BOM hint on a line-1 anchor no-match
        bom = os.path.join(arch, "bom.do")
        with open(bom, "wb") as fh:
            fh.write(b"\xef\xbb\xbfcd \"C:\\x\"\r\nuse a.dta\r\n")
        try:
            apply_repair(bom, r'^cd "[^"]*"', 'cd "."', flags="M", out=os.path.join(outdir, "bom.do"))
            check("BOM line-1 ^ no-match raises with a hint", False, "matched")
        except RepairNoMatch as e:
            check("BOM line-1 ^ no-match raises with a hint", "BOM" in str(e))
        check("pristine still untouched at the end", sha256_file(prog) == sha_prog)

        # 15. R4: the guard is derived from the ROOT, not from a directory named archive.
        #     A deposit root called deposit_original is never rewritten without
        #     the explicit opt-in -- in place, through --out-dir inside the root, or through
        #     out= under root=; a dry run is guarded the same way; --in-place-ok is recorded.
        dep = os.path.join(work, "deposit_original", "code")
        os.makedirs(dep)
        dprog = os.path.join(dep, "prog.m")
        with open(dprog, "wb") as fh:
            fh.write(body.encode())
        sha_dep = sha256_file(dprog)
        droot = os.path.join(work, "deposit_original")
        with open(man, "w", encoding="utf-8") as fh:
            json.dump({"repairs": [{"id": "A", "file": "code/prog.m", "pattern": "parfor",
                                    "replacement": "for", "literal": True}]}, fh)
        r = subprocess.run([sys.executable, me, "apply", "--manifest", man, "--root", droot],
                           capture_output=True, text=True)
        check("CLI apply --root deposit_original without --out-dir refused (rc 2)",
              r.returncode == 2 and "REPAIR FAIL" in r.stderr and "--out-dir" in r.stderr
              and "Traceback" not in r.stderr and sha256_file(dprog) == sha_dep,
              r.stdout + r.stderr)
        r = subprocess.run([sys.executable, me, "apply", "--manifest", man, "--root", droot,
                            "--dry-run"], capture_output=True, text=True)
        check("CLI --dry-run without --out-dir refused too", r.returncode == 2)
        for name, od in (("--out-dir inside --root", os.path.join(droot, "run")),
                         ("--out-dir == --root (not named archive)", droot),
                         ("--out-dir a symlink onto --root", os.path.join(work, "rootlink"))):
            if od.endswith("rootlink") and not os.path.lexists(od):
                os.symlink(droot, od)
            r = subprocess.run([sys.executable, me, "apply", "--manifest", man, "--root", droot,
                                "--out-dir", od], capture_output=True, text=True)
            check("CLI %s refused (rc 2, pristine intact)" % name,
                  r.returncode == 2 and sha256_file(dprog) == sha_dep
                  and not os.path.exists(os.path.join(droot, "run", "code", "prog.m")),
                  r.stdout + r.stderr)
        try:
            apply_repair(dprog, "parfor", "for", literal=True)
            check("library in-place under deposit_original refused", False, "written")
        except RepairInPlace:
            check("library in-place under deposit_original refused", sha256_file(dprog) == sha_dep)
        try:
            apply_repair(dprog, "parfor", "for", literal=True, out=os.path.join(droot, "copy.m"),
                         root=droot)
            check("library out= under root= refused", False, "written")
        except RepairInPlace:
            check("library out= under root= refused",
                  not os.path.exists(os.path.join(droot, "copy.m")))
        try:
            apply_repair(dprog, "parfor", "for", literal=True, dry_run=True)
            check("library dry-run in place refused too", False, "accepted")
        except RepairInPlace:
            check("library dry-run in place refused too", True)
        rec = apply_repair(dprog, "parfor", "for", literal=True, out=os.path.join(outdir, "d.m"),
                           root=droot)
        check("library out= outside root= accepted", rec["written"] and not rec["in_place_ok"]
              and sha256_file(dprog) == sha_dep)
        r = subprocess.run([sys.executable, me, "apply", "--manifest", man, "--root", droot,
                            "--in-place-ok", "--record", os.path.join(work, "logs", "ip.json")],
                           capture_output=True, text=True)
        with open(os.path.join(work, "logs", "ip.json"), encoding="utf-8") as fh:
            iprec = json.load(fh)["repairs"]
        check("CLI --in-place-ok rewrites the root explicitly and records it",
              r.returncode == 0 and sha256_file(dprog) != sha_dep
              and iprec[0]["in_place"] and iprec[0]["in_place_ok"], r.stdout + r.stderr)

        # 16. R5: expect_min=0 is the silent no-op class -- rejected as a declaration
        #     (library, manifest, CLI apply and check), nothing written
        try:
            apply_repair(prog, "nothing-here", "x", expect_min=0, literal=True,
                         out=os.path.join(outdir, "min0.m"))
            check("expect_min=0 rejected (library)", False, "accepted")
        except RepairDeclaration as e:
            check("expect_min=0 rejected (library)", "expect_min must be >= 1" in str(e)
                  and not os.path.exists(os.path.join(outdir, "min0.m")))
        try:
            subn_guarded("abc", "zzz", "", expect_min=0, expect_max=0)
            check("expect_min=0, expect_max=0 absence assertion rejected", False, "accepted")
        except RepairDeclaration:
            check("expect_min=0, expect_max=0 absence assertion rejected", True)
        try:
            _norm_decl({"file": "code/prog.m", "pattern": "x", "replacement": "",
                        "expect_min": 0}, 0)
            check("manifest expect_min: 0 rejected at load", False, "accepted")
        except RepairDeclaration:
            check("manifest expect_min: 0 rejected at load", True)
        with open(man, "w", encoding="utf-8") as fh:
            json.dump({"repairs": [{"id": "Z", "file": "code/prog.m", "pattern": "nothing-here",
                                    "replacement": "x", "literal": True, "expect_min": 0}]}, fh)
        for cmd, extra in (("apply", ["--out-dir", out2]), ("check", [])):
            r = subprocess.run([sys.executable, me, cmd, "--manifest", man, "--root",
                                os.path.join(work, "archive")] + extra,
                               capture_output=True, text=True)
            check("CLI %s rejects expect_min: 0 (rc 2, no traceback)" % cmd,
                  r.returncode == 2 and "REPAIR FAIL" in r.stderr and "Traceback" not in r.stderr,
                  r.stdout + r.stderr)

        # 17. R2 per-hit record: two hits on ONE line record two distinct hits -- col,
        #     match, replaced, and an after-line with THIS hit alone substituted; the written
        #     file carries both; a multi-line DOTALL match spans its lines in before/after
        two = os.path.join(arch, "two.m")
        with open(two, "wb") as fh:
            fh.write(b"% two on a line\nload('results\\a.mat'); load('results\\b.mat')\n"
                     b"x = 1;\ny = 2;\n")
        rec = apply_repair(two, "results\\", "", literal=True, expect_max=2,
                           out=os.path.join(outdir, "two.m"))
        h = rec["lines"]
        check("two hits on one line: two records, same line, distinct cols",
              len(h) == 2 and h[0]["line"] == h[1]["line"] == 2 and h[0]["col"] == 7
              and h[1]["col"] == 30, str(h))
        check("two hits on one line: after shows THIS hit alone",
              h[0]["after"] == "load('a.mat'); load('results\\b.mat')"
              and h[1]["after"] == "load('results\\a.mat'); load('b.mat')"
              and h[0]["after"] != h[1]["after"], str(h))
        check("two hits on one line: match / replaced per hit",
              all(x["match"] == "results\\" and x["replaced"] == "" for x in h))
        with open(os.path.join(outdir, "two.m"), "rb") as fh:
            check("two hits on one line: the written copy carries both",
                  b"load('a.mat'); load('b.mat')" in fh.read())
        rec = apply_repair(two, r"x = (\d);\ny = (\d);", r"z = [\1 \2];", flags="S",
                           expect_max=1, out=os.path.join(outdir, "two2.m"))
        h = rec["lines"][0]
        check("multi-line match: before spans lines 3-4, after is the expansion",
              h["line"] == 3 and h["before"] == "x = 1;\ny = 2;" and h["after"] == "z = [1 2];"
              and h["match"] == "x = 1;\ny = 2;" and h["replaced"] == "z = [1 2];", str(h))
        rec = apply_repair(two, r"^(x|y) = (\d);$", r"\1 = 10*\2;", flags="M", expect_max=2,
                           out=os.path.join(outdir, "two3.m"))
        h = rec["lines"]
        check("group refs expand per hit",
              h[0]["after"] == "x = 10*1;" and h[1]["after"] == "y = 10*2;"
              and h[0]["replaced"] == "x = 10*1;", str(h))

        # 18. R3: --check drift-checks EVERY declaration on a file, not the first one
        #     only -- a wrong pin on the second FAILs the second alone; a wrong
        #     pin on the first does not FAIL a correct second
        good = sha256_file(prog)
        wrong = "0" * 64
        dA = _norm_decl({"id": "DA", "file": "code/prog.m", "pattern": "parfor",
                         "replacement": "for", "literal": True, "sha256_before": good}, 0)
        dB = _norm_decl({"id": "DB", "file": "code/prog.m", "pattern": "results\\",
                         "replacement": "", "literal": True, "expect_max": 2,
                         "sha256_before": wrong}, 1)
        ok, rows = check_all([dA, dB], os.path.join(work, "archive"))
        check("--check: wrong pin on the SECOND declaration fails it alone",
              not ok and rows[0]["pass"] and not rows[1]["pass"] and "drift" in rows[1]["why"],
              str([(r_["id"], r_["pass"], r_["why"]) for r_ in rows]))
        ok, rows = check_all([dB, dA], os.path.join(work, "archive"))
        check("--check: wrong pin on the FIRST declaration does not fail a correct second",
              not ok and not rows[0]["pass"] and rows[1]["pass"] and rows[1]["matches"] == 1,
              str([(r_["id"], r_["pass"], r_["why"]) for r_ in rows]))
        dC = _norm_decl({"id": "DC", "file": "code/prog.m", "pattern": "results\\",
                         "replacement": "", "literal": True, "expect_max": 2}, 2)
        ok, rows = check_all([dA, dC], os.path.join(work, "archive"))
        check("--check: an unpinned declaration beside a pinned one passes", ok)
        ok, rows = check_all([dB, dA], os.path.join(work, "archive"), chain=True)
        check("--check chained: drift on the first, second still replayed on the pristine",
              not ok and not rows[0]["pass"] and rows[1]["pass"])
        check("pristine still untouched after the drift checks", sha256_file(prog) == sha_prog)

        # 19. a literal pattern with flags="I": the count and the substitutions WRITTEN
        #     must agree (the write uses the matcher that counted)
        ci = os.path.join(arch, "ci.m")
        with open(ci, "wb") as fh:
            fh.write(b"Results\\one.mat; results\\two.mat\n")
        rec = apply_repair(ci, "results\\", "", literal=True, flags="I", expect_max=2,
                           out=os.path.join(outdir, "ci.m"))
        with open(os.path.join(outdir, "ci.m"), "rb") as fh:
            got = fh.read()
        check("literal + I: matches == substitutions written",
              rec["matches"] == 2 and got == b"one.mat; two.mat\n"
              and rec["sha256_after"] == sha256_bytes(got)
              and [h["after"] for h in rec["lines"]] == ["one.mat; results\\two.mat",
                                                         "Results\\one.mat; two.mat"],
              repr(got) + " " + str(rec["lines"]))

        # 20. the archive/ NAME belt fires only when no root is named. `--root p/deposit
        #     --out-dir p/archive` is a run copy the root-derived guard proves outside the
        #     deposit -> accepted; the library the same with root=; with NO root the belt
        #     refuses an out= under archive/.
        pd = os.path.join(work, "p")
        pdep = os.path.join(pd, "deposit", "code")
        os.makedirs(pdep)
        pprog = os.path.join(pdep, "prog.m")
        with open(pprog, "wb") as fh:
            fh.write(b"% synthetic\nparfor i = 1:3\nend\n")
        sha_p = sha256_file(pprog)
        with open(man, "w", encoding="utf-8") as fh:
            json.dump({"repairs": [{"id": "A", "file": "code/prog.m", "pattern": "parfor",
                                    "replacement": "for", "literal": True}]}, fh)
        r = subprocess.run([sys.executable, me, "apply", "--manifest", man, "--root",
                            os.path.join(pd, "deposit"), "--out-dir", os.path.join(pd, "archive")],
                           capture_output=True, text=True)
        pcopy = os.path.join(pd, "archive", "code", "prog.m")
        check("CLI --root p/deposit --out-dir p/archive accepted (belt gated on no root)",
              r.returncode == 0 and os.path.exists(pcopy) and sha256_file(pprog) == sha_p
              and "REPAIR FAIL" not in r.stdout + r.stderr, r.stdout + r.stderr)
        with open(pcopy, "rb") as fh:
            check("run copy under p/archive carries the repair",
                  fh.read() == b"% synthetic\nfor i = 1:3\nend\n")
        rec = apply_repair(pprog, "parfor", "for", literal=True,
                           out=os.path.join(pd, "archive", "lib", "prog.m"),
                           root=os.path.join(pd, "deposit"))
        check("library out= under archive/ with root= outside it accepted",
              rec["written"] and not rec["in_place_ok"] and sha256_file(pprog) == sha_p)
        try:
            apply_repair(pprog, "parfor", "for", literal=True,
                         out=os.path.join(pd, "archive", "noroot", "prog.m"))
            check("belt stays: out= under archive/ with NO root refused", False, "written")
        except RepairInPlace as e:
            check("belt stays: out= under archive/ with NO root refused",
                  "no root" in str(e)
                  and not os.path.exists(os.path.join(pd, "archive", "noroot", "prog.m")))
        try:
            guard_out_dir(None, os.path.join(pd, "archive"))
            check("guard_out_dir(root=None) keeps the belt", False, "accepted")
        except RepairInPlace:
            check("guard_out_dir(root=None) keeps the belt", True)
        check("guard_out_dir(root=p/deposit, out_dir=p/archive) accepts",
              guard_out_dir(os.path.join(pd, "deposit"), os.path.join(pd, "archive")) is None)

        # 21. every REPAIR FAIL is printed ONCE, on stderr -- a `2>&1` caller sees one
        #     line -- at each of the three CLI failure sites
        bad_rx = os.path.join(work, "bad.json")
        with open(bad_rx, "w", encoding="utf-8") as fh:
            json.dump({"repairs": [{"id": "X", "file": "code/prog.m", "pattern": "[",
                                    "replacement": ""}]}, fh)
        nomatch = os.path.join(work, "nomatch.json")
        with open(nomatch, "w", encoding="utf-8") as fh:
            json.dump({"repairs": [{"id": "N", "file": "code/prog.m", "pattern": "nothing-here",
                                    "replacement": "", "literal": True}]}, fh)
        scratch = os.path.join(work, "scratch_once")
        for name, argv_ in (("guard (no --out-dir)",
                             ["apply", "--manifest", man, "--root", os.path.join(pd, "deposit")]),
                            ("declaration rejected",
                             ["apply", "--manifest", bad_rx, "--root", os.path.join(pd, "deposit"),
                              "--out-dir", scratch]),
                            ("apply failure",
                             ["apply", "--manifest", nomatch, "--root", os.path.join(pd, "deposit"),
                              "--out-dir", scratch])):
            r = subprocess.run([sys.executable, me] + argv_, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True)
            check("REPAIR FAIL once on 2>&1: " + name,
                  r.returncode == 2 and r.stdout.count("REPAIR FAIL") == 1, r.stdout)
            r = subprocess.run([sys.executable, me] + argv_, capture_output=True, text=True)
            check("REPAIR FAIL on stderr, not stdout: " + name,
                  "REPAIR FAIL" in r.stderr and "REPAIR FAIL" not in r.stdout)
        check("pristine still untouched after the belt and stderr checks",
              sha256_file(prog) == sha_prog and sha256_file(pprog) == sha_p)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    n_ok = sum(results)
    print("repairs selftest: %d/%d assertions passed" % (n_ok, len(results)))
    return 0 if n_ok == len(results) else 1


# --------------------------------------------------------------------------- CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Declared deposit repairs: apply with a match-count assertion, "
                    "record file:line + hashes, replay read-only against the pristine archive.")
    ap.add_argument("command", nargs="?", choices=["apply", "check", "selftest"],
                    help="apply | check | selftest")
    ap.add_argument("--check", action="store_true", help="same as the `check` command")
    ap.add_argument("--selftest", action="store_true", help="same as the `selftest` command")
    ap.add_argument("--manifest", help="declaration manifest or a RepairLog record (JSON)")
    ap.add_argument("--root", help="deposit root every declared `file` is relative to")
    ap.add_argument("--out-dir", help="apply: mirror run copies under this directory "
                                      "(required unless --in-place-ok; must resolve outside --root)")
    ap.add_argument("--record", help="apply: write the repairs[] record here (JSON)")
    ap.add_argument("--dry-run", action="store_true", help="apply: report, write nothing")
    ap.add_argument("--in-place-ok", action="store_true",
                    help="apply: the explicit opt-in to rewrite files under --root in place "
                         "(recorded on every repair)")
    ap.add_argument("--chain", dest="chain", action="store_true", default=None,
                    help="check: replay repairs on the same file in order (default when "
                         "the manifest is a RepairLog record)")
    ap.add_argument("--no-chain", dest="chain", action="store_false",
                    help="check: match every repair against the pristine bytes")
    args = ap.parse_args(argv)

    cmd = args.command
    if args.selftest:
        cmd = "selftest"
    elif args.check:
        cmd = "check"
    if cmd == "selftest":
        return selftest()
    if cmd not in ("apply", "check"):
        ap.print_help()
        return 2
    if not args.manifest or not args.root:
        print("repairs: --manifest and --root are required", file=sys.stderr)
        return 2
    # every REPAIR FAIL goes to stderr ONCE (the diagnostic stream, beside argparse's own
    # errors); a `2>&1` caller sees one line, a stdout-only log keeps rc 2
    if cmd == "apply":
        try:
            guard_out_dir(args.root, args.out_dir, args.in_place_ok)
        except RepairError as e:
            print("REPAIR FAIL (rc=2, nothing written): %s" % e, file=sys.stderr)
            return 2
    try:
        declared = load_manifest(args.manifest)
    except (RepairError, ValueError, OSError) as e:
        print("REPAIR FAIL (rc=2, declaration rejected, nothing written): %s" % e,
              file=sys.stderr)
        return 2
    if cmd == "check":
        ok, _ = check_all(declared, args.root, chain=args.chain)
        return 0 if ok else 1
    log = RepairLog(args.record)
    try:
        apply_all(declared, args.root, out_dir=args.out_dir, log=log, dry_run=args.dry_run,
                  in_place_ok=args.in_place_ok)
    except RepairError as e:
        print("REPAIR FAIL (rc=2, nothing written for that file): %s" % e, file=sys.stderr)
        return 2
    if args.record and not args.dry_run:
        print("REPAIRS RECORD: %s (%d repair(s))" % (log.write(), len(log.repairs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
