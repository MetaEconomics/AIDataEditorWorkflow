# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
#
# verify_lib.R -- the verify library in R: the same functions as tools/verify/verify_lib.py, the same
# positional arguments, the same VERIFY-CELL / VERIFY-NA / VERIFY-VERDICT lines. Base R only.
#
#   source(file.path(Sys.getenv("VERIFY_LIB"), "tools", "verify", "verify_lib.R")); verify_require()
#   cells <- verify_read_cells("<case>/ledger/ledger.json")          # a data.frame, one row per cell
#   verify_cell("t1_c1", 0.4137, "0.414", out = out)                   # -> "REPRODUCED"
#   verify_cell("t1_mc", 0.41, "0.414", se = 0.002, se_method = "mc-se", se_n = 400, out = out)
#   verify_cell(cells[1, ], 0.4137, out = out)                         # a cell row in place of the id and token
#   verify_na("fig_2", "NOT-A-CALCULATION", "a caption", out = out)    # -> "NA"
#   verify_verdict(out, out = out)                                     # -> c(reproduced, differs, na)
#
# verify_require() is the gate a verify script runs first: VERIFY_LIB names the Workflow checkout root that
# holds this file, this sourced file is the one under it, the ledger validator is beside it, and a .PIN there
# (if any) reads as the full 40-hex commit or the word unpinned under the one rule of every language
# (vfy_read_pin_file); otherwise the stop is printed by name (VERIFY-LIBRARY-MISSING, VERIFY-PIN-INVALID) and R
# quits with status 97.
#
# The numeric legs (half-unit, relative-0.1pct, printed-truncation, prose-approx, port-mc-3se) are computed
# here from the definitions of the README of the companion repository MetaEconomics/AIDataEditorDatabase
# (https://github.com/MetaEconomics/AIDataEditorDatabase) with the arithmetic of the ledger validator: the half-unit by
# the value printed at the printed decimals (sprintf: the module requires the engine's fixed-point display of a
# double to be exact at the asked width, and the selftest checks it on the listed doubles), and -- the tie -- by the exact
# decimal gap between the shortest read-back digits of the two numbers, at or below half a unit of the last
# printed digit (so 0.1175 against 0.118 is within, whatever the binary double below 0.1175 says); the
# truncation on those digits toward zero; the relative leg at 0.1 percent of the print; the approximate
# leg within one unit of the last printed digit; the resampling leg within three times the port's own error
# under a token naming that error (the Database README's families mc, monte-carlo, bootstrap, seed, posterior), the
# sweep count behind it (se_n, the ledger's reproduced_se_n: seeds, replications or runs -- a whole number of
# one or more, a description, or empty; the Database README sets no minimum) named in the leg's detail as
# the validator names it (the count, a description's leading whole number, or `count not stated`); the leg is
# the Database README's row, the port's own error alone; where the method token's `:<detail>` carries exactly one
# word `paper-n-<m>`, the last word, <m> ASCII digits and nothing after them (the count read from the article or
# the package's own documentation, never program code) the detail names the count, `, paper-n <m>`, and nothing
# else. A sign flip against the print meets no numeric leg. A port value that is NaN, Inf or -Inf meets no numeric leg and
# is written as NaN, Inf, -Inf. Decimal text -- a token's digits, a reproduced_se or reproduced_se_n text, the
# ledger's reproduced field -- is read as the nearest double on digit vectors (vfy_nearest: the correctly rounded
# reading, the one Python's float() gives), and a double is written through sprintf("%.*f") alone (vfy_shortest,
# vfy_fixed); as.numeric is not called on any of it.
#
# The bound leg, the ledger's JSON, a range-valued port value (list(min = , max = )) and any printed token
# this reader does not read (a middle-dot print, a unit word, a percent-as-fraction reading, the token-reading
# class, whose value of record is the recorded printed_parsed and not the print) go to the
# Python module: one shell step, `python3 -m tools.verify @<argsfile>` with the repository root on
# PYTHONPATH and the arguments written one per line to a temporary file (no shell quoting), whose one output
# line is read back (verify_bound; verify_printed, verify_mc and verify_compare on such a token or value;
# verify_read_cells writes a temporary tab-separated file and reads it). The root is VERIFY_LIB when set,
# else the directory two levels above this file as sourced, else the working directory; the interpreter is
# VERIFY_PYTHON when set, else python3.
#
# Lines: VERIFY-CELL <value_id> PASS|FAIL status=REPRODUCED|DIFFERS leg=<leg|-> port=<repr> printed=<token|->
#        parsed=<number|op+limit|-> decimals=<n|-> detail=<text>: PASS where the port's value meets the print
#        (status REPRODUCED), FAIL where it does not (DIFFERS), the status itself after the mark; a scaffold's
#        pin line carries CONFIRMED|CONTRADICTED with status=pin and is read apart;
#        VERIFY-NA <value_id> reason=<token> detail=<text>;
#        VERIFY-VERDICT reproduced=<n> differs=<n> na=<n> total=<n> [pin=<n>] lib=<sha|unpinned> at=<utc>,
#        pin= the scaffold's lines where present, lib= the library's pin (verify_pin: the 40-hex `git rev-parse HEAD` of the root when it is
#        a git checkout, else the first line of the root's .PIN file read under the one rule of every language --
#        ASCII spaces, tabs and carriage returns stripped at both ends, nothing else; empty after that is
#        unpinned; the full commit or the word unpinned; anything else stops by name VERIFY-PIN-INVALID -- else
#        `unpinned`). A printed token is written bare
#        only when every character is printable ASCII other than `"` and `\` or a non-ASCII character outside
#        VFY_TOKEN_ESCAPED (vfy_tok: the table alone decides), else in double quotes with JSON escapes, \uXXXX
#        for every character of the table and DEL; `port=` is the shortest decimal that reads back as the value
#        (vfy_repr: the form Python's repr prints, decided on exact digits), the digits alone on a whole number
#        (45, never 45.0), 0 for a zero of either sign.
# The glyph constants below are written as \u escapes and the inputs declared UTF-8, so the module runs the
# same under a C locale as under a UTF-8 one; the lines are written byte for byte.

.vfy_source_file <- local({
  f <- NULL
  for (i in rev(seq_len(sys.nframe()))) {
    of <- sys.frame(i)$ofile
    if (!is.null(of)) { f <- of; break }
  }
  if (is.null(f)) {
    a <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
    if (length(a)) f <- sub("^--file=", "", a[1])
  }
  if (is.null(f)) "" else normalizePath(f, mustWork = FALSE)
})
.vfy_source_root <- if (nzchar(.vfy_source_file)) normalizePath(file.path(dirname(.vfy_source_file), "..", ".."), mustWork = FALSE) else ""

VFY_STATUSES <- c("REPRODUCED", "DIFFERS", "NA")
VFY_LINE_MARKS <- c(REPRODUCED = "PASS", DIFFERS = "FAIL")
VFY_PIN_MARKS <- c("CONFIRMED", "CONTRADICTED")
VFY_NA_REASONS <- c("NOT-A-CALCULATION", "NO-PRODUCING-CODE", "OUT-OF-SCOPE", "NEEDS-ORIGINAL-SOFTWARE", "NONRUNNABLE:<label>")
VFY_NUMERIC_LEGS <- c("half-unit", "relative-0.1pct", "printed-truncation", "prose-approx")
VFY_COMPARE_LEGS <- c("half-unit", "port-mc-3se", "relative-0.1pct", "printed-truncation", "prose-approx", "bound")
VFY_DASHES <- c("\u2013", "\u2014", "\u2012", "\u2212", "\u02d7", "\ufe63", "\uff0d")
VFY_MARKS <- c("\u2217", "\u204e", "\u066d", "\u2020", "\u2021", "\u00a7")
VFY_LIBRARY_MISSING <- "VERIFY-LIBRARY-MISSING"
VFY_PIN_INVALID <- "VERIFY-PIN-INVALID"
VFY_REQUIRE_EXIT <- 97L

# a string declared UTF-8 (its bytes untouched when they are valid UTF-8, converted otherwise), so the regexes
# below read it the same under every locale
vfy_utf8 <- function(x) {
  if (!is.character(x)) return(x)
  ok <- !is.na(x) & validUTF8(x)
  if (any(ok)) { y <- x[ok]; Encoding(y) <- "UTF-8"; x[ok] <- y }
  bad <- !ok & !is.na(x)
  if (any(bad)) x[bad] <- enc2utf8(x[bad])
  x
}

vfy_root <- function() {
  r <- Sys.getenv("VERIFY_LIB", unset = "")
  if (nzchar(r)) return(r)
  if (nzchar(.vfy_source_root)) return(.vfy_source_root)
  getwd()
}

# the gate: VERIFY_LIB (or root) names the checkout that holds this library and this sourced file is the one
# under it; returns the root, else prints the stop by name and quits with status 97 (quit = FALSE: stop())
verify_require <- function(root = NULL, quit = TRUE) {
  if (is.null(root)) root <- Sys.getenv("VERIFY_LIB", unset = "")
  why <- NULL
  if (!nzchar(root)) {
    why <- sprintf("%s VERIFY_LIB is not set: it names the Workflow checkout root that holds tools/verify", VFY_LIBRARY_MISSING)
  } else if (!dir.exists(root)) {
    why <- sprintf("%s VERIFY_LIB='%s' is not a directory", VFY_LIBRARY_MISSING, root)
  } else {
    lib <- file.path(root, "tools", "verify", "verify_lib.R")
    val <- file.path(root, "tools", "ledger", "ledger_validate.py")
    if (!file.exists(lib)) {
      why <- sprintf("%s %s is not a file", VFY_LIBRARY_MISSING, lib)
    } else if (!file.exists(val)) {
      why <- sprintf("%s %s is not a file", VFY_LIBRARY_MISSING, val)
    } else if (!nzchar(.vfy_source_file) || normalizePath(lib, mustWork = FALSE) != .vfy_source_file) {
      why <- sprintf("%s the module sourced is %s, not the library under VERIFY_LIB (%s): source it from the checkout", VFY_LIBRARY_MISSING, if (nzchar(.vfy_source_file)) .vfy_source_file else "(no file)", lib)
    } else {
      pin <- tryCatch(vfy_read_pin_file(root), error = function(e) conditionMessage(e))
      if (!is.null(pin) && startsWith(pin, VFY_PIN_INVALID)) why <- pin
    }
  }
  if (is.null(why)) return(root)
  cat(why, "\n", sep = "")
  if (quit) quit(save = "no", status = VFY_REQUIRE_EXIT)
  stop(why, call. = FALSE)
}

