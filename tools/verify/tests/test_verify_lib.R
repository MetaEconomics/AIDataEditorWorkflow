# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
#
# The selftest of tools/verify/verify_lib.R: every row of tests/leg_fixtures.tsv (the table the Python module
# writes from its own calls to the ledger validator) through verify_compare (status, leg, parsed, decimals,
# detail) and through verify_cell (the whole line), in the session's locale and again under the C locale; then
# the legs one by one, the lines, the NA reasons, the verdict, the pin and its refusals, verify_require, the
# clock, the ledger reader.
#
# Run: Rscript tools/verify/tests/test_verify_lib.R      (from the repository root, or anywhere: the module
# finds the root from its own path; under LC_ALL=C as under a UTF-8 locale). Prints one line per check,
# `VERIFY-SELFCHECK PASS|FAIL <what>` (the count-bearing messages among them: 20,000 doubles, 3,000 decimal strings,
# 1,000 exact midpoints, 3,000 generated cases), then VERIFY-SELFTEST R rows=<n> pass=<n> fail=<n> checks=<n>
# failed=<n>, and exits 1 on any failure.

args_file <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
here <- if (length(args_file)) dirname(normalizePath(sub("^--file=", "", args_file[1]))) else getwd()
root <- normalizePath(file.path(here, "..", "..", ".."))
Sys.setenv(VERIFY_LIB = root)
source(file.path(root, "tools", "verify", "verify_lib.R"))

checks <- 0L; failures <- character(0)
check <- function(cond, what) {
  checks <<- checks + 1L
  if (!isTRUE(cond)) failures <<- c(failures, what)
  cat(sprintf("VERIFY-SELFCHECK %s %s\n", if (isTRUE(cond)) "PASS" else "FAIL", what))
  invisible(isTRUE(cond))
}

# ---- the fixture table: every row through verify_compare (status, leg, parsed, decimals, detail) and through
# verify_cell (the whole VERIFY-CELL line), in the session's locale and again under the C locale
fx <- read.delim(file.path(here, "leg_fixtures.tsv"), sep = "\t", quote = "", comment.char = "#", stringsAsFactors = FALSE,
                 colClasses = "character", na.strings = character(0), encoding = "UTF-8")
run_table <- function(label) {
  rows_pass <- 0L; rows_fail <- 0L
  log <- tempfile("verify_fx_", fileext = ".log")
  for (i in seq_len(nrow(fx))) {
    r <- fx[i, ]
    dec <- if (nzchar(r$decimals)) as.integer(r$decimals) else NULL
    se <- if (nzchar(r$se)) vfy_nearest(r$se) else NULL
    sem <- if (nzchar(r$se_method)) r$se_method else NULL
    sen <- if (nzchar(r$se_n)) r$se_n else NULL
    x <- verify_compare(vfy_nearest(r$port), r$token, dec, r$class, se, sem, sen)
    want_dec <- sub("^.* decimals=([^ ]+) detail=.*$", "\\1", r$line)
    ok <- identical(x$status, r$status) && identical(x$leg, r$leg) && identical(x$parsed, r$parsed) &&
      identical(as.character(x$decimals), want_dec) && identical(vfy_one_line(x$detail), r$detail)
    unlink(log)
    st <- verify_cell("fx", vfy_nearest(r$port), r$token, dec, r$class, se, sem, log, sen)
    got <- readLines(log, warn = FALSE, encoding = "UTF-8")
    ok <- ok && identical(st, r$status) && length(got) == 1 && identical(got, vfy_utf8(r$line))
    if (ok) rows_pass <- rows_pass + 1L else { rows_fail <- rows_fail + 1L; cat(sprintf("FIXTURE FAIL (%s) row %d (%s): got %s %s %s %s -- %s | line: %s\n", label, i, r$note, x$status, x$leg, x$parsed, x$decimals, x$detail, got[1])) }
  }
  unlink(log)
  c(rows_pass, rows_fail)
}
tab <- run_table(Sys.getlocale("LC_CTYPE"))
rows_pass <- tab[1]; rows_fail <- tab[2]
check(rows_fail == 0L && rows_pass == nrow(fx) && nrow(fx) == 133L, "fixture table")
old_locale <- Sys.getlocale("LC_CTYPE")
c_locale <- suppressWarnings(Sys.setlocale("LC_CTYPE", "C"))
tab_c <- run_table("C")
suppressWarnings(Sys.setlocale("LC_CTYPE", old_locale))
check(identical(c_locale, "C") && tab_c[2] == 0L && tab_c[1] == nrow(fx), "fixture table under the C locale")
check(sum(nzchar(fx$se_n)) == 32L && sum(nzchar(fx$se_n) & fx$status == "REPRODUCED" & fx$leg == "port-mc-3se") == 20L && sum(nzchar(fx$se_n) & grepl("(reproduced_se_n ", fx$detail, fixed = TRUE)) == 32L, "the sweep rows of the table")
alone_detail <- function(count) sprintf("port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n %s)", count)
paper_detail <- function(count, m) sprintf("port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n %s, paper-n %s)", count, m)
paper_rows <- fx[(grepl("paper-n-", fx$se_method, fixed = TRUE) | fx$se_method == "mc-se") & fx$se == "0.001", ]
# below, the Database README is the README of the companion repository MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase)
check(nrow(paper_rows) == 13L && all(paper_rows$status == "DIFFERS") && all(paper_rows$leg == "-"), "the paper-n rows of the table: the Database README's row, the port's own error alone")
check(grepl(alone_detail("400"), paper_rows$detail[1], fixed = TRUE) && grepl(paper_detail("400", "100"), paper_rows$detail[2], fixed = TRUE) && grepl(paper_detail("count not stated", "100"), paper_rows$detail[3], fixed = TRUE) && grepl(alone_detail("400"), paper_rows$detail[4], fixed = TRUE) && grepl(paper_detail("400", "100"), paper_rows$detail[5], fixed = TRUE) && all(vapply(paper_rows$detail[6:10], function(d) grepl(alone_detail("400"), d, fixed = TRUE), logical(1))) && grepl(paper_detail("400", "7"), paper_rows$detail[11], fixed = TRUE) && grepl(paper_detail("400", "100"), paper_rows$detail[12], fixed = TRUE) && grepl(paper_detail("400", "0"), paper_rows$detail[13], fixed = TRUE), "the paper-n rows' details")
check(identical(paper_rows$note, c("port-mc-3se: the port's error alone misses, no paper-n word", "port-mc-3se: paper-n 100 named, the port's error alone misses", "port-mc-3se: paper-n 100 named beside a count not stated, the port's error alone", "port-mc-3se: paper-n not a whole number is not named, the port's error alone", "port-mc-3se: paper-n 100 as a later word of the detail is named, the port's error alone", "port-mc-3se: paper-n-1.5 is not a whole-digits word and is not named, the port's error alone", "port-mc-3se: paper-n-1_000 is not a whole-digits word and is not named, the port's error alone", "port-mc-3se: paper-n-2.5e3 is not a whole-digits word and is not named, the port's error alone", "port-mc-3se: two paper-n words name no count", "port-mc-3se: a paper-n word in digits that are not ASCII names no count", "port-mc-3se: paper-n-007 names 7, the whole number its digits spell", "port-mc-3se: paper-n-000100 names 100, the digits without their leading zeros", "port-mc-3se: paper-n-000 names 0")), "the paper-n rows' notes")
# the tokens with the named characters (U+0085, U+00A0, U+2002, U+2009, U+2028, U+2029, U+202F, DEL, a backslash, a
# middle dot) are rows of the table, their whole lines compared above; the escape in each printed= field here
tok_rows <- fx[grepl("written in quotes with the escape|written bare", fx$note), ]
check(nrow(tok_rows) == 10L && all(grepl("printed=\"1\\\\u00a0000\"|printed=\"1\\\\u2009000\"|printed=\"1\\\\u202f000\"|printed=\"0.414\\\\u0085\"|printed=\"0.414\\\\u2002\"|printed=\"0.414\\\\u2028\"|printed=\"0.414\\\\u2029\"|printed=\"0.414\\\\u007f\"|printed=\"0.414\\\\\\\\\"|printed=0.414\u00b7 ", tok_rows$line, perl = TRUE)), "the token rows of the table carry the escapes")
count_rows <- fx[fx$se_n %in% c("400.0", "-5", "\u0663 seeds"), ]
check(nrow(count_rows) == 3L && grepl("(reproduced_se_n 400)", count_rows$detail[1], fixed = TRUE) && all(grepl("(reproduced_se_n count not stated)", count_rows$detail[2:3], fixed = TRUE)), "the count rows: 400.0 names 400, a negative count and digits that are not ASCII name none")
ws_rows <- fx[fx$se_method == "\u00a0mc-se" | fx$se_n %in% c("\u00a012", "\v12", "\u300012 seeds"), ]
check(nrow(ws_rows) == 4L && all(ws_rows$status == "REPRODUCED" & ws_rows$leg == "port-mc-3se") && grepl("(reproduced_se_n 400)", ws_rows$detail[1], fixed = TRUE) && all(grepl("(reproduced_se_n 12)", ws_rows$detail[2:4], fixed = TRUE)), "the whitespace rows: the ends of the method head and of the count stripped of the table, the count named 12")

