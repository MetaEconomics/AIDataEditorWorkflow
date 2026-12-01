# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
#
# smoke_ledgers.R -- the row-feeding smoke over a list of ledgers (the R part of a test set that runs over a list of
# ledgers where R is present): for every line `<case><TAB><ledger path>` of the list file, verify_smoke(ledger, port, out,
# label = case) prints the VERIFY-CELL lines and one `SMOKE <case> cells=<n> reproduced=<n> differs=<n> na=<n>
# stops=<n>` line (a refused ledger `REFUSED <case> <why>`), then `SMOKE-ALL ledgers=<n> stops=<n> refused=<n>`
# closes the run; the exit status is 1 where a stop was counted, else 0.
#
# Run: Rscript tools/verify/tests/smoke_ledgers.R <list.tsv> [<port>] [<log>]      (the root is VERIFY_LIB when
# set, else found from this file's path). A relative ledger path in the list is read against the list file's
# directory. Blank lines and lines opening with `#` are skipped.

args <- commandArgs(trailingOnly = TRUE)
if (length(args) < 1) { cat("usage: Rscript tools/verify/tests/smoke_ledgers.R <list.tsv> [<port>] [<log>]\n"); quit(save = "no", status = 2) }
args_file <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
here <- if (length(args_file)) dirname(normalizePath(sub("^--file=", "", args_file[1]))) else getwd()
root <- Sys.getenv("VERIFY_LIB")
if (!nzchar(root)) root <- normalizePath(file.path(here, "..", "..", ".."))
Sys.setenv(VERIFY_LIB = root)
source(file.path(root, "tools", "verify", "verify_lib.R"))

list_file <- args[1]
port <- if (length(args) >= 2 && nzchar(args[2])) vfy_nearest(args[2]) else 1
out <- if (length(args) >= 3 && nzchar(args[3])) args[3] else NULL
base <- dirname(normalizePath(list_file))
lines <- readLines(list_file, warn = FALSE, encoding = "UTF-8")
lines <- lines[nzchar(trimws(lines)) & !startsWith(trimws(lines), "#")]
stops <- 0L; refused <- 0L; ledgers <- 0L
for (ln in lines) {
  parts <- strsplit(ln, "\t", fixed = TRUE)[[1]]
  if (length(parts) < 2) stop(sprintf("smoke_ledgers: a list line is `<case><TAB><ledger path>`, not '%s'", ln))
  case <- trimws(parts[1]); ledger <- trimws(parts[2])
  if (!grepl("^(/|[A-Za-z]:)", ledger)) ledger <- file.path(base, ledger)
  ledgers <- ledgers + 1L
  n <- verify_smoke(ledger, port, out = out, label = case)
  stops <- stops + n$stops
  if (isTRUE(n$refused)) refused <- refused + 1L
}
line <- sprintf("SMOKE-ALL ledgers=%d stops=%d refused=%d", ledgers, stops, refused)
verify_emit(NULL, line)
if (!is.null(out)) verify_emit(out, line)
quit(save = "no", status = if (stops > 0L) 1L else 0L)