# ---------------------------------------------------------------- the clock, the relative difference, the log
verify_utc <- function() format(Sys.time(), "%Y-%m-%dT%H:%M:%SZ", tz = "UTC")

vfy_rel <- function(a, b) abs(as.numeric(a) - as.numeric(b)) / max(abs(as.numeric(b)), .Machine$double.xmin)

verify_outfile <- function(path) {
  path <- normalizePath(path, mustWork = FALSE)
  d <- dirname(path)
  if (!dir.exists(d)) dir.create(d, recursive = TRUE)
  if (!file.exists(path)) file.create(path)
  path
}

# one line written byte for byte (UTF-8), to stdout or appended to the file `out`
verify_emit <- function(out, line) {
  text <- vfy_utf8(sub("\n+$", "", as.character(line)))
  if (is.null(out)) {
    writeLines(text, useBytes = TRUE)
  } else {
    con <- file(out, open = "a", encoding = "native.enc")
    on.exit(close(con), add = TRUE)
    writeLines(text, con, useBytes = TRUE)
  }
  invisible(text)
}

# ---------------------------------------------------------------- the python step
# the arguments written one per line (UTF-8; a backslash, a newline and a carriage return in an argument as
# \\, \n and \r) to a temporary file the python step reads as `@<file>`: no token passes through a shell
vfy_python <- function(args) {
  py <- Sys.getenv("VERIFY_PYTHON", unset = "python3")
  af <- tempfile("verify_args_", fileext = ".txt")
  on.exit(unlink(af), add = TRUE)
  con <- file(af, open = "wb")
  lines <- vfy_utf8(as.character(args))
  lines <- gsub("\\", "\\\\", lines, fixed = TRUE)
  lines <- gsub("\n", "\\n", lines, fixed = TRUE)
  lines <- gsub("\r", "\\r", lines, fixed = TRUE)
  writeLines(lines, con, sep = "\n", useBytes = TRUE)
  close(con)
  out <- suppressWarnings(system2(py, c("-m", "tools.verify", paste0("@", af)), stdout = TRUE, stderr = FALSE,
                                  env = paste0("PYTHONPATH=", shQuote(vfy_root()))))
  st <- attr(out, "status")
  list(status = if (is.null(st)) 0L else as.integer(st), lines = vfy_utf8(as.character(out)))
}

vfy_line_field <- function(line, key, next_key = NULL) {
  pat <- if (is.null(next_key)) paste0(" ", key, "=(.*)$") else paste0(" ", key, "=(.*?) ", next_key, "=")
  m <- regmatches(line, regexec(pat, line, perl = TRUE))[[1]]
  if (length(m) < 2) NA_character_ else m[2]
}

vfy_py_flag <- function(s) switch(s, "true" = TRUE, "false" = FALSE, NA)

# ---------------------------------------------------------------- decimal digits
vfy_is_num <- function(x) is.numeric(x) && length(x) == 1 && (!is.na(x) || is.nan(x))

vfy_is_range <- function(x) {
  if (is.list(x) && !is.data.frame(x)) return(all(c("min", "max") %in% names(x)) && vfy_is_num(x$min) && vfy_is_num(x$max) && is.finite(x$min) && is.finite(x$max) && x$min < x$max)
  is.numeric(x) && length(x) == 2 && !is.null(names(x)) && all(c("min", "max") %in% names(x)) && all(is.finite(x)) && x[["min"]] < x[["max"]]
}

# ---------------------------------------------------------------- exact decimal digits
# the arithmetic below is on vectors of decimal digits (integers 0-9, the most significant first), every value
# exact: the module requires that sprintf("%.*f", p, x) writes the exact decimal expansion of the double x at
# the asked precision p (correctly rounded at that precision: every double is a finite decimal, and p at or
# above the fractional digits the double holds leaves nothing to round), and the selftest checks it on 2^-1074
# at 1074 fractional digits and on the 20,000 doubles whose shortest forms it pins against Python; a sum, a
# difference, a small multiple and a comparison of two such vectors are exact; no double is read back from text
# to decide anything
vfy_exact_digits <- function(x, p) {   # the digits of sprintf("%.*f", p, x), the point dropped
  d <- utf8ToInt(sprintf("%.*f", as.integer(p), x)) - 48L
  d[d >= 0L]
}
vfy_digits_add <- function(a, b) {     # a + b, the vectors of one length; the sum may be one digit longer
  s <- a + b
  repeat {
    k <- which(s >= 10L)
    if (!length(k)) return(s)
    s[k] <- s[k] - 10L
    if (k[1] == 1L) { s <- c(0L, s); k <- k + 1L }
    s[k - 1L] <- s[k - 1L] + 1L
  }
}
vfy_digits_sub <- function(a, b) {     # a - b, the vectors of one length, a >= b
  s <- a - b
  repeat {
    k <- which(s < 0L)
    if (!length(k)) return(s)
    s[k] <- s[k] + 10L
    s[k - 1L] <- s[k - 1L] - 1L
  }
}
vfy_digits_scale <- function(a, f) {   # a * f for a small whole f; the product may be longer
  s <- a * as.integer(f)
  repeat {
    k <- which(s >= 10L)
    if (!length(k)) return(s)
    carry <- s[k] %/% 10L
    s[k] <- s[k] %% 10L
    if (k[1] == 1L) { s <- c(0L, s); k <- k + 1L }
    s[k - 1L] <- s[k - 1L] + carry
  }
}
vfy_digits_cmp <- function(a, b) {     # -1, 0, 1 on vectors of one length
  k <- which(a != b)
  if (!length(k)) 0L else if (a[k[1]] > b[k[1]]) 1L else -1L
}

# the significant digits of the positive double a, exact: the digits of sprintf("%.*f", p, a) at p = the fractional
# digits a holds (a is a whole multiple of 2^-p), the leading zeros dropped; e10 = the power of ten of the first
vfy_sig_digits <- function(a, p) {
  d <- vfy_exact_digits(a, p)
  k <- which(d != 0L)[1]
  list(d = d[k:length(d)], e10 = (length(d) - p) - k)
}
# the significant digits d (the first nonzero) rounded to n digits on the digit vector, half to even: the digits
# after the n-th read as a fraction of a unit of the n-th (above a half up, a half to the even digit, below down);
# e_add = 1 where the rounding carries into a new first digit (999 -> 100 one place higher)
vfy_round_sig <- function(d, n) {
  if (length(d) <= n) return(list(d = c(d, integer(n - length(d))), e_add = 0L))
  head <- d[seq_len(n)]; rest <- d[(n + 1L):length(d)]
  up <- rest[1] > 5L || (rest[1] == 5L && (any(rest[-1] != 0L) || head[n] %% 2L == 1L))
  if (up) {
    head <- vfy_digits_add(head, c(integer(n - 1L), 1L))
    if (length(head) > n) return(list(d = head[seq_len(n)], e_add = 1L))
  }
  list(d = head, e_add = 0L)
}

# the shortest decimal that reads back as the positive double a: list(digits = the significant digits as text,
# e10 = the power of ten of the first digit). The reading-back is decided exactly, on digit vectors alone, never
# by as.numeric or any reader of decimal text: a decimal reads back as a iff it lies in a's rounding interval
# (a - h_lo, a + h_hi) -- h_hi half the unit in the last place of a, h_lo the same, or a quarter of the unit
# where a is a power of two (the interval below is then half as wide) -- the ends included iff a's significand
# is even. The candidates are a's exact significant digits rounded half to even to d digits on the digit
# vector (vfy_round_sig) for d = 1 .. 17, the least d with a candidate inside the interval taken, by bisection
# (below a power of two the next d-digit decimal up is tried as well; every double lies in the interval of
# its 17-digit rounding). Every quantity is scaled by 4 (by 1/4 above 2^1021) so that the half units are doubles
# down to the smallest subnormal, then written as exact digit vectors on one scale. The one primitive under all
# of it is sprintf("%.*f", p, x), which the module requires to write the exact decimal expansion of the double x
# at the asked precision p (correctly rounded at that precision; the same expansion the module's fixed-form
# printer rests on): the selftest checks it on 2^-1074 at 1074 fractional digits (the expansion ends 265625)
# and on the 20,000 doubles whose shortest forms it pins against Python's repr, so a build whose reader of
# decimal text is off near 1e-300 or 1e300 does not move the pin, the reader being called nowhere in it. This
# is the form Python's repr prints (the shortest, and the nearest among the shortest).
vfy_shortest <- function(a) {
  e2 <- floor(log2(a))
  if (2^e2 > a) e2 <- e2 - 1 else if (2^(e2 + 1) <= a) e2 <- e2 + 1
  normal <- a >= 2^-1022
  j_ulp <- if (normal) e2 - 52 else -1074
  M <- a / 2^j_ulp                           # the significand, a whole number below 2^53
  even <- (M %% 2) == 0
  pow2 <- normal && M == 2^52
  up <- a < 2^1021                           # the scale: 4, else 1/4
  j_hi <- j_ulp - 1 + (if (up) 2 else -2)
  j_lo <- j_hi - (if (pow2) 1 else 0)
  A <- a * (if (up) 4 else 0.25); Hhi <- 2^j_hi; Hlo <- 2^j_lo
  p <- max(0L, as.integer(-j_lo))
  dA <- vfy_exact_digits(A, p); dH <- vfy_exact_digits(Hhi, p); dL <- vfy_exact_digits(Hlo, p)
  front <- function(d, n) c(integer(n - length(d)), d)
  n <- max(length(dA), length(dH), length(dL))
  dA <- front(dA, n); dH <- front(dH, n); dL <- front(dL, n)
  hi <- vfy_digits_add(dA, dH); lo <- vfy_digits_sub(dA, dL)
  n <- max(length(hi), length(lo), length(dA))
  hi <- front(hi, n); lo <- front(lo, n); dA <- front(dA, n)
  nint <- n - p                              # the digits above the point in the three vectors
  inside <- function(cv, lo, hi) {
    c1 <- vfy_digits_cmp(cv, lo); c2 <- vfy_digits_cmp(cv, hi)
    if (even) c1 >= 0L && c2 <= 0L else c1 > 0L && c2 < 0L
  }
  S <- vfy_sig_digits(a, max(0L, as.integer(-j_ulp)))   # a's exact significant digits
  # the d-digit candidate inside the interval, else NULL: a's digits rounded to d (and, below a power of two,
  # the next d-digit decimal up where the rounding fell below a)
  at <- function(d) {
    r <- vfy_round_sig(S$d, d)
    D <- r$d; E <- S$e10 + r$e_add           # the candidate and the power of ten of its first digit
    q <- E - d + 1L                          # the place of the candidate's last digit
    for (step in 0:1) {
      if (step == 1L && !pow2) break
      Dc <- if (step == 1L) vfy_digits_add(D, c(integer(length(D) - 1L), 1L)) else D
      cs <- vfy_digits_scale(Dc, if (up) 4L else 25L)
      qs <- if (up) q else q - 2L
      m <- length(cs)
      # the candidate placed on the common scale, the vectors widened where it reaches beyond them
      fb <- max(0L, -qs - p); ff <- max(0L, qs + m - nint)
      wid <- function(v) c(integer(ff), v, integer(fb))
      L <- n + fb + ff
      cv <- integer(L)
      last <- L - (p + fb) - qs
      cv[(last - m + 1L):last] <- cs
      if (inside(cv, wid(lo), wid(hi))) return(list(digits = paste(Dc, collapse = ""), e10 = E + (length(Dc) - length(D))))
      if (step == 0L && vfy_digits_cmp(cv, wid(dA)) >= 0L) break
    }
    NULL
  }
  # a d-digit decimal inside the interval exists for every d from the least such d on (a d-digit decimal is a
  # (d+1)-digit one), so the least d is found by bisection over 1..17
  d_lo <- 1L; d_hi <- 17L; found <- NULL
  while (d_lo < d_hi) {
    d <- (d_lo + d_hi) %/% 2L
    f <- at(d)
    if (is.null(f)) d_lo <- d + 1L else { d_hi <- d; found <- f }
  }
  if (is.null(found)) found <- at(d_lo)
  if (!is.null(found)) return(found)
  stop("vfy_shortest: no decimal of 17 digits lies in the rounding interval of ", sprintf("%.17e", a))
}