# ---- the decimal arithmetic
# the pinned doubles are built as a whole significand M (below 2^53, digits a reader accumulates exactly) times
# an exact power of two, never as decimal literals, so the pin is the printer's output string against the expected
# string on every build (the module calls no reader of decimal text in the printer, so a build whose reader is off
# near 1e300 or 1e-300 cannot move the pin: the pin checks the printer alone)
bits <- function(M, e) M * 2^e
check(vfy_repr(bits(2116691824864133, -54)) == "0.1175" && vfy_repr(bits(5902958103587057, -69)) == "1e-05" && vfy_repr(100) == "100" && vfy_repr(45.0) == "45" && vfy_repr(1000) == "1000" && vfy_repr(0) == "0" && vfy_repr(-bits(1, -2)) == "-0.25", "repr: the digits alone on a whole number")
check(vfy_repr(-0) == "0" && vfy_repr(0.1 + 0.2) == "0.30000000000000004" && vfy_repr(bits(1351079888211149, -52)) == "0.30000000000000004" && vfy_repr(bits(1, 53)) == "9007199254740992" && vfy_repr(bits(7716049313271605, 4)) == "1.2345678901234568e+17" && vfy_repr(bits(2384185791015625, 22)) == "1e+22" && vfy_repr(bits(7378697629483821, -66)) == "0.0001" && vfy_repr(bits(1844674407370955, -64)) == "9.999999999999999e-05" && vfy_repr(bits(1, -1074)) == "5e-324" && vfy_repr(bits(1, -1022)) == "2.2250738585072014e-308" && vfy_repr(bits(9007199254740991, 971)) == "1.7976931348623157e+308" && vfy_repr(bits(1681218273811815, 946)) == "1e+300" && vfy_repr(bits(30517578125, 15)) == "1000000000000000" && vfy_repr(bits(4503599627370497, -2)) == "1125899906842624.2", "repr: a zero of either sign is 0, the shortest round-trip form, the exponent form")
# the band near 1e-300 and the subnormal edge: 1.3 x 2^-997 is 9.705941632433477e-301 (a PASS against 0.000 at the
# half-unit), 2^-1074 is 5e-324 and 2^-1070 is 8e-323; the module requires sprintf("%.*f") to write the exact
# decimal expansion of a double at the asked precision (the one primitive the printer and the reader rest on),
# checked here on 2^-1074 at 1074 fractional digits (the expansion ends in 265625) and by the 20,000-double pin
check(vfy_repr(bits(5854679515581645, -1049)) == "9.705941632433477e-301" && vfy_repr(bits(1, -1074)) == "5e-324" && vfy_repr(bits(1, -1070)) == "8e-323" && endsWith(sprintf("%.1074f", bits(1, -1074)), "265625") && nchar(sprintf("%.1074f", bits(1, -1074))) == 1076L, "repr: the band near 1e-300, the subnormal edge, the exact expansion of 2^-1074")
check(verify_cell("x", bits(5854679515581645, -1049), "0.000") == "REPRODUCED", "a cell whose port value is 1.3 x 2^-997 against 0.000 is REPRODUCED")
# the shortest round-trip form against Python's repr on 20,000 doubles (one python step, `repr`): 5,000 of
# ordinary magnitude, 5,000 random bit patterns across the whole range, 5,000 in the band 2^-1000 .. 2^-983 and
# 5,000 subnormals (random significands below 2^52 at 2^-1074)
set.seed(22)
n_q <- 5000L
ordinary <- sample(c(-1, 1), n_q, replace = TRUE) * 10^runif(n_q, -4, 15)
mant <- floor(runif(n_q) * 2^26) * 2^27 + floor(runif(n_q) * 2^27)
mant[mant == 0] <- 1
patterns <- sample(c(-1, 1), n_q, replace = TRUE) * mant * 2^sample(-1074:971, n_q, replace = TRUE)
mant2 <- floor(runif(n_q) * 2^26) * 2^27 + floor(runif(n_q) * 2^27)
mant2[mant2 < 2^52] <- mant2[mant2 < 2^52] + 2^52
band <- sample(c(-1, 1), n_q, replace = TRUE) * mant2 * 2^sample(-1052:-1036, n_q, replace = TRUE)
mant3 <- floor(runif(n_q) * 2^25) * 2^27 + floor(runif(n_q) * 2^27)
mant3[mant3 == 0] <- 1
subn <- sample(c(-1, 1), n_q, replace = TRUE) * mant3 * 2^-1074
xs <- c(ordinary, patterns, band, subn)
pr <- vfy_python(c("repr", sprintf("%.17g", xs)))
want <- sub("^REPR .* num=", "", grep("^REPR ", pr$lines, value = TRUE))
got <- vapply(xs, vfy_repr, "")
check(pr$status == 0L && length(want) == 20000L && identical(got, want), sprintf("repr: 20,000 doubles against Python's repr (%d differ)", sum(got != want)))
check(min(abs(band)) >= 2^-1000 && max(abs(band)) < 2^-983 && all(abs(subn) < 2^-1022), "repr: the band and the subnormals lie where the test says")
# the validator's fixed() at a negative decimal: the exact decimal digits rounded half to even, the nearest double
# printed (8e15 at the place -15 is 8000000000000000, never 7999999999999999)
check(vfy_fixed(-15, 8e15) == "8000000000000000" && vfy_fixed(-15, 8500000100000000) == "9000000000000000" && vfy_fixed(-15, 8.5e15) == "8000000000000000" && vfy_fixed(-15, 9.5e15) == "10000000000000000" && vfy_fixed(-21, 5.25e22) == "52999999999999997902848" && vfy_fixed(-15, -4e14) == "0" && vfy_fixed(-12, 8.5e12 + 0.3) == "9000000000000" && vfy_fixed(-1, 25) == "20" && vfy_fixed(-1, 35) == "40", "fixed at a negative decimal")
x <- verify_compare(8500000100000000, "8e15"); check(identical(x$status, "REPRODUCED") && identical(x$leg, "printed-truncation") && identical(x$parsed, "8000000000000000") && identical(x$detail, "printed-truncation at -15 decimal(s) against 8e15"), "compare: 8500000100000000 against 8e15 is REPRODUCED printed-truncation")
# exponent prints 1e12 .. 1e22 at the half-unit boundary: 200 generated cases, every status, leg, parsed form and
# detail equal to the python step's
grid_bad <- 0L; grid_n <- 0L
for (k in 12:22) for (m in c(1, 5, 8, 9)) for (off in c(0, 0.5, 0.5 + 1e-9, 0.4999, 0.75)) {
  if (grid_n >= 200L) break
  grid_n <- grid_n + 1L
  xv <- (m + off) * 10^k; tok <- sprintf("%de%d", m, k)
  r <- verify_compare(xv, tok); y <- vfy_compare_python(xv, tok, NULL, "plain", NULL, NULL)
  if (!(identical(r$status, y$status) && identical(r$leg, y$leg) && identical(r$parsed, y$parsed) && identical(r$decimals, y$decimals) && identical(r$detail, y$detail))) grid_bad <- grid_bad + 1L
}
check(grid_n == 200L && grid_bad == 0L, sprintf("exponent prints at the half-unit boundary against the python step (%d of %d differ)", grid_bad, grid_n))
# ---- the reader of decimal text: vfy_nearest against Python's float on 3,000 decimal strings (one python step,
# `repr`: num= is the shortest form of float(x), equal to vfy_repr(vfy_nearest(x)) iff the doubles are equal) --
# 2,000 random digit strings of 1 to 25 digits with a point at a random place, a sign on some, and an exponent in
# -60..60; 1,000 exact midpoints between two adjacent doubles (a random significand M at 2^e2; the midpoint
# (2M + 1) 2^(e2 - 1) written as the exact sum of the doubles M 2^e2 and 2^(e2 - 1) on digit vectors), which read as
# the neighbour with the even significand -- and the hinted bracket equal to the plain bisection on every third string
set.seed(23)
n_r <- 2000L
nd_r <- sample(1:25, n_r, replace = TRUE); ex_r <- sample(-60:60, n_r, replace = TRUE)
strs <- vapply(seq_len(n_r), function(i) {
  d <- paste(sample(0:9, nd_r[i], replace = TRUE), collapse = "")
  pt <- sample(0:nd_r[i], 1)
  if (pt > 0 && pt < nd_r[i]) d <- paste0(substr(d, 1, pt), ".", substr(d, pt + 1, nd_r[i]))
  paste0(if (runif(1) < 0.3) "-" else "", d, "e", ex_r[i])
}, "")
n_m <- 1000L
M_m <- floor(runif(n_m) * 2^52) + 2^52; e2_m <- sample(-1073:970, n_m, replace = TRUE)
mids <- character(n_m); evens <- numeric(n_m)
for (i in seq_len(n_m)) {
  x <- M_m[i] * 2^e2_m[i]; h <- 2^(e2_m[i] - 1); p <- max(0L, 1L - e2_m[i])
  d <- paste(vfy_scaled_add(vfy_exact_digits(x, p), p, vfy_exact_digits(h, p), p), collapse = "")
  mids[i] <- if (p > 0) paste0(substr(d, 1L, nchar(d) - p), ".", substr(d, nchar(d) - p + 1L, nchar(d))) else d
  evens[i] <- if (M_m[i] %% 2 == 0) x else (M_m[i] + 1) * 2^e2_m[i]
}
pr <- vfy_python(c("repr", strs, mids))
want_r <- sub("^REPR .* num=", "", grep("^REPR ", pr$lines, value = TRUE))
got_r <- vapply(c(strs, mids), function(t) vfy_repr(vfy_nearest(t)), "", USE.NAMES = FALSE)
n_read_differ <- sum(got_r != want_r)
check(pr$status == 0L && length(want_r) == n_r + n_m && n_read_differ == 0L, sprintf("the reader: 3,000 decimal strings (2,000 random digit strings and 1,000 exact midpoints) against Python's float (%d differ)", n_read_differ))
n_mid_wrong <- sum(vapply(mids, vfy_nearest, 0, USE.NAMES = FALSE) != evens)
check(n_mid_wrong == 0L, sprintf("the reader: the 1,000 exact midpoints read as the even neighbour (%d do not)", n_mid_wrong))
# an exponent beyond the integer range reads as Python's float() reads it, Inf or 0 by the sign of the exponent
# (the range rule on the power of ten of the first digit, before any digit vector is built), never an NA exponent
check(identical(vfy_nearest("1e2147483648"), Inf) && identical(vfy_nearest("-1e2147483648"), -Inf) && identical(vfy_nearest("1e-2147483649"), 0) && identical(vfy_nearest("1e99999999999"), Inf) && identical(vfy_nearest("-1e-99999999999"), 0) && identical(vfy_nearest("0.5e999999999999999999"), Inf) && identical(vfy_nearest("1e309"), Inf) && identical(vfy_nearest("0.1e309"), bits(5010420900022432, 971)) && identical(vfy_nearest("1e-324"), 0) && identical(vfy_nearest("2.5e-324"), 2^-1074) && identical(vfy_num_text("1e2147483648"), Inf), "the reader: an exponent beyond the integer range reads as Inf or 0 by its sign, as Python's float() does")
third <- c(strs, mids)[seq(1L, n_r + n_m, by = 3L)]
n_hint_differ <- sum(vapply(third, function(t) !identical(vfy_nearest(t), vfy_nearest(t, hint = FALSE)), NA, USE.NAMES = FALSE))
check(n_hint_differ == 0L, sprintf("the reader: the hinted bracket equals the plain bisection on %d strings (%d differ)", length(third), n_hint_differ))
check(identical(vfy_nearest("437e28"), bits(7762679388179095, 49)) && identical(vfy_nearest("1e400"), Inf) && identical(vfy_nearest("-1e400"), -Inf) && identical(vfy_nearest("2.4703282292062327e-324"), 0) && identical(vfy_nearest("2.4703282292062328e-324"), 2^-1074) && identical(vfy_nearest("1.797693134862315807e308"), 2^1023 * (2 - 2^-52)) && identical(vfy_nearest("1.797693134862315808e308"), Inf) && identical(vfy_nearest("9007199254740993"), 2^53) && identical(vfy_nearest("-0.000"), 0) && identical(vfy_nearest(".5e1"), 5) && is.nan(vfy_nearest("NaN")), "the reader at the edges: the overflow midpoint, half the smallest subnormal, a tie at 2^53, a signed zero")
check(identical(vfy_num_text("pending"), NA_real_) && identical(vfy_num_text(""), NA_real_) && identical(vfy_num_text("{\"min\": 0.41, \"max\": 0.42}"), NA_real_) && identical(vfy_num_text(" 0.414 "), bits(7457960982925541, -54)) && identical(vfy_num_text("-Inf"), -Inf) && identical(vfy_num_text("1e2"), 100), "a text as a number: a word, an empty text and a range's JSON object are NA")
check(identical(vfy_num_text("\u00a0\u300012\u2002"), 12) && identical(vfy_num_text("\u200912.5\v"), bits(25, -1)) && identical(vfy_nearest("\u00a0\u30001e2\u2002"), 100) && identical(vfy_dec_norm("\u2002-1.5e1\u00a0"), list(neg = TRUE, digits = "15", e = 0)) && identical(vfy_num_text("\u200b12"), NA_real_), "the number readers strip the whitespace table at both ends (vfy_trim), not a zero-width space")
# the python oracle on many cases in one step: a script run by the interpreter of the python step with the root on
# its path, reading tab-separated cases from a file -- `fixed <dec> <x>` prints the validator's fixed(dec, x), `compare
# <port> <token>` the five fields of verify_compare
oracle_py <- tempfile("verify_oracle_", fileext = ".py")
writeLines(c(
  "import sys",
  "sys.path.insert(0, sys.argv[1])",
  "from tools.verify import verify_lib as V",
  "for ln in open(sys.argv[3], encoding='utf-8'):",
  "    f = ln.rstrip('\\n').split('\\t')",
  "    if sys.argv[2] == 'fixed':",
  "        print(V.lv.fixed(int(f[0]), float(f[1])))",
  "    else:",
  "        st, leg, parsed, detail = V.verify_compare(float(f[0]), f[1])",
  "        d = V._decimals_of(V._readings(f[1], 'plain'), None)",
  "        print('\\t'.join([st, leg or '-', parsed, '-' if d is None else str(d), V._one_line(detail)]))"), oracle_py)
