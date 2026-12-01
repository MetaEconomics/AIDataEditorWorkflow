*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_dec: the decimal-digit arithmetic of the verify legs, this module's own rule, stated here.
*!   vfy_dec repr, x(#)              r(s): the shortest decimal string that reads back as the double x, found by
*!                                   widening a %w.0g display format until real() of the text equals x; the digits
*!                                   alone on a whole number (45, never 45.0)
*!   vfy_dec frepr, x(#)             r(s): the same with .0 on a whole number (the validator's float form of the
*!                                   prose-approx unit in a detail: 1.0 at zero decimals)
*!   vfy_dec fixed, x(#) dec(#)      r(s): x printed at dec decimals (the %w.df display below 2^53 in magnitude; the digits
*!                                   of vfy_dec_whole, a point and dec zeros at or above it), a signed zero folded; at
*!                                   a negative dec (the place of the last digit of an exponent print, 1e5 at -5) x rounded
*!                                   to that power of ten on its exact decimal digits in Mata, half to even, read as the
*!                                   nearest double and written as that double's exact decimal digits with no decimals:
*!                                   the three steps of the ledger validator's fixed() (Python's round(x, -k), then "%.0f")
*!   vfy_dec gap_le_half, a() b() dec(#)   r(ok): |A - B| <= 5 * 10^-(dec+1), exactly, on the decimal strings a and b
*!                                   (digit-string arithmetic in Mata, so no binary double decides a tie)
*!   vfy_dec trunc, x(#) dec(#)      r(s): x truncated toward zero at dec decimals on its shortest read-back digits
*! The half-unit leg of the README of the companion repository MetaEconomics/AIDataEditorDatabase
*! (https://github.com/MetaEconomics/AIDataEditorDatabase) is read on the decimal digits the ledger books: a port value whose digits lie
*! exactly half a unit from the print (0.1175 against 0.118) meets the leg. This module's rule: the engine's round()
*! is not called on the binary double; at a non-negative dec the leg compares the value printed at dec decimals with
*! the print (below 2^53 in magnitude the %f display of the value: the module requires the engine's fixed-point
*! display of such a double to be exact at the asked width, and the selftest checks it on the listed doubles; at or
*! above 2^53 the value is a whole number and its digits are formed from the double's binary decomposition,
*! vfy_dec_whole below, a point and dec zeros after them) and, where that differs, the exact decimal gap of the two
*! digit strings (digit-string arithmetic in Mata); at a negative dec the value is rounded on its decimal digits
*! (vfy_dec_round_pow10 below: the whole part of |x| by Mata's floor(), exact, its digits by vfy_dec_whole, the
*! digits below the place compared against 5 and zeros, a fractional part counting above zero, a tie to the even
*! digit, the rounded digits followed by zeros read as a double by strtoreal, that double's digits by vfy_dec_whole).
*! The digits of a whole-number double (vfy_dec_whole): below 2^53 the %21.0f display, which the module requires to
*! be exact there (at most 16 digits; the selftest checks the listed doubles); at or above 2^53 the double is
*! M * 2^e with M a whole number below 2^53 -- M is the double halved e times, each halving exact -- and the digits
*! are M's display doubled e times by the digit-string addition (vfy_big_add). The module reads no %w.0f display of a
*! double at or above 2^53, at any width. The engine's readers of decimal text
*! are called on this module's own text: the shortest form (repr) is found by widening a %w.0g display until real()
*! of the display equals the value held in the scalar, so real() decides the read-back at every width; strtoreal
*! reads the rounded digits in the fixed form and an exponent in vfy_dec_norm; real() and strtoreal test a display
*! for zero in the signed-zero fold and in trunc. x() is a number or a scalar name; the value is held in a scalar from
*! the moment it is read. Every double has its digits: the largest, near 1.8e308, has 309 of them.
program define vfy_dec, rclass
    version 14
    gettoken sub 0 : 0, parse(" ,")
    if "`sub'" == "repr" | "`sub'" == "frepr" {
        syntax, x(string)
        * the value is held in a scalar from here on; the shortest round-trip form is the narrowest %w.0g display
        * whose real() equals the scalar (real() decides the read-back at every width); the width reaches 26 so
        * that a 17-digit mantissa with a sign and a three-digit exponent fits, 1.1451142445049154e-299 among them
        tempname xx
        scalar `xx' = `x'
        if missing(`xx') {
            * a missing value is not a number: written NaN, the form the other modules write
            return local s "NaN"
            exit
        }
        forvalues w = 1/26 {
            local s = strtrim(string(`xx', "%`w'.0g"))
            if real("`s'") == `xx' continue, break
        }
        if real("`s'") != `xx' local s = strtrim(string(`xx', "%26.0g"))
        * the shortest round-trip form found above fixes the significant digits; the form written is the one the
        * other modules write: `0` for zero; plain digits for 1e-4 <= |x| < 1e16; otherwise d.ddde+XX with the
        * mantissa's trailing zeros dropped and the exponent two digits wide (three above 99)
        local mant = "`s'"
        if strpos("`mant'", "e") local mant = substr("`mant'", 1, strpos("`mant'", "e") - 1)
        local mant = subinstr(subinstr(`"`mant'"', "-", "", .), ".", "", .)
        while strlen("`mant'") > 1 & substr("`mant'", 1, 1) == "0" {
            local mant = substr("`mant'", 2, .)
        }
        while strlen("`mant'") > 1 & substr("`mant'", -1, 1) == "0" {
            local mant = substr("`mant'", 1, strlen("`mant'") - 1)
        }
        local sig = strlen("`mant'")
        if `xx' == 0 {
            local s "0"
        }
        else if abs(`xx') >= 2^53 & abs(`xx') < 1e16 {
            * a whole number of 16 digits: its exact digits are its shortest read-back form, by the decomposition
            mata: st_local("s", vfy_dec_whole_fixed(st_numscalar("`xx'"), 0))
        }
        else if abs(`xx') >= 1e-4 & abs(`xx') < 1e16 {
            local f = max(0, `sig' - 1 - floor(log10(abs(`xx'))))
            local s = strtrim(string(`xx', "%40.`f'f"))
        }
        else {
            local d = max(1, `sig' - 1)
            local s = strtrim(string(`xx', "%26.`d'e"))
            local epos = strpos("`s'", "e")
            local m = substr("`s'", 1, `epos' - 1)
            local ex = substr("`s'", `epos' + 1, .)
            if `sig' == 1 & substr("`m'", -2, 2) == ".0" local m = substr("`m'", 1, strlen("`m'") - 2)
            local esign = substr("`ex'", 1, 1)
            local edig = substr("`ex'", 2, .)
            while strlen("`edig'") > 2 & substr("`edig'", 1, 1) == "0" {
                local edig = substr("`edig'", 2, .)
            }
            local s "`m'e`esign'`edig'"
        }
        if substr("`s'", 1, 1) == "." local s = "0`s'"
        if substr("`s'", 1, 2) == "-." local s = "-0" + substr("`s'", 2, .)
        if "`sub'" == "frepr" & ustrregexm("`s'", "^-?[0-9]+$") local s "`s'.0"
        return local s "`s'"
        exit
    }
    if "`sub'" == "fixed" {
        syntax, x(string) dec(integer)
        tempname xx
        scalar `xx' = `x'
        if `dec' < 0 {
            * the place of the last printed digit of an exponent print: the value rounded to that power of ten on
            * its exact decimal digits (half to even, the nearest double), that double's exact digits with no decimals
            local pw = -`dec'
            mata: st_numscalar("`xx'", vfy_dec_round_pow10(st_numscalar("`xx'"), `pw'))
            mata: st_local("s", vfy_dec_whole_fixed(st_numscalar("`xx'"), 0))
        }
        else if abs(`xx') >= 2^53 {
            * a whole number: its exact digits from the double's binary decomposition, a point and dec zeros
            mata: st_local("s", vfy_dec_whole_fixed(st_numscalar("`xx'"), `dec'))
        }
        else {
            local s = strtrim(string(`xx', "%40.`dec'f"))
        }
        if substr("`s'", 1, 1) == "-" & real("`s'") == 0 local s = substr("`s'", 2, .)
        return local s "`s'"
        exit
    }
    if "`sub'" == "gap_le_half" {
        syntax, a(string) b(string) dec(integer)
        mata: st_local("ok", strofreal(vfy_dec_gap_le_half("`a'", "`b'", `dec')))
        return scalar ok = `ok'
        exit
    }
    if "`sub'" == "trunc" {
        syntax, x(string) dec(integer)
        vfy_dec repr, x(`x')
        mata: st_local("s", vfy_dec_trunc("`r(s)'", `dec'))
        return local s "`s'"
        exit
    }
    display as error _asis "vfy_dec: no such subcommand `sub'"
    exit 198
end

mata:

// a decimal string (plain or with an exponent) as sign, digits (no leading zeros; "0" for zero) and the
// power of ten of its last digit: value = (-1)^neg * digits * 10^e
void vfy_dec_norm(string scalar s, real scalar neg, string scalar digits, real scalar e)
{
    real scalar k, ex
    string scalar frac
    s = strtrim(s)
    neg = (substr(s, 1, 1) == "-")
    if (substr(s, 1, 1) == "-" | substr(s, 1, 1) == "+") s = substr(s, 2, .)
    ex = 0
    k = strpos(strlower(s), "e")
    if (k > 0) {
        ex = strtoreal(substr(s, k + 1, .))
        s = substr(s, 1, k - 1)
    }
    frac = ""
    k = strpos(s, ".")
    if (k > 0) {
        frac = substr(s, k + 1, .)
        s = substr(s, 1, k - 1)
    }
    digits = vfy_big_strip(s + frac)
    e = ex - strlen(frac)
    if (digits == "0") neg = 0
}

string scalar vfy_big_strip(string scalar a)
{
    while (strlen(a) > 1 & substr(a, 1, 1) == "0") a = substr(a, 2, .)
    if (a == "") a = "0"
    return(a)
}

real scalar vfy_big_cmp(string scalar a, string scalar b)
{
    a = vfy_big_strip(a); b = vfy_big_strip(b)
    if (strlen(a) != strlen(b)) return(sign(strlen(a) - strlen(b)))
    if (a == b) return(0)
    return(a > b ? 1 : -1)
}

string scalar vfy_big_add(string scalar a, string scalar b)
{
    real scalar n, i, s, carry
    string scalar out
    n = max((strlen(a), strlen(b)))
    a = (n - strlen(a)) * "0" + a; b = (n - strlen(b)) * "0" + b
    out = ""; carry = 0
    for (i = n; i >= 1; i--) {
        s = (ascii(substr(a, i, 1)) - 48) + (ascii(substr(b, i, 1)) - 48) + carry
        out = char(48 + mod(s, 10)) + out
        carry = floor(s / 10)
    }
    if (carry) out = "1" + out
    return(vfy_big_strip(out))
}

string scalar vfy_big_sub(string scalar a, string scalar b)   // a >= b
{
    real scalar n, i, s, borrow
    string scalar out
    n = max((strlen(a), strlen(b)))
    a = (n - strlen(a)) * "0" + a; b = (n - strlen(b)) * "0" + b
    out = ""; borrow = 0
    for (i = n; i >= 1; i--) {
        s = (ascii(substr(a, i, 1)) - 48) - (ascii(substr(b, i, 1)) - 48) - borrow
        if (s < 0) {
            s = s + 10; borrow = 1
        }
        else borrow = 0
        out = char(48 + s) + out
    }
    return(vfy_big_strip(out))
}

// |A - B| <= 5 * 10^-(dec + 1), exactly, on the decimal strings sa and sb
real scalar vfy_dec_gap_le_half(string scalar sa, string scalar sb, real scalar dec)
{
    real scalar nega, negb, ea, eb, e0
    string scalar da, db, thr, mag
    vfy_dec_norm(sa, nega, da, ea)
    vfy_dec_norm(sb, negb, db, eb)
    e0 = min((ea, eb, -(dec + 1)))
    da = da + (ea - e0) * "0"
    db = db + (eb - e0) * "0"
    thr = "5" + (-(dec + 1) - e0) * "0"
    if (nega == negb) mag = (vfy_big_cmp(da, db) >= 0 ? vfy_big_sub(da, db) : vfy_big_sub(db, da))
    else mag = vfy_big_add(da, db)
    return(vfy_big_cmp(mag, thr) <= 0)
}

// the exact decimal digits of a non-negative whole-number double w, from the double itself. Below 2^53 the %21.0f
// display, which the module requires to be exact there (a whole number of at most 16 digits). At or above 2^53
// w = M * 2^e with M a whole number below 2^53: M is w halved e times (each halving of a double is exact, the
// value staying whole throughout), M's digits are its %21.0f display, and the digits of w are M's doubled e times
// by vfy_big_add. No %w.0f display of a double at or above 2^53 is read, at any width. A missing value is "."
string scalar vfy_dec_whole(real scalar w)
{
    real scalar m, e, lim
    string scalar d
    if (missing(w)) return(".")
    lim = 2^53
    m = w; e = 0
    while (m >= lim) {
        m = m / 2
        e = e + 1
    }
    d = strofreal(m, "%21.0f")
    while (e > 0) {
        d = vfy_big_add(d, d)
        e = e - 1
    }
    return(d)
}

// a whole-number double x at dec decimals (dec >= 0): the sign, the digits of |x| by vfy_dec_whole, then a point
// and dec zeros when dec is above zero; a missing value is "."
string scalar vfy_dec_whole_fixed(real scalar x, real scalar dec)
{
    string scalar s
    if (missing(x)) return(".")
    s = (x < 0 ? "-" : "") + vfy_dec_whole(abs(x))
    if (dec > 0) s = s + "." + dec * "0"
    return(s)
}

// x rounded to a multiple of 10^k (k >= 1) on its exact decimal digits, half to even, as the nearest double: the
// whole-number digits of |x| (floor(|x|) is a whole number the double holds; its digits by vfy_dec_whole) are split
// at the place, the lower digits compared against 5 followed by zeros (a fractional part of |x| counts above zero),
// a tie resolved to the even upper digit; the result is the double nearest the upper digits followed by zeros
real scalar vfy_dec_round_pow10(real scalar x, real scalar k)
{
    real scalar a, frac_pos, n, cmp, up
    string scalar I, hi, lo
    if (missing(x) | x == 0) return(x)
    a = abs(x)
    I = vfy_dec_whole(floor(a))
    frac_pos = (a != floor(a))
    n = strlen(I)
    if (n <= k) {
        hi = "0"; lo = I
    }
    else {
        hi = substr(I, 1, n - k); lo = substr(I, n - k + 1, .)
    }
    lo = (k - strlen(lo)) * "0" + lo
    cmp = vfy_big_cmp(lo, "5" + (k - 1) * "0")
    up = (cmp > 0) | (cmp == 0 & frac_pos) | (cmp == 0 & mod(strtoreal(substr(hi, strlen(hi), 1)), 2) == 1)
    if (up) hi = vfy_big_add(hi, "1")
    return((x < 0 ? -1 : 1) * strtoreal(hi + k * "0"))
}

// the value truncated toward zero at dec decimals, on the decimal string of its shortest read-back digits
string scalar vfy_dec_trunc(string scalar srepr, real scalar dec)
{
    real scalar neg, e, k
    string scalar d, ipart, frac, s
    vfy_dec_norm(srepr, neg, d, e)
    if (e >= 0) {
        ipart = d + e * "0"; frac = ""
    }
    else {
        k = -e
        if (strlen(d) <= k) d = (k - strlen(d) + 1) * "0" + d
        ipart = substr(d, 1, strlen(d) - k); frac = substr(d, strlen(d) - k + 1, .)
    }
    ipart = vfy_big_strip(ipart)
    if (dec >= 0) {
        frac = substr(frac + dec * "0", 1, dec)
        s = (dec > 0 ? ipart + "." + frac : ipart)
    }
    else {
        k = -dec
        s = (strlen(ipart) <= k ? "0" : substr(ipart, 1, strlen(ipart) - k) + k * "0")
    }
    if (neg & strtoreal(s) != 0) s = "-" + s
    return(s)
}
end