# the one serialisation of a number: the shortest decimal that reads back as the double (vfy_shortest, the form
# Python's repr prints), the digits alone on a whole number (45, 1000, 0; a zero of either sign is 0), plain
# digits for 1e-4 <= |x| < 1e16 and otherwise d.ddde+XX with the mantissa's trailing zeros dropped and the
# exponent two digits wide (three above 99); NaN / Inf / -Inf; a range as min..max
vfy_repr <- function(x) {
  if (vfy_is_range(x)) return(paste0(vfy_repr(x[["min"]]), "..", vfy_repr(x[["max"]])))
  x <- as.numeric(x)
  if (is.nan(x)) return("NaN")
  if (!is.finite(x)) return(if (x > 0) "Inf" else "-Inf")
  if (x == 0) return("0")
  sh <- vfy_shortest(abs(x))
  D <- sub("0+$", "", sh$digits); if (!nzchar(D)) D <- "0"
  e <- sh$e10; nd <- nchar(D)
  if (e >= -4 && e < 16) {
    s <- if (e >= 0) {
      int <- if (nd > e + 1) substr(D, 1L, e + 1L) else paste0(D, strrep("0", e + 1L - nd))
      frac <- if (nd > e + 1) substr(D, e + 2L, nd) else ""
      if (nzchar(frac)) paste0(int, ".", frac) else int
    } else paste0("0.", strrep("0", -e - 1L), D)
  } else {
    mant <- if (nd > 1) paste0(substr(D, 1L, 1L), ".", substr(D, 2L, nd)) else D
    s <- sprintf("%se%s%02d", mant, if (e < 0) "-" else "+", abs(e))
  }
  if (x < 0) paste0("-", s) else s
}

# a double written as the validator writes a float (the shortest decimal with `.0` on a whole number): the
# prose-approx unit in a detail
vfy_frepr <- function(x) {
  s <- vfy_repr(x)
  if (grepl("^-?[0-9]+$", s, perl = TRUE)) paste0(s, ".0") else s
}

# x rounded to a multiple of 10^k (k >= 1) on its exact decimal digits, half to even, as the nearest double: the
# three steps of the validator's fixed() at a negative decimal (Python's round(x, -k) rounds the double's exact
# decimal value half to even and returns the nearest double to the result; "%.0f" then prints that double's
# digits). The digits above the place are split from those below it (the integer digits of |x| from sprintf,
# exact: floor(|x|) is the whole part of the double, which sprintf writes as digits), the lower digits compared
# against 5 followed by zeros (a fractional part of |x| counts above zero), a tie resolved to the even upper
# digit, and the rounded digits followed by zeros read as the nearest double by vfy_nearest (digit vectors, the
# correctly rounded reading); the digit comparisons decide every step, and the engine's reader of decimal text
# is not called -- the engine's round() is called in one place, vfy_nearest's hint, where it proposes a bracket
# that the same digit comparisons check before it is used
vfy_round_pow10 <- function(x, k) {
  x <- as.numeric(x); k <- as.integer(k)
  if (!is.finite(x) || x == 0) return(x)
  a <- abs(x)
  I <- sprintf("%.0f", floor(a))
  frac_pos <- a != floor(a)
  n <- nchar(I)
  if (n <= k) { hi <- "0"; lo <- I } else { hi <- substr(I, 1L, n - k); lo <- substr(I, n - k + 1L, n) }
  lo <- paste0(strrep("0", k - nchar(lo)), lo)
  cmp <- vfy_big_cmp(lo, paste0("5", strrep("0", k - 1L)))
  up <- cmp > 0 || (cmp == 0 && frac_pos) || (cmp == 0 && (as.integer(substr(hi, nchar(hi), nchar(hi))) %% 2L == 1L))
  if (up) hi <- vfy_big_add(hi, "1")
  v <- vfy_nearest(paste0(hi, strrep("0", k)))
  if (x < 0) -v else v
}

# the value printed at dec decimals (sprintf, required exact at the asked width and checked by the selftest on the
# listed doubles), the signed zero folded; at a
# negative dec -- the place of the last digit of an exponent print, 1e5 at -5 -- the value rounded to that power
# of ten (vfy_round_pow10) and printed with no decimals: the validator's fixed()
vfy_fixed <- function(dec, x) {
  dec <- as.integer(dec)
  s <- if (dec < 0) sprintf("%.0f", vfy_round_pow10(x, -dec)) else sprintf("%.*f", dec, x)
  if (grepl("^-[0.]*$", s, perl = TRUE)) s <- substring(s, 2)   # a signed zero, every digit 0, folded
  s
}

# a decimal string (plain or with an exponent) as sign, digits (no leading zeros; "0" for zero) and the
# power of ten of its last digit: value = (-1)^neg * digits * 10^e. The exponent is read digit by digit into a
# double (the engine's reader of decimal text is not called), an exponent of more than 15 digits after its
# leading zeros as 10^15 with its sign -- every such value lies beyond the range of a double, and vfy_nearest
# reads it as Inf or 0 by the sign of the exponent before any digit vector is built -- so "1e2147483648" and
# "1e99999999999" read as Python's float() reads them, Inf and (with a minus) 0, and no exponent is NA
vfy_dec_norm <- function(s) {
  s <- vfy_trim(s)
  neg <- startsWith(s, "-")
  s <- sub("^[-+]", "", s)
  m <- regmatches(s, regexec("^([0-9]*)(?:\\.([0-9]*))?(?:[eE]([-+]?[0-9]+))?$", s, perl = TRUE))[[1]]
  if (length(m) == 0) stop("vfy_dec_norm: not a decimal string: ", s)
  int <- m[2]; frac <- m[3]
  ex <- 0
  if (nzchar(m[4])) {
    xs <- if (startsWith(m[4], "-")) -1 else 1
    xd <- sub("^0+", "", sub("^[-+]", "", m[4]))
    if (nchar(xd) > 15L) {
      ex <- xs * 1e15
    } else {
      for (d in utf8ToInt(xd) - 48L) ex <- ex * 10 + d
      ex <- xs * ex
    }
  }
  digits <- sub("^0+", "", paste0(int, frac))
  e <- ex - nchar(frac)
  if (!nzchar(digits)) { digits <- "0"; neg <- FALSE }
  list(neg = neg, digits = digits, e = e)
}

# ---------------------------------------------------------------- reading a decimal string
# a*10^-pa against b*10^-pb on digit vectors (a, b whole numbers as digits): -1, 0, 1
vfy_scaled_cmp <- function(a, pa, b, pb) {
  p <- max(pa, pb)
  a <- c(a, integer(p - pa)); b <- c(b, integer(p - pb))
  n <- max(length(a), length(b))
  vfy_digits_cmp(c(integer(n - length(a)), a), c(integer(n - length(b)), b))
}
# a*10^-pa + b*10^-pb as a digit vector at max(pa, pb) fractional digits
vfy_scaled_add <- function(a, pa, b, pb) {
  p <- max(pa, pb)
  a <- c(a, integer(p - pa)); b <- c(b, integer(p - pb))
  n <- max(length(a), length(b))
  vfy_digits_add(c(integer(n - length(a)), a), c(integer(n - length(b)), b))
}