oracle <- function(mode, lines) {
  cf <- tempfile("verify_cases_", fileext = ".tsv"); on.exit(unlink(cf), add = TRUE)
  con <- file(cf, open = "wb"); writeLines(vfy_utf8(lines), con, useBytes = TRUE); close(con)
  vfy_utf8(suppressWarnings(system2(Sys.getenv("VERIFY_PYTHON", unset = "python3"), c(oracle_py, shQuote(vfy_root()), mode, cf), stdout = TRUE, stderr = FALSE)))
}
# the fixed form at a negative decimal against the validator's on 20,000 random values in 1e12 .. 1e23 at the
# decimals -1 .. -12 (the place of the last digit of an exponent print): 0 differ
set.seed(25)
n_f <- 20000L
x_f <- 10^runif(n_f, 12, 23); d_f <- sample(-12:-1, n_f, replace = TRUE)
got_f <- mapply(vfy_fixed, d_f, x_f)
want_f <- oracle("fixed", sprintf("%d\t%.17g", d_f, x_f))
n_fixed_differ <- if (length(want_f) == n_f) sum(got_f != want_f) else n_f
check(n_fixed_differ == 0L, sprintf("fixed at a negative decimal: 20,000 values in 1e12 .. 1e23 against the validator's fixed (%d differ)", n_fixed_differ))
# verify_compare against the python oracle on 3,000 generated (port value, token) cases: a token of 1 to 17 digits
# with a point at a random place and an exponent in -60..60; the port value the double nearest the token's digits
# continued by a tail at the next places (the exact tie `5`, just below it `4999`, just above it `5000000000000001`,
# nothing, `2` or `7`, the digits one less with `5`, `5001` or `4999` after them), on three in ten the next double
# up or down; the status, leg, parsed form, decimals and detail equal on every case
set.seed(26)
n_c <- 3000L
nd_c <- sample(1:17, n_c, replace = TRUE); ex_c <- sample(-60:60, n_c, replace = TRUE)
tails <- c("5", "4999", "5000000000000001", "", "2", "7", "-5", "-5001", "-4999")
tok_c <- character(n_c); port_c <- numeric(n_c)
for (i in seq_len(n_c)) {
  d <- paste0(sample(1:9, 1), paste(sample(0:9, nd_c[i] - 1L, replace = TRUE), collapse = ""))
  pt <- sample(0:(nd_c[i] - 1L), 1)
  tok_c[i] <- paste0(if (pt > 0) paste0(substr(d, 1L, nd_c[i] - pt), ".", substr(d, nd_c[i] - pt + 1L, nd_c[i])) else d, "e", ex_c[i])
  tl <- sample(tails, 1)
  if (startsWith(tl, "-")) { d <- vfy_big_sub(d, "1"); tl <- substring(tl, 2) }
  x <- vfy_nearest(paste0(d, tl, "e", ex_c[i] - pt - nchar(tl)))
  if (runif(1) < 0.3) x <- x * (1 + sample(c(-1, 1), 1) * 2^-52)
  port_c[i] <- x
}
want_c <- oracle("compare", sprintf("%s\t%s", vapply(port_c, vfy_repr, ""), tok_c))
n_case_differ <- 0L; n_case_flip <- 0L; shown <- 0L
for (i in seq_len(n_c)) {
  r <- verify_compare(port_c[i], tok_c[i])
  got <- paste(r$status, r$leg, r$parsed, r$decimals, vfy_one_line(r$detail), sep = "\t")
  if (i > length(want_c) || got != want_c[i]) {
    n_case_differ <- n_case_differ + 1L
    if (i <= length(want_c) && strsplit(want_c[i], "\t")[[1]][1] != r$status) n_case_flip <- n_case_flip + 1L
    if (shown < 5L) { shown <- shown + 1L; cat(sprintf("CASE DIFFERS port=%s token=%s\n  R:  %s\n  py: %s\n", vfy_repr(port_c[i]), tok_c[i], got, if (i <= length(want_c)) want_c[i] else "(no line)")) }
  }
}
check(length(want_c) == n_c && n_case_differ == 0L, sprintf("verify_compare against the python oracle on 3,000 generated cases at exponents -60..60 (%d differ, %d status flips)", n_case_differ, n_case_flip))
unlink(oracle_py)
check(vfy_repr(NaN) == "NaN" && vfy_repr(Inf) == "Inf" && vfy_repr(-Inf) == "-Inf" && vfy_repr(list(min = 0.41, max = 0.42)) == "0.41..0.42" && vfy_repr(1e16) == "1e+16" && vfy_repr(123456789012345) == "123456789012345", "repr: NaN, the infinities, a range, the exponent form")
check(vfy_frepr(1) == "1.0" && vfy_frepr(0.1) == "0.1" && vfy_frepr(100) == "100.0", "the validator's float form of the prose-approx unit")
check(vfy_fixed(3, 0.1175) == "0.117" || vfy_fixed(3, 0.1175) == "0.118", "fixed prints")
check(vfy_fixed(2, -0.001) == "0.00", "fixed folds the signed zero")
check(vfy_dec_gap_le_half("0.1175", "0.118", 3) && vfy_dec_gap_le_half("0.11751", "0.118", 3) && !vfy_dec_gap_le_half("0.11749", "0.118", 3), "exact half-unit tie")
check(vfy_dec_gap_le_half("-0.1175", "-0.118", 3) && !vfy_dec_gap_le_half("0.1175", "-0.118", 3), "tie with signs")
check(vfy_dec_gap_le_half("2.26e-05", "2.26e-05", 7) && vfy_dec_gap_le_half("12345.678901234567", "12345.6789012345675", 12) && !vfy_dec_gap_le_half("12345.678901234567", "12345.6789012345675", 13), "tie on long digits")
# the digit strings of unequal length are padded with zeros, never with spaces (0.95 against 1.0: 95 and 100)
check(vfy_big_add("5", "100") == "105" && vfy_big_sub("100", "95") == "5" && vfy_big_sub("1000", "5") == "995" && identical(vfy_big_pad("5", 3), c(0L, 0L, 5L)), "digit strings padded with zeros")
check(vfy_dec_gap_le_half("0.95", "1", 1) && !vfy_dec_gap_le_half("0.949", "1", 1) && vfy_dec_gap_le_half("0.005", "0", 2) && !vfy_dec_gap_le_half("49", "100", -2), "the tie on operands of unequal length")
check(vfy_trunc_str(-1.4500650, 2) == "-1.45" && vfy_trunc_str(-0.0037, 2) == "0.00" && vfy_trunc_str(0.1189, 3) == "0.118", "truncation toward zero")
check(vfy_trunc_str(123456, -5) == "100000" && vfy_trunc_str(2.26e-05, 7) == "0.0000226", "truncation at a power of ten and on an exponent")

# the values the readers return are compared with doubles built as bits(M, e), a whole significand times an exact
# power of two, never with a decimal literal of the engine (the pin is the reader's digits, not the engine's reader)
# ---- reading tokens
p <- vfy_parse_token("(0.123)", "plain"); check(!is.null(p) && p$val == bits(553942754166571, -52) && p$dec == 3L, "bracket wrapper")
p <- vfy_parse_token("2.26E-05", "plain"); check(!is.null(p) && p$dec == 7L, "exponent decimals")
p <- vfy_parse_token("1e5", "plain"); check(!is.null(p) && p$dec == -5L && p$val == bits(3125, 5), "exponent without a point")
p <- vfy_parse_token("45%", "plain"); check(!is.null(p) && p$val == 45 && p$dec == 0L, "percent sign")
p <- vfy_parse_token("12,345.6", "plain"); check(!is.null(p) && p$val == bits(6787065375935693, -39) && p$dec == 1L, "grouping commas")
p <- vfy_parse_token("0.41***", "plain"); check(!is.null(p) && p$val == bits(7385903388887613, -54), "significance marks")
p <- vfy_parse_token("0.41\u2020", "plain"); check(!is.null(p) && p$val == bits(7385903388887613, -54), "a dagger mark")
p <- vfy_parse_token("0.41\u2217", "plain"); check(!is.null(p) && p$val == bits(7385903388887613, -54), "an asterisk operator mark")
endash <- "\u2013"
check(is.null(vfy_parse_token(paste0(endash, "0.25"), "plain")), "an en dash is not read plainly")
p <- vfy_parse_token(paste0(endash, "0.25"), "sign-glyph"); check(!is.null(p) && p$val == bits(-1, -2), "sign-glyph")
p <- vfy_parse_token(paste0(endash, "0.25"), "en-dash"); check(!is.null(p) && p$val == bits(-1, -2), "en-dash class")
# the minus glyphs: U+2212 is the minus under plain (the validator's plain reader); the dash forms (U+2013, U+2012,
# U+2014, U+02D7, U+FE63, U+FF0D) are the minus under sign-glyph and leading-zero, byte for byte whatever the locale
minus <- "\u2212"; figdash <- "\u2012"
p <- vfy_parse_token(paste0(minus, "0.189"), "plain"); check(!is.null(p) && p$val == bits(-3404721318292095, -54) && p$dec == 3L, "the minus sign U+2212 is read plainly")
r <- verify_compare(-0.189, paste0(minus, "0.189")); check(identical(r$status, "REPRODUCED") && identical(r$leg, "half-unit") && identical(r$parsed, "-0.189"), "compare: the minus sign U+2212")
r <- verify_compare(-0.189, paste0(minus, ".189")); check(identical(r$status, "REPRODUCED") && identical(r$leg, "half-unit") && identical(r$parsed, "-0.189"), "compare: the minus sign U+2212 before a dropped leading zero")
r <- verify_compare(-0.189, paste0(endash, "0.189"), cls = "sign-glyph"); check(identical(r$status, "REPRODUCED") && identical(r$leg, "half-unit") && identical(r$parsed, "-0.189"), "compare: an en dash U+2013 under sign-glyph")
r <- verify_compare(-0.189, paste0(figdash, "0.189"), cls = "sign-glyph"); check(identical(r$status, "REPRODUCED") && identical(r$leg, "half-unit") && identical(r$parsed, "-0.189"), "compare: a figure dash U+2012 under sign-glyph")
r <- verify_compare(-0.189, paste0(figdash, ".189"), cls = "leading-zero"); check(identical(r$status, "REPRODUCED") && identical(r$leg, "half-unit") && identical(r$parsed, "-0.189"), "compare: a figure dash U+2012 under leading-zero, the leading zero restored")
r <- verify_compare(-0.189, paste0(figdash, "0.189")); check(identical(r$status, "DIFFERS") && identical(r$leg, "-") && identical(r$parsed, "-"), "compare: a figure dash is not read plainly")
dashes_ok <- TRUE
for (g in c("\u2013", "\u2014", "\u2012", "\u2212", "\u02d7", "\ufe63", "\uff0d")) {
  r <- verify_compare(-0.189, paste0(g, "0.189"), cls = "leading-zero"); dashes_ok <- dashes_ok && identical(r$status, "REPRODUCED") && identical(r$parsed, "-0.189")
}
check(dashes_ok, "every dash glyph of the validator's list is the minus under leading-zero")
p <- vfy_parse_token("about 0.5", "plain"); check(!is.null(p) && p$cls == "prose-approx" && p$val == bits(1, -1), "a hedge")
check(is.null(vfy_parse_token("n.s.", "plain")) && is.null(vfy_parse_token("less than 20 percent", "plain")), "no reading")
# token-reading: the value of record is the recorded printed_parsed, never the print, so this reader reads none and the
# python step decides: a bare call records no printed_parsed (DIFFERS), the decimals given record the first reading
check(is.null(vfy_parse_token("0.635", "token-reading")), "token-reading is not read locally")
x <- verify_printed(bits(2859785763380265, -52), "0.635", NULL, "token-reading"); check(!x$ok && is.null(x$leg) && startsWith(x$detail, "token-reading: printed_parsed '' is not a number"), "printed: token-reading on a bare call is not met")
x <- verify_printed(bits(2859785763380265, -52), "0.635", 3, "token-reading"); check(x$ok && identical(x$leg, "half-unit") && identical(x$detail, "half-unit at 3 decimal(s) against 0.635"), "printed: token-reading at the given decimals")
check(is.null(vfy_parse_token("45%", "percent-as-fraction")), "a class this reader leaves to the python step")

