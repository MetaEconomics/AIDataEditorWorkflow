*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_parse_token, [token(string) class(string asis) fromglobals]: the reading of a printed token under this
*! module's class -> r(found) 1/0, r(val), r(dec), r(text), r(cls). The classes: plain (the ledger validator's
*! plain reader: a sign, a currency mark, grouping commas, a decimal or leading-dot fraction, plain scientific
*! notation, a percent sign, significance marks, a bracket wrapper), sign-glyph (the leading non-digit glyph run
*! read as the minus sign), leading-zero (a dropped leading zero restored, dash glyphs read as the minus),
*! prose-approx (a leading hedge -- about, roughly, around, approximately, nearly -- dropped); a hedged token
*! under plain reads as prose-approx. A bound, a middle-dot print, a unit word, the percent-as-fraction and
*! unit-word-stripped classes, the flag:, reason: and recorded-status classes and token-reading (its value of record is the recorded
*! printed_parsed, never the print) are left to the python step. r(val) is set from a scalar, never from macro
*! text. class() is taken as typed (asis) and read as written after one pair of outer double quotes is dropped
*! (vfy_asis): a class name with a blank at either end is no class of the module, and so is one with a quote.
*! fromglobals (internal: the other verify programs' way of handing the texts over) replaces token() and class()
*! by the globals VERIFY_ARG_TOKEN and VERIFY_ARG_CLASS, read in Mata and cleared. The token and the class are
*! read, stripped, matched and rewritten in Mata (st_local, [M-5] st_local(); ustrregexm, ustrregexrf,
*! ustrregexra, [M-5] ustrregexm()) and r(text) is set from Mata (st_global, [M-5] st_global(); return add,
*! [P] return), never written into a quoted expression of a command line; the word that reaches a macro (cls)
*! is one of this module's own class names or `other`, never the text, and the digits text (u) holds digits, a
*! point, a sign and an exponent mark alone.
program define vfy_parse_token, rclass
    version 14
    syntax, [token(string) class(string asis) fromglobals]
    if "`fromglobals'" != "" {
        mata: st_local("token", st_global("VERIFY_ARG_TOKEN")); st_local("class", st_global("VERIFY_ARG_CLASS")); st_global("VERIFY_ARG_TOKEN", ""); st_global("VERIFY_ARG_CLASS", "")
    }
    else {
        vfy_asis, text(`macval(class)')
        mata: st_local("class", st_global("r(s)"))
    }
    * cls: the class name of this module the text names -- empty is plain; sign-glyph is jpe-sign-glyph;
    * leading-zero is plain, with its own glyph reading below; plain, prose-approx, printconv:truncation,
    * two-step-rounding, en-dash and en-dash-minus are themselves -- else other; lz is 1 under leading-zero
    mata: vfy_parse_class(st_local("class"))
    * the token's ends stripped, the hedge, the glyphs and the pattern of a number in Mata: found, s (the text as
    * read), u (its digits) and cls set for this program
    mata: vfy_parse_read(st_local("token"), st_local("cls"), strtoreal(st_local("lz")))
    if !`found' {
        return scalar found = 0
        exit
    }
    * the number read is held in a scalar from here on (this module's rule: no double is read back from macro text)
    tempname val
    scalar `val' = real("`u'")
    if missing(`val') {
        return scalar found = 0
        exit
    }
    local epos = ustrpos(ustrlower("`u'"), "e")
    if `epos' > 0 {
        local mant = substr("`u'", 1, `epos' - 1)
        local ex = real(substr("`u'", `epos' + 1, .))
    }
    else {
        local mant "`u'"
        local ex = 0
    }
    local ppos = strpos("`mant'", ".")
    if `ppos' > 0 local dec = strlen("`mant'") - `ppos'
    else local dec = 0
    local dec = `dec' - `ex'
    return scalar found = 1
    return scalar val = `val'
    return scalar dec = `dec'
    return local cls "`cls'"
    * the text as read is returned from Mata: it may hold a currency mark, a glyph or a bracket
    mata: st_rclear(); st_global("r(text)", st_local("s"))
    return add
end

mata:
mata set matastrict on
// the caller's locals cls (this module's class name the text names, or other) and lz (1 under leading-zero)
void vfy_parse_class(string scalar cname)   // cname, not class: class is a reserved word of Mata ([M-2] reswords)
{
    string rowvector own
    real scalar i
    st_local("lz", strofreal(cname == "leading-zero"))
    if (cname == "" | cname == "leading-zero") {
        st_local("cls", "plain")
        return
    }
    if (cname == "sign-glyph") {
        st_local("cls", "jpe-sign-glyph")
        return
    }
    own = ("plain", "prose-approx", "printconv:truncation", "two-step-rounding", "en-dash", "en-dash-minus")
    for (i = 1; i <= cols(own); i++) {
        if (cname == own[i]) {
            st_local("cls", own[i])
            return
        }
    }
    st_local("cls", "other")
}

// the reading of the token t under the class name cls0 (lz 1 under leading-zero): the caller's locals found (1
// where the token is a number of the plain pattern after the class's rewriting), s (the token as read: its ends
// stripped of the module's whitespace table -- ASCII whitespace, the information separators U+001C to U+001F and
// the Unicode whitespace of the token rule, the set Python's str.strip() strips -- the hedge dropped under
// prose-approx, the leading glyph run or dash rewritten as the minus under the glyph classes), u (the digits of s:
// the significance marks, the minus sign U+2212, the brackets, the currency mark, the percent sign, the commas and
// the whitespace removed) and cls (prose-approx where a hedged token came under plain). The minus glyphs of the
// ledger validator's list (U+2013, U+2014, U+2012, U+2212, U+02D7, U+FE63, U+FF0D), the minus sign among them, and
// the significance marks (U+2217, U+204E, U+066D, U+2020, U+2021, U+00A7) are built from their code points
// (uchar(), [M-5] uchar(): the Unicode character in UTF-8 encoding corresponding to a code point), so that the
// reading does not depend on how this file's bytes are decoded
void vfy_parse_read(string scalar t0, string scalar cls0, real scalar lz)
{
    string scalar t, s, u, cls, ws, minus, dashes, marks, pat
    t = t0
    cls = cls0
    // the glyph constants from their code points (uchar(), [M-5] uchar() -- Convert code point to Unicode character;
    // the entry of [M-4] String): U+2212; U+2013 U+2014 U+2012 U+2212 U+02D7 U+FE63 U+FF0D; U+2217 U+204E U+066D
    // U+2020 U+2021 U+00A7
    minus = uchar(8722)
    dashes = uchar(8211) + uchar(8212) + uchar(8210) + uchar(8722) + uchar(727) + uchar(65123) + uchar(65293)
    marks = "*" + uchar(8727) + uchar(8270) + uchar(1645) + uchar(8224) + uchar(8225) + uchar(167)
    st_local("found", "0")
    st_local("s", "")
    st_local("u", "")
    if (lz) {
        t = ustrregexra(t, "[" + dashes + "]", "-")
        t = ustrregexra(t, "(?<![0-9.])\.(?=[0-9])", "0.")
    }
    // the ends stripped before any class reader looks at the first character: under sign-glyph a space of the
    // table before the digits is no sign
    ws = "[\t\n\x0B\f\r\x1C-\x1F \x{85}\x{A0}\x{1680}\x{2000}-\x{200A}\x{2028}\x{2029}\x{202F}\x{205F}\x{3000}]"
    s = ustrregexra(t, "^" + ws + "+|" + ws + "+\z", "")
    if (cls == "plain" & ustrregexm(s, "^(about|roughly|around|approximately|nearly)\s*", 1) == 1) cls = "prose-approx"
    if (cls == "prose-approx") {
        s = ustrregexra(ustrregexrf(s, "^(about|roughly|around|approximately|nearly)\s*", "", 1), "^" + ws + "+|" + ws + "+\z", "")
    }
    if (cls == "en-dash" | cls == "en-dash-minus") {
        s = ustrregexrf(s, "^\s*[" + dashes + "]\s*", "-")
    }
    else if (cls == "jpe-sign-glyph") {
        s = ustrregexrf(s, "^[^0-9.(\[]+(?=[0-9.])", "-")
    }
    else if (!anyof(("plain", "prose-approx", "printconv:truncation", "two-step-rounding"), cls)) {
        // percent-as-fraction, unit-word-stripped, the flag:, reason: and recorded-status classes, token-reading: the python step reads them
        st_local("cls", cls)
        return
    }
    u = ustrregexra(s, "[" + marks + "]", "*")
    u = subinstr(u, minus, "-", .)
    pat = "^[({\[]?\s*-?\s*\x{24}?([0-9][0-9,]*(\.[0-9]+|\.(?=[eE]))?|\.[0-9]+)([eE][-+]?[0-9]{1,2})?\s*%?\s*\**[)}\]]?\**\z"
    if (ustrregexm(u, pat) != 1) {
        st_local("cls", cls)
        return
    }
    u = ustrregexra(u, "[(){}\[\]\x{24}%,\s*]", "")
    st_local("found", "1")
    st_local("s", s)
    st_local("u", u)
    st_local("cls", cls)
}
end