# the double nearest a decimal string, decided on digit vectors alone -- the correctly rounded reading Python's
# float() gives, never the engine's reader of decimal text (as.numeric): the string's digits D and the power of
# ten e of its last digit (vfy_dec_norm) make the target T = D * 10^e as a digit vector; a candidate double is
# built exactly as base + m * u -- base 2^k and u = 2^(k-52) for a normal double with 2^k <= T < 2^(k+1), base 0
# and u = 2^-1074 for a subnormal -- and compared with T through its exact decimal expansion (sprintf("%.*f", p,
# x), the one primitive); k is found by bisection over the powers of two, then the largest m with base + m * u
# <= T by bisection over 0 .. 2^52 (52 steps), then the nearer of that double and the next one up, decided on
# T against their midpoint (the double plus half a unit, as digits), a tie to the even mantissa. Below half
# the smallest subnormal the reading is 0; at or above the midpoint between the largest double and 2^1024
# it is Inf; a string with no nonzero digit is 0. NaN, Inf and -Inf by name. The range rule is applied first
# on the power of ten of the first digit, E10 = length(D) - 1 + e, before any digit vector is built: at E10 >=
# 309 the target is above the overflow midpoint (Inf, with the sign); at E10 <= -325 it is below half the
# smallest subnormal (0) -- so an exponent far beyond the range ("1e2147483648", "1e-99999999999") reads as
# Python's float() reads it with no digit vector of that length. With hint = TRUE the bisection over m opens on
# a bracket of seven candidates around the double the first 17 digits approximate (that approximation is
# engine arithmetic on the digits, a product with a power of ten and the engine's round(), and decides nothing:
# the bracket's ends are checked by the same exact comparisons, and where they do not enclose T the bisection
# runs over 0 .. 2^52 as with hint = FALSE); the selftest pins the two paths equal.
# the four digit vectors every reading compares against: 2^1024 - 2^970 (the overflow midpoint), 2^-1074, 2^-1075
# (at 1075 fractional digits) and 2^-1022
VFY_DBL_TOP <- vfy_scaled_add(vfy_exact_digits(2^1023, 0L), 0L, vfy_exact_digits(2^1023 - 2^970, 0L), 0L)
VFY_DBL_TINY <- vfy_exact_digits(2^-1074, 1074L)
VFY_DBL_TINY_HALF <- vfy_digits_scale(VFY_DBL_TINY, 5L)
VFY_DBL_MINNORM <- vfy_exact_digits(2^-1022, 1022L)
vfy_nearest <- function(s, hint = TRUE) {
  s <- vfy_trim(as.character(s))
  if (s %in% c("NaN", "nan")) return(NaN)
  if (s %in% c("Inf", "inf", "+Inf", "+inf", "Infinity")) return(Inf)
  if (s %in% c("-Inf", "-inf", "-Infinity")) return(-Inf)
  N <- vfy_dec_norm(s)
  if (N$digits == "0") return(0)
  sgn <- function(v) if (N$neg) -v else v
  D <- as.integer(strsplit(N$digits, "")[[1]]); e <- N$e
  E10 <- length(D) - 1 + e                                        # T lies in [10^E10, 10^(E10 + 1))
  if (E10 >= 309) return(sgn(Inf))                                # above the overflow midpoint, whatever the digits
  if (E10 <= -325) return(0)                                      # below half the smallest subnormal
  e <- as.integer(e)
  if (e >= 0) { Td <- c(D, integer(e)); pT <- 0L } else { Td <- D; pT <- -e }
  cmp_x <- function(x, px) vfy_scaled_cmp(Td, pT, vfy_exact_digits(x, px), px)   # T against the double x
  # at or above the midpoint between the largest double and 2^1024 (2^1024 - 2^970): Inf
  if (vfy_scaled_cmp(Td, pT, VFY_DBL_TOP, 0L) >= 0L) return(sgn(Inf))
  if (vfy_scaled_cmp(Td, pT, VFY_DBL_TINY, 1074L) < 0L) {         # below the smallest subnormal: 0 or 2^-1074
    return(if (vfy_scaled_cmp(Td, pT, VFY_DBL_TINY_HALF, 1075L) > 0L) sgn(2^-1074) else 0)
  }
  if (vfy_scaled_cmp(Td, pT, VFY_DBL_MINNORM, 1022L) < 0L) {
    base <- 0; u <- 2^-1074; p <- 1074L; k <- -1075L
  } else {
    k_lo <- max(-1022L, as.integer(floor(E10 * log2(10))) - 1L)
    k_hi <- min(1023L, as.integer(floor((E10 + 1) * log2(10))) + 1L)
    while (k_lo < k_hi) {                                         # the largest k with 2^k <= T
      k <- (k_lo + k_hi + 1L) %/% 2L
      if (cmp_x(2^k, max(0L, -k)) >= 0L) k_lo <- k else k_hi <- k - 1L
    }
    k <- k_lo; base <- 2^k; u <- 2^(k - 52); p <- max(0L, 52L - k)
  }
  m_lo <- 0; m_hi <- 2^52                                         # base + m_lo * u <= T < base + m_hi * u
  if (hint) {
    n17 <- min(17L, length(D)); x0 <- 0
    for (d in D[seq_len(n17)]) x0 <- x0 * 10 + d
    x0 <- x0 * 10^(e + length(D) - n17)
    if (is.finite(x0) && x0 > 0) {
      m0 <- round((x0 - base) / u)
      a <- max(0, m0 - 3); b <- min(2^52, m0 + 4)
      if (is.finite(m0) && a < b && cmp_x(base + a * u, p) >= 0L && (b == 2^52 || cmp_x(base + b * u, p) < 0L)) {
        m_lo <- a; m_hi <- b
      }
    }
  }
  while (m_hi - m_lo > 1) {
    m <- floor((m_lo + m_hi) / 2)
    if (cmp_x(base + m * u, p) >= 0L) m_lo <- m else m_hi <- m
  }
  lo <- base + m_lo * u
  hi <- if (k == 1023L && m_hi == 2^52) Inf else base + m_hi * u
  half <- vfy_digits_scale(vfy_exact_digits(u, p + 1L), 5L)      # u / 2 at p + 2 fractional digits
  mid <- vfy_scaled_add(vfy_exact_digits(lo, p), p, half, p + 2L)
  c0 <- vfy_scaled_cmp(Td, pT, mid, p + 2L)
  sgn(if (c0 > 0L || (c0 == 0L && m_lo %% 2 == 1)) hi else lo)
}

# a text as the number it states, through vfy_nearest: NaN, Inf and -Inf by name, a decimal string (an optional
# sign, digits with an optional point, an optional exponent) as the nearest double, anything else NA
vfy_num_text <- function(s) {
  if (is.null(s) || length(s) != 1 || is.na(s)) return(NA_real_)
  s <- vfy_trim(as.character(s))
  if (s %in% c("NaN", "Inf", "-Inf", "+Inf")) return(vfy_nearest(s))
  if (!grepl("^[-+]?(?:[0-9]+\\.?[0-9]*|\\.[0-9]+)(?:[eE][-+]?[0-9]+)?$", s, perl = TRUE)) return(NA_real_)
  vfy_nearest(s)
}

vfy_big_strip <- function(s) { s <- sub("^0+", "", s); if (nzchar(s)) s else "0" }

vfy_big_cmp <- function(a, b) {
  a <- vfy_big_strip(a); b <- vfy_big_strip(b)
  if (nchar(a) != nchar(b)) return(sign(nchar(a) - nchar(b)))
  if (a == b) 0 else if (a > b) 1 else -1
}

# the digit string padded on the left with zeros to n digits, as a vector of digits
vfy_big_pad <- function(s, n) as.integer(strsplit(paste0(strrep("0", n - nchar(s)), s), "")[[1]])

vfy_big_add <- function(a, b) {
  n <- max(nchar(a), nchar(b))
  x <- vfy_big_pad(a, n); y <- vfy_big_pad(b, n)
  out <- integer(n); carry <- 0L
  for (i in n:1) { s <- x[i] + y[i] + carry; out[i] <- s %% 10L; carry <- s %/% 10L }
  vfy_big_strip(paste0(if (carry) "1" else "", paste(out, collapse = "")))
}

vfy_big_sub <- function(a, b) {   # a >= b
  n <- max(nchar(a), nchar(b))
  x <- vfy_big_pad(a, n); y <- vfy_big_pad(b, n)
  out <- integer(n); borrow <- 0L
  for (i in n:1) { s <- x[i] - y[i] - borrow; if (s < 0) { s <- s + 10L; borrow <- 1L } else borrow <- 0L; out[i] <- s }
  vfy_big_strip(paste(out, collapse = ""))
}

# |A - B| <= 5 * 10^-(dec + 1), exactly, on the decimal strings sa and sb
vfy_dec_gap_le_half <- function(sa, sb, dec) {
  A <- vfy_dec_norm(sa); B <- vfy_dec_norm(sb)
  e0 <- min(A$e, B$e, -(as.integer(dec) + 1L))
  da <- paste0(A$digits, strrep("0", A$e - e0))
  db <- paste0(B$digits, strrep("0", B$e - e0))
  thr <- paste0("5", strrep("0", -(as.integer(dec) + 1L) - e0))
  mag <- if (A$neg == B$neg) { if (vfy_big_cmp(da, db) >= 0) vfy_big_sub(da, db) else vfy_big_sub(db, da) } else vfy_big_add(da, db)
  vfy_big_cmp(mag, thr) <= 0
}

# the value truncated toward zero at `dec` decimals, on its shortest read-back digits, as a plain string
vfy_trunc_str <- function(x, dec) {
  N <- vfy_dec_norm(vfy_repr(x)); d <- N$digits; e <- N$e; dec <- as.integer(dec)
  if (e >= 0) { int <- paste0(d, strrep("0", e)); frac <- "" } else {
    k <- -e
    if (nchar(d) <= k) d <- paste0(strrep("0", k - nchar(d) + 1L), d)
    int <- substr(d, 1L, nchar(d) - k); frac <- substr(d, nchar(d) - k + 1L, nchar(d))
  }
  int <- vfy_big_strip(int)
  if (dec >= 0) {
    frac <- substr(paste0(frac, strrep("0", dec)), 1L, dec)
    s <- if (dec > 0) paste0(int, ".", frac) else int
  } else {
    k <- -dec
    s <- if (nchar(int) <= k) "0" else paste0(substr(int, 1L, nchar(int) - k), strrep("0", k))
  }
  if (N$neg && grepl("[1-9]", s, perl = TRUE)) s <- paste0("-", s)
  s
}

# ---------------------------------------------------------------- reading a printed token
vfy_hedged <- function(t) grepl("^(about|roughly|around|approximately|nearly)\\s*", vfy_trim(t), ignore.case = TRUE, perl = TRUE)

# a glyph replaced byte for byte (useBytes: the pattern is never translated to the session's native encoding,
# so a C locale reads the UTF-8 glyphs as a UTF-8 locale does), the result declared UTF-8 again
vfy_gsub_glyph <- function(g, repl, x) vfy_utf8(gsub(g, repl, x, fixed = TRUE, useBytes = TRUE))

vfy_glyph_normal <- function(t) {
  for (g in VFY_DASHES) t <- vfy_gsub_glyph(g, "-", t)
  gsub("(?<![0-9.])\\.(?=[0-9])", "0.", t, perl = TRUE)
}

vfy_class_of <- function(token, cls) {
  cls <- if (is.null(cls) || is.na(cls) || !nzchar(cls)) "plain" else cls
  t <- if (is.null(token) || (length(token) == 1 && is.na(token))) "" else vfy_utf8(as.character(token))
  if (cls == "leading-zero") t <- vfy_glyph_normal(t)
  c <- switch(cls, "sign-glyph" = "jpe-sign-glyph", "leading-zero" = "plain", cls)
  if (c == "plain" && vfy_hedged(t)) c <- "prose-approx"
  list(text = t, cls = c)
}