# ---- the legs
check(identical(VFY_NUMERIC_LEGS, VFY_COMPARE_LEGS[!(VFY_COMPARE_LEGS %in% c("port-mc-3se", "bound"))]), "verify_printed walks the legs in verify_compare's order")
x <- verify_printed(0.4137, "0.414"); check(isTRUE(x$ok) && x$leg == "half-unit", "printed: half-unit")
x <- verify_printed(0.1175, "0.118"); check(isTRUE(x$ok) && x$leg == "half-unit", "printed: the tie")
x <- verify_printed(0.1189, "0.118"); check(isTRUE(x$ok) && x$leg == "printed-truncation", "printed: truncation, the relative leg not met")
x <- verify_printed(1234.9, "1234"); y <- verify_compare(1234.9, "1234"); check(isTRUE(x$ok) && x$leg == "relative-0.1pct" && y$leg == "relative-0.1pct", "printed: relative before truncation where both are met, as verify_compare")
x <- verify_printed(1233.4, "1234"); check(isTRUE(x$ok) && x$leg == "relative-0.1pct", "printed: relative")
x <- verify_printed(0.42, "about 0.5"); check(isTRUE(x$ok) && x$leg == "prose-approx", "printed: prose-approx")
x <- verify_printed(0.42, "0.5"); check(!x$ok && is.null(x$leg) && !grepl("prose-approx", x$detail), "printed: no hedge")
x <- verify_printed(-0.414, "0.414"); check(!x$ok && grepl("sign flip", x$detail), "printed: sign flip")
x <- verify_printed(0.4151, "0.414", 2); check(isTRUE(x$ok) && x$leg == "half-unit", "printed: given decimals")
x <- verify_printed("0.41", "0.414"); check(!x$ok && grepl("not a number", x$detail), "printed: port not a number")
x <- verify_printed(0.05, "5%", NULL, "percent-as-fraction"); check(isTRUE(x$ok) && x$leg == "half-unit" && x$detail == "half-unit at 2 decimal(s) against 5%", "printed: percent-as-fraction through the python step")
x <- verify_printed(0.06, "5%", NULL, "percent-as-fraction"); check(!x$ok && is.null(x$leg) && grepl("half-unit at 2 decimal", x$detail), "printed: percent-as-fraction not met through the python step")
x <- verify_printed(list(min = 0.41, max = 0.42), "0.414"); check(isTRUE(x$ok) && x$leg == "half-unit", "printed: a range through the python step")
x <- verify_printed(0.95, "1.0"); y <- verify_printed(0.949, "1.0"); check(isTRUE(x$ok) && x$leg == "half-unit" && !y$ok, "printed: the tie at one decimal")
x <- verify_printed(49, "1e2"); y <- verify_printed(0.005, "0.00"); check(!x$ok && isTRUE(y$ok) && y$leg == "half-unit", "printed: an exponent print and a printed zero")
for (v in list(Inf, -Inf, NaN)) { x <- verify_printed(v, "0.414"); y <- verify_compare(v, "0.414"); check(!x$ok && is.null(x$leg) && y$status == "DIFFERS" && y$leg == "-" && y$parsed == "0.414", paste("printed and compare on", vfy_repr(v))) }
x <- verify_compare(Inf, "0.414"); check(x$detail == "half-unit at 3 decimal(s) against 0.414; relative-0.1pct: |Inf - 0.414| / |0.414|; printed-truncation at 3 decimal(s) against 0.414", "compare on Inf: the detail of the oracle")
x <- verify_compare(NaN, "0.414"); check(startsWith(x$detail, "half-unit: the port value NaN is not a number and meets no numeric leg; relative-0.1pct: the port value NaN"), "compare on NaN: the detail of the oracle")
x <- verify_compare(list(min = 0.41, max = 0.42), "0.414"); check(x$status == "REPRODUCED" && x$leg == "half-unit" && x$parsed == "0.414" && x$decimals == "3", "compare on a range through the python step")
x <- verify_compare(c(min = 0.41, max = 0.42), "0.414"); check(x$status == "REPRODUCED" && x$leg == "half-unit", "compare on a range given as a named vector")
x <- verify_compare(list(min = 0.42, max = 0.41), "0.414"); check(x$status == "DIFFERS" && x$detail == "the port value is not a number", "a range whose ends are out of order is not a port value")
x <- verify_bound(12.5, "less than 20 percent"); check(isTRUE(x$ok) && x$parsed == "<20" && x$detail == "bound: 12.5 <20", "bound met")
x <- verify_bound(25, "less than 20 percent"); check(identical(x$ok, FALSE) && x$parsed == "<20", "bound not met")
x <- verify_bound(0.5, "0.5"); check(is.na(x$ok) && x$parsed == "-", "no bound read")
x <- verify_mc(0.41, "0.414", 0.002, "mc-se"); check(isTRUE(x$ok) && x$leg == "port-mc-3se", "mc met")
x <- verify_mc(0.41, "0.414", 0.002, "printed-se"); check(!x$ok && grepl("not the port's own", x$detail), "mc refused by method")
x <- verify_mc(0.41, "0.414", 0, "mc-se"); check(!x$ok && grepl("zero", x$detail), "mc refused at zero")
x <- verify_mc(0.41, "0.414", "pending", "mc-se"); check(!x$ok && grepl("pending", x$detail), "mc refused pending")
x <- verify_mc(0.404, "41%", 0.002, "mc-se", 12); check(!x$ok && x$leg == "port-mc-3se" && x$detail == "port-mc-3se: |0.404 - 41%| <= 3 x 0.002 (reproduced_se_n 12)", "mc on a plain percent print reads 41")
x <- verify_mc(0.41, "0.414\u00b7", 0.002, "mc-se", 12); check(!x$ok && x$leg == "port-mc-3se" && grepl("no numeric reading", x$detail), "mc: a token this reader does not read goes to the python step")
mc_detail <- function(count) sprintf("port-mc-3se: |0.41 - 0.414| <= 3 x 0.002 (reproduced_se_n %s)", count)
x <- verify_mc(0.41, "0.414", 0.002, "mc-se", 3); check(isTRUE(x$ok) && identical(x$detail, mc_detail("3")), "mc: a sweep of 3, the count named")
x <- verify_mc(0.41, "0.414", 0.002, "mc-se", 1); check(isTRUE(x$ok) && identical(x$detail, mc_detail("1")), "mc: a sweep of 1")
x <- verify_mc(0.41, "0.414", 0.002, "mc-se", "400"); check(isTRUE(x$ok) && identical(x$detail, mc_detail("400")), "mc: a count given as text")
x <- verify_mc(0.41, "0.414", 0.002, "mc-se", 400.0); y <- verify_mc(0.41, "0.414", 0.002, "mc-se", "400.0"); check(identical(x$detail, mc_detail("400")) && identical(y$detail, mc_detail("400")), "mc: 400.0 as a number and as text name 400")
x <- verify_mc(0.41, "0.414", 0.002, "mc-se", -5); y <- verify_mc(0.41, "0.414", 0.002, "mc-se", "-5"); check(identical(x$detail, mc_detail("count not stated")) && identical(y$detail, mc_detail("count not stated")), "mc: a negative count is no count")
x <- verify_mc(0.41, "0.414", 0.002, "mc-se", "\u0663 seeds"); y <- verify_mc(0.41, "0.414", 0.002, "mc-se", "\u0663"); check(identical(x$detail, mc_detail("count not stated")) && identical(y$detail, mc_detail("count not stated")), "mc: digits that are not ASCII are no count")
x <- verify_mc(0.41, "0.414", 0.002, "mc-se", "3 seeds"); check(isTRUE(x$ok) && identical(x$detail, mc_detail("3")), "mc: a count in words names its leading number")
x <- verify_mc(0.41, "0.414", 0.002, "bootstrap-se", "the bootstrap draws"); check(isTRUE(x$ok) && identical(x$detail, mc_detail("count not stated")), "mc: a description without a count, the count not stated")
x <- verify_mc(0.41, "0.414", 0.002, "mc-se", NULL); check(isTRUE(x$ok) && identical(x$detail, mc_detail("count not stated")), "mc: no count, the count not stated")
x <- verify_mc(0.41, "0.414", 0.002, "mc-se", 2.5); check(isTRUE(x$ok) && identical(x$detail, mc_detail("count not stated")), "mc: a count that is not whole is not stated")
x <- verify_mc(0.41, "0.414", 0.001, "mc-se", 3); check(!x$ok && identical(x$detail, "port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n 3)"), "mc: beyond three errors names the count too")
check(identical(vfy_se_sweep_count("3 seeds"), "3") && is.null(vfy_se_sweep_count("the bootstrap draws")) && is.null(vfy_se_sweep_count(NULL)) && is.null(vfy_se_sweep_count("")) && identical(vfy_se_sweep_count(12), "12") && is.null(vfy_se_sweep_count(2.5)), "sweep count")
check(identical(vfy_se_sweep_count(400.0), "400") && identical(vfy_se_sweep_count("400.0"), "400") && is.null(vfy_se_sweep_count(-5)) && is.null(vfy_se_sweep_count("-5")) && is.null(vfy_se_sweep_count(0)) && is.null(vfy_se_sweep_count("\u0663")) && is.null(vfy_se_sweep_count("\u0663 seeds")) && is.null(vfy_se_sweep_count("2.5")) && is.null(vfy_se_sweep_count(NaN)), "sweep count: whole and positive, ASCII digits")
check(vfy_se_sweep_name("3 seeds") == "3" && vfy_se_sweep_name("") == "count not stated" && vfy_se_sweep_name(NULL) == "count not stated" && vfy_se_sweep_name(400) == "400", "sweep count named")
# a count above 2^53: a string of digits is carried as its digits, a float as the whole number the double holds
check(vfy_se_sweep_name("9007199254740993") == "9007199254740993" && vfy_se_sweep_name(9007199254740993) == "9007199254740992" && vfy_se_sweep_name("0400") == "400" && vfy_se_sweep_name("0") == "count not stated" && vfy_se_sweep_name(1e16) == "10000000000000000" && vfy_se_sweep_name("1e16") == "10000000000000000", "sweep count: the digits of the field, the whole number a double holds")
x <- verify_mc(0.41, "0.414", 0.002, "mc-se", "9007199254740993"); y <- verify_mc(0.41, "0.414", 0.002, "mc-se", 9007199254740993); check(identical(x$detail, mc_detail("9007199254740993")) && identical(y$detail, mc_detail("9007199254740992")), "mc: a count above 2^53 as digits and as a float")
check(identical(vfy_se_paper_count("mc-se:paper-n-100"), "100") && identical(vfy_se_paper_count("mc-sd:batch-means.paper-n-100"), "100") && identical(vfy_se_paper_count("mc-se:x_paper-n-7"), "7"), "paper count")
check(is.null(vfy_se_paper_count("mc-se:paper-n-many")) && is.null(vfy_se_paper_count("mc-se")) && is.null(vfy_se_paper_count("mc-se:batch-means")) && is.null(vfy_se_paper_count(NULL)) && is.null(vfy_se_paper_count("")), "no paper count")
check(is.null(vfy_se_paper_count("mc-se:paper-n-1.5")) && is.null(vfy_se_paper_count("mc-se:paper-n-1_000")) && is.null(vfy_se_paper_count("mc-se:paper-n-2.5e3")) && is.null(vfy_se_paper_count("mc-se:paper-n-100.batch-means")) && is.null(vfy_se_paper_count("mc-se:paper-n-\u0663")), "paper count: a whole number of ASCII digits with nothing after it, else none")
# the one rule: exactly one paper-n word, the last, ASCII digits, nothing after -- two words, a line break after the
# digits and digits that are not ASCII name none; the digits above 2^53 are carried as text
check(is.null(vfy_se_paper_count("mc-se:paper-n-5.paper-n-7")) && is.null(vfy_se_paper_count("mc-se:paper-n-100\n")) && is.null(vfy_se_paper_count("mc-se:paper-n-100_paper-n-100")) && identical(vfy_se_paper_count("mc-se:paper-n-9007199254740993"), "9007199254740993") && identical(vfy_se_paper_count("mc-se:paper-n-007"), "7") && identical(vfy_se_paper_count("mc-se:paper-n-000100"), "100") && identical(vfy_se_paper_count("mc-se:paper-n-000"), "0"), "paper count: one word, the last, ASCII digits")
for (w in c("paper-n-5.paper-n-7", "paper-n-100\n", "paper-n-\u0663")) { x <- verify_mc(0.41, "0.414", 0.001, paste0("mc-se:", w), 400); check(!x$ok && identical(x$detail, alone_detail("400")), paste("mc: no count named for", w)) }
x <- verify_mc(0.41, "0.414", 0.001, "mc-se", 400); check(!x$ok && identical(x$detail, alone_detail("400")), "mc: the port's error alone misses")
x <- verify_mc(0.41, "0.414", 0.001, "mc-se:paper-n-100", 400); check(!x$ok && x$leg == "port-mc-3se" && identical(x$detail, paper_detail("400", "100")), "mc: paper-n 100 named, the port's error alone misses")
x <- verify_mc(0.41, "0.414", 0.001, "mc-sd:batch-means.paper-n-100", "400 runs"); check(!x$ok && identical(x$detail, paper_detail("400", "100")), "mc: paper-n as a later word of the detail, the port's count in words")
x <- verify_mc(0.41, "0.414", 0.001, "mc-se:paper-n-100", NULL); check(!x$ok && identical(x$detail, paper_detail("count not stated", "100")), "mc: paper-n stated, the port's count not")
x <- verify_mc(0.41, "0.414", 0.001, "mc-se:paper-n-100", "the runs"); check(!x$ok && identical(x$detail, paper_detail("count not stated", "100")), "mc: paper-n stated, the port's count a description")
x <- verify_mc(0.41, "0.414", 0.001, "mc-se:paper-n-many", 400); check(!x$ok && identical(x$detail, alone_detail("400")), "mc: paper-n not a whole number is not named")
x <- verify_mc(0.41, "0.414", 0.001, "mc-se:paper-n-1.5", 400); y <- verify_mc(0.41, "0.414", 0.001, "mc-se:paper-n-1_000", 400); z <- verify_mc(0.41, "0.414", 0.001, "mc-se:paper-n-2.5e3", 400)
check(identical(x$detail, alone_detail("400")) && identical(y$detail, alone_detail("400")) && identical(z$detail, alone_detail("400")), "mc: paper-n-1.5, paper-n-1_000 and paper-n-2.5e3 name no count")
x <- verify_mc(0.41, "0.414", 0.001, "mc-se:paper-n-0", 400); check(!x$ok && identical(x$detail, paper_detail("400", "0")), "mc: paper-n zero is named")
x <- verify_mc(0.41, "0.414", 0.001, "mc-se:paper-n-1600", 400); check(!x$ok && identical(x$detail, paper_detail("400", "1600")), "mc: paper-n 1600 named, the port's error alone")
x <- verify_mc(0.41, "0.414", 0.003, "mc-se:paper-n-100", 400); check(isTRUE(x$ok) && identical(x$detail, "port-mc-3se: |0.41 - 0.414| <= 3 x 0.003 (reproduced_se_n 400, paper-n 100)"), "mc: met on the port's own error, paper-n named")
x <- verify_mc(0.41, "0.414", 0.001, "printed-se:paper-n-100", 400); check(!x$ok && startsWith(x$detail, "port-mc-3se refused: "), "mc: paper-n under a token that is not the port's own")
x <- verify_compare(0.41, "0.414", NULL, "plain", 0.001, "mc-se:paper-n-100", 400); check(x$status == "DIFFERS" && x$leg == "-" && identical(x$detail, paste0("half-unit at 3 decimal(s) against 0.414; ", paper_detail("400", "100"), "; relative-0.1pct: |0.41 - 0.414| / |0.414|; printed-truncation at 3 decimal(s) against 0.414")), "compare: the port's own error alone, paper-n named")
x <- verify_compare(0.41, "0.414", NULL, "plain", 0.001, "mc-se:paper-n-100", ""); check(x$status == "DIFFERS" && x$leg == "-", "compare: the port's count empty")
x <- verify_compare(0.404, "41%", NULL, "percent-as-fraction", 0.001, "mc-se:paper-n-100", 400); check(x$status == "DIFFERS" && x$leg == "-" && grepl("3 x 0.001 (reproduced_se_n 400, paper-n 100)", x$detail, fixed = TRUE), "the port's own error alone through the python step")
check(verify_cell("x9", 0.41, "0.414", NULL, "plain", 0.001, "mc-se:paper-n-100", NULL, 400) == "DIFFERS" && verify_cell("x9", 0.41, "0.414", NULL, "plain", 0.003, "mc-se:paper-n-100", NULL, 400) == "REPRODUCED", "verify_cell with paper-n named")
x <- verify_compare(0.404, "41%", NULL, "percent-as-fraction", 0.002, "mc-se", 12); check(x$status == "REPRODUCED" && x$leg == "port-mc-3se" && grepl("(reproduced_se_n 12)", x$detail, fixed = TRUE), "se_n through the python step")
x <- verify_compare(0.404, "41%", NULL, "percent-as-fraction", 0.002, "mc-se", "3 seeds"); check(x$status == "REPRODUCED" && grepl("(reproduced_se_n 3)", x$detail, fixed = TRUE), "se_n in words through the python step")
check(verify_cell("x8", 0.41, "0.414", NULL, "plain", 0.002, "mc-se", NULL, 3) == "REPRODUCED" && verify_cell("x8", 0.41, "0.414", se = 0.001, se_method = "mc-se", se_n = 12) == "DIFFERS", "verify_cell with se_n")
check(vfy_se_port_own("mc-sd-over-seeds") && vfy_se_port_own("bootstrap:cluster") && vfy_se_port_own("seed") && vfy_se_port_own("mcse-x"), "port-own heads")
check(!vfy_se_port_own("bootstrap-cluster") && !vfy_se_port_own("mc-printed") && !vfy_se_port_own("mcse") && !vfy_se_port_own("bootstrapped") && !vfy_se_port_own("mc-") && !vfy_se_port_own("se"), "heads that are not the port's own")
x <- verify_compare(45, "45%", NULL, "percent-as-fraction"); check(x$status == "DIFFERS" || x$status == "REPRODUCED", "a class routed to python answers")
x <- verify_compare(0.45, "45%", NULL, "percent-as-fraction"); check(x$status == "REPRODUCED" && x$leg == "half-unit", "percent-as-fraction through python")

