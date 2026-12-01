*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_pyrepr, [text(string asis) fromglobals]: the text as Python's repr writes it (the ledger validator's %r of a refused
*! reproduced_se_method token) in r(s): in single quotes, or in double quotes where the text holds a single quote
*! and no double quote; a backslash doubled; a tab, a line feed and a carriage return as \t, \n, \r; a single
*! quote inside single quotes as \'; every other code point the running Python's repr escapes (the inclusive
*! ranges the python step prints, `python3 -m tools.verify escaped`, the line `ESCAPED unicodedata=<version> n=<k>
*! ranges=<start>-<end>,...` in lower-case hex: the code points whose str.isprintable() is false in the Python the
*! step runs -- the controls, DEL, the C1 controls, the format, private-use and unassigned code points, the
*! separators other than the space) as \xhh
*! below U+0100, \uhhhh below U+10000 and \Uhhhhhhhh above, lower-case hex; every other character as it is. The
*! line is asked once, on the first call (vfy_argfile, vfy_python), and kept for the session in the global
*! VERIFY_PYREPR_ESCAPED, set and read in Mata; its ranges are read on each call (a refusal detail is the one
*! caller). The code point and glyph readers are this file's own Mata (an
*! ado-file's Mata is private to the ado, [M-1] ado: the functions of vfy_tok.ado are not reachable from here).
*! Internal to the verify ado programs. text() is taken as typed (asis), one quote layer the option carries
*! dropped and nothing else (vfy_asis, wrapper): a blank at either end of the text is a character of the text;
*! fromglobals (the other verify programs' way of handing the text over) replaces text() by the global
*! VERIFY_ARG_TEXT, read in Mata and cleared. The text and the repr are held in Mata and in r(s) and never written
*! into a command line (st_local and st_global, [M-5] st_local(), [M-5] st_global(); return add, [P] return): a
*! repr ends in a quote, and a repr in single quotes of a text ending in a double quote carries the pair "', which
*! closes a compound double quote ([U] 18.3.5 Double quotes: the close quote is "', paired with the open quote `").
program define vfy_pyrepr, rclass
    version 14
    syntax, [text(string asis) fromglobals]
    if "`fromglobals'" != "" {
        mata: st_local("t", st_global("VERIFY_ARG_TEXT")); st_global("VERIFY_ARG_TEXT", "")
    }
    else {
        vfy_asis, text(`macval(text)') wrapper
        mata: st_local("t", st_global("r(s)"))
    }
    * the ranges the python step prints, asked where the global VERIFY_PYREPR_ESCAPED does not hold the line yet:
    * the line opening `ESCAPED ` among r(line1) ... r(lineN) of vfy_python is found and kept in Mata (st_global,
    * [M-5] st_global()), never written into a command line
    mata: st_local("have", strofreal(substr(st_global("VERIFY_PYREPR_ESCAPED"), 1, 8) == "ESCAPED "))
    if `have' == 0 {
        tempfile af
        vfy_argfile, file("`af'") clear args(escaped)
        vfy_python, argsfile("`af'")
        local n = r(n)
        mata: vfy_pyrepr_keep(`n')
        mata: st_local("have", strofreal(substr(st_global("VERIFY_PYREPR_ESCAPED"), 1, 8) == "ESCAPED "))
        if `have' == 0 {
            display as error _asis "vfy_pyrepr: the python step failed"
            exit 498
        }
    }
    mata: st_rclear(); st_global("r(s)", vfy_pyrepr_str(st_local("t"), vfy_pyrepr_table(st_global("VERIFY_PYREPR_ESCAPED"))))
    return add
end

mata:
mata set matastrict on
// the character readers of vfy_tok.ado, copied under this file's own names: an ado-file's Mata is private to
// the ado ([M-1] ado), so no ado calls another ado's Mata
real rowvector vfy_pyrepr_cps(string scalar s)
{
    real scalar i, n, cp, k
    real rowvector b, cps
    b = ascii(s)
    n = cols(b)
    cps = J(1, 0, .)
    i = 1
    while (i <= n) {
        cp = b[i]; k = 1
        if (b[i] >= 240 & b[i] < 248 & i + 3 <= n) {
            cp = mod(b[i], 8) * 262144 + mod(b[i + 1], 64) * 4096 + mod(b[i + 2], 64) * 64 + mod(b[i + 3], 64); k = 4
        }
        else if (b[i] >= 224 & b[i] < 240 & i + 2 <= n) {
            cp = mod(b[i], 16) * 4096 + mod(b[i + 1], 64) * 64 + mod(b[i + 2], 64); k = 3
        }
        else if (b[i] >= 192 & b[i] < 224 & i + 1 <= n) {
            cp = mod(b[i], 32) * 64 + mod(b[i + 1], 64); k = 2
        }
        cps = cps, cp
        i = i + k
    }
    return(cps)
}

string scalar vfy_pyrepr_glyph(real scalar cp)
{
    if (cp < 128) return(char(cp))
    if (cp < 2048) return(char(192 + floor(cp / 64)) + char(128 + mod(cp, 64)))
    if (cp < 65536) return(char(224 + floor(cp / 4096)) + char(128 + mod(floor(cp / 64), 64)) + char(128 + mod(cp, 64)))
    return(char(240 + floor(cp / 262144)) + char(128 + mod(floor(cp / 4096), 64)) + char(128 + mod(floor(cp / 64), 64)) + char(128 + mod(cp, 64)))
}

// the global VERIFY_PYREPR_ESCAPED set to the first of r(line1) ... r(lineN) opening `ESCAPED `; left as it is
// where there is none
void vfy_pyrepr_keep(real scalar n)
{
    real scalar i
    string scalar line
    for (i = 1; i <= n; i++) {
        line = st_global("r(line" + strofreal(i) + ")")
        if (substr(line, 1, 8) == "ESCAPED ") {
            st_global("VERIFY_PYREPR_ESCAPED", line)
            break
        }
    }
}

// the code points Python's repr escapes: the ranges <start>-<end> after ` ranges=` on the line of the python step,
// separated by commas, hex, as a two-column matrix; a line that carries no such ranges stops by name
real matrix vfy_pyrepr_table(string scalar line)
{
    string scalar r, t
    real matrix tab
    real scalar p, q
    p = strpos(line, " ranges=")
    if (p == 0) _error(3498, "vfy_pyrepr: the python step printed no ranges <start>-<end> in hex")
    r = substr(line, p + 8, .)
    tab = J(0, 2, .)
    while (strlen(r) > 0) {
        p = strpos(r, ",")
        if (p == 0) {
            t = r
            r = ""
        }
        else {
            t = substr(r, 1, p - 1)
            r = substr(r, p + 1, .)
        }
        q = strpos(t, "-")
        if (q == 0) _error(3498, "vfy_pyrepr: the python step printed no ranges <start>-<end> in hex")
        tab = tab \ (vfy_pyrepr_unhex(substr(t, 1, q - 1)), vfy_pyrepr_unhex(substr(t, q + 1, .)))
    }
    if (rows(tab) == 0) _error(3498, "vfy_pyrepr: the python step printed no ranges <start>-<end> in hex")
    if (any(tab[., 1] :> tab[., 2])) _error(3498, "vfy_pyrepr: the python step printed no ranges <start>-<end> in hex")
    return(tab)
}

// the number a string of lower-case hex digits spells; a string that is not one stops by name
real scalar vfy_pyrepr_unhex(string scalar h)
{
    real scalar i, v, d
    v = 0
    if (strlen(h) == 0) _error(3498, "vfy_pyrepr: " + h + " is not a hex number")
    for (i = 1; i <= strlen(h); i++) {
        d = strpos("0123456789abcdef", substr(h, i, 1)) - 1
        if (d < 0) _error(3498, "vfy_pyrepr: " + h + " is not a hex number")
        v = v * 16 + d
    }
    return(v)
}

// 1 where the code point lies in a range of the table
real scalar vfy_pyrepr_escaped(real scalar cp, real matrix tab)
{
    return(any(tab[., 1] :<= cp :& cp :<= tab[., 2]))
}

// the lower-case hex digits of a code point, left-padded with zeros to the width (two below 256, four below 65536, eight above)
string scalar vfy_pyrepr_hex(real scalar cp, real scalar width)
{
    string scalar h
    h = strlower(inbase(16, cp))
    return((width - strlen(h)) * "0" + h)
}

string scalar vfy_pyrepr_str(string scalar s, real matrix tab)
{
    real scalar i, c, dq
    real rowvector cps
    string scalar out, q
    cps = vfy_pyrepr_cps(s)
    dq = 0
    if (anyof(cps, 39) & !anyof(cps, 34)) dq = 1
    q = dq ? char(34) : char(39)
    out = ""
    for (i = 1; i <= cols(cps); i++) {
        c = cps[i]
        if (c == 92) out = out + char(92) + char(92)
        else if (c == 10) out = out + char(92) + "n"
        else if (c == 13) out = out + char(92) + "r"
        else if (c == 9) out = out + char(92) + "t"
        else if (c == 39 & !dq) out = out + char(92) + char(39)
        else if (vfy_pyrepr_escaped(c, tab)) {
            if (c < 256) out = out + char(92) + "x" + vfy_pyrepr_hex(c, 2)
            else if (c < 65536) out = out + char(92) + "u" + vfy_pyrepr_hex(c, 4)
            else out = out + char(92) + "U" + vfy_pyrepr_hex(c, 8)
        }
        else out = out + vfy_pyrepr_glyph(c)
    }
    return(q + out + q)
}
end