# the validator's plain reader on one printed number: value and decimals, or NULL; the value is the double
# nearest the digits (vfy_nearest, decided on digit vectors: the reading Python's float() gives), never the
# engine's as.numeric
vfy_read_plain <- function(t) {
  u <- vfy_trim(t)
  for (g in VFY_MARKS) u <- vfy_gsub_glyph(g, "*", u)
  u <- vfy_gsub_glyph("\u2212", "-", u)
  pat <- "^[({\\[]?\\s*-?\\s*\\$?(?:[0-9][0-9,]*(?:\\.[0-9]+|\\.(?=[eE]))?|\\.[0-9]+)(?:[eE][-+]?[0-9]{1,2})?\\s*%?\\s*\\**[)}\\]]?\\**$"
  if (!grepl(pat, u, perl = TRUE)) return(NULL)
  u <- gsub("[(){}\\[\\]$%,\\s*]", "", u, perl = TRUE)
  val <- vfy_nearest(u)
  parts <- strsplit(u, "[eE]")[[1]]
  mant <- parts[1]
  dec <- if (grepl(".", mant, fixed = TRUE)) nchar(sub("^[^.]*\\.", "", mant)) else 0L
  if (length(parts) > 1) dec <- dec - as.integer(parts[2])
  list(val = val, dec = as.integer(dec), text = t)
}

# the readings of a token under this module's class: list(val, dec, text, cls) or NULL
vfy_parse_token <- function(token, cls = "plain") {
  k <- vfy_class_of(token, cls)
  s <- vfy_trim(k$text)
  if (k$cls == "prose-approx") s <- vfy_trim(sub("^(about|roughly|around|approximately|nearly)\\s*", "", s, ignore.case = TRUE, perl = TRUE))
  if (k$cls %in% c("en-dash", "en-dash-minus")) {
    s <- sub(paste0("^\\s*[", paste(VFY_DASHES, collapse = ""), "]\\s*"), "-", s, perl = TRUE)
  } else if (k$cls == "jpe-sign-glyph") {
    s <- sub("^[^0-9.(\\[]+(?=[0-9.])", "-", s, perl = TRUE)
  } else if (!(k$cls %in% c("plain", "prose-approx", "printconv:truncation", "two-step-rounding"))) {
    return(NULL)                 # percent-as-fraction, unit-word-stripped, the flag:, reason: and recorded-status classes, token-reading (the value of record is the recorded printed_parsed, never the print): the python step reads them
  }
  r <- vfy_read_plain(s)
  if (is.null(r)) return(NULL)
  list(val = r$val, dec = r$dec, text = s, cls = k$cls)
}

# a port value this module compares: one number (NaN, Inf and -Inf included) or a range list(min, max)
vfy_port_ok <- function(x) vfy_is_num(x) || vfy_is_range(x)

vfy_sign_flip <- function(r, val) !isTRUE(val == 0) && !isTRUE(r == 0) && (isTRUE(r > 0) != isTRUE(val > 0))

vfy_se_port_own <- function(method) {
  if (!is.character(method) || length(method) != 1 || is.na(method) || !nzchar(method)) return(FALSE)
  head <- vfy_trim(strsplit(method, ":", fixed = TRUE)[[1]][1])    # the head's ends stripped of the whitespace table, as the validator's se_method_port_own strips them; the :<detail> is read as written
  if (head %in% c("printed", "regression", "cluster", "robust", "delta-on-printed", "t-stat")) return(FALSE)
  if (head %in% c("mc", "monte-carlo", "bootstrap", "seed", "posterior")) return(TRUE)
  excluded <- c("printed", "regression", "cluster", "robust", "delta-on-printed", "t-stat")
  for (fam in c("monte-carlo", "mcse", "mc", "bootstrap", "seed", "posterior")) {
    if (startsWith(head, paste0(fam, "-"))) {
      suffix <- substring(head, nchar(fam) + 2L)
      if (!nzchar(suffix)) return(FALSE)
      return(!any(suffix == excluded | startsWith(suffix, paste0(excluded, "-"))))
    }
  }
  FALSE
}

# the sweep count a reproduced_se_n states, as the text the port-mc-3se detail names: a whole number of one or
# more -- a string of ASCII digits ("400", "9007199254740993") carried as its digits (leading zeros dropped: the
# whole number of the digits, above 2^53 too), a number or a numeric string with a fraction or an exponent (400,
# 400.0, "400.0", "4e2") as the digits of the whole number the double holds, or the leading word of a
# description ("3 seeds" -> "3") -- else NULL (empty, a description without a leading count, a negative or zero
# count, a count that is not whole, digits that are not ASCII); nothing is refused on it
vfy_se_sweep_count <- function(n) {
  if (is.null(n) || length(n) != 1 || is.logical(n)) return(NULL)
  if (is.numeric(n)) { if (!is.finite(n) || n != floor(n) || n < 1) return(NULL); return(sprintf("%.0f", n)) }
  if (!is.character(n) || is.na(n)) return(NULL)
  s <- vfy_trim(vfy_utf8(n))                   # the field's ends stripped of the whitespace table, as the validator's count readers strip them
  if (!nzchar(s)) return(NULL)
  digits_of <- function(w) { w <- sub("^0+", "", w); if (nzchar(w)) w else NULL }   # "0" is no count
  if (vfy_ascii_digits(s)) return(digits_of(s))
  if (grepl("^[-+]?(?:[0-9]+\\.?[0-9]*|\\.[0-9]+)(?:[eE][-+]?[0-9]+)?$", s, perl = TRUE)) {
    v <- vfy_nearest(s)
    return(if (is.finite(v) && v == floor(v) && v >= 1) sprintf("%.0f", v) else NULL)
  }
  first <- strsplit(s, " ", fixed = TRUE)[[1]][1]
  if (vfy_ascii_digits(first)) digits_of(first) else NULL
}

# a non-empty string of ASCII digits and nothing else (a regex `$` would admit a line break after the digits)
vfy_ascii_digits <- function(w) is.character(w) && length(w) == 1 && !is.na(w) && nzchar(w) && !grepl("[^0-9]", w, perl = TRUE)

# the article's own replication count a reproduced_se_method token's `:<detail>` states as the word
# `paper-n-<m>`, one rule in every language: the detail's words are separated by `.` or `_`; exactly one of them
# opens with `paper-n-`; it is the last word, with nothing after it to the end of the detail; its remainder is
# ASCII digits and nothing else. Two such words, digits that are not ASCII, a line break after the digits, a
# point, an underscore or a letter after them (`paper-n-1.5`, `paper-n-1_000`, `paper-n-2.5e3`) read as no
# count -> the digits as text, the leading zeros dropped (the whole number they spell; "0" kept), or NULL
vfy_se_paper_count <- function(method) {
  if (!is.character(method) || length(method) != 1 || is.na(method) || !grepl(":", method, fixed = TRUE)) return(NULL)
  detail <- vfy_utf8(sub("^[^:]*:", "", method))
  words <- strsplit(detail, "[._]+")[[1]]
  hits <- which(startsWith(words, "paper-n-"))
  if (length(hits) != 1L || hits != length(words)) return(NULL)
  w <- words[hits]
  if (!endsWith(detail, w)) return(NULL)
  v <- substring(w, nchar("paper-n-") + 1L)
  if (!vfy_ascii_digits(v)) return(NULL)
  v <- sub("^0+(?=.)", "", v, perl = TRUE)    # the whole number the digits spell: leading zeros dropped, "0" kept
  v
}

# the port's own error usable for the port-mc-3se leg: list(se, why, paper_n); the error is the port's own alone (the
# Database README's row); paper_n is the article's count the method's detail states (vfy_se_paper_count), named on
# the leg line, or NULL; se_n is read by the leg line only
vfy_port_se <- function(se, se_method, val, se_n = NULL) {
  if (is.character(se) && length(se) == 1 && !is.na(se) && se == "pending") return(list(se = NULL, why = "reproduced_se is pending"))
  if (!vfy_is_num(se) || is.nan(se)) return(list(se = NULL, why = "reproduced_se is not a number"))
  if (se <= 0) return(list(se = NULL, why = "reproduced_se is zero or negative"))
  if (!vfy_se_port_own(se_method)) return(list(se = NULL, why = sprintf("reproduced_se_method %s is not the port's own resampling error", vfy_pyrepr(if (is.null(se_method)) "" else se_method))))
  if (!is.null(val) && abs(se) >= abs(val)) return(list(se = NULL, why = "reproduced_se at or above the magnitude of the printed value"))
  list(se = se, why = NULL, paper_n = vfy_se_paper_count(se_method))
}

# the count the port-mc-3se detail names: the whole number se_n states, else the words `count not stated`
vfy_se_sweep_name <- function(se_n) {
  n <- vfy_se_sweep_count(se_n)
  if (is.null(n)) "count not stated" else n
}

# one numeric leg on a read token: list(ok, detail); a port value that is not finite meets no leg
vfy_leg <- function(leg, r, val, d, as_read, se = NULL, se_method = NULL, se_n = NULL) {
  if (is.nan(r)) return(list(ok = FALSE, detail = sprintf("%s: the port value NaN is not a number and meets no numeric leg", leg)))
  if (vfy_sign_flip(r, val)) {
    return(list(ok = FALSE, detail = sprintf("%s: the port value %s is of the opposite sign to the print %s: a sign flip meets no numeric leg", leg, vfy_repr(r), as_read)))
  }
  fin <- is.finite(r)
  if (leg == "half-unit") {
    ok <- fin && (vfy_fixed(d, r) == vfy_fixed(d, val) || vfy_dec_gap_le_half(vfy_repr(r), vfy_repr(val), d))
    return(list(ok = ok, detail = sprintf("half-unit at %d decimal(s) against %s", d, as_read)))
  }
  if (leg == "printed-truncation") {
    return(list(ok = fin && vfy_trunc_str(r, d) == vfy_fixed(d, val), detail = sprintf("printed-truncation at %d decimal(s) against %s", d, as_read)))
  }
  if (leg == "relative-0.1pct") {
    if (val == 0) return(list(ok = isTRUE(r == 0), detail = "relative-0.1pct against a printed zero"))
    return(list(ok = fin && abs(r - val) / abs(val) <= 0.001, detail = sprintf("relative-0.1pct: |%s - %s| / |%s|", vfy_repr(r), as_read, as_read)))
  }
  if (leg == "prose-approx") {
    unit <- 10^(-d)
    return(list(ok = fin && abs(r - val) <= unit * (1 + 1e-9), detail = sprintf("prose-approx: within %s of %s", vfy_frepr(unit), as_read)))
  }
  if (leg == "port-mc-3se") {
    p <- vfy_port_se(se, se_method, val, se_n)
    if (is.null(p$se)) return(list(ok = FALSE, detail = paste0("port-mc-3se refused: ", p$why)))
    paper <- if (is.null(p$paper_n)) "" else paste0(", paper-n ", p$paper_n)
    return(list(ok = fin && abs(r - val) <= 3 * p$se, detail = sprintf("port-mc-3se: |%s - %s| <= 3 x %s (reproduced_se_n %s%s)", vfy_repr(r), as_read, vfy_repr(p$se), vfy_se_sweep_name(se_n), paper)))
  }
  stop("vfy_leg: not a leg: ", leg)
}