# ---- the lines
check(vfy_tok("0.414") == "0.414" && vfy_tok("") == "-" && vfy_tok(NULL) == "-" && vfy_tok("less than 20 percent") == "\"less than 20 percent\"", "tokens bare and quoted")
check(vfy_tok("0.414\t(a)\n\"b\" \\c") == "\"0.414\\t(a)\\n\\\"b\\\" \\\\c\"" && vfy_tok("a\rb") == "\"a\\rb\"" && vfy_tok("a\001b") == "\"a\\u0001b\"", "tokens with control characters in JSON form")
# the one rule of every language's serialiser: bare only when every character is printable ASCII other than `"` and
# `\` or a non-ASCII character that is neither whitespace nor a format character; else JSON form with \uXXXX for
# every such character and DEL
tok_ok <- TRUE
for (cp in c(0x85L, 0xA0L, 0x2002L, 0x2009L, 0x2028L, 0x2029L, 0x202FL, 0x200BL, 0xFEFFL, 0x3000L, 0xADL)) tok_ok <- tok_ok && identical(vfy_tok(paste0("a", intToUtf8(cp), "b")), sprintf("\"a\\u%04xb\"", cp))
check(tok_ok && vfy_tok("a\u007fb") == "\"a\\u007fb\"" && vfy_tok("a\\b") == "\"a\\\\b\"" && vfy_tok("a\"b") == "\"a\\\"b\"" && vfy_tok("a b") == "\"a b\"" && vfy_tok("\u20130.25") == "\u20130.25" && vfy_tok("0.414\u00b7") == "0.414\u00b7" && vfy_tok("\u22120.189") == "\u22120.189", "tokens: the whitespace and format characters and DEL quoted with the escape, other non-ASCII characters bare")
check(vfy_one_line("  a\u00a0\u2028b \t c  ") == "a b c" && vfy_one_line("a\u200bb") == "a\u200bb" && vfy_one_line("   ") == "" && vfy_one_line("x\u0085y") == "x y", "one line: a run of whitespace, ASCII or Unicode, is one space")
# vfy_pyrepr against Python's repr on the token set of tests/pyrepr_expect.tsv (written by tests/pyrepr_expect.py from
# the Python named on its version line, the first line opening "# tokens" after the legal header; the tokens built
# from their code points, the expected repr read from the file,
# none typed here): the quoting rule and every escape form -- \xhh, \uhhhh, \Uhhhhhhhh -- on a control, DEL, a C1
# control, a format character inside and outside the token rule's table (U+0600), a private-use code point (U+E000),
# an unassigned code point, the line and paragraph separators, the ideographic space, a tag character beyond the
# plane, and the printable characters that stay as they are (a space, a middle dot, the minus sign, an emoji)
pe <- readLines(file.path(here, "pyrepr_expect.tsv"), warn = FALSE, encoding = "UTF-8")
pe_first <- c(pe[startsWith(pe, "# tokens and Python's repr of each; ")], "")[1]
pe <- pe[nzchar(pe) & !startsWith(pe, "#")][-1]
pr_n <- 0L; pr_bad <- character(0)
for (ln in pe) {
  f <- strsplit(ln, "\t", fixed = TRUE)[[1]]
  cps <- if (nzchar(f[1])) strtoi(strsplit(f[1], " ", fixed = TRUE)[[1]], 16L) else integer(0)
  tok <- if (length(cps)) intToUtf8(cps) else ""
  got <- vfy_pyrepr(tok); pr_n <- pr_n + 1L
  if (!identical(charToRaw(got), charToRaw(enc2utf8(f[2])))) pr_bad <- c(pr_bad, sprintf("%s: %s", f[1], got))
}
check(pr_n >= 40L && length(pr_bad) == 0L && startsWith(pe_first, "# tokens and Python's repr of each; unicodedata "), sprintf("pyrepr: %d tokens of tests/pyrepr_expect.tsv against Python's repr (%d differ%s)", pr_n, length(pr_bad), if (length(pr_bad)) paste0(": ", paste(head(pr_bad, 5L), collapse = "; ")) else ""))
# the ranges the python step prints (`python3 -m tools.verify escaped`), as vfy_pyrepr reads them: sorted disjoint
# ranges from U+0000-U+001F to U+10FFFF, the space outside them, as many as the line's n= counts
esc_line <- vfy_py_line(vfy_python("escaped"), "ESCAPED", "selftest")
tab <- vfy_pyrepr_table()
check(startsWith(esc_line, "ESCAPED unicodedata=") && grepl(sprintf(" n=%d ranges=", nrow(tab)), esc_line, fixed = TRUE) && nrow(tab) > 0L && all(tab[, 1] <= tab[, 2]) && all(tab[-1, 1] > tab[-nrow(tab), 2]) && tab[1, 1] == 0L && tab[1, 2] == 0x1FL && tab[nrow(tab), 2] == 0x10FFFFL && !any(tab[, 1] <= 0x20L & 0x20L <= tab[, 2]), "pyrepr: the code points Python's repr escapes, as the python step prints them, read as sorted disjoint ranges from U+0000-U+001F to U+10FFFF, the space outside them")

