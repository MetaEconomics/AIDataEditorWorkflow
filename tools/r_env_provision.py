#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""r_env_provision.py -- provision, pin and check a vintage-pinned R package library for a deposit's R chain.

A deposit's R scripts `require()` CRAN packages that the port host's R library
may not carry. R's `require()` returns FALSE with a warning and the script runs on until the first call into
the missing package, where it stops (`could not find function "vcovHC"`); every printed cell that stage would
have produced then reads as a port gap. This tool provisions the environment under two rules:

  1. VINTAGE. Package versions are pinned to the deposit date through a dated CRAN snapshot (the Posit package
     manager serves CRAN as of any date: https://packagemanager.posit.co/cran/<YYYY-MM-DD>), the same rule
     `package_preflight.py` applies when it records a requirement's vintage (`snapshot-url`). A package that had
     already been archived from CRAN at the snapshot date is installed from the CRAN Archive tarball the manifest
     names. Base and recommended packages ship with R and are never installed.
  2. ISOLATION. The pinned packages go into ONE library directory dedicated to that snapshot date (a "vintage
     library"), placed FIRST on the chain's library path (`R_LIBS_USER=<vintage lib>:<host libs>`), so a chain
     sees the deposit-date versions while every other chain on the machine keeps its own. Dependencies that the
     host already carries (at any version) are reused; only what is missing is pulled from the snapshot.

`Rscript --vanilla` (which runners use for determinism) does NOT read
`~/.Renviron`, so a user library declared there is invisible to the chain although `Rscript -e ".libPaths()"`
shows it. The library path must arrive as an exported environment variable (`R_LIBS_USER`), which --vanilla
honours; this tool always passes it that way and prints the effective `.libPaths()` in its report.

Subcommands
  resolve  --manifest M --snapshot DATE [--packages-file F] [--mirror URL] [--write]
           fill/verify the manifest's `version` column from the snapshot's PACKAGES index (fetched from
           <mirror>/<date>/src/contrib/PACKAGES, or read from --packages-file for an offline run); one RESOLVE line per
           package; exit 1 when a `snapshot` package is not in the index or an `archive` row lacks a version; exit 2
           (refusal, one line, no traceback) when the index cannot be fetched -- a date the mirror does not serve
           (HTTP 404), an unreachable mirror -- or holds no package records.
  install  --manifest M --snapshot DATE --lib DIR [--libs-extra P[:P..]] [--rscript PATH] [--only pkg,..]
           [--timeout S] [--jobs N] [--mirror URL] [--report JSON]
           install every manifest package whose pinned version is not already on the library stack, into DIR
           (created), from the snapshot; archive rows from their Archive tarball (their `deps` first, from the
           snapshot). Serialised by a lock file in DIR (a run that finds it held says LOCK-WAIT at once, naming the
           holder, and refuses -- exit 2 -- once --timeout seconds have passed without getting it; never a silent
           wait); single-thread BLAS; MAKEFLAGS=-j<N> (default 1). Prints
           MISSING-BEFORE / INSTALL / PKG / INSTALLED / STILL-MISSING / LIBPATHS / R lines; exit 0 iff every package
           ends CONFORM. `00LOCK-<pkg>` directories (what `R CMD INSTALL` holds while it installs a package and a
           killed one leaves; R refuses the next install of that package while one exists) are removed ONLY when
           this tool can attribute them to itself, and a lock is its own only while its own R's transcript says
           that package is in progress (`* installing *source* package 'X' ...` with no `* DONE (X)` after it): the
           lock of the package in progress when its R is killed (at --timeout, or by a signal) is cleared, and the
           one a previous run of this tool recorded (DIR/.provision.state.json: locks seen, package in progress)
           before being killed from outside (its pid dead) is cleared by the next run. Everything else is somebody
           else's -- a plain `R CMD INSTALL` into DIR that may be live, and can take its lock WHILE this tool's R
           runs; R removes its own lock whenever it exits on its own, so nothing left after a normal exit is this tool's --
           and is reported LOCK-PRESENT and left alone (R then refuses that package and the run ends FAIL naming
           it); `--clear-locks` removes every lock present, for the operator who knows no install runs.
           LOCK-CLEARED / LOCK-PRESENT lines.
           An index that lists a package twice (one record per R-version constraint) resolves
           to the HIGHER version; when the installed R cannot take it the R side stops with `INSTALL-ERROR <pkg>
           snapshot has <lower> pin is <higher>` -- pin the lower version in the manifest by hand.
  check    --manifest M --lib DIR [--libs-extra ..] [--rscript PATH] [--report JSON]
           for every manifest package: the version found first on the stack (DIR first) versus the pin, and a load
           test -> PKG <name> <found|ABSENT> <pin> <CONFORM|DRIFT|ABSENT|base> <library path or LOAD-FAIL ...>;
           SUMMARY line; exit 0 iff no DRIFT / ABSENT / LOAD-FAIL. DIR must exist (R silently drops a missing
           directory from R_LIBS_USER, which would report every package ABSENT or DRIFT from a host copy); for the
           same reason every --libs-extra entry must be a directory (a mistyped host library is a refusal, exit 2,
           on check and install alike -- R would drop it without a word).
  Both `install` and `check` also walk the TRANSITIVE dependencies (Depends / Imports / LinkingTo from each package's
  DESCRIPTION on the stack, recursively) and print one `DEP <name> <version> <library> <status> needed-by <pkg>` line
  per dependency outside the manifest, status = vintage (installed into DIR from the snapshot: pinned by construction)
  | host (reused from a host library at whatever version it has: NOT pinned) | base | recommended (ship with R) |
  ABSENT, then `DEPS-UNPINNED <n>: <name=version ..>` naming the host ones. The vintage rule pins manifest rows only;
  this line is where the rest of the chain's package set shows -- pin a dependency by giving it a manifest row. It is
  informational: the verdict and exit code do not depend on it; the parsed report carries `deps` and `deps_unpinned`.
  Both report the library stack exactly as the chain would see it: the vintage library reaches R only through the
  exported R_LIBS_USER (never prepended inside the R program), and if anything else sits ahead of it -- an `R_LIBS`
  in the environment ranks before R_LIBS_USER -- a STACK-SHADOWED line is printed and the verdict is FAIL (exit 1),
  because the chain would load that library's copies, not the pinned ones.
  --timeout S is enforced on the wall clock even when R prints nothing (a stalled compile); on expiry the R process
  group this tool started (its own child and that child's subprocesses -- make, the compiler) is killed; nothing
  outside that group is ever signalled. --only must name packages of the manifest (unknown names are a refusal).
  selftest [--fixtures DIR]
           hermetic: synthetic PACKAGES index + manifest, a stub `Rscript` on a private PATH, a loopback HTTP mirror
           for the fetched-index refusals; no host beyond 127.0.0.1 is reached, and no real R. The mirror is a TCP
           socket bound on 127.0.0.1 at an ephemeral port for the span of those checks, and one check connects to
           127.0.0.1:1 to prove a mirror nobody listens on is refused: a host that forbids binding a TCP socket on
           loopback ends the selftest there with the OSError. When a real Rscript is on PATH six extra checks
           run `check` / `install` on base packages and DESCRIPTION-only fake packages (still no network, nothing
           installed). Every run is made in a clean R environment (an R_LIBS / R_LIBS_USER / R_LIBS_SITE the host
           exports is scrubbed and said so; the shadow check sets R_LIBS itself), so a host that exports R_LIBS
           does not fail the real-R checks while the tool is right.

Manifest (TSV, `#` comments allowed; header row required)
  package  version  source  deps  note
  source = snapshot (CRAN as of the date) | archive (CRAN Archive tarball; version REQUIRED; deps = packages to
  install from the snapshot first, comma-separated) | base (ships with R; listed so `check` reports it; never installed)
  version blank on a snapshot row = resolve it from the index (`resolve --write` fills it in).

Exit codes: 0 ok / all CONFORM; 1 a package DRIFTs, is ABSENT, fails to load, or a resolve failure; 2 refusal
(bad arguments, manifest unreadable, Rscript missing, a --lib that cannot be a library directory -- an existing file,
a path under one, a parent directory that refuses the write -- snapshot index unreachable or empty, R run timed out or
crashed before its summary).
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import queue
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

__version__ = "0.1.0"
POSIT_CRAN = "https://packagemanager.posit.co/cran"
SOURCES = ("snapshot", "archive", "base")
MANIFEST_COLS = ("package", "version", "source", "deps", "note")
PKG_RE = re.compile(r"^[A-Za-z][A-Za-z0-9.]*[A-Za-z0-9]$|^[A-Za-z]$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# ----------------------------------------------------------------------------------------------- utilities ---
def rver_key(v):
    """Sort key for R package versions: '1.2-10' > '1.2-9'; '_' and '-' and '.' are all separators."""
    parts = re.split(r"[.\-_]", (v or "").strip())
    key = []
    for p in parts:
        key.append(int(p) if p.isdigit() else -1)
    return tuple(key)


def rver_eq(a, b):
    return rver_key(a) == rver_key(b) and a.replace("_", "-") == b.replace("_", "-")


def _pid_alive(pid):
    """True iff a process with this pid exists, on any POSIX host: signal 0 through os.kill (a pid the caller has no
    right to signal still exists). Where /proc is mounted (Linux) a zombie -- exited, not yet reaped -- counts as gone; elsewhere its
    parent reaps it. Never `os.path.exists('/proc/<pid>')`: that is False for EVERY pid where /proc is absent (macOS)."""
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        with open("/proc/%d/stat" % int(pid)) as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except (OSError, IndexError):
        return True


def snapshot_repo(date, mirror=None):
    if not DATE_RE.match(date or ""):
        raise SystemExit("refusal: --snapshot must be YYYY-MM-DD (got %r)" % (date,))
    base = (mirror or POSIT_CRAN).rstrip("/")
    if not re.match(r"^https?://\S+$", base):
        raise SystemExit("refusal: --mirror must be an http(s) URL (got %r)" % (mirror,))
    return "%s/%s" % (base, date)


# ----------------------------------------------------------------------------------------------- manifest ---
def read_manifest(path):
    """[{package, version, source, deps: [..], note, line}] in file order. Refuses malformed rows."""
    rows = []
    with open(path, encoding="utf-8") as f:
        header = None
        for ln, raw in enumerate(f, 1):
            line = raw.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            cells = line.split("\t")
            if header is None:
                header = [c.strip() for c in cells]
                for c in MANIFEST_COLS[:3]:
                    if c not in header:
                        raise SystemExit("refusal: manifest %s lacks column %r (header %r)" % (path, c, header))
                continue
            cells += [""] * (len(header) - len(cells))
            rec = dict(zip(header, [c.strip() for c in cells]))
            pkg, ver, src = rec.get("package", ""), rec.get("version", ""), rec.get("source", "") or "snapshot"
            if not PKG_RE.match(pkg):
                raise SystemExit("refusal: manifest %s line %d: bad package name %r" % (path, ln, pkg))
            if src not in SOURCES:
                raise SystemExit("refusal: manifest %s line %d: source %r not in %s" % (path, ln, src, SOURCES))
            if src == "archive" and not ver:
                raise SystemExit("refusal: manifest %s line %d: archive row %s needs a version" % (path, ln, pkg))
            deps = [d.strip() for d in re.split(r"[,\s]+", rec.get("deps", "")) if d.strip()]
            rows.append({"package": pkg, "version": ver, "source": src, "deps": deps,
                         "note": rec.get("note", ""), "line": ln})
    if header is None:
        raise SystemExit("refusal: manifest %s has no header row" % path)
    if not rows:
        raise SystemExit("refusal: manifest %s has no package rows" % path)
    seen = set()
    for r in rows:
        if r["package"] in seen:
            raise SystemExit("refusal: manifest %s lists %s twice" % (path, r["package"]))
        seen.add(r["package"])
    return rows


def write_manifest(path, rows, preamble=None):
    with open(path, "w", encoding="utf-8") as f:
        for p in (preamble or []):
            f.write("# %s\n" % p)
        f.write("\t".join(MANIFEST_COLS) + "\n")
        for r in rows:
            f.write("\t".join([r["package"], r["version"], r["source"], ",".join(r["deps"]), r["note"]]) + "\n")


# -------------------------------------------------------------------------------------- PACKAGES index ---
def parse_packages_index(text):
    """DCF PACKAGES index -> {package: {version, depends, imports, linkingto, needscompilation}}.
    A package listed more than once (one record per R-version constraint) keeps its highest version."""
    out = {}
    for rec in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        fields = {}
        key = None
        for line in rec.split("\n"):
            if not line.strip():
                continue
            if line[0] in " \t" and key:
                fields[key] += " " + line.strip()
                continue
            m = re.match(r"^([A-Za-z][A-Za-z0-9/@_.\-]*):\s*(.*)$", line)
            if not m:
                continue
            key = m.group(1)
            fields[key] = m.group(2).strip()
        pkg, ver = fields.get("Package"), fields.get("Version")
        if not pkg or not ver:
            continue
        if pkg in out and rver_key(out[pkg]["version"]) >= rver_key(ver):
            continue
        out[pkg] = {"version": ver, "depends": fields.get("Depends", ""), "imports": fields.get("Imports", ""),
                    "linkingto": fields.get("LinkingTo", ""), "needscompilation": fields.get("NeedsCompilation", "")}
    return out


def fetch_packages_index(repo, timeout=60):
    """The snapshot's src/contrib/PACKAGES text. Any failure to fetch it -- a snapshot date the mirror does not serve
    (HTTP 404), an unreachable mirror (DNS, refused connection, timeout) -- is a refusal (SystemExit, exit 2), never a
    traceback: the caller cannot resolve anything without the index, and the message says which URL and why."""
    url = "%s/src/contrib/PACKAGES" % repo
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310 -- the mirror URL the caller chose
            return resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise SystemExit("refusal: snapshot index %s answered HTTP %s %s (no such snapshot date on this mirror? "
                         "an offline run takes --packages-file)" % (url, e.code, e.reason))
    except (urllib.error.URLError, OSError, ValueError) as e:
        reason = getattr(e, "reason", None) or e
        raise SystemExit("refusal: snapshot index %s unreachable: %s (an offline run takes --packages-file)" % (url, reason))


def resolve(rows, index, repo):
    """Fill versions from the index. Returns (rows, lines, n_fail)."""
    lines, nfail = [], 0
    for r in rows:
        p = r["package"]
        if r["source"] == "base":
            lines.append("RESOLVE %s base ships-with-R" % p)
            continue
        if r["source"] == "archive":
            url = "%s/src/contrib/Archive/%s/%s_%s.tar.gz" % (repo, p, p, r["version"])
            lines.append("RESOLVE %s %s archive-pinned %s" % (p, r["version"], url))
            continue
        hit = index.get(p)
        if hit is None:
            lines.append("RESOLVE %s %s NOT-IN-SNAPSHOT (archived before the date? give source=archive + version)"
                         % (p, r["version"] or "?"))
            nfail += 1
            continue
        if r["version"] and not rver_eq(r["version"], hit["version"]):
            lines.append("RESOLVE %s %s PIN-MISMATCH snapshot-has=%s" % (p, r["version"], hit["version"]))
            nfail += 1
            continue
        r["version"] = hit["version"]
        lines.append("RESOLVE %s %s snapshot%s" % (p, hit["version"],
                                                    " compiled" if hit["needscompilation"].lower() == "yes" else ""))
    return rows, lines, nfail


# -------------------------------------------------------------------------------------------- R scripts ---
R_COMMON = r'''
args <- commandArgs(TRUE)
lib <- args[1]; specfile <- args[2]; repo <- args[3]
spec <- read.delim(specfile, stringsAsFactors = FALSE, comment.char = "", quote = "", colClasses = "character")
# The vintage library reaches this process ONLY through the exported R_LIBS_USER (as it reaches the chain): nothing is
# prepended here, so .libPaths() below is what the chain sees. Anything ranked ahead of it (R_LIBS) is a failure.
cat("LIBPATHS", paste(.libPaths(), collapse = ":"), "\n")
shadowed <- FALSE
if (nzchar(lib)) {
  first <- if (length(.libPaths())) normalizePath(.libPaths()[1], mustWork = FALSE) else ""
  if (!identical(first, normalizePath(lib, mustWork = FALSE))) {
    shadowed <- TRUE
    cat("STACK-SHADOWED first=", first, " expected=", lib,
        " (R_LIBS in the environment or a missing --lib dir ranks another library ahead of the vintage library; the chain would load from it)\n", sep = "")
  }
}
found <- function(p) {
  for (l in .libPaths()) { d <- file.path(l, p, "DESCRIPTION")
    if (file.exists(d)) return(list(version = as.character(read.dcf(d, fields = "Version")[1, 1]), lib = l)) }
  NULL
}
loads <- function(p) tryCatch({ suppressWarnings(suppressPackageStartupMessages(library(p, character.only = TRUE))); "load-OK" },
                              error = function(e) paste("LOAD-FAIL", gsub("[\r\n\t]+", " ", conditionMessage(e))))
report <- function(p, pin, src) {
  f <- found(p); pinp <- if (nzchar(pin)) pin else "-"
  if (src == "base") { st <- if (is.null(f)) "ABSENT" else "base"; v <- if (is.null(f)) "ABSENT" else f$version
    cat("PKG", p, v, pinp, st, if (is.null(f)) "-" else f$lib, if (is.null(f)) "-" else loads(p), "\n"); return(st) }
  if (is.null(f)) { cat("PKG", p, "ABSENT", pinp, "ABSENT", "-", "-", "\n"); return("ABSENT") }
  st <- if (identical(gsub("_", "-", f$version), gsub("_", "-", pin))) "CONFORM" else "DRIFT"
  ld <- loads(p)
  cat("PKG", p, f$version, pinp, st, f$lib, ld, "\n")
  if (grepl("^LOAD-FAIL", ld)) "LOAD-FAIL" else st
}
# Transitive dependencies (Depends / Imports / LinkingTo, read from each package's own DESCRIPTION on the stack,
# recursively). The manifest pins only its own rows; a dependency the host already carried is reused AT WHATEVER
# VERSION THE HOST HAS -- so every dependency outside the manifest is reported
# with where it was found: manifest / vintage (installed into the vintage library from the snapshot: pinned by
# construction) / host (a host library: NOT pinned) / base or recommended (ships with R) / ABSENT. DEPS-UNPINNED
# lists the host ones; informational (the verdict is unchanged) -- pin one by giving it a manifest row.
dcf_fields <- function(d, fields) {
  m <- tryCatch(read.dcf(d, fields = fields), error = function(e) NULL)
  out <- setNames(rep("", length(fields)), fields)
  if (!is.null(m) && nrow(m)) for (f in fields) { v <- m[1, f]; if (!is.na(v)) out[[f]] <- as.character(v) }
  out
}
dep_names <- function(s) {
  if (!nzchar(s)) return(character(0))
  x <- strsplit(gsub("\\([^)]*\\)", "", s), ",")[[1]]
  x <- trimws(gsub("[[:space:]]+", " ", x))
  unique(x[nzchar(x) & x != "R"])
}
report_deps <- function(manifest_pkgs) {
  libn <- if (nzchar(lib)) normalizePath(lib, mustWork = FALSE) else ""
  seen <- manifest_pkgs; queue <- manifest_pkgs; unpinned <- character(0)
  while (length(queue)) {
    p <- queue[1]; queue <- queue[-1]
    f <- found(p); if (is.null(f)) next
    fl <- dcf_fields(file.path(f$lib, p, "DESCRIPTION"), c("Depends", "Imports", "LinkingTo", "Priority"))
    if (identical(fl[["Priority"]], "base")) next
    for (d in dep_names(paste(fl[["Depends"]], fl[["Imports"]], fl[["LinkingTo"]], sep = ","))) {
      if (d %in% seen) next
      seen <- c(seen, d)
      g <- found(d)
      if (is.null(g)) { cat("DEP", d, "ABSENT", "-", "ABSENT", "needed-by", p, "\n"); next }
      pr <- dcf_fields(file.path(g$lib, d, "DESCRIPTION"), "Priority")[["Priority"]]
      st <- if (pr %in% c("base", "recommended")) pr else if (identical(normalizePath(g$lib, mustWork = FALSE), libn)) "vintage" else "host"
      cat("DEP", d, g$version, g$lib, st, "needed-by", p, "\n")
      if (st == "host") unpinned <- c(unpinned, paste0(d, "=", g$version))
      if (st != "base") queue <- c(queue, d)
    }
  }
  cat("DEPS-UNPINNED ", length(unpinned), ": ", paste(unpinned, collapse = " "), "\n", sep = "")
}
'''

R_CHECK = R_COMMON + r'''
st <- character(0)
for (i in seq_len(nrow(spec))) st[i] <- report(spec$package[i], spec$version[i], spec$source[i])
report_deps(spec$package)
cat("SUMMARY conform=", sum(st == "CONFORM"), " base=", sum(st == "base"), " drift=", sum(st == "DRIFT"),
    " absent=", sum(st == "ABSENT"), " loadfail=", sum(st == "LOAD-FAIL"), "\n", sep = "")
cat("R", R.version.string, "\n")
quit(status = if (shadowed || any(st %in% c("DRIFT", "ABSENT", "LOAD-FAIL"))) 1 else 0)
'''

R_INSTALL = R_COMMON + r'''
options(repos = c(CRAN = repo), Ncpus = 1, timeout = 600, warn = 1, install.packages.compile.from.source = "always")
pinned <- function(p, pin) { f <- found(p); !is.null(f) && identical(gsub("_", "-", f$version), gsub("_", "-", pin)) }
todo <- spec[spec$source != "base", , drop = FALSE]
pinned_all <- function() vapply(seq_len(nrow(todo)), function(i) pinned(todo$package[i], todo$version[i]), logical(1))
miss <- todo$package[!pinned_all()]
cat("MISSING-BEFORE:", paste(miss, collapse = " "), "\n")
avail <- NULL
inst_snapshot <- function(p, pin) {
  if (is.null(avail)) avail <<- available.packages(repos = repo)
  if (!(p %in% rownames(avail))) { cat("INSTALL-ERROR", p, "not in the snapshot index\n"); return(invisible()) }
  have <- avail[p, "Version"]
  if (!identical(gsub("_", "-", have), gsub("_", "-", pin))) { cat("INSTALL-ERROR", p, "snapshot has", have, "pin is", pin, "\n"); return(invisible()) }
  tryCatch(install.packages(p, lib = lib, repos = repo, dependencies = c("Depends", "Imports", "LinkingTo"), type = "source"),
           error = function(e) cat("INSTALL-ERROR", p, conditionMessage(e), "\n"))
}
inst_archive <- function(p, pin, deps) {
  for (d in deps) if (is.null(found(d))) {
    if (is.null(avail)) avail <<- available.packages(repos = repo)
    if (d %in% rownames(avail)) { cat("INSTALL dep", d, avail[d, "Version"], "for", p, "\n"); inst_snapshot(d, avail[d, "Version"]) }
    else cat("INSTALL-ERROR dep", d, "for", p, "not in the snapshot index\n")
  }
  url <- sprintf("%s/src/contrib/Archive/%s/%s_%s.tar.gz", repo, p, p, pin)
  cat("INSTALL archive", p, pin, url, "\n")
  tryCatch(install.packages(url, lib = lib, repos = NULL, type = "source"),
           error = function(e) cat("INSTALL-ERROR", p, conditionMessage(e), "\n"))
}
for (i in seq_len(nrow(todo))) {
  p <- todo$package[i]; pin <- todo$version[i]; src <- todo$source[i]
  if (pinned(p, pin)) { cat("PINNED-ALREADY", p, pin, found(p)$lib, "\n"); next }
  cat("INSTALL", p, pin, src, "\n")
  deps <- if (nzchar(todo$deps[i])) strsplit(todo$deps[i], "[, ]+")[[1]] else character(0)
  if (src == "archive") inst_archive(p, pin, deps) else inst_snapshot(p, pin)
}
st <- character(0)
for (i in seq_len(nrow(spec))) st[i] <- report(spec$package[i], spec$version[i], spec$source[i])
report_deps(spec$package)
ok <- todo$package[pinned_all()]
cat("INSTALLED:", paste(intersect(miss, ok), collapse = " "), "\n")
cat("STILL-MISSING:", paste(setdiff(miss, ok), collapse = " "), "\n")
cat("SUMMARY conform=", sum(st == "CONFORM"), " base=", sum(st == "base"), " drift=", sum(st == "DRIFT"),
    " absent=", sum(st == "ABSENT"), " loadfail=", sum(st == "LOAD-FAIL"), "\n", sep = "")
cat("R", R.version.string, "\n")
quit(status = if (shadowed || any(st %in% c("DRIFT", "ABSENT", "LOAD-FAIL"))) 1 else 0)
'''


# ------------------------------------------------------------------------------------------ running R ---
def libs_extra_dirs(libs_extra):
    """The --libs-extra entries, each verified to be a directory. R silently DROPS a path that is not a directory from
    R_LIBS_USER (`.libPaths()` keeps only existing directories), so a mistyped host library would not shadow anything
    and not be missed: every package it holds would read ABSENT, or DRIFT from another copy, and the report would not
    say why. The same rule the tool applies to --lib; a refusal (exit 2) naming the entry."""
    entries = [x for x in (libs_extra or "").split(":") if x]
    bad = [x for x in entries if not os.path.isdir(x)]
    if bad:
        raise SystemExit("refusal: --libs-extra names a path that is not a directory: %s (R would drop it from R_LIBS_USER "
                         "silently and every package it holds would read ABSENT or DRIFT from another copy)" % ", ".join(bad))
    return entries


def r_env(lib, libs_extra, jobs):
    env = dict(os.environ)
    stack = [p for p in ([lib] if lib else []) + libs_extra_dirs(libs_extra)]
    env["R_LIBS_USER"] = ":".join(stack)
    env["MAKEFLAGS"] = "-j%d" % max(1, int(jobs or 1))
    for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "GOTO_NUM_THREADS"):
        env[k] = "1"
    env["TZ"] = "UTC"
    # R's default staged install is kept: a failed build then leaves nothing under <lib>/<pkg>. What a KILLED build
    # leaves is a 00LOCK-<pkg> directory; cmd_install removes the ones it can attribute to its own R (triage_locks_before).
    return env


STATE_FILE = ".provision.state.json"


def list_locks(lib):
    """The 00LOCK* directories in the library (what `R CMD INSTALL` creates for the package it is installing and
    removes when it ends; a killed install leaves it, and R then refuses the next install of that package)."""
    if not (lib and os.path.isdir(lib)):
        return []
    return sorted(n for n in os.listdir(lib) if n.startswith("00LOCK") and os.path.isdir(os.path.join(lib, n)))


def remove_locks(lib, names):
    gone = []
    for name in names:
        p = os.path.join(lib, name)
        if os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)
            gone.append(name)
    return gone


INSTALLING_RE = re.compile(r"^\* installing \*(?:source|binary)\* package \W*([A-Za-z][A-Za-z0-9.]*)\W* \.\.\.")
DONE_RE = re.compile(r"^\* DONE \(([A-Za-z][A-Za-z0-9.]*)\)")
LOCKFAIL_RE = re.compile(r"failed to lock directory")


def installing_now(lines):
    """The package R is installing at the END of this transcript, read from R's own lines: the last
    `* installing *source* package 'X' ...` (what `R CMD INSTALL` prints as it takes 00LOCK-X) with no `* DONE (X)`
    after it and no 'failed to lock directory' after it (then the lock was somebody else's and R gave up on X).
    None between packages, or when R never reached an install. This is how a lock is attributed to this tool's own
    R: 00LOCK-X is this tool's only while this tool's transcript says X is in progress."""
    cur = None
    for line in lines:
        m = INSTALLING_RE.match(line)
        if m:
            cur = m.group(1)
            continue
        if cur and (DONE_RE.match(line) or LOCKFAIL_RE.search(line)):
            cur = None
    return cur


def read_state(lib):
    try:
        with open(os.path.join(lib, STATE_FILE), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_state(lib, state):
    tmp = os.path.join(lib, STATE_FILE + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, sort_keys=True)
    os.replace(tmp, os.path.join(lib, STATE_FILE))


def triage_locks_before(lib, clear_all):
    """Lock directories present BEFORE this run's R starts (called under the library's lock file). Only a lock this
    tool can ATTRIBUTE TO ITSELF is removed: the one an earlier run of this tool recorded in the library's state file
    as the package its R was installing (`installing`, read from R's own transcript) when that run died with its pid
    (killed from outside -- OOM, SIGKILL -- before it could clean up). A lock that run merely SAW appear is not
    enough: a concurrent plain `R CMD INSTALL` into the same library (it takes no lock file of this tool's) creates locks
    while this tool's R runs too, and R itself removes its own lock whenever it exits on its own, so a lock that is not the
    dead run's in-progress package is somebody else's, possibly LIVE right now: reported (LOCK-PRESENT) and left
    alone; R will refuse to install that package and the run ends FAIL with the line naming it. `--clear-locks`
    removes every lock present, for the operator who knows no install is running. Returns report lines."""
    lines = []
    present = list_locks(lib)
    if not present:
        return lines
    state = read_state(lib) or {}
    prior_pid = state.get("pid")
    valid_pid = isinstance(prior_pid, int) and not isinstance(prior_pid, bool) and prior_pid > 0 and prior_pid != os.getpid()
    prior_dead = valid_pid and not _pid_alive(prior_pid)
    seen = set(state.get("locks_seen", []) or [])
    cur = state.get("installing")
    ours = {"00LOCK-%s" % cur} & seen if (prior_dead and isinstance(cur, str) and PKG_RE.match(cur)) else set()
    for name in present:
        if name in ours:
            remove_locks(lib, [name])
            lines.append("LOCK-CLEARED %s (left by this tool's run pid %s, dead, while installing %s)\n" % (name, prior_pid, cur))
        elif clear_all:
            remove_locks(lib, [name])
            lines.append("LOCK-CLEARED %s (--clear-locks)\n" % name)
        else:
            why = ("recorded by this tool's dead run pid %s as present but not the package it was installing%s"
                   % (prior_pid, " (%s)" % cur if cur else "") if (prior_dead and name in seen)
                   else "not this tool's")
            lines.append("LOCK-PRESENT %s (%s: a live R CMD INSTALL may hold it; R refuses to install that "
                         "package while it exists -- remove it by hand, or pass --clear-locks, once no install is running)\n" % (name, why))
    return lines


def parse_report(text):
    """Report lines -> dict(packages={name: {...}}, summary={...}, libpaths=[..], r_version, installed, still_missing)."""
    out = {"packages": {}, "summary": None, "libpaths": [], "r_version": None, "installed": [], "still_missing": [],
           "missing_before": [], "install_errors": [], "stack_shadowed": None, "locks_cleared": [], "locks_present": [],
           "timed_out": False, "pipe_held": False, "deps": {}, "deps_unpinned": None}
    for line in text.splitlines():
        t = line.rstrip()
        if t.startswith("PKG "):
            parts = t.split(None, 6)
            if len(parts) >= 6:
                out["packages"][parts[1]] = {"found": parts[2], "pin": parts[3], "status": parts[4], "lib": parts[5],
                                             "load": parts[6] if len(parts) > 6 else ""}
        elif t.startswith("DEP "):
            parts = t.split()
            if len(parts) >= 7 and parts[5] == "needed-by":
                out["deps"][parts[1]] = {"found": parts[2], "lib": parts[3], "status": parts[4], "needed_by": parts[6]}
        elif t.startswith("DEPS-UNPINNED "):
            m = re.match(r"^DEPS-UNPINNED (\d+):\s*(.*)$", t)
            if m:
                out["deps_unpinned"] = m.group(2).split()
        elif t.startswith("SUMMARY "):
            out["summary"] = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", t)}
        elif t.startswith("LIBPATHS "):
            out["libpaths"] = t.split(None, 1)[1].split(":")
        elif t.startswith("R R version") or t.startswith("R version"):
            out["r_version"] = t.split(None, 1)[1] if t.startswith("R R") else t
        elif t.startswith("INSTALLED:"):
            out["installed"] = t.split(":", 1)[1].split()
        elif t.startswith("STILL-MISSING:"):
            out["still_missing"] = t.split(":", 1)[1].split()
        elif t.startswith("MISSING-BEFORE:"):
            out["missing_before"] = t.split(":", 1)[1].split()
        elif t.startswith("INSTALL-ERROR "):
            out["install_errors"].append(t)
        elif t.startswith("STACK-SHADOWED "):
            out["stack_shadowed"] = t.split(None, 1)[1]
        elif t.startswith("LOCK-CLEARED "):
            out["locks_cleared"].append(t.split(None, 1)[1])
        elif t.startswith("LOCK-PRESENT "):
            out["locks_present"].append(t.split(None, 2)[1])
        elif t.startswith("TIMEOUT after "):
            out["timed_out"] = True
        elif t.startswith("PIPE-HELD "):
            out["pipe_held"] = True
    return out


def run_r(rscript, script_text, lib, specfile, repo, env, timeout, log_path=None, on_tick=None):
    """Run the R program; returns (rc, text). rc None = timeout.
    stdout+stderr are read by a thread and, when log_path is given, appended there AS THEY ARRIVE, so a long install
    can be followed from the log while it runs. The timeout is a wall-clock deadline enforced whether or not R prints
    (a stalled compile is silent); on expiry the process group this call created (start_new_session: the R child and
    every subprocess it forked -- sh, make, the compiler) is killed with SIGKILL. That group is this tool's own tree by
    construction; nothing outside it is signalled. If R exits while a subprocess of its still holds the pipe open, the
    remaining lines are drained for a moment and the leftover group is killed the same way. A holder of the pipe that
    LEFT the group (its own setsid) survives both kills by design; it is reported (PIPE-HELD) and abandoned, and the
    call still returns on its deadline -- the output is read from the raw descriptor by a daemon thread so that no
    buffered close() waits for that process to exit.
    on_tick, when given, is called about once a second while R runs with the transcript lines so far (the install
    path records the lock directories that appear and the package R reports installing, so a run killed from outside
    can be cleaned up by the next one)."""
    with tempfile.NamedTemporaryFile("w", suffix=".R", prefix="r_env_provision_", delete=False) as f:
        f.write(script_text)
        rpath = f.name
    cmd = [rscript, "--vanilla", rpath, lib or "", specfile, repo or ""]
    lines = []
    lf = open(log_path, "a", encoding="utf-8") if log_path else None
    if lf:
        lf.write("$ %s\n" % " ".join(cmd))
        lf.flush()

    def note(text):
        lines.append(text)
        if lf:
            lf.write(text)
            lf.flush()

    rc, timed_out = None, False
    try:
        p = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0,
                             start_new_session=True)
        q = queue.Queue()
        fd = p.stdout.fileno()

        def reader():
            # Reads the RAW descriptor, never through a buffered file object: the main thread must be able to return
            # from a timeout while this thread is still blocked in read() -- a process that left the group this tool
            # started (setsid) and kept R's output pipe open cannot be killed by the group kill and would otherwise
            # hold a buffered close() (and with it the tool) until it exits on its own.
            buf = b""
            try:
                while True:
                    chunk = os.read(fd, 65536)
                    if not chunk:
                        break
                    buf += chunk
                    while b"\n" in buf:
                        line, buf = buf.split(b"\n", 1)
                        q.put(line.decode("utf-8", "replace") + "\n")
            except OSError:
                pass
            finally:
                if buf:
                    q.put(buf.decode("utf-8", "replace"))
                q.put(None)

        threading.Thread(target=reader, daemon=True).start()

        def kill_group(why):
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            p.wait()
            note("\n%s (the R process group this tool started -- its own child and that child's subprocesses -- was killed)\n" % why)
            # Every holder of the pipe was in that group, so EOF follows at once -- unless a subprocess had left the
            # group (its own setsid/setpgid) and still holds the pipe: it is outside what this tool may signal, so it
            # is SAID and abandoned; the tool returns on its deadline regardless.
            grace = time.time() + 2.0
            while time.time() < grace:
                try:
                    line = q.get(timeout=0.2)
                except queue.Empty:
                    continue
                if line is None:
                    return
                note(line)
            note("PIPE-HELD after the kill: a process outside the process group this tool started still holds R's output "
                 "pipe (it left the group on its own; nothing outside the group is signalled) -- abandoned, the run ends here\n")

        deadline = time.time() + timeout
        eof = False
        last_tick = 0.0
        while not eof:
            remaining = deadline - time.time()
            if remaining <= 0:
                timed_out = True
                kill_group("TIMEOUT after %ss" % timeout)
                break
            if on_tick and time.time() - last_tick >= 1.0:
                last_tick = time.time()
                on_tick(lines)
            try:
                line = q.get(timeout=min(remaining, 0.5))
            except queue.Empty:
                if p.poll() is not None:
                    # R exited but the pipe is still open: a subprocess of its outlived it; drain briefly, then end it
                    grace = time.time() + 2.0
                    while time.time() < grace:
                        try:
                            line = q.get(timeout=0.2)
                        except queue.Empty:
                            continue
                        if line is None:
                            eof = True
                            break
                        note(line)
                    if not eof:
                        kill_group("ORPHAN after R exit")
                    break
                continue
            if line is None:
                eof = True
                break
            note(line)
        if not timed_out:
            rc = p.wait()
        try:
            p.stdout.close()   # a raw FileIO (bufsize=0): no buffer lock, so it cannot wait on a reader parked in read()
        except OSError:
            pass
    finally:
        if lf:
            lf.write("\n")
            lf.close()
        try:
            os.remove(rpath)
        except OSError:
            pass
    return rc, "".join(lines)


def write_spec(rows, only=None):
    """The rows the R side reads (TSV; a temp file)."""
    with tempfile.NamedTemporaryFile("w", suffix=".tsv", prefix="r_env_spec_", delete=False, encoding="utf-8") as f:
        f.write("package\tversion\tsource\tdeps\n")
        for r in rows:
            if only and r["package"] not in only:
                continue
            f.write("%s\t%s\t%s\t%s\n" % (r["package"], r["version"], r["source"], ",".join(r["deps"])))
        return f.name


def need_versions(rows, only=None):
    for r in rows:
        if only and r["package"] not in only:
            continue
        if r["source"] != "base" and not r["version"]:
            raise SystemExit("refusal: %s has no pinned version -- run `resolve --write` first" % r["package"])


def find_rscript(explicit):
    if explicit:
        if not (os.path.isfile(explicit) and os.access(explicit, os.X_OK)):
            raise SystemExit("refusal: --rscript %s is not an executable file" % explicit)
        return explicit
    p = shutil.which("Rscript")
    if not p:
        raise SystemExit("refusal: no Rscript on PATH (pass --rscript)")
    return p


def emit_report(path, payload):
    if path:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=1, sort_keys=True)
            f.write("\n")


# ---------------------------------------------------------------------------------------- subcommands ---
def cmd_resolve(a):
    rows = read_manifest(a.manifest)
    repo = snapshot_repo(a.snapshot, a.mirror)
    if a.packages_file:
        with open(a.packages_file, encoding="utf-8", errors="replace") as f:
            index = parse_packages_index(f.read())
        src = a.packages_file
    else:
        index = parse_packages_index(fetch_packages_index(repo))
        src = repo + "/src/contrib/PACKAGES"
    if not index:
        raise SystemExit("refusal: %s holds no package records (not a CRAN PACKAGES index; wrong snapshot date or mirror?)" % src)
    rows, lines, nfail = resolve(rows, index, repo)
    print("INDEX %s packages=%d" % (src, len(index)))
    for ln in lines:
        print(ln)
    if a.write and not nfail:
        write_manifest(a.manifest, rows, preamble=["r_env_provision manifest -- versions resolved from %s" % repo,
                                                     "snapshot %s" % a.snapshot])
        print("WROTE %s" % a.manifest)
    print("RESOLVE %s: %d packages, %d unresolved" % ("FAIL" if nfail else "OK", len(rows), nfail))
    return 1 if nfail else 0


def _only(a, rows):
    only = set(x.strip() for x in (a.only or "").split(",") if x.strip())
    if not only:
        return None
    unknown = sorted(only - set(r["package"] for r in rows))
    if unknown:
        raise SystemExit("refusal: --only names packages not in the manifest: %s" % ", ".join(unknown))
    return only


def cmd_install(a):
    rows = read_manifest(a.manifest)
    only = _only(a, rows)
    need_versions(rows, only)
    repo = snapshot_repo(a.snapshot, a.mirror)
    rscript = find_rscript(a.rscript)
    lib = os.path.abspath(a.lib)
    # --lib must be a directory this process can create or write into: an existing regular file, a path under one, or a
    # parent directory that refuses the write is a refusal (exit 2), never a traceback out of os.makedirs / the lock
    # file open.
    try:
        os.makedirs(lib, exist_ok=True)
    except OSError as e:
        raise SystemExit("refusal: --lib %s cannot be used as a library directory: %s" % (lib, e.strerror or e))
    if not os.path.isdir(lib):
        raise SystemExit("refusal: --lib %s exists and is not a directory" % lib)
    env = r_env(lib, a.libs_extra, a.jobs)
    spec = write_spec(rows, only)
    lock = os.path.join(lib, ".provision.lock")
    try:
        try:
            lf = open(lock, "w")
        except OSError as e:
            raise SystemExit("refusal: cannot open the library lock file %s: %s" % (lock, e.strerror or e))
        with lf:
            # The library lock serialises runs of this tool on one --lib. A wait on it is SAID (LOCK-WAIT, at once,
            # naming the holder when its state file says) and BOUNDED by --timeout (then a refusal, exit 2): a second
            # run must never sit on the lock silently and without limit while the operator watches nothing happen.
            lock_wait_s = 0.0
            t_lock = time.time()
            while True:
                try:
                    fcntl.flock(lf, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError:
                    holder = (read_state(lib) or {}).get("pid")
                    who = "another run of this tool%s" % (" (pid %s)" % holder if isinstance(holder, int) and not isinstance(holder, bool) else "")
                    if lock_wait_s == 0.0:
                        line = "LOCK-WAIT %s held by %s; waiting up to --timeout %ss\n" % (lock, who, a.timeout)
                        sys.stdout.write(line)
                        sys.stdout.flush()
                        if a.log:
                            with open(a.log, "a", encoding="utf-8") as f:
                                f.write(line)
                    lock_wait_s = time.time() - t_lock
                    if lock_wait_s >= a.timeout:
                        raise SystemExit("refusal: the library lock %s is still held by %s after %ss (--timeout): rerun when that "
                                         "run finishes, or give a longer --timeout" % (lock, who, a.timeout))
                    time.sleep(0.5)
            cleared = triage_locks_before(lib, a.clear_locks)
            # A lock is THIS TOOL'S only while its own R's transcript says it is installing that package (R CMD INSTALL
            # prints `* installing *source* package 'X' ...` as it takes 00LOCK-X and `* DONE (X)` as it releases it).
            # The library lock file serialises this tool, not a plain `R CMD INSTALL` into the same directory, so a
            # lock that merely APPEARS while this tool's R runs may be a concurrent installer's -- and R removes its own lock
            # whenever it exits on its own (success or error), so after a normal exit nothing left behind is this tool's.
            # The locks seen and the package in progress are recorded in the state file as R runs, so a run of this
            # tool that is itself killed from outside leaves a record the next run can act on.
            before = set(list_locks(lib))
            state = {"pid": os.getpid(), "started": time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()), "locks_seen": [],
                     "installing": None}
            write_state(lib, state)

            def on_tick(lines=()):
                new = [n for n in list_locks(lib) if n not in before and n not in state["locks_seen"]]
                cur = installing_now(lines)
                if new or cur != state["installing"]:
                    state["locks_seen"].extend(new)
                    state["installing"] = cur
                    write_state(lib, state)

            rc, text = run_r(rscript, R_INSTALL, lib, spec, repo, env, a.timeout, a.log, on_tick=on_tick)
            on_tick(text.splitlines())
            killed = rc is None or rc < 0      # the --timeout kill of this tool, or a signal from outside: R could not clean up
            cur = state["installing"]
            for n in [n for n in list_locks(lib) if n in state["locks_seen"]]:
                if killed and cur and n == "00LOCK-%s" % cur:
                    remove_locks(lib, [n])
                    cleared.append("LOCK-CLEARED %s (this run's R was installing %s when it was %s)\n"
                                   % (n, cur, "killed at --timeout" if rc is None else "killed by signal %d" % -rc))
                else:
                    cleared.append("LOCK-PRESENT %s (appeared while this tool's R ran but is not the package it was installing%s: "
                                   "another installer's, kept -- pass --clear-locks once no install is running)\n"
                                   % (n, "" if killed else "; R removes its own locks when it exits"))
            try:
                os.remove(os.path.join(lib, STATE_FILE))
            except OSError:
                pass
            text = "".join(cleared) + text
            if cleared and a.log:
                with open(a.log, "a", encoding="utf-8") as f:
                    f.write("".join(cleared))
    finally:
        try:
            os.remove(spec)
        except OSError:
            pass
    sys.stdout.write("\n".join(t for t in text.splitlines()
                               if re.match(r"^(PKG|DEP|DEPS-UNPINNED|INSTALL|INSTALLED|STILL-MISSING|MISSING-BEFORE|PINNED-ALREADY|"
                                           r"SUMMARY|LIBPATHS|R R version|TIMEOUT|ORPHAN|PIPE-HELD|INSTALL-ERROR|STACK-SHADOWED|LOCK-CLEARED|LOCK-PRESENT)", t)) + "\n")
    rep = parse_report(text)
    rep.update({"mode": "install", "manifest": os.path.abspath(a.manifest), "snapshot": a.snapshot, "repo": repo,
                "lock_wait_s": round(lock_wait_s, 1),
                "lib": lib, "rscript": rscript, "r_rc": rc, "only": sorted(only) if only else None,
                "tool_version": __version__})
    emit_report(a.report, rep)
    if rc is None or rep["summary"] is None:
        print("INSTALL REFUSAL: R did not reach its summary (rc=%s)" % rc)
        return 2
    s = rep["summary"]
    ok = rc == 0 and rep["stack_shadowed"] is None
    print("INSTALL %s: conform=%d base=%d drift=%d absent=%d loadfail=%d installed=%d still_missing=%d deps_unpinned=%s%s lib=%s"
          % ("OK" if ok else "FAIL", s.get("conform", 0), s.get("base", 0), s.get("drift", 0), s.get("absent", 0),
             s.get("loadfail", 0), len(rep["installed"]), len(rep["still_missing"]),
             "?" if rep["deps_unpinned"] is None else len(rep["deps_unpinned"]),
             " STACK-SHADOWED" if rep["stack_shadowed"] else "", lib))
    return 0 if ok else 1


def cmd_check(a):
    rows = read_manifest(a.manifest)
    only = _only(a, rows)
    need_versions(rows, only)
    rscript = find_rscript(a.rscript)
    lib = os.path.abspath(a.lib) if a.lib else ""
    if lib and not os.path.isdir(lib):
        raise SystemExit("refusal: --lib %s is not a directory (run install first; R drops a missing directory from "
                         "R_LIBS_USER silently and every package would read ABSENT or DRIFT from a host copy)" % lib)
    env = r_env(lib, a.libs_extra, 1)
    spec = write_spec(rows, only)
    try:
        rc, text = run_r(rscript, R_CHECK, lib, spec, "", env, a.timeout, a.log)
    finally:
        try:
            os.remove(spec)
        except OSError:
            pass
    sys.stdout.write("\n".join(t for t in text.splitlines()
                               if re.match(r"^(PKG|DEP|DEPS-UNPINNED|SUMMARY|LIBPATHS|R R version|TIMEOUT|ORPHAN|PIPE-HELD|STACK-SHADOWED)", t)) + "\n")
    rep = parse_report(text)
    rep.update({"mode": "check", "manifest": os.path.abspath(a.manifest), "lib": lib, "rscript": rscript, "r_rc": rc,
                "only": sorted(only) if only else None, "tool_version": __version__})
    emit_report(a.report, rep)
    if rc is None or rep["summary"] is None:
        print("CHECK REFUSAL: R did not reach its summary (rc=%s)" % rc)
        return 2
    s = rep["summary"]
    ok = rc == 0 and rep["stack_shadowed"] is None
    print("CHECK %s: conform=%d base=%d drift=%d absent=%d loadfail=%d deps_unpinned=%s%s"
          % ("OK" if ok else "FAIL", s.get("conform", 0), s.get("base", 0), s.get("drift", 0),
             s.get("absent", 0), s.get("loadfail", 0), "?" if rep["deps_unpinned"] is None else len(rep["deps_unpinned"]),
             " STACK-SHADOWED" if rep["stack_shadowed"] else ""))
    return 0 if ok else 1


# ------------------------------------------------------------------------------------------- selftest ---
def cmd_selftest(a):
    here = os.path.dirname(os.path.abspath(__file__))
    fx = a.fixtures or os.path.join(here, "r_env_provision_selftest", "fixtures")
    n = [0, 0]

    def check(name, cond, detail=""):
        n[0] += 1
        if cond:
            n[1] += 1
            print("ok   %s" % name)
        else:
            print("FAIL %s %s" % (name, detail))

    def fixture(name):
        with open(os.path.join(fx, name), encoding="utf-8") as f:
            return f.read()

    # Every tool run below gets a CLEAN R environment: an R_LIBS (or R_LIBS_USER / R_LIBS_SITE) the host exports would
    # rank a library ahead of the vintage library and fail the real-R checks although the tool is right (it reports
    # the shadow, as it must for a chain). The one check that wants a shadow sets R_LIBS itself.
    clean_env = dict(os.environ)
    scrubbed = sorted(k for k in ("R_LIBS", "R_LIBS_USER", "R_LIBS_SITE") if clean_env.pop(k, None) is not None)
    if scrubbed:
        print("selftest: the host exports %s -- scrubbed from the environment of every run below" % " ".join(scrubbed))

    # 1. version keys
    check("rver: 1.2-10 > 1.2-9", rver_key("1.2-10") > rver_key("1.2-9"))
    check("rver: 0.9_40 == 0.9-40", rver_eq("0.9_40", "0.9-40"))
    check("rver: 3.0-2 < 3.1-2", rver_key("3.0-2") < rver_key("3.1-2"))
    check("rver: 5.2.3 != 5.2.3.1", not rver_eq("5.2.3", "5.2.3.1") and rver_key("5.2.3") < rver_key("5.2.3.1"))
    # 2. PACKAGES index parsing (synthetic; a duplicated record keeps the higher version; continuation lines fold)
    idx = parse_packages_index(fixture("PACKAGES_synthetic"))
    check("index: 6 packages parsed", len(idx) == 6, str(sorted(idx)))
    check("index: duplicate record keeps the higher version", idx.get("dupepkg", {}).get("version") == "0.8-84")
    check("index: continuation line folded into Imports", "thirdimp" in idx.get("widepkg", {}).get("imports", ""))
    check("index: NeedsCompilation read", idx.get("compiledpkg", {}).get("needscompilation") == "yes")
    # 3. manifest + resolve
    man = read_manifest(os.path.join(fx, "manifest_synthetic.tsv"))
    check("manifest: 6 rows, sources kept", len(man) == 6 and [r["source"] for r in man].count("base") == 1)
    check("manifest: archive deps parsed", next(r for r in man if r["package"] == "oldpkg")["deps"] == ["basepkg2"])
    rows, lines, nfail = resolve([dict(r) for r in man], idx, "https://example.invalid/cran/2020-01-01")
    check("resolve: blank snapshot version filled", next(r for r in rows if r["package"] == "purepkg")["version"] == "1.2-2")
    check("resolve: pinned version equal to the index passes", any(l.startswith("RESOLVE compiledpkg 1.7 snapshot") for l in lines), "\n".join(lines))
    check("resolve: archive row keeps its version + tarball URL",
          any(l.startswith("RESOLVE oldpkg 2.0.8 archive-pinned https://example.invalid/cran/2020-01-01/src/contrib/Archive/oldpkg/oldpkg_2.0.8.tar.gz") for l in lines))
    check("resolve: base row never resolved", any(l == "RESOLVE basestats base ships-with-R" for l in lines))
    check("resolve: package missing from the index fails", nfail == 1 and any("NOT-IN-SNAPSHOT" in l and "ghostpkg" in l for l in lines))
    bad = [dict(r) for r in man]
    next(r for r in bad if r["package"] == "purepkg")["version"] = "9.9-9"
    _, lines2, nfail2 = resolve(bad, idx, "https://example.invalid/cran/2020-01-01")
    check("resolve: pin that disagrees with the index is a PIN-MISMATCH", nfail2 == 2 and any("PIN-MISMATCH" in l for l in lines2))
    # 4. manifest refusals
    def refuses(text):
        with tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False, encoding="utf-8") as f:
            f.write(text)
        try:
            read_manifest(f.name)
            return False
        except SystemExit:
            return True
        finally:
            os.remove(f.name)
    check("manifest: archive row without a version refused", refuses("package\tversion\tsource\noldpkg\t\tarchive\n"))
    check("manifest: bad source refused", refuses("package\tversion\tsource\nx\t1.0\tcran\n"))
    check("manifest: duplicate package refused", refuses("package\tversion\tsource\nx\t1.0\tsnapshot\nx\t1.0\tsnapshot\n"))
    check("manifest: bad package name refused", refuses("package\tversion\tsource\n1x\t1.0\tsnapshot\n"))
    check("manifest: header-only manifest (no package rows) refused", refuses("package\tversion\tsource\n"))
    # 5. report parsing on canned transcripts
    rep = parse_report(fixture("stub_install.out"))
    check("report: PKG lines parsed with lib + load", rep["packages"].get("purepkg", {}).get("status") == "CONFORM"
          and rep["packages"]["purepkg"]["load"] == "load-OK" and rep["packages"]["purepkg"]["lib"].endswith("vintage"))
    check("report: installed / still-missing lists", rep["installed"] == ["purepkg", "compiledpkg", "oldpkg"] and rep["still_missing"] == [])
    check("report: summary counts", rep["summary"] == {"conform": 4, "base": 1, "drift": 0, "absent": 0, "loadfail": 0})
    check("report: libpaths split", len(rep["libpaths"]) == 3 and rep["libpaths"][0].endswith("vintage"))
    check("report: DEP lines parsed (vintage / host / base, with the needing package) + DEPS-UNPINNED names the host one",
          rep["deps"].get("hostdep", {}).get("status") == "host" and rep["deps"]["hostdep"]["needed_by"] == "widepkg"
          and rep["deps"].get("basepkg2", {}).get("status") == "vintage" and rep["deps"].get("basegraphics", {}).get("status") == "base"
          and rep["deps_unpinned"] == ["hostdep=0.3-1"], str(rep["deps"]) + str(rep["deps_unpinned"]))
    rep2 = parse_report(fixture("stub_check_drift.out"))
    check("report: DRIFT + ABSENT + LOAD-FAIL statuses", rep2["packages"]["purepkg"]["status"] == "DRIFT"
          and rep2["packages"]["ghostpkg"]["status"] == "ABSENT" and rep2["packages"]["widepkg"]["load"].startswith("LOAD-FAIL"))
    check("report: an ABSENT dependency is a DEP line too", rep2["deps"].get("firstimp", {}).get("status") == "ABSENT")
    rep3 = parse_report(fixture("stub_check_shadow.out"))
    check("report: STACK-SHADOWED line parsed (all packages CONFORM yet the stack is wrong)",
          rep3["stack_shadowed"] is not None and rep3["stack_shadowed"].startswith("first=/opt/shadow") and rep3["summary"]["conform"] == 4)
    check("report: DEPS-UNPINNED 0 parses as an empty list (reported, none), a transcript without the line as None",
          rep3["deps_unpinned"] == [] and parse_report(fixture("stub_dies.out"))["deps_unpinned"] is None)
    # 6. end to end through the CLI with a stub Rscript (no R, no network): install -> exit 0, check(drift) -> exit 1,
    #    a stub that dies before its summary -> exit 2; the R_LIBS_USER the stub sees puts the vintage lib first.
    tmp = tempfile.mkdtemp(prefix="r_env_selftest_")
    try:
        stub = os.path.join(tmp, "Rscript")
        with open(stub, "w") as f:
            f.write("#!/bin/sh\n# stub Rscript: prints the canned transcript named by STUB_OUT; records its environment\n"
                    "echo \"ENV R_LIBS_USER=$R_LIBS_USER MAKEFLAGS=$MAKEFLAGS OPENBLAS=$OPENBLAS_NUM_THREADS\" >> \"$STUB_ENV\"\n"
                    "echo \"ARGS $*\" >> \"$STUB_ENV\"\n"
                    "case \"$STUB_OUT\" in *hang*) sleep 5;; esac\n"
                    # silent stall: STUB_LOCK = the lock the stub's own 'R CMD INSTALL' takes (announced the way R does,
                    # then held); STUB_LOCK2 = a lock that appears at the same time and belongs to no process the stub
                    # knows (a concurrent installer's); then a sleeper is forked into the process group and the stub stalls without output
                    "case \"$STUB_OUT\" in *silent*) if [ -n \"$STUB_LOCK\" ]; then echo \"* installing *source* package '${STUB_LOCK#00LOCK-}' ...\"; "
                    "mkdir -p \"$3/$STUB_LOCK/00new\"; fi; [ -n \"$STUB_LOCK2\" ] && mkdir -p \"$3/$STUB_LOCK2/00new\"; "
                    # STUB_ESCAPE: the sleeper LEAVES the process group (setsid) and keeps stdout -- what a daemonising
                    # configure script does; the group kill cannot reach it by design
                    "if [ -n \"$STUB_ESCAPE\" ]; then \"$STUB_PY\" -c 'import os,sys,time; os.setsid(); open(sys.argv[1],\"w\").write(str(os.getpid())); time.sleep(30)' \"$STUB_ENV.child\" & "
                    "else sleep 30 & echo $! > \"$STUB_ENV.child\"; fi; sleep 30; exit 0;; esac\n"
                    # STUB_MIDLOCK: a lock that appears while the stub runs and is still there when it exits normally
                    "[ -n \"$STUB_MIDLOCK\" ] && { mkdir -p \"$3/$STUB_MIDLOCK/00new\"; sleep 2.5; }\n"
                    "cat \"$STUB_OUT\"\n"
                    "case \"$STUB_OUT\" in *drift*) exit 1;; *dies*) exit 1;; *shadow*) exit 1;; esac\nexit 0\n")
        os.chmod(stub, os.stat(stub).st_mode | stat.S_IXUSR)
        envf = os.path.join(tmp, "env.txt")
        manifest = os.path.join(fx, "manifest_resolved.tsv")
        lib = os.path.join(tmp, "vintage")
        base = [sys.executable, os.path.abspath(__file__)]

        def cli(args, out, **extra):
            env = dict(clean_env, STUB_OUT=os.path.join(fx, out), STUB_ENV=envf, **extra)
            return subprocess.run(base + args, env=env, capture_output=True, text=True, timeout=120)

        hostlib0 = os.path.join(tmp, "hostlib0")   # a host library for --libs-extra: must exist (see the refusal check below)
        os.makedirs(hostlib0)
        r = cli(["install", "--manifest", manifest, "--snapshot", "2020-01-01", "--lib", lib, "--rscript", stub,
                 "--libs-extra", hostlib0, "--report", os.path.join(tmp, "install.json")], "stub_install.out")
        check("cli install: exit 0 on an all-CONFORM transcript", r.returncode == 0, r.stdout[-400:] + r.stderr[-400:])
        check("cli install: INSTALL OK line with counts", "INSTALL OK: conform=4 base=1" in r.stdout, r.stdout[-300:])
        check("cli install: DEP / DEPS-UNPINNED lines pass through to stdout and the count is on the verdict line",
              "DEPS-UNPINNED 1: hostdep=0.3-1" in r.stdout and "DEP hostdep 0.3-1 /opt/hostlib host needed-by widepkg" in r.stdout
              and "deps_unpinned=1" in r.stdout and json.load(open(os.path.join(tmp, "install.json")))["deps_unpinned"] == ["hostdep=0.3-1"], r.stdout[-400:])
        check("cli install: report JSON written", os.path.isfile(os.path.join(tmp, "install.json"))
              and json.load(open(os.path.join(tmp, "install.json")))["mode"] == "install")
        check("cli install: lock file created in the lib", os.path.isfile(os.path.join(lib, ".provision.lock")))
        # the library lock held by another process (this one, here): the second run says so at once and gives up at
        # --timeout with a refusal -- never a silent, unbounded wait
        holder = open(os.path.join(lib, ".provision.lock"), "w")
        fcntl.flock(holder, fcntl.LOCK_EX)
        try:
            t_lock = time.time()
            r = cli(["install", "--manifest", manifest, "--snapshot", "2020-01-01", "--lib", lib, "--rscript", stub, "--timeout", "1"], "stub_install.out")
            el_lock = time.time() - t_lock
        finally:
            fcntl.flock(holder, fcntl.LOCK_UN)
            holder.close()
        check("cli install: a library lock held by another process is reported (LOCK-WAIT) and refused at --timeout (exit 2), not waited on silently",
              r.returncode == 2 and r.stdout.startswith("LOCK-WAIT ") and "refusal: the library lock" in r.stderr and el_lock < 5.0,
              "rc=%s %.1fs %s %s" % (r.returncode, el_lock, r.stdout[:120], r.stderr[-200:]))
        envtxt = open(envf).read()
        check("cli install: vintage lib FIRST on R_LIBS_USER, host libs after",
              "R_LIBS_USER=%s:%s " % (lib, hostlib0) in envtxt, envtxt)
        check("cli install: MAKEFLAGS=-j1 and single-thread BLAS", "MAKEFLAGS=-j1 OPENBLAS=1" in envtxt, envtxt)
        check("cli install: R called with --vanilla, the lib, the spec and the snapshot repo",
              re.search(r"ARGS --vanilla \S+\.R %s \S+\.tsv https://packagemanager\.posit\.co/cran/2020-01-01" % re.escape(lib), envtxt) is not None, envtxt)
        r = cli(["check", "--manifest", manifest, "--lib", lib, "--rscript", stub], "stub_check_drift.out")
        check("cli check: exit 1 on DRIFT/ABSENT/LOAD-FAIL", r.returncode == 1 and "CHECK FAIL: conform=2 base=1 drift=1 absent=1 loadfail=1" in r.stdout, r.stdout[-300:])
        r = cli(["check", "--manifest", manifest, "--lib", lib, "--rscript", stub], "stub_dies.out")
        check("cli check: exit 2 when R dies before its summary", r.returncode == 2 and "REFUSAL" in r.stdout, r.stdout[-300:])
        r = cli(["check", "--manifest", manifest, "--lib", lib, "--rscript", stub, "--timeout", "1", "--log", os.path.join(tmp, "hang.log")], "stub_hang.out")
        check("cli check: exit 2 + TIMEOUT line when R exceeds --timeout (own child killed)", r.returncode == 2 and "TIMEOUT after 1s" in r.stdout, r.stdout[-300:])
        check("cli check: the transcript log is written line by line (TIMEOUT recorded)", "TIMEOUT after 1s" in open(os.path.join(tmp, "hang.log")).read())
        # a SILENT stall (no output at all) must hit the same wall-clock deadline, and the kill must reach the R child's
        # own subprocess (the stub forks a 30 s sleeper into its process group and records the pid)
        import time as _time
        t0 = _time.time()
        r = cli(["check", "--manifest", manifest, "--lib", lib, "--rscript", stub, "--timeout", "1"], "stub_silent.out")
        el = _time.time() - t0
        childpid = open(envf + ".child").read().strip() if os.path.isfile(envf + ".child") else ""
        _time.sleep(0.3)
        # liveness is asked of the OS (signal 0), not of /proc -- and the probe is proven live first: a process of the
        # test's own reads alive, one that has exited reads gone, so "the sleeper is gone" below cannot pass vacuously
        exited = subprocess.Popen(["true"])
        exited.wait()
        check("liveness probe: own pid alive, an exited child gone (no /proc dependence)", _pid_alive(os.getpid()) and not _pid_alive(exited.pid))
        child_alive = childpid.isdigit() and _pid_alive(childpid)
        if child_alive:
            os.kill(int(childpid), signal.SIGKILL)   # the stub's sleeper, recorded by pid: the test's own
        check("cli check: a silent stall still times out on the wall clock (--timeout 1 -> < 4 s)", r.returncode == 2 and el < 4.0,
              "elapsed %.1fs rc=%s" % (el, r.returncode))
        check("cli check: the timeout kill reaches the R child's own subprocess (process group)", childpid.isdigit() and not child_alive,
              "child pid %r alive=%s" % (childpid, child_alive))
        # a subprocess that LEFT the group (setsid) and holds R's output pipe cannot be killed by the group kill, by
        # design; the tool must still return on its deadline (not wait for that process to exit) and say PIPE-HELD
        if os.path.isfile(envf + ".child"):
            os.remove(envf + ".child")
        t0 = _time.time()
        r = cli(["check", "--manifest", manifest, "--lib", lib, "--rscript", stub, "--timeout", "1", "--report", os.path.join(tmp, "escape.json")],
                "stub_silent.out", STUB_ESCAPE="1", STUB_PY=sys.executable)
        el = _time.time() - t0
        _time.sleep(0.3)
        escaped = open(envf + ".child").read().strip() if os.path.isfile(envf + ".child") else ""
        escaped_alive = escaped.isdigit() and _pid_alive(escaped)
        if escaped_alive:
            os.kill(int(escaped), signal.SIGKILL)   # the stub's escaped sleeper, recorded by pid: the test's own
        check("cli check: a pipe holder that left the process group does not hold the tool past its deadline (--timeout 1 -> < 4 s, PIPE-HELD said, exit 2)",
              r.returncode == 2 and el < 4.0 and "TIMEOUT after 1s" in r.stdout and "PIPE-HELD after the kill" in r.stdout
              and json.load(open(os.path.join(tmp, "escape.json")))["pipe_held"] is True,
              "elapsed %.1fs rc=%s %s" % (el, r.returncode, r.stdout[-300:]))
        check("cli check: the escaped holder itself was recorded live after the tool returned (the tool signals nothing outside its group)",
              escaped.isdigit() and escaped_alive, "escaped pid %r alive=%s" % (escaped, escaped_alive))
        r = cli(["check", "--manifest", manifest, "--lib", lib, "--rscript", stub], "stub_check_shadow.out")
        check("cli check: exit 1 + STACK-SHADOWED when another library ranks ahead of the vintage lib",
              r.returncode == 1 and "STACK-SHADOWED first=/opt/shadow" in r.stdout and "CHECK FAIL" in r.stdout, r.stdout[-300:])
        r = cli(["check", "--manifest", manifest, "--lib", lib, "--rscript", stub, "--only", "purepkg,nosuchpkg"], "stub_check_drift.out")
        check("cli check: --only naming a package not in the manifest is a refusal (exit 2)", r.returncode == 2 and "nosuchpkg" in (r.stdout + r.stderr), r.stdout + r.stderr)
        r = cli(["check", "--manifest", manifest, "--lib", os.path.join(tmp, "no_such_lib"), "--rscript", stub], "stub_check_drift.out")
        check("cli check: a --lib that does not exist is a refusal (exit 2), not a page of ABSENT rows", r.returncode == 2 and "refusal" in (r.stdout + r.stderr), r.stdout + r.stderr)
        # the same rule through --libs-extra: R drops a non-directory from R_LIBS_USER silently (every package that
        # host library held would read ABSENT or DRIFT from another copy) -> refused by name, on check and on install
        for sub in (["check", "--manifest", manifest, "--lib", lib],
                    ["install", "--manifest", manifest, "--snapshot", "2020-01-01", "--lib", lib]):
            r = cli(sub + ["--rscript", stub, "--libs-extra", "%s:%s" % (hostlib0, os.path.join(tmp, "no_such_hostlib"))], "stub_check_drift.out")
            check("cli %s: a --libs-extra entry that is not a directory is a refusal (exit 2) naming it" % sub[0],
                  r.returncode == 2 and "refusal" in r.stderr and "no_such_hostlib" in r.stderr and "ARGS" not in r.stdout, r.stdout[-200:] + r.stderr[-300:])
        # 00LOCK-<pkg> handling: a lock this tool cannot attribute to itself is somebody else's (a plain R CMD INSTALL
        # into the library, possibly live) and must survive; only locks its own R created, or a dead earlier run of
        # this tool recorded, are cleared; --clear-locks is the operator's explicit override
        foreign = os.path.join(lib, "00LOCK-foreignpkg")
        os.makedirs(os.path.join(foreign, "00new"), exist_ok=True)
        r = cli(["install", "--manifest", manifest, "--snapshot", "2020-01-01", "--lib", lib, "--rscript", stub], "stub_install.out")
        check("cli install: a 00LOCK-<pkg> this tool did not create is LEFT IN PLACE and reported LOCK-PRESENT (a live R CMD INSTALL may hold it)",
              r.returncode == 0 and "LOCK-PRESENT 00LOCK-foreignpkg" in r.stdout and "LOCK-CLEARED" not in r.stdout and os.path.isdir(foreign), r.stdout[-400:])
        # a DEAD earlier run of this tool (state file, pid gone) recorded two locks: the package its R was installing
        # (attributable: cleared) and one that merely appeared during it (a concurrent installer's: kept)
        dead = subprocess.Popen(["true"])
        dead.wait()
        os.makedirs(os.path.join(lib, "00LOCK-purepkg", "00new"), exist_ok=True)
        os.makedirs(os.path.join(lib, "00LOCK-bystanderpkg", "00new"), exist_ok=True)
        write_state(lib, {"pid": dead.pid, "started": "earlier", "locks_seen": ["00LOCK-purepkg", "00LOCK-bystanderpkg"], "installing": "purepkg"})
        r = cli(["install", "--manifest", manifest, "--snapshot", "2020-01-01", "--lib", lib, "--rscript", stub], "stub_install.out")
        check("cli install: the lock a DEAD earlier run of this tool recorded as its in-progress package is cleared; the foreign one still survives",
              r.returncode == 0 and ("LOCK-CLEARED 00LOCK-purepkg (left by this tool's run pid %d, dead, while installing purepkg)" % dead.pid) in r.stdout
              and not os.path.isdir(os.path.join(lib, "00LOCK-purepkg")) and os.path.isdir(foreign) and "LOCK-PRESENT 00LOCK-foreignpkg" in r.stdout
              and not os.path.exists(os.path.join(lib, STATE_FILE)), r.stdout[-400:])
        check("cli install: a lock the dead run merely SAW appear (not the package it was installing) is kept and reported LOCK-PRESENT",
              "LOCK-PRESENT 00LOCK-bystanderpkg (recorded by this tool's dead run pid %d as present but not the package it was installing (purepkg)" % dead.pid in r.stdout
              and os.path.isdir(os.path.join(lib, "00LOCK-bystanderpkg")), r.stdout[-400:])
        shutil.rmtree(os.path.join(lib, "00LOCK-bystanderpkg"))
        # the tool's OWN R killed at --timeout: the lock of the package its transcript reports in progress is cleared;
        # a lock that appeared at the same time for another package (a concurrent installer's) is kept
        r = cli(["install", "--manifest", manifest, "--snapshot", "2020-01-01", "--lib", lib, "--rscript", stub, "--timeout", "1"],
                "stub_silent.out", STUB_LOCK="00LOCK-stubpkg", STUB_LOCK2="00LOCK-neighbourpkg")
        childpid2 = open(envf + ".child").read().strip() if os.path.isfile(envf + ".child") else ""
        if childpid2.isdigit() and _pid_alive(childpid2):
            os.kill(int(childpid2), signal.SIGKILL)   # the stub's sleeper, recorded by pid: the test's own
        check("cli install: the lock of the package the tool's OWN R was installing when killed at --timeout is cleared (announced in its transcript); the foreign one survives",
              r.returncode == 2 and "LOCK-CLEARED 00LOCK-stubpkg (this run's R was installing stubpkg when it was killed at --timeout)" in r.stdout
              and not os.path.isdir(os.path.join(lib, "00LOCK-stubpkg")) and os.path.isdir(foreign), r.stdout[-400:])
        check("cli install: a lock that appeared during the killed run for ANOTHER package is kept and reported LOCK-PRESENT",
              "LOCK-PRESENT 00LOCK-neighbourpkg (appeared while this tool's R ran but is not the package it was installing" in r.stdout
              and os.path.isdir(os.path.join(lib, "00LOCK-neighbourpkg")), r.stdout[-400:])
        shutil.rmtree(os.path.join(lib, "00LOCK-neighbourpkg"))
        # a lock that appears while the tool's R runs and is still there after R exits NORMALLY: R removes its own
        # lock on exit, so this one is a concurrent installer's -- kept, reported
        r = cli(["install", "--manifest", manifest, "--snapshot", "2020-01-01", "--lib", lib, "--rscript", stub], "stub_install.out",
                STUB_MIDLOCK="00LOCK-concurrentpkg")
        check("cli install: a lock that appeared mid-run and outlives a NORMAL R exit is another installer's: kept, LOCK-PRESENT (exit still 0)",
              r.returncode == 0 and "LOCK-PRESENT 00LOCK-concurrentpkg (appeared while this tool's R ran but is not the package it was installing; R removes its own locks when it exits" in r.stdout
              and "LOCK-CLEARED" not in r.stdout and os.path.isdir(os.path.join(lib, "00LOCK-concurrentpkg")), r.stdout[-400:])
        shutil.rmtree(os.path.join(lib, "00LOCK-concurrentpkg"))
        check("transcript attribution: the package in progress is the last '* installing' without a '* DONE' or a lock failure after it",
              installing_now(["* installing *source* package ‘alpha’ ...", "* DONE (alpha)", "* installing *source* package 'beta' ..."]) == "beta"
              and installing_now(["* installing *source* package 'beta' ...", "ERROR: failed to lock directory 'lib' for modifying"]) is None
              and installing_now(["* installing *source* package 'beta' ...", "* DONE (beta)"]) is None and installing_now([]) is None)
        r = cli(["install", "--manifest", manifest, "--snapshot", "2020-01-01", "--lib", lib, "--rscript", stub, "--clear-locks"], "stub_install.out")
        check("cli install --clear-locks: every lock present is removed (the operator's explicit override)",
              r.returncode == 0 and "LOCK-CLEARED 00LOCK-foreignpkg (--clear-locks)" in r.stdout and not os.path.isdir(foreign), r.stdout[-300:])
        r = cli(["install", "--manifest", manifest, "--snapshot", "2020-01-01", "--lib", lib, "--rscript", stub,
                 "--only", "purepkg"], "stub_install.out")
        check("cli install --only: accepted", r.returncode == 0)
        r = cli(["install", "--manifest", manifest, "--snapshot", "20200101", "--lib", lib, "--rscript", stub], "stub_install.out")
        check("cli: malformed --snapshot refused (exit 2)", r.returncode == 2 and "refusal" in (r.stdout + r.stderr))
        # --lib that cannot be a library directory: an existing regular file, or a path under one -> refusal, no traceback
        afile = os.path.join(tmp, "afile")
        with open(afile, "w") as f:
            f.write("not a directory\n")
        for badlib in (afile, os.path.join(afile, "sub")):
            r = cli(["install", "--manifest", manifest, "--snapshot", "2020-01-01", "--lib", badlib, "--rscript", stub], "stub_install.out")
            check("cli install: --lib %s is a refusal (exit 2), not a traceback" % ("naming an existing file" if badlib == afile else "under a file"),
                  r.returncode == 2 and "refusal" in r.stderr and "Traceback" not in r.stderr, r.stderr[-300:])
        r = cli(["resolve", "--manifest", os.path.join(fx, "manifest_synthetic.tsv"), "--snapshot", "2020-01-01",
                 "--packages-file", os.path.join(fx, "PACKAGES_synthetic")], "stub_install.out")
        check("cli resolve --packages-file: offline, exit 1 on the unresolved ghost package", r.returncode == 1
              and "RESOLVE FAIL: 6 packages, 1 unresolved" in r.stdout, r.stdout[-300:])
        # resolve --write round-trips a manifest whose packages all resolve
        m2 = os.path.join(tmp, "m2.tsv")
        write_manifest(m2, [r_ for r_ in man if r_["package"] != "ghostpkg"])
        r = cli(["resolve", "--manifest", m2, "--snapshot", "2020-01-01", "--packages-file",
                 os.path.join(fx, "PACKAGES_synthetic"), "--write"], "stub_install.out")
        m2rows = read_manifest(m2)
        check("cli resolve --write: versions filled and the manifest re-reads", r.returncode == 0
              and all(x["version"] for x in m2rows if x["source"] != "base") and len(m2rows) == 5, r.stdout[-300:])
        # resolve WITHOUT --packages-file, against a local loopback mirror (a TCP socket bound on 127.0.0.1, no host
        # beyond loopback): a date the mirror does not
        # serve (404) and a mirror nobody listens on are one-line refusals with exit 2, never a traceback; the date it
        # does serve resolves from the fetched index exactly as the offline run did
        import http.server
        import socketserver

        class _Mirror(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/cran/2020-01-01/src/contrib/PACKAGES":
                    body = fixture("PACKAGES_synthetic").encode("utf-8")
                    self.send_response(200)
                elif self.path == "/cran/2021-01-01/src/contrib/PACKAGES":
                    body = b"<html>not a PACKAGES index</html>"
                    self.send_response(200)
                else:
                    body = b"not found"
                    self.send_response(404)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        srv = socketserver.TCPServer(("127.0.0.1", 0), _Mirror)
        mirror = "http://127.0.0.1:%d/cran" % srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            r = cli(["resolve", "--manifest", m2, "--snapshot", "1999-01-01", "--mirror", mirror], "stub_install.out")
            check("cli resolve (fetched): a snapshot date the mirror does not serve (HTTP 404) is a one-line refusal, exit 2, no traceback",
                  r.returncode == 2 and "refusal" in r.stderr and "404" in r.stderr and "Traceback" not in r.stderr, r.stdout[-200:] + r.stderr[-300:])
            r = cli(["resolve", "--manifest", m2, "--snapshot", "2021-01-01", "--mirror", mirror], "stub_install.out")
            check("cli resolve (fetched): a 200 that is not a PACKAGES index (no records) is a refusal, exit 2",
                  r.returncode == 2 and "no package records" in r.stderr, r.stdout[-200:] + r.stderr[-300:])
            r = cli(["resolve", "--manifest", m2, "--snapshot", "2020-01-01", "--mirror", mirror], "stub_install.out")
            check("cli resolve (fetched): the served date resolves from the fetched index (INDEX line names the URL)",
                  r.returncode == 0 and ("INDEX %s/2020-01-01/src/contrib/PACKAGES packages=6" % mirror) in r.stdout
                  and "RESOLVE OK: 5 packages, 0 unresolved" in r.stdout, r.stdout[-300:] + r.stderr[-300:])
        finally:
            srv.shutdown()
            srv.server_close()
        r = cli(["resolve", "--manifest", m2, "--snapshot", "2020-01-01", "--mirror", "http://127.0.0.1:1/cran"], "stub_install.out")
        check("cli resolve (fetched): an unreachable mirror (connection refused) is a one-line refusal, exit 2, no traceback",
              r.returncode == 2 and "refusal" in r.stderr and "unreachable" in r.stderr and "Traceback" not in r.stderr, r.stdout[-200:] + r.stderr[-300:])
        r = cli(["resolve", "--manifest", m2, "--snapshot", "2020-01-01", "--mirror", "ftp://mirror.invalid/cran"], "stub_install.out")
        check("cli resolve: a --mirror that is not an http(s) URL is refused (exit 2)", r.returncode == 2 and "refusal" in r.stderr, r.stderr[-200:])
        # 7. real R when present: check on base packages only (no network, no install). The vintage lib is passed through
        #    a SYMLINK on purpose: R reports .libPaths() resolved (normalizePath: /var -> /private/var on macOS, any
        #    symlinked TMPDIR elsewhere), so the assertion compares realpaths, never the literal string.
        real = shutil.which("Rscript")
        if real:
            m3 = os.path.join(tmp, "m3.tsv")
            write_manifest(m3, [{"package": "stats4", "version": "", "source": "base", "deps": [], "note": ""},
                                {"package": "utils", "version": "", "source": "base", "deps": [], "note": ""}])
            linkdir = os.path.join(tmp, "linkdir")
            os.symlink(tmp, linkdir)
            lib_via_link = os.path.join(linkdir, "vintage")
            r = subprocess.run(base + ["check", "--manifest", m3, "--lib", lib_via_link, "--rscript", real, "--timeout", "120"],
                               env=clean_env, capture_output=True, text=True, timeout=180)
            check("real R: check on base packages -> base 2, exit 0", r.returncode == 0 and "base=2" in r.stdout, r.stdout[-400:] + r.stderr[-400:])
            libpaths = next((l.split(None, 1)[1].split(":") for l in r.stdout.splitlines() if l.startswith("LIBPATHS ")), [])
            first = os.path.realpath(libpaths[0].strip()) if libpaths else ""
            check("real R: LIBPATHS puts the vintage lib first under --vanilla (via the exported R_LIBS_USER only; --lib given through a symlink, compared by realpath)",
                  bool(libpaths) and first == os.path.realpath(lib_via_link) and first == os.path.realpath(lib),
                  "first=%r lib=%r via=%r" % (first, lib, lib_via_link))
            shadow = os.path.join(tmp, "shadowlib")
            os.makedirs(shadow, exist_ok=True)
            r = subprocess.run(base + ["check", "--manifest", m3, "--lib", lib, "--rscript", real, "--timeout", "120"],
                               env=dict(clean_env, R_LIBS=shadow), capture_output=True, text=True, timeout=180)
            check("real R: an R_LIBS in the environment ranks ahead of the vintage lib -> STACK-SHADOWED, exit 1",
                  r.returncode == 1 and "STACK-SHADOWED first=" in r.stdout and "CHECK FAIL" in r.stdout, r.stdout[-400:] + r.stderr[-400:])
            r = subprocess.run(base + ["install", "--manifest", m3, "--snapshot", "2020-01-01", "--lib", lib, "--rscript", real, "--timeout", "120"],
                               env=clean_env, capture_output=True, text=True, timeout=180)
            check("real R: install with nothing to install (base rows only) -> INSTALL OK, exit 0, no network",
                  r.returncode == 0 and "INSTALL OK: conform=0 base=2" in r.stdout, r.stdout[-400:] + r.stderr[-400:])
            # the transitive-dependency walk, on DESCRIPTION-only fake packages (no install, no network): the manifest
            # package sits in a HOST library and imports fakedepb (host: unpinned), which imports fakedepc (in the
            # vintage lib: pinned by construction) and methods (base); fakedepb also links to a package nobody has
            hostlib = os.path.join(tmp, "hostlib")
            for pkg, where, fields in (("fakeapkg", hostlib, "Imports: fakedepb (>= 0.4)\nDepends: R (>= 3.5.0)\n"),
                                       ("fakedepb", hostlib, "Imports: fakedepc,\n    methods\nLinkingTo: fakeghostdep\n"),
                                       ("fakedepc", lib, "")):
                os.makedirs(os.path.join(where, pkg), exist_ok=True)
                with open(os.path.join(where, pkg, "DESCRIPTION"), "w") as f:
                    f.write("Package: %s\nVersion: %s\nTitle: selftest fake\n%s" % (pkg, {"fakeapkg": "1.0", "fakedepb": "0.5", "fakedepc": "0.2"}[pkg], fields))
            m4 = os.path.join(tmp, "m4.tsv")
            write_manifest(m4, [{"package": "fakeapkg", "version": "1.0", "source": "snapshot", "deps": [], "note": ""}])
            r = subprocess.run(base + ["check", "--manifest", m4, "--lib", lib, "--libs-extra", hostlib, "--rscript", real, "--timeout", "120",
                                       "--report", os.path.join(tmp, "check4.json")], env=clean_env, capture_output=True, text=True, timeout=180)
            rep4 = json.load(open(os.path.join(tmp, "check4.json")))
            check("real R: transitive deps walked from DESCRIPTION (host / vintage / base / ABSENT) and DEPS-UNPINNED names the host one",
                  rep4["deps"].get("fakedepb", {}).get("status") == "host" and rep4["deps"]["fakedepb"]["needed_by"] == "fakeapkg"
                  and rep4["deps"].get("fakedepc", {}).get("status") == "vintage" and rep4["deps"].get("methods", {}).get("status") == "base"
                  and rep4["deps"].get("fakeghostdep", {}).get("status") == "ABSENT" and rep4["deps_unpinned"] == ["fakedepb=0.5"]
                  and "DEPS-UNPINNED 1: fakedepb=0.5" in r.stdout and "deps_unpinned=1" in r.stdout,
                  r.stdout[-600:] + r.stderr[-300:])
            check("real R: the dependency report leaves the verdict alone (the fake package cannot load: exit 1 for LOAD-FAIL, not for the unpinned dep)",
                  r.returncode == 1 and "loadfail=1" in r.stdout, r.stdout[-300:])
        else:
            print("SKIP real R: no Rscript on PATH")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("selftest: %d/%d checks passed" % (n[1], n[0]))
    print("selftest: %s" % ("PASS" if n[0] == n[1] else "FAIL"))
    return 0 if n[0] == n[1] else 1


# ------------------------------------------------------------------------------------------------ main ---
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("resolve", help="fill/verify manifest versions from the dated CRAN snapshot index")
    p.add_argument("--manifest", required=True)
    p.add_argument("--snapshot", required=True, help="YYYY-MM-DD (the deposit date)")
    p.add_argument("--packages-file", help="a saved src/contrib/PACKAGES index (offline)")
    p.add_argument("--mirror", help="dated-snapshot CRAN mirror base URL (default %s; <mirror>/<date> is the repository)" % POSIT_CRAN)
    p.add_argument("--write", action="store_true", help="rewrite the manifest with the resolved versions")
    p.set_defaults(fn=cmd_resolve)
    for name, fn in (("install", cmd_install), ("check", cmd_check)):
        p = sub.add_parser(name)
        p.add_argument("--manifest", required=True)
        if name == "install":
            p.add_argument("--snapshot", required=True, help="YYYY-MM-DD (the deposit date)")
            p.add_argument("--mirror", help="dated-snapshot CRAN mirror base URL (default %s)" % POSIT_CRAN)
            p.add_argument("--lib", required=True, help="the vintage library directory (created)")
            p.add_argument("--jobs", type=int, default=1, help="MAKEFLAGS=-j<N> for compiled packages (default 1)")
            p.add_argument("--clear-locks", action="store_true",
                           help="remove EVERY 00LOCK* directory in --lib before R starts (only when no other install runs there); "
                                "by default only locks left by a dead run of this tool are removed, others are reported LOCK-PRESENT")
        else:
            p.add_argument("--lib", default="", help="the vintage library directory (first on the stack)")
        p.add_argument("--libs-extra", default="", help="colon-separated host libraries appended after --lib")
        p.add_argument("--rscript", help="Rscript to use (default: the one on PATH)")
        p.add_argument("--only", help="comma-separated subset of manifest packages")
        p.add_argument("--timeout", type=int, default=3600 if name == "install" else 600, help="seconds for the R run")
        p.add_argument("--report", help="write the parsed report as JSON here")
        p.add_argument("--log", help="append the full R transcript here")
        p.set_defaults(fn=fn)
    p = sub.add_parser("selftest")
    p.add_argument("--fixtures", help="fixtures dir (default: r_env_provision_selftest/fixtures beside this file)")
    p.set_defaults(fn=cmd_selftest)
    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return 2
    try:
        return a.fn(a)
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            return 2
        raise


if __name__ == "__main__":
    sys.exit(main())