# ---------------------------------------------------------------- the legs
# the print as the validator names it in a detail: the token's text; with the decimals given, the number of
# record at the token's own decimals, marked `(printed_parsed, read as recorded)` as the validator marks a
# recorded printed_parsed
vfy_as_read <- function(p, decimals) {
  if (is.null(decimals)) p$text else paste0(vfy_fixed(p$dec, p$val), " (printed_parsed, read as recorded)")
}

# the python step on a value or token this reader does not read: the arguments of a subcommand
vfy_py_args <- function(cmd, port_value, printed_token, decimals = NULL, cls = NULL, se = NULL, se_method = NULL, se_n = NULL) {
  args <- c(cmd, vfy_repr(port_value), vfy_utf8(as.character(printed_token)))
  if (!is.null(decimals)) args <- c(args, "--decimals", as.character(as.integer(decimals)))
  if (!is.null(cls)) args <- c(args, "--class", cls)
  if (!is.null(se)) args <- c(args, "--se", if (is.numeric(se)) vfy_repr(se) else as.character(se), "--se-method", if (is.null(se_method)) "" else as.character(se_method))
  if (!is.null(se_n) && length(se_n) == 1 && !is.na(se_n) && nzchar(as.character(se_n))) args <- c(args, "--se-n", if (is.numeric(se_n)) vfy_repr(se_n) else as.character(se_n))
  args
}

vfy_py_line <- function(r, head, what) {
  line <- grep(paste0("^", head, " "), r$lines, value = TRUE)
  if (r$status != 0 || !length(line)) stop(what, ": the python step failed: ", paste(r$lines, collapse = " | "))
  line[1]
}

verify_printed <- function(port_value, printed_token, decimals = NULL, cls = "plain") {
  if (!vfy_port_ok(port_value)) return(list(ok = FALSE, leg = NULL, detail = "the port value is not a number"))
  p <- if (vfy_is_range(port_value)) NULL else vfy_parse_token(printed_token, cls)
  if (is.null(p)) {   # a range, or a print this reader does not read: the python oracle decides
    line <- vfy_py_line(vfy_python(vfy_py_args("printed", port_value, printed_token, decimals, cls)), "PRINTED", "verify_printed")
    leg <- vfy_line_field(line, "leg", "detail")
    return(list(ok = isTRUE(vfy_py_flag(vfy_line_field(line, "ok", "leg"))), leg = if (leg == "-") NULL else leg, detail = vfy_line_field(line, "detail")))
  }
  d <- if (is.null(decimals)) p$dec else as.integer(decimals)
  as_read <- vfy_as_read(p, decimals)
  details <- character(0)
  for (leg in VFY_NUMERIC_LEGS) {
    if (leg == "prose-approx" && p$cls != "prose-approx") next
    x <- vfy_leg(leg, port_value, p$val, d, as_read)
    if (isTRUE(x$ok)) return(list(ok = TRUE, leg = leg, detail = vfy_one_line(x$detail)))
    details <- c(details, x$detail)
  }
  list(ok = FALSE, leg = NULL, detail = vfy_one_line(paste(details, collapse = "; ")))
}

# whether a print can state a bound: TRUE where it holds a character outside the number characters (digits, the point,
# the comma, plus, hyphen-minus, the minus and dash glyphs of the token rule, the whitespace of the table, percent, per
# mille, round and square brackets, a slash) -- an operator phrase needs a letter or a relation glyph, so a token of
# number characters alone reads no bound and the python step is not asked (this module's own rule; the validator's
# bound reader returns none on every such token)
vfy_bound_possible <- function(token) {
  cps <- utf8ToInt(vfy_utf8(as.character(token)))
  if (length(cps) == 0L) return(FALSE)
  num <- c(48:57, 46L, 44L, 43L, 45L, 37L, 40L, 41L, 91L, 93L, 47L, 8240L, 8722L, 8208L, 8209L, 8210L, 8211L, 8212L, 8213L, 727L, 65123L, 65293L, 32L, 9L, 160L, 8201L, 8239L, 8194L, 8195L, 12288L)
  any(!(cps %in% num))
}

verify_bound <- function(port_value, printed_text) {
  if (!vfy_is_num(port_value)) return(list(ok = FALSE, parsed = "-", detail = "bound: the port value is not a number"))
  line <- vfy_py_line(vfy_python(c("bound", vfy_repr(port_value), vfy_utf8(as.character(printed_text)))), "BOUND", "verify_bound")
  list(ok = vfy_py_flag(vfy_line_field(line, "ok", "parsed")), parsed = vfy_line_field(line, "parsed", "detail"),
       detail = vfy_line_field(line, "detail"))
}

verify_mc <- function(port_value, printed_token, se, se_method, se_n = NULL) {
  if (!vfy_port_ok(port_value)) return(list(ok = FALSE, leg = "port-mc-3se", detail = "the port value is not a number"))
  p <- if (vfy_is_range(port_value)) NULL else vfy_parse_token(printed_token, "plain")
  if (is.null(p)) {
    line <- vfy_py_line(vfy_python(vfy_py_args("mc", port_value, printed_token, se = se, se_method = se_method, se_n = se_n)), "MC", "verify_mc")
    return(list(ok = isTRUE(vfy_py_flag(vfy_line_field(line, "ok", "leg"))), leg = "port-mc-3se", detail = vfy_line_field(line, "detail")))
  }
  x <- vfy_leg("port-mc-3se", port_value, p$val, p$dec, p$text, se, se_method, se_n)
  list(ok = isTRUE(x$ok), leg = "port-mc-3se", detail = vfy_one_line(x$detail))
}

vfy_compare_python <- function(port_value, printed_token, decimals, cls, se, se_method, se_n = NULL) {
  line <- vfy_py_line(vfy_python(vfy_py_args("compare", port_value, printed_token, decimals, cls, se, se_method, se_n)), "COMPARE", "verify_compare")
  list(status = vfy_line_field(line, "status", "leg"), leg = vfy_line_field(line, "leg", "parsed"),
       parsed = vfy_line_field(line, "parsed", "decimals"), decimals = vfy_line_field(line, "decimals", "detail"),
       detail = vfy_line_field(line, "detail"))
}

verify_compare <- function(port_value, printed_token, decimals = NULL, cls = "plain", se = NULL, se_method = NULL, se_n = NULL) {
  if (!vfy_port_ok(port_value)) return(list(status = "DIFFERS", leg = "-", parsed = "-", detail = "the port value is not a number", decimals = "-"))
  p <- if (vfy_is_range(port_value)) NULL else vfy_parse_token(printed_token, cls)
  if (is.null(p)) {   # a range, a bound, or a print this reader does not read: the python oracle decides
    x <- vfy_compare_python(port_value, printed_token, decimals, cls, se, se_method, se_n)
    return(list(status = x$status, leg = x$leg, parsed = x$parsed, detail = x$detail, decimals = x$decimals))
  }
  d <- if (is.null(decimals)) p$dec else as.integer(decimals)
  as_read <- vfy_as_read(p, decimals)
  parsed <- vfy_repr(p$val)
  details <- character(0)
  for (leg in VFY_COMPARE_LEGS) {
    if (leg == "bound") {
      # the last leg, after every numeric leg on the number read: the bound the print states (the python step's
      # read_bound), skipped where the print states none -- a token read as a number under sign-glyph (`<1` as -1)
      # can state one
      # the python step is asked only where the print can state one: a token of number characters alone (digits,
      # the point, the comma, plus, hyphen-minus, the minus and dash glyphs, the table's whitespace, percent, per
      # mille, brackets, a slash) names no operator phrase and reads no bound (vfy_bound_possible)
      if (!vfy_bound_possible(printed_token)) next
      x <- verify_bound(port_value, printed_token)
      if (is.na(x$ok)) next
      if (isTRUE(x$ok)) return(list(status = "REPRODUCED", leg = leg, parsed = parsed, detail = vfy_one_line(x$detail), decimals = as.character(d)))
      details <- c(details, x$detail)
      next
    }
    if (leg == "port-mc-3se" && is.null(se)) next
    if (leg == "prose-approx" && p$cls != "prose-approx") next
    x <- vfy_leg(leg, port_value, p$val, d, as_read, se, se_method, se_n)
    if (isTRUE(x$ok)) return(list(status = "REPRODUCED", leg = leg, parsed = parsed, detail = vfy_one_line(x$detail), decimals = as.character(d)))
    details <- c(details, x$detail)
  }
  list(status = "DIFFERS", leg = "-", parsed = parsed, detail = vfy_one_line(paste(details, collapse = "; ")), decimals = as.character(d))
}

# ---------------------------------------------------------------- the lines
# the Unicode whitespace characters outside ASCII (the Basic Multilingual Plane's: NEL, the no-break space, the
# Ogham space mark, the en quad to the hair space, the line and paragraph separators, the narrow no-break
# space, the medium mathematical space, the ideographic space): a run of them is one space in a detail, as a
# run of ASCII whitespace is, and a printed token that carries one is quoted with \uXXXX; then every character
# a bare token may not carry beyond those, the control characters, `"`, `\` and DEL: the format characters of
# the plane listed here (the soft hyphen, the Arabic letter mark, the Mongolian vowel separator, the zero-width
# and directional marks, the word joiner and its neighbours, the byte order mark, the interlinear annotation
# characters) -- the one table of every language's serialiser, as code points; the plane's other format
# characters (the Arabic number signs U+0600-U+0605, U+06DD, U+070F, U+0890, U+0891, U+08E2) and every character
# beyond the plane, the tag characters among them, are outside the table and stand bare
VFY_TOKEN_WHITESPACE <- c(0x85L, 0xA0L, 0x1680L, 0x2000L:0x200AL, 0x2028L, 0x2029L, 0x202FL, 0x205FL, 0x3000L)
VFY_TOKEN_ESCAPED <- c(VFY_TOKEN_WHITESPACE, 0xADL, 0x61CL, 0x180EL, 0x200BL:0x200FL, 0x202AL:0x202EL, 0x2060L:0x2064L,
                       0x2066L:0x206FL, 0xFEFFL, 0xFFF9L:0xFFFBL)

# the code points of a string (UTF-8 declared, so the same under every locale)
vfy_codepoints <- function(s) utf8ToInt(vfy_utf8(as.character(s)))