# the detail every leg function returns is on one line, as it stands on the VERIFY-CELL line: a run of whitespace
# in it, ASCII or VFY_TOKEN_WHITESPACE, is one space, whether this reader or the python step read the token (the
# tab in "45\t %" is read here; the thin space U+2009 goes to the python step)
ol <- verify_compare(1000.2, "45\u2009%")
check(identical(c(ol$status, ol$leg, ol$parsed), c("DIFFERS", "-", "45")) && ol$detail == "half-unit at 0 decimal(s) against 45 %; relative-0.1pct: |1000.2 - 45 %| / |45 %|; printed-truncation at 0 decimal(s) against 45 %" &&
      verify_compare(45.2, "45\u00a0%")$detail == "half-unit at 0 decimal(s) against 45 %" && verify_printed(45.2, "45\u2009%")$detail == "half-unit at 0 decimal(s) against 45 %" &&
      !grepl("\u2009", verify_mc(45.2, "45\u2009%", 0.1, "mc-se")$detail, fixed = TRUE) && verify_bound(19, "less\u2009than\u00a020")$detail == "bound: the reader reads no bound in 'less\\u2009than\\xa020'",
      "the detail is one line: the python step's tokens")
ol <- verify_compare(1000.2, "45\t %")
check(identical(c(ol$status, ol$leg, ol$parsed), c("DIFFERS", "-", "45")) && ol$detail == "half-unit at 0 decimal(s) against 45 %; relative-0.1pct: |1000.2 - 45 %| / |45 %|; printed-truncation at 0 decimal(s) against 45 %" &&
      verify_printed(45.2, "45\t %")$detail == "half-unit at 0 decimal(s) against 45 %" && verify_mc(45.2, "45\t %", 0.1, "mc:400")$detail == "port-mc-3se: |45.2 - 45 %| <= 3 x 0.1 (reproduced_se_n count not stated)",
      "the detail is one line: a tab and a space in a token this reader reads")
ol_ok <- TRUE
for (fn in list(function(x, t) verify_compare(x, t)$detail, function(x, t) verify_printed(x, t)$detail, function(x, t) verify_mc(x, t, 0.1, "mc-se")$detail)) {
  for (d in c(fn(1.0, "1\u2009000"), fn(1.0, "1 \t 000"), fn(45.2, "45\u2009%"), fn(45.2, "45\t %"))) {
    cps <- utf8ToInt(d)
    ws <- (cps >= 9L & cps <= 13L) | (cps >= 28L & cps <= 32L) | cps %in% VFY_TOKEN_WHITESPACE
    ol_ok <- ol_ok && all(cps[ws] == 32L) && !grepl("  ", d, fixed = TRUE)
  }
}
check(ol_ok, "the detail is one line: no whitespace but a single space in any of the three functions' details")
log <- verify_outfile(file.path(tempdir(), "verify_r", "verify.log")); check(file.exists(log), "outfile")
s <- c(verify_cell("x1", 0.4137, "0.414", out = log), verify_cell("x2", 12.5, "less than 20 percent", out = log),
       verify_cell("x4", 0.1194, "0.118", out = log), verify_cell("x5", 1, "n.s.", out = log),
       verify_cell("x6", -0.25, paste0(endash, "0.25"), NULL, "sign-glyph", out = log),
       verify_na("x7", "NONRUNNABLE:SOFTWARE-UNAVAILABLE:toolname", "the routine's software", out = log),
       verify_cell("x8", 45, "45%", out = log), verify_cell("x9", 1000, "1,000", out = log), verify_cell("x10", 0, "0", out = log),
       verify_cell("x11", NaN, "0.414", out = log), verify_cell("x12", Inf, "0.414", out = log), verify_cell("x13", -Inf, "0.414", out = log),
       verify_cell("x14", 0.4137, "0.414\t(a)\n\"b\" \\c", out = log), verify_cell("x15", list(min = 0.41, max = 0.42), "0.414", out = log))
check(identical(s, c("REPRODUCED", "REPRODUCED", "DIFFERS", "DIFFERS", "REPRODUCED", "NA", "REPRODUCED", "REPRODUCED", "REPRODUCED", "DIFFERS", "DIFFERS", "DIFFERS", "DIFFERS", "REPRODUCED")), "cell statuses")
lines <- readLines(log, warn = FALSE, encoding = "UTF-8")
check(lines[1] == "VERIFY-CELL x1 PASS status=REPRODUCED leg=half-unit port=0.4137 printed=0.414 parsed=0.414 decimals=3 detail=half-unit at 3 decimal(s) against 0.414", "line 1")
check(startsWith(lines[2], "VERIFY-CELL x2 PASS status=REPRODUCED leg=bound port=12.5 printed=\"less than 20 percent\" parsed=<20 decimals=- detail=bound: 12.5 <20"), "line 2")
check(startsWith(lines[3], "VERIFY-CELL x4 FAIL status=DIFFERS leg=- port=0.1194 printed=0.118 parsed=0.118 decimals=3 detail="), "line 3")
check(startsWith(lines[4], "VERIFY-CELL x5 FAIL status=DIFFERS leg=- port=1 printed=n.s. parsed=- decimals=- detail="), "line 4")
check(startsWith(lines[5], paste0("VERIFY-CELL x6 PASS status=REPRODUCED leg=half-unit port=-0.25 printed=", endash, "0.25 parsed=-0.25 decimals=2 detail=")), "line 5")
k <- which(charToRaw(lines[5]) == as.raw(0xe2))[1]; check(!is.na(k) && identical(charToRaw(lines[5])[k:(k + 2)], as.raw(c(0xe2, 0x80, 0x93))) && grepl("printed=\u20130.25 ", lines[5], fixed = TRUE, useBytes = TRUE), "line 5 carries the en dash as its UTF-8 bytes")
check(lines[6] == "VERIFY-NA x7 reason=NONRUNNABLE:SOFTWARE-UNAVAILABLE:toolname detail=the routine's software", "line 6")
check(startsWith(lines[7], "VERIFY-CELL x8 PASS status=REPRODUCED leg=half-unit port=45 printed=45% parsed=45 decimals=0 ") && startsWith(lines[8], "VERIFY-CELL x9 PASS status=REPRODUCED leg=half-unit port=1000 printed=1,000 parsed=1000 decimals=0 ") && startsWith(lines[9], "VERIFY-CELL x10 PASS status=REPRODUCED leg=half-unit port=0 printed=0 parsed=0 decimals=0 "), "whole numbers written as their digits")
check(startsWith(lines[10], "VERIFY-CELL x11 FAIL status=DIFFERS leg=- port=NaN printed=0.414 parsed=0.414 decimals=3 ") && startsWith(lines[11], "VERIFY-CELL x12 FAIL status=DIFFERS leg=- port=Inf printed=0.414 parsed=0.414 decimals=3 ") && startsWith(lines[12], "VERIFY-CELL x13 FAIL status=DIFFERS leg=- port=-Inf printed=0.414 "), "NaN, Inf and -Inf written so")
check(startsWith(lines[13], "VERIFY-CELL x14 FAIL status=DIFFERS leg=- port=0.4137 printed=\"0.414\\t(a)\\n\\\"b\\\" \\\\c\" parsed=- decimals=- detail=the print '0.414\\t(a)\\n\"b\" \\\\c' yields no numeric reading") && !grepl("\t", lines[13], fixed = TRUE), "a token with control characters stays one line")
check(startsWith(lines[14], "VERIFY-CELL x15 PASS status=REPRODUCED leg=half-unit port=0.41..0.42 printed=0.414 parsed=0.414 decimals=3 "), "a range port value written min..max")
zl <- tempfile(); verify_cell("x16", -0, "0", out = zl); verify_cell("x17", 0.4137, "0.414\u00a0", out = zl); zlines <- readLines(zl, warn = FALSE, encoding = "UTF-8")
check(startsWith(zlines[1], "VERIFY-CELL x16 PASS status=REPRODUCED leg=half-unit port=0 printed=0 parsed=0 decimals=0 ") && startsWith(zlines[2], "VERIFY-CELL x17 PASS status=REPRODUCED leg=half-unit port=0.4137 printed=\"0.414\\u00a0\" parsed=0.414 decimals=3 "), "a zero of either sign is written 0; a no-break space in a token is quoted with its escape")
check(!any(grepl(" REPRODUCED | DIFFERS ", lines)), "the cell lines carry PASS or FAIL only")
refused <- tryCatch({ verify_na("x", "WHATEVER"); FALSE }, error = function(e) grepl("not a token of the Database README", conditionMessage(e)))
check(refused, "verify_na refuses")
for (r in c("NOT-A-CALCULATION", "NO-PRODUCING-CODE", "OUT-OF-SCOPE", "NONRUNNABLE:PACKAGE-DATA-ABSENT")) check(verify_na("x", r) == "NA", paste("reason", r))
for (r in c("NONRUNNABLE", "NONRUNNABLE:Other", "DIFFERS", "", "NONRUNNABLE:SOFTWARE-UNAVAILABLE:Upper", "UNLISTED-REASON")) check(tryCatch({ verify_na("x", r); FALSE }, error = function(e) TRUE), paste("refused reason", r))
n <- verify_verdict(log, out = log); check(identical(unname(n), c(7L, 6L, 1L)), "verdict from the file")
check(identical(unname(verify_verdict(s)), c(7L, 6L, 1L)) && identical(unname(verify_verdict(lines)), c(7L, 6L, 1L)), "verdict from statuses and lines")
last <- tail(readLines(log, warn = FALSE, encoding = "UTF-8"), 1)
check(grepl("^VERIFY-VERDICT reproduced=7 differs=6 na=1 total=14 lib=([0-9a-f]{40}|unpinned) at=[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$", last, perl = TRUE), "verdict line")
check(sub("^.*lib=([^ ]+) at=.*$", "\\1", last) == verify_pin(), "the verdict line carries the pin")
check(is.na(vfy_line_status("VERIFY-CELL a REPRODUCED status=REPRODUCED leg=- port=1 printed=- parsed=- decimals=- detail=")) && is.na(vfy_line_status("VERIFY-CELL a FAIL leg=- port=1 printed=- parsed=- decimals=- detail=")) && is.na(vfy_line_status("VERIFY-CELL a PASS status=DIFFERS leg=- port=1 printed=- parsed=- decimals=- detail=")) && vfy_line_status("VERIFY-CELL a FAIL status=DIFFERS leg=- port=1 printed=- parsed=- decimals=- detail=") == "DIFFERS", "the verdict reads the one grammar only")
# one meaning per mark: PASS is REPRODUCED and FAIL is DIFFERS, with or without a cell row (its recorded status is not compared)
cellrow <- data.frame(value_id = "c1", printed = "0.414", printed_parsed = "0.414", printed_decimals = "3", comparison_class = "plain", reproduced = "0.4137", reproduced_se = "", reproduced_se_method = "", se_n = "", status = "DIFFERS", stringsAsFactors = FALSE)
mlog <- tempfile(); verify_cell(cellrow, 0.5, out = mlog); verify_cell(cellrow, 0.4137, out = mlog); cellrow$status <- "REPRODUCED"; verify_cell(cellrow, 0.4137, out = mlog); verify_cell(cellrow, 0.5, out = mlog)
ml <- readLines(mlog, warn = FALSE, encoding = "UTF-8")
check(startsWith(ml[1], "VERIFY-CELL c1 FAIL status=DIFFERS ") && startsWith(ml[2], "VERIFY-CELL c1 PASS status=REPRODUCED ") && startsWith(ml[3], "VERIFY-CELL c1 PASS status=REPRODUCED ") && startsWith(ml[4], "VERIFY-CELL c1 FAIL status=DIFFERS "), "PASS for REPRODUCED and FAIL for DIFFERS whatever the cell row's recorded status")
n <- verify_verdict(ml); check(identical(unname(n), c(2L, 2L, 0L)), "the verdict counts the cell lines by status")
pins <- c("VERIFY-CELL t1 CONFIRMED status=pin leg=pin:differs port=0.36 printed=0.414 parsed=0.36 decimals=3 detail=pin=1", "VERIFY-CELL t2 CONTRADICTED status=pin leg=pin:reproduced port=0.5 printed=0.414 parsed=0.414 decimals=3 detail=pin=0")
plog <- tempfile(); n <- verify_verdict(c(ml, pins), out = plog); pl <- readLines(plog, warn = FALSE)
check(identical(unname(n), c(2L, 2L, 0L)) && grepl(" total=4 pin=2 lib=", pl[1], fixed = TRUE), "a scaffold's pin lines are counted under pin= and in none of the three")
x <- vfy_line_read(pins[1]); check(identical(x, list(kind = "PIN", status = "pin", mark = "CONFIRMED")) && is.null(vfy_line_read("VERIFY-CELL t1 CONFIRMED status=REPRODUCED leg=half-unit port=0.4137 printed=0.414 parsed=0.414 decimals=3 detail=x")) && is.null(vfy_line_read("VERIFY-CELL t1 PASS status=pin leg=pin:differs port=0.36 printed=0.414 parsed=0.36 decimals=3 detail=x")), "the two kinds of line are read apart")
pin <- verify_pin(root)
git_sha <- tryCatch(suppressWarnings(system2("git", c("-C", shQuote(root), "rev-parse", "HEAD"), stdout = TRUE, stderr = FALSE)), error = function(e) character(0))
if (length(git_sha) == 1 && is.null(attr(git_sha, "status")) && grepl("^[0-9a-f]{40}$", git_sha)) check(pin == git_sha, "the pin is the checkout's head") else check(pin == "unpinned" || file.exists(file.path(root, ".PIN")), "the pin without a checkout")
plain <- file.path(tempdir(), "verify_pin_r"); dir.create(plain, showWarnings = FALSE)
check(verify_pin(plain) == "unpinned", "pin: unpinned")
pindir <- file.path(tempdir(), "verify_pin_r_dir"); dir.create(file.path(pindir, ".PIN"), recursive = TRUE, showWarnings = FALSE)
check(verify_pin(pindir) == "unpinned", "pin: a directory named .PIN is no pin file and reads unpinned")
full <- "0123456789abcdef0123456789abcdef01234567"
writeLines(c(full, "second line"), file.path(plain, ".PIN")); check(verify_pin(plain) == full, "pin: the first line of .PIN")
Sys.setenv(VERIFY_LIB = plain); check(verify_pin() == full, "pin: VERIFY_LIB names the root")
writeLines("unpinned", file.path(plain, ".PIN")); check(verify_pin() == "unpinned", "pin: the word unpinned")
# the one rule of the four readers: ASCII spaces, tabs and carriage returns (bytes 32, 9, 13) are stripped at both
# ends of the first line and nothing else; an empty line after that reads as unpinned; the file is read as bytes,
# so the rule is the same under the C locale
pin_bytes <- function(...) writeBin(as.raw(c(...)), file.path(plain, ".PIN"))
pin_bytes(0x20, utf8ToInt(full), 0x20, 0x09, 0x0a); p1 <- verify_pin()
pin_bytes(utf8ToInt(full), 0x0d, 0x0a); p2 <- verify_pin()
pin_bytes(0x09, 0x09, 0x0a); p3 <- verify_pin()
pin_bytes(0x0d, 0x0a); p4 <- verify_pin()
pin_bytes(0x20, utf8ToInt("unpinned"), 0x0a); p5 <- verify_pin()
pin_bytes(utf8ToInt(full)); p6 <- verify_pin()
check(p1 == full && p2 == full && p3 == "unpinned" && p4 == "unpinned" && p5 == "unpinned" && p6 == full, "pin: a line ' <sha> \\t' reads the sha, '\\t\\t' and ' unpinned' read unpinned")
for (bad in list(c(0x0c, utf8ToInt(full)), c(0xef, 0xbb, 0xbf, utf8ToInt(full)), c(0x0b, utf8ToInt(full)), c(0xc2, 0xa0, utf8ToInt(full)), c(0xe3, 0x80, 0x80, utf8ToInt(full)), c(0x00, utf8ToInt(full)), c(0xc2, 0xa0, utf8ToInt("unpinned")), c(0x0c), c(0x0b), c(0xc2, 0xa0), c(0xe3, 0x80, 0x80), c(0x00), c(0xef, 0xbb, 0xbf))) {
  pin_bytes(bad, 0x0a)
  r1 <- tryCatch({ verify_pin(); "" }, error = function(e) conditionMessage(e))
  check(startsWith(r1, "VERIFY-PIN-INVALID "), paste("pin refused by name: a line of bytes", paste(sprintf("%02x", bad), collapse = " ")))
}
for (bad in c("abc", "v1.2.3", substr(full, 1, 12), toupper(full))) {
  writeLines(bad, file.path(plain, ".PIN"))
  r1 <- tryCatch({ verify_pin(); "" }, error = function(e) conditionMessage(e))
  r2 <- tryCatch({ verify_verdict(character(0)); "" }, error = function(e) conditionMessage(e))
  check(startsWith(r1, "VERIFY-PIN-INVALID ") && startsWith(r2, "VERIFY-PIN-INVALID "), paste("pin refused:", bad))
}
Sys.setenv(VERIFY_LIB = root)
# verify_require: the gate, in a fresh R under each condition (the stop is printed by name, the status is 97)
req <- function(lib, src = root) {
  out <- tempfile()
  st <- suppressWarnings(system2("Rscript", c("-e", shQuote(sprintf("source(file.path(%s, 'tools', 'verify', 'verify_lib.R')); cat(verify_require(), '\\n')", deparse(src)))),
                                 stdout = out, stderr = FALSE, env = paste0("VERIFY_LIB=", shQuote(lib))))
  list(status = if (is.null(st)) 0L else as.integer(st), out = readLines(out, warn = FALSE))
}
x <- req(root); check(x$status == 0L && identical(trimws(x$out[1]), normalizePath(root)), "verify_require: the checkout")
x <- req(""); check(x$status == 97L && startsWith(x$out[1], "VERIFY-LIBRARY-MISSING VERIFY_LIB is not set"), "verify_require: VERIFY_LIB unset")
x <- req(file.path(tempdir(), "none")); check(x$status == 97L && startsWith(x$out[1], "VERIFY-LIBRARY-MISSING ") && grepl("not a directory", x$out[1]), "verify_require: no directory")
x <- req(tempdir()); check(x$status == 97L && startsWith(x$out[1], "VERIFY-LIBRARY-MISSING ") && grepl("verify_lib.R is not a file", x$out[1]), "verify_require: no library there")
co <- file.path(tempdir(), "verify_co_r"); dir.create(file.path(co, "tools", "verify"), recursive = TRUE, showWarnings = FALSE); dir.create(file.path(co, "tools", "ledger"), recursive = TRUE, showWarnings = FALSE)
file.copy(file.path(root, "tools", "verify", "verify_lib.R"), file.path(co, "tools", "verify"), overwrite = TRUE); file.copy(file.path(root, "tools", "ledger", "ledger_validate.py"), file.path(co, "tools", "ledger"), overwrite = TRUE)
x <- req(co, co); check(x$status == 0L && identical(normalizePath(trimws(x$out[1])), normalizePath(co)), "verify_require: a copy of the checkout (the root as set, compared as a normalised path)")
x <- req(co, root); check(x$status == 97L && startsWith(x$out[1], "VERIFY-LIBRARY-MISSING the module sourced is "), "verify_require: the module sourced is not the one under VERIFY_LIB")
writeLines("v1.2.3", file.path(co, ".PIN")); x <- req(co, co); check(x$status == 97L && startsWith(x$out[1], "VERIFY-PIN-INVALID ") && grepl("'v1.2.3'", x$out[1]), "verify_require: a .PIN that is not the full commit")
writeLines("abc", file.path(co, ".PIN")); x <- req(co, co); check(x$status == 97L && startsWith(x$out[1], "VERIFY-PIN-INVALID "), "verify_require: a .PIN of abc")
writeLines("unpinned", file.path(co, ".PIN")); x <- req(co, co); check(x$status == 0L, "verify_require: a .PIN of unpinned")
writeBin(as.raw(c(0x09, 0x09, 0x0a)), file.path(co, ".PIN")); x <- req(co, co); check(x$status == 0L, "verify_require: a .PIN of tabs alone reads unpinned")
writeBin(as.raw(c(0xef, 0xbb, 0xbf, utf8ToInt("unpinned"), 0x0a)), file.path(co, ".PIN")); x <- req(co, co); check(x$status == 97L && startsWith(x$out[1], "VERIFY-PIN-INVALID "), "verify_require: a byte order mark before unpinned is refused")
r1 <- tryCatch({ verify_require(tempdir(), quit = FALSE); "" }, error = function(e) conditionMessage(e)); check(startsWith(r1, "VERIFY-LIBRARY-MISSING "), "verify_require without quitting stops by name")
check(identical(verify_require(root, quit = FALSE), root), "verify_require returns the root")
u <- verify_utc(); check(grepl("^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$", u), "utc stamp")
check(abs(vfy_rel(1.001, 1) - 0.001) < 1e-12 && vfy_rel(2, -4) == 1.5 && vfy_rel(0, 0) == 0 && vfy_rel(1, 0) > 1e300, "vfy_rel")