# the code points Python's repr escapes: the inclusive ranges the python step prints (`python3 -m tools.verify
# escaped`, the line `ESCAPED unicodedata=<version> n=<k> ranges=<start>-<end>,...` in lower-case hex; the characters
# whose str.isprintable() is false in the Python the step runs -- the categories Cc, Cf, Cs, Co, Cn, Zl, Zp and Zs
# other than U+0020), asked once, on the first call of vfy_pyrepr, and kept for the session: a two-column matrix
# (start, end)
.vfy_pyrepr_env <- new.env(parent = emptyenv())
vfy_pyrepr_table <- function() {
  if (!is.null(.vfy_pyrepr_env$table)) return(.vfy_pyrepr_env$table)
  line <- vfy_py_line(vfy_python("escaped"), "ESCAPED", "vfy_pyrepr")
  rows <- strsplit(strsplit(sub("^.* ranges=", "", line), ",", fixed = TRUE)[[1]], "-", fixed = TRUE)
  tab <- if (length(rows) && all(lengths(rows) == 2L)) cbind(strtoi(vapply(rows, `[`, "", 1L), 16L), strtoi(vapply(rows, `[`, "", 2L), 16L)) else matrix(NA_integer_, 0L, 2L)
  if (!grepl(" ranges=", line, fixed = TRUE) || nrow(tab) == 0L || anyNA(tab) || any(tab[, 1] > tab[, 2])) stop(sprintf("vfy_pyrepr: the python step printed no ranges <start>-<end> in hex: %s", substr(line, 1L, 80L)))
  .vfy_pyrepr_env$table <- tab
  tab
}

# a string as Python's repr writes it (the ledger validator's %r of a refused `reproduced_se_method` token): in single
# quotes, or in double quotes where the text holds a single quote and no double quote; a backslash doubled; a tab, a
# line feed and a carriage return as \t, \n, \r; a single quote inside single quotes as \'; every other code point
# of the table vfy_pyrepr_table (the characters Python's repr escapes: the controls, DEL, the C1 controls, the format,
# private-use and unassigned code points, the separators other than the space) as \xhh below U+0100, \uhhhh below
# U+10000 and \Uhhhhhhhh above, lower-case hex; every other character as it is
vfy_pyrepr <- function(s) {
  cps <- if (is.null(s) || length(s) == 0 || is.na(s[1])) integer(0) else vfy_codepoints(s)
  tab <- vfy_pyrepr_table()
  q <- if (any(cps == 39L) && !any(cps == 34L)) 34L else 39L
  out <- vapply(cps, function(cp) {
    if (cp == 92L) return("\\\\")
    if (cp == 10L) return("\\n")
    if (cp == 13L) return("\\r")
    if (cp == 9L) return("\\t")
    if (cp == 39L && q == 39L) return("\\'")
    if (any(tab[, 1] <= cp & cp <= tab[, 2])) return(if (cp < 256L) sprintf("\\x%02x", cp) else if (cp < 65536L) sprintf("\\u%04x", cp) else sprintf("\\U%08x", cp))
    intToUtf8(cp)
  }, "")
  vfy_utf8(paste0(intToUtf8(q), paste(out, collapse = ""), intToUtf8(q)))
}

# a string in JSON form: \\, \", \n, \t, \r, \b, \f by name, the other control characters and DEL as \u00XX,
# every character of VFY_TOKEN_ESCAPED as \uXXXX, every other character as it is
vfy_json_string <- function(s) {
  cps <- vfy_codepoints(s)
  named <- c("92" = "\\\\", "34" = "\\\"", "10" = "\\n", "9" = "\\t", "13" = "\\r", "8" = "\\b", "12" = "\\f")
  out <- vapply(cps, function(cp) {
    key <- as.character(cp)
    if (!is.na(named[key])) named[[key]]
    else if (cp < 32L || cp == 127L || cp %in% VFY_TOKEN_ESCAPED) sprintf("\\u%04x", cp)
    else intToUtf8(cp)
  }, "", USE.NAMES = FALSE)
  vfy_utf8(paste0("\"", paste(out, collapse = ""), "\""))
}

# a token field of a line: `-` when empty; bare when every character may stand bare -- printable ASCII other
# than `"` and `\` (so no space, no control character), or a non-ASCII character that is not in
# VFY_TOKEN_ESCAPED (the table alone decides: a format character it does not list stands bare) -- else in
# double quotes in JSON form (vfy_json_string), the one rule of every language
vfy_tok <- function(s) {
  if (is.null(s) || length(s) == 0 || is.na(s) || !nzchar(s)) return("-")
  s <- vfy_utf8(as.character(s))
  cps <- vfy_codepoints(s)
  bare <- ifelse(cps < 128L, cps > 32L & cps < 127L & cps != 34L & cps != 92L, !(cps %in% VFY_TOKEN_ESCAPED))
  if (all(bare)) s else vfy_json_string(s)
}

# a text's ends stripped of the module's whitespace table -- ASCII whitespace (the tab to the carriage return,
# the information separators U+001C to U+001F, the space) and VFY_TOKEN_WHITESPACE, the set Python's str.strip()
# strips -- on every field the readers compare: a printed token before any class reader looks at its first
# character (the sign-glyph class reads the leading non-digit run as the minus sign: a space of the table before
# the digits is no sign), the head of a reproduced_se_method token (vfy_se_port_own) and the text of a
# reproduced_se_n (vfy_se_sweep_count); the method's :<detail> and the class name are read as written
vfy_trim <- function(x) {
  if (is.null(x) || length(x) == 0 || is.na(x[1])) return("")
  cps <- vfy_codepoints(x)
  ws <- (cps >= 9L & cps <= 13L) | (cps >= 28L & cps <= 32L) | cps %in% VFY_TOKEN_WHITESPACE
  keep <- which(!ws)
  if (!length(keep)) return("")
  vfy_utf8(intToUtf8(cps[keep[1]:keep[length(keep)]]))
}

# the text on one line: every run of whitespace -- ASCII whitespace (the tab to the carriage return, the
# information separators U+001C to U+001F, the space) and VFY_TOKEN_WHITESPACE -- is one space, the ends trimmed
vfy_one_line <- function(x) {
  if (is.null(x) || length(x) == 0 || is.na(x[1])) return("")
  cps <- vfy_codepoints(x)
  if (!length(cps)) return("")
  ws <- (cps >= 9L & cps <= 13L) | (cps >= 28L & cps <= 32L) | cps %in% VFY_TOKEN_WHITESPACE
  cps[ws] <- 32L
  keep <- !ws | c(TRUE, !ws[-length(ws)])            # a run of whitespace keeps its first character
  s <- intToUtf8(cps[keep])
  vfy_utf8(sub("^ ", "", sub(" $", "", s)))
}

vfy_is_cell <- function(x) (is.data.frame(x) && nrow(x) == 1 && "value_id" %in% names(x)) || (is.list(x) && !is.data.frame(x) && !is.null(x$value_id))

vfy_cell_args <- function(cell, printed_token, decimals, cls, se, se_method, se_n) {
  g <- function(k) { v <- cell[[k]]; if (is.null(v) || length(v) == 0 || is.na(v)) "" else as.character(v) }
  pp <- g("printed_parsed"); ccls <- g("comparison_class"); if (!nzchar(ccls)) ccls <- "plain"
  if (!is.null(vfy_read_plain(pp))) {
    token <- pp; kls <- if (ccls == "prose-approx") "prose-approx" else "plain"
  } else {
    token <- if (nzchar(pp) && !is.na(verify_bound(0, pp)$ok)) pp else g("printed")
    kls <- if (ccls %in% c("bound", "token-reading", "two-step-rounding")) "plain" else ccls
  }
  if (!is.null(printed_token)) { token <- printed_token; kls <- if (is.null(cls)) "plain" else cls }
  pd <- suppressWarnings(as.integer(g("printed_decimals")))
  if (is.null(decimals) && !is.na(pd)) decimals <- pd
  cse <- vfy_num_text(g("reproduced_se"))
  if (is.null(se) && !is.na(cse)) {
    se <- cse
    if (is.null(se_method)) se_method <- g("reproduced_se_method")
    if (is.null(se_n) && nzchar(g("se_n"))) se_n <- g("se_n")
  }
  list(value_id = g("value_id"), token = token, decimals = decimals, cls = kls, se = se, se_method = se_method, se_n = se_n)
}

# the VERIFY-CELL line from its fields (the one grammar every language prints): PASS where the status is
# REPRODUCED, FAIL where it is DIFFERS, the status after the mark
vfy_cell_line <- function(value_id, status, leg, port_value, token, parsed, decimals, detail) {
  sprintf("VERIFY-CELL %s %s status=%s leg=%s port=%s printed=%s parsed=%s decimals=%s detail=%s", value_id, VFY_LINE_MARKS[[status]], status,
          if (is.null(leg) || !nzchar(leg)) "-" else leg, if (vfy_port_ok(port_value)) vfy_repr(port_value) else "-",
          vfy_tok(token), parsed, if (is.null(decimals)) "-" else as.character(decimals), vfy_one_line(detail))
}

# verify_compare, then the VERIFY-CELL line (PASS for REPRODUCED, FAIL for DIFFERS, with or without a cell row;
# a cell row's recorded status is not compared) -> the status
verify_cell <- function(value_id, port_value, printed_token = NULL, decimals = NULL, cls = "plain", se = NULL, se_method = NULL, out = NULL, se_n = NULL) {
  if (vfy_is_cell(value_id)) {
    a <- vfy_cell_args(value_id, printed_token, decimals, cls, se, se_method, se_n)
    value_id <- a$value_id; printed_token <- a$token; decimals <- a$decimals; cls <- a$cls; se <- a$se; se_method <- a$se_method; se_n <- a$se_n
  }
  x <- verify_compare(port_value, printed_token, decimals, cls, se, se_method, se_n)
  line <- vfy_cell_line(value_id, x$status, x$leg, port_value, printed_token, x$parsed, x$decimals, x$detail)
  verify_emit(NULL, line)
  if (!is.null(out)) verify_emit(out, line)
  x$status
}

vfy_na_reason_ok <- function(reason) {
  if (!is.character(reason) || length(reason) != 1 || is.na(reason)) return(FALSE)
  if (reason %in% VFY_NA_REASONS[1:4]) return(TRUE)
  if (!startsWith(reason, "NONRUNNABLE:")) return(FALSE)
  label <- substring(reason, nchar("NONRUNNABLE:") + 1L)
  if (label %in% c("PACKAGE-DATA-ABSENT", "PACKAGE-CODE-ABSENT", "COMPUTE-TOO-HIGH")) return(TRUE)
  startsWith(label, "SOFTWARE-UNAVAILABLE:") && grepl("^[a-z0-9][a-z0-9._+-]*$", substring(label, nchar("SOFTWARE-UNAVAILABLE:") + 1L), perl = TRUE)
}

verify_na <- function(value_id, reason, detail = "", out = NULL) {
  if (!vfy_na_reason_ok(reason)) stop(sprintf("verify_na: reason '%s' is not a token of the Database README: one of %s", if (is.null(reason)) "" else reason, paste(VFY_NA_REASONS, collapse = ", ")))
  line <- sprintf("VERIFY-NA %s reason=%s detail=%s", value_id, reason, vfy_one_line(detail))
  verify_emit(NULL, line)
  if (!is.null(out)) verify_emit(out, line)
  "NA"
}

# a line read back: list(kind, status, mark), or NULL where the line is neither this library's cell line (PASS |
# FAIL with status=REPRODUCED | DIFFERS, the mark being the status), a scaffold's pin line (CONFIRMED |
# CONTRADICTED with status=pin) nor an NA line; a bare status word reads as that status with no mark
vfy_line_read <- function(s) {
  if (s %in% VFY_STATUSES) return(list(kind = "status", status = s, mark = NA_character_))
  m <- regmatches(s, regexec("^VERIFY-CELL \\S+ (PASS|FAIL|CONFIRMED|CONTRADICTED) status=(\\S+) leg=", s, perl = TRUE))[[1]]
  if (length(m) == 3) {
    if (m[2] %in% VFY_LINE_MARKS && m[3] %in% names(VFY_LINE_MARKS) && VFY_LINE_MARKS[[m[3]]] == m[2]) return(list(kind = "CELL", status = m[3], mark = m[2]))
    if (m[2] %in% VFY_PIN_MARKS && m[3] == "pin") return(list(kind = "PIN", status = "pin", mark = m[2]))
    return(NULL)
  }
  if (grepl("^VERIFY-NA \\S+ reason=", s, perl = TRUE)) return(list(kind = "NA", status = "NA", mark = NA_character_))
  NULL
}

vfy_line_status <- function(s) { x <- vfy_line_read(s); if (is.null(x)) NA_character_ else x$status }

# the first line of <root>/.PIN when the file exists, read as bytes up to the first line feed with the ASCII
# spaces, tabs and carriage returns (32, 9, 13) stripped at both ends and nothing else (not a form feed, a
# vertical tab, U+00A0, U+3000, a NUL or a byte order mark) -- the one rule of the four readers, the same under
# every locale -- validated: the full 40-hex commit or the word unpinned; NULL where the file is absent (a
# directory of that name is no file) or the line is empty after the strip; a stop by name (VERIFY-PIN-INVALID) on any other line
vfy_read_pin_file <- function(root) {
  pin <- file.path(root, ".PIN")
  if (!file.exists(pin) || dir.exists(pin)) return(NULL)    # absent, or a directory of that name: no pin file
  raw <- readBin(pin, "raw", n = max(1L, file.size(pin)))
  nl <- which(raw == as.raw(10L))
  if (length(nl)) raw <- raw[seq_len(nl[1] - 1L)]
  ws <- raw %in% as.raw(c(32L, 9L, 13L))
  keep <- if (any(!ws)) seq(which(!ws)[1], max(which(!ws))) else integer(0)
  raw <- raw[keep]
  if (!length(raw)) return(NULL)
  txt <- if (any(raw == as.raw(0L))) NULL else rawToChar(raw)
  first <- if (is.null(txt) || !validUTF8(txt)) paste0("\\x", paste(as.character(raw), collapse = "\\x")) else vfy_utf8(txt)   # a NUL or bytes that are not UTF-8: named by their hex
  if (first == "unpinned" || grepl("^[0-9a-f]{40}$", first, perl = TRUE, useBytes = TRUE)) return(first)
  stop(sprintf("%s the first line of %s is '%s', neither the full 40-hex commit nor the word unpinned (ASCII spaces, tabs and carriage returns stripped at both ends, nothing else)", VFY_PIN_INVALID, pin, first), call. = FALSE)
}

# the library's pin: the 40-hex `git -C <root> rev-parse HEAD` where the root is a git checkout, else the first
# line of <root>/.PIN when that file exists (read and validated by vfy_read_pin_file: ASCII spaces, tabs and
# carriage returns stripped at both ends, nothing else; empty after that is unpinned; the full commit or the word
# unpinned; anything else stops by name), else `unpinned`; the root is the argument, else vfy_root()
verify_pin <- function(root = NULL) {
  if (is.null(root) || !nzchar(root)) root <- vfy_root()
  sha <- tryCatch(suppressWarnings(system2("git", c("-C", shQuote(root), "rev-parse", "HEAD"), stdout = TRUE, stderr = FALSE, timeout = 10)),
                  error = function(e) character(0))
  st <- attr(sha, "status")
  if ((is.null(st) || st == 0) && length(sha) >= 1 && grepl("^[0-9a-f]{40}$", trimws(sha[1]), perl = TRUE)) return(trimws(sha[1]))
  pin <- vfy_read_pin_file(root)
  if (is.null(pin)) "unpinned" else pin
}

# the counts of the lines (or a log file's lines, or bare statuses): reproduced= differs= from this library's
# cell lines, na= from the NA lines; a scaffold's pin lines are neither and are counted under pin=, written
# only where present
verify_verdict <- function(lines_or_cells, out = NULL) {
  items <- if (is.character(lines_or_cells) && length(lines_or_cells) == 1 && file.exists(lines_or_cells)) readLines(lines_or_cells, warn = FALSE, encoding = "UTF-8") else as.character(lines_or_cells)
  n <- c(reproduced = 0L, differs = 0L, na = 0L)
  pins <- 0L
  for (s in items) {
    x <- vfy_line_read(s)
    if (is.null(x)) next
    if (x$kind == "PIN") pins <- pins + 1L
    else if (x$status == "REPRODUCED") n[["reproduced"]] <- n[["reproduced"]] + 1L
    else if (x$status == "DIFFERS") n[["differs"]] <- n[["differs"]] + 1L
    else if (x$status == "NA") n[["na"]] <- n[["na"]] + 1L
  }
  line <- sprintf("VERIFY-VERDICT reproduced=%d differs=%d na=%d total=%d%s lib=%s at=%s", n[["reproduced"]], n[["differs"]], n[["na"]], sum(n), if (pins > 0L) sprintf(" pin=%d", pins) else "", verify_pin(), verify_utc())
  verify_emit(NULL, line)
  if (!is.null(out)) verify_emit(out, line)
  n
}

# ---------------------------------------------------------------- the ledger
verify_read_cells <- function(ledger_path, ids = NULL, exhibit = NULL, section = NULL) {
  tsv <- tempfile("verify_cells_", fileext = ".tsv")
  on.exit(unlink(tsv), add = TRUE)
  args <- c("read-cells", ledger_path)
  if (!is.null(ids)) args <- c(args, "--ids", ids)
  if (!is.null(exhibit)) args <- c(args, "--exhibit", exhibit)
  if (!is.null(section)) args <- c(args, "--section", section)
  args <- c(args, "--tsv", tsv)
  r <- vfy_python(args)
  ref <- grep("^REFUSED ", r$lines, value = TRUE)
  if (length(ref)) stop("verify_read_cells: ", sub("^REFUSED ", "", ref[1]))
  if (r$status != 0 || !length(grep("^CELLS ", r$lines))) stop("verify_read_cells: the python step failed: ", paste(r$lines, collapse = " | "))
  df <- read.delim(tsv, sep = "\t", quote = "", comment.char = "", stringsAsFactors = FALSE, colClasses = "character",
                   na.strings = character(0), encoding = "UTF-8", check.names = FALSE)
  df$reproduced_text <- df$reproduced
  df$reproduced <- vapply(df$reproduced_text, vfy_num_text, 0, USE.NAMES = FALSE)   # a range's JSON object reads NA
  df$printed_decimals <- suppressWarnings(as.integer(df$printed_decimals))
  df$appearance_index <- as.integer(df$appearance_index)
  df
}

# ---------------------------------------------------------------- the row-feeding smoke
# the SMOKE line from its counts (the one grammar every language prints)
vfy_smoke_line <- function(n, label = NULL) {
  sprintf("SMOKE %scells=%d reproduced=%d differs=%d na=%d stops=%d", if (is.null(label) || !nzchar(label)) "" else paste0(label, " "),
          n$cells, n$reproduced, n$differs, n$na, n$stops)
}

# every cell of a ledger through verify_cell with one stand-in port value (1 unless given): verify_read_cells
# -- a refused ledger prints `REFUSED [<label> ]<why>` and returns refused = TRUE with no SMOKE line; the python step
# failing on a ledger that is not refused is one stop under the value_id `-` -- then verify_cell(cells[i, ],
# port, out = out) on each row in the ledger's order, every error caught (tryCatch), printed as one line
# `SMOKE-STOP <value_id> error: <message>` (stdout, and `out` when given) and counted, and the SMOKE line
# closes the run: `SMOKE [<label> ]cells=<n> reproduced=<n> differs=<n> na=<n> stops=<n>` -> list(refused,
# cells, reproduced, differs, na, stops). A library in order gives stops = 0 on every ledger the validator
# accepts; the statuses on a stand-in value carry no verdict.
verify_smoke <- function(ledger, port = 1, out = NULL, label = NULL) {
  n <- list(refused = FALSE, cells = 0L, reproduced = 0L, differs = 0L, na = 0L, stops = 0L)
  say <- function(line) { verify_emit(NULL, line); if (!is.null(out)) verify_emit(out, line) }
  cells <- tryCatch(verify_read_cells(ledger), error = function(e) e)
  if (inherits(cells, "error")) {
    msg <- sub("^verify_read_cells: ", "", conditionMessage(cells))
    if (startsWith(msg, "the python step failed")) {
      say(paste0("SMOKE-STOP - error: ", vfy_one_line(msg)))
      n$stops <- 1L
      cells <- data.frame(value_id = character(0), stringsAsFactors = FALSE)
    } else {
      say(paste0("REFUSED ", if (is.null(label) || !nzchar(label)) "" else paste0(label, " "), vfy_one_line(msg)))
      n$refused <- TRUE
      return(n)
    }
  }
  n$cells <- nrow(cells)
  for (i in seq_len(nrow(cells))) {
    status <- tryCatch(verify_cell(cells[i, ], port, out = out), error = function(e) e)
    if (inherits(status, "error")) {
      say(sprintf("SMOKE-STOP %s error: %s", cells$value_id[i], vfy_one_line(conditionMessage(status))))
      n$stops <- n$stops + 1L
      next
    }
    if (identical(status, "REPRODUCED")) n$reproduced <- n$reproduced + 1L
    else if (identical(status, "DIFFERS")) n$differs <- n$differs + 1L
    else if (identical(status, "NA")) n$na <- n$na + 1L
  }
  say(vfy_smoke_line(n, label))
  n
}