# ---- the ledger
cells <- verify_read_cells(file.path(here, "fixtures", "case_ok", "ledger", "ledger.json"))
case_ok_ids <- c("t1_c1", "t1_c2", "txt_share", "t2_c1", "fig_a", "t3_c1", "t3_c2", "t3_c3", "t3_txt", "t3_c4", "t4_c1", "t4_c2")
check(identical(cells$value_id, case_ok_ids), "read_cells ids")
check(identical(cells$exhibit, c("Table 1", "Table 1", "text", "Table 2", "Figure 1", "Table 3", "Table 3", "Table 3", "text", "Table 3", "Table 4", "Table 4")) && identical(cells$appearance_index, c(1:4, 12L, 5:11)), "read_cells appearances")
check(cells$location[3] == "article:body:p5" && cells$printed_decimals[4] == 2L && cells$reproduced[4] == bits(2769713770832855, -51) && is.na(cells$reproduced[2]) && grepl("min", cells$reproduced_text[2]), "read_cells fields")
check("se_n" %in% names(cells) && all(cells$se_n[1:10] == ""), "read_cells carries se_n")
mc_cells <- verify_read_cells(file.path(root, "tools", "ledger", "summary_fixtures", "resampling", "ledger", "ledger.json"), ids = "tab1_mc")
check(nrow(mc_cells) == 1L && mc_cells$se_n[1] == "400" && mc_cells$reproduced_se_method[1] == "mc-se", "read_cells se_n from the ledger")
check(verify_cell(mc_cells[1, ], 0.4137) == "REPRODUCED" && verify_cell(mc_cells[1, ], 0.4137, se_n = 3) == "REPRODUCED", "a cell's se_n through verify_cell")
x <- verify_compare(0.41, "0.414", NULL, "plain", vfy_num_text(mc_cells$reproduced_se[1]), mc_cells$reproduced_se_method[1], mc_cells$se_n[1]); check(x$status == "REPRODUCED" && grepl("(reproduced_se_n 400)", x$detail, fixed = TRUE), "a cell's se_n named in the detail")
check(nrow(verify_read_cells(file.path(here, "fixtures", "case_ok", "ledger", "ledger.json"), ids = c("t1_c1", "fig_a"))) == 2L, "read_cells ids filter")
check(nrow(verify_read_cells(file.path(here, "fixtures", "case_ok", "ledger", "ledger.json"), exhibit = "Table 2")) == 1L, "read_cells exhibit filter")
check(nrow(verify_read_cells(file.path(here, "fixtures", "case_ok", "ledger", "ledger.json"), section = "appendix")) == 1L, "read_cells section filter")
check(verify_cell(cells[1, ], 0.4137) == "REPRODUCED" && verify_cell(cells[3, ], 12.5) == "REPRODUCED" && verify_cell(cells[4, ], 1.2349) == "REPRODUCED" && verify_cell(cells[5, ], 0.42) == "REPRODUCED" && verify_cell(cells[1, ], 0.5) == "DIFFERS", "cells through verify_cell")
bad <- tryCatch({ verify_read_cells(file.path(here, "leg_fixtures.tsv")); "" }, error = function(e) conditionMessage(e))
check(grepl("S0", bad), "a refused ledger is named")
# the rows with an empty printed_parsed read their print: `1,013` as 1013 (the flag class, through the python
# step), the U+2212 print as its negative number; the empty print and the prose print yield no reading (DIFFERS,
# never a stop); the NOT-REPRODUCIBLE row compares all the same
check(cells$printed[6] == "1,013" && cells$printed_parsed[6] == "" && verify_cell(cells[6, ], 1013) == "REPRODUCED" && verify_cell(cells[6, ], 1) == "DIFFERS", "a cell with an empty printed_parsed reads its print")
check(cells$printed[7] == "\u22120.189" && cells$printed_parsed[7] == "-0.189" && verify_cell(cells[7, ], -0.189) == "REPRODUCED" && verify_cell(cells[7, ], 0.189) == "DIFFERS", "a cell printed with the minus sign U+2212")
check(cells$printed[8] == "" && cells$status[8] == "DIFFERS" && verify_cell(cells[8, ], 0.3) == "DIFFERS", "a cell with an empty print")
check(cells$printed_parsed[9] == "" && cells$status[9] == "NOT-REPRODUCIBLE" && is.na(cells$reproduced[9]) && verify_cell(cells[9, ], 0.33) == "DIFFERS", "a prose print with an empty printed_parsed")
check(cells$printed[10] == "\u22120.25" && cells$printed_parsed[10] == "" && verify_cell(cells[10, ], -0.25) == "REPRODUCED" && verify_cell(cells[10, ], 0.31) == "DIFFERS", "a U+2212 print read with an empty printed_parsed")
# the two rows whose texts carry double quotes are read as written (the tab-separated file carries every text raw
# and unquoted, read with quote = ""): the count `"3" seeds` names no count where `3 seeds` would name 3; the print
# `"0.25"` with its quotes yields no reading where `0.25` would read; the count `a "x"' b` (an odd quote, the pair
# "') is carried as written
check(cells$printed[11] == "0.520" && cells$printed_parsed[11] == "0.520" && cells$reproduced_se_method[11] == "mc-se" && cells$se_n[11] == "\"3\" seeds" && verify_cell(cells[11, ], 0.5213) == "REPRODUCED" && verify_cell(cells[11, ], 1) == "DIFFERS", "a cell whose count text carries double quotes")
q1 <- verify_compare(0.5213, cells$printed_parsed[11], 3L, "plain", vfy_num_text(cells$reproduced_se[11]), cells$reproduced_se_method[11], cells$se_n[11])
q2 <- verify_compare(0.5213, cells$printed_parsed[11], 3L, "plain", vfy_num_text(cells$reproduced_se[11]), cells$reproduced_se_method[11], "3 seeds")
check(endsWith(q1$detail, "(reproduced_se_n count not stated)") && endsWith(q2$detail, "(reproduced_se_n 3)"), "the quoted count names no count, the bare one names 3")
check(cells$printed[12] == "\"0.25\"" && cells$printed_parsed[12] == "" && cells$status[12] == "DIFFERS" && cells$se_n[12] == "a \"x\"' b" && verify_cell(cells[12, ], 0.25) == "DIFFERS" && verify_cell(cells[12, ], 0.31) == "DIFFERS" && verify_compare(0.25, cells$printed[12])$status == "DIFFERS" && verify_compare(0.25, "0.25")$status == "REPRODUCED", "a print carrying double quotes yields no reading; the bare one reads")

# ---- the row-feeding smoke: every row of case_ok through verify_cell with the stand-in value, no stop, the
# statuses and parsed forms pinned (the bound holds at 1, every other row differs), the log as stdout, the SMOKE
# line last; every fixture ledger of the validator; a refused ledger; a stop caught, named and counted
smoke_rows <- function(lines) {
  m <- regmatches(lines, regexec("^VERIFY-CELL (\\S+) (PASS|FAIL) status=(\\S+) leg=\\S+ port=\\S+ printed=.* parsed=(\\S+) decimals=", lines, perl = TRUE))
  do.call(rbind, lapply(m[lengths(m) == 5], function(x) data.frame(id = x[2], status = x[4], parsed = x[5], stringsAsFactors = FALSE)))
}
smoke_log <- tempfile("verify_smoke_", fileext = ".log")
smoke_out <- capture.output(n <- verify_smoke(file.path(here, "fixtures", "case_ok", "ledger", "ledger.json"), 1, out = smoke_log, label = "case_ok"))
check(identical(n, list(refused = FALSE, cells = 12L, reproduced = 1L, differs = 11L, na = 0L, stops = 0L)), "smoke over case_ok: the counts")
sr <- smoke_rows(smoke_out)
check(identical(sr$id, case_ok_ids) && identical(sr$status, c("DIFFERS", "DIFFERS", "REPRODUCED", rep("DIFFERS", 9))) && identical(sr$parsed, c("0.414", "0.414", "<20", "1.23", "0.5", "1013", "-0.189", "-", "-", "-0.25", "0.52", "-")), "smoke over case_ok: the statuses and parsed forms")
check(smoke_out[length(smoke_out)] == "SMOKE case_ok cells=12 reproduced=1 differs=11 na=0 stops=0" && vfy_smoke_line(n) == "SMOKE cells=12 reproduced=1 differs=11 na=0 stops=0", "smoke over case_ok: the SMOKE line")
check(any(grepl("printed=\"\\\"0.25\\\"\" parsed=- decimals=- detail=the print '\"0.25\"' yields no numeric reading", smoke_out, fixed = TRUE)) && any(grepl("<= 3 x 0.002 (reproduced_se_n count not stated)", smoke_out, fixed = TRUE)), "smoke over case_ok: the quoted print and the quoted count on the lines")
check(identical(lapply(readLines(smoke_log, warn = FALSE, encoding = "UTF-8"), charToRaw), lapply(smoke_out, charToRaw)), "smoke over case_ok: the log is the output, byte for byte")
check(any(grepl("printed=\u22120.25 parsed=-0.25", smoke_out, fixed = TRUE, useBytes = TRUE)) && any(grepl("printed=1,013 parsed=1013 decimals=0", smoke_out, fixed = TRUE)), "smoke over case_ok: the U+2212 print and the thousands comma on the lines")
for (f in list.files(file.path(root, "tools", "ledger", "summary_fixtures"), full.names = TRUE)) {
  lf <- file.path(f, "ledger", "ledger.json")
  if (!file.exists(lf)) next
  o <- capture.output(n <- verify_smoke(lf, 1))
  check(n$stops == 0L && !n$refused && n$cells == nrow(smoke_rows(o)) && n$cells == n$reproduced + n$differs + n$na && o[length(o)] == vfy_smoke_line(n), paste("smoke over the fixture ledger", basename(f)))
}
o <- capture.output(n <- verify_smoke(file.path(here, "fixtures", "case_no_notice", "ledger", "ledger.json"), 1, label = "nn"))
check(isTRUE(n$refused) && n$cells == 0L && startsWith(o[1], "REFUSED nn the ledger validator refuses ") && !any(grepl("^SMOKE ", o)), "smoke over a refused ledger")
real_verify_cell <- verify_cell
verify_cell <- function(value_id, port_value, ...) { if (vfy_is_cell(value_id) && value_id$value_id == "t2_c1") stop("a stop\nnamed on one line"); real_verify_cell(value_id, port_value, ...) }
o <- capture.output(n <- verify_smoke(file.path(here, "fixtures", "case_ok", "ledger", "ledger.json")))
verify_cell <- real_verify_cell
check(identical(n, list(refused = FALSE, cells = 12L, reproduced = 1L, differs = 10L, na = 0L, stops = 1L)) && "SMOKE-STOP t2_c1 error: a stop named on one line" %in% o && o[length(o)] == "SMOKE cells=12 reproduced=1 differs=10 na=0 stops=1" && identical(smoke_rows(o)$id, setdiff(case_ok_ids, "t2_c1")), "smoke counts and names a stop")

cat(sprintf("VERIFY-SELFTEST R rows=%d pass=%d fail=%d checks=%d failed=%d\n", nrow(fx), rows_pass, rows_fail, checks, length(failures)))
if (length(failures)) { cat("FAILED:", paste(failures, collapse = "; "), "\n"); quit(status = 1) }
