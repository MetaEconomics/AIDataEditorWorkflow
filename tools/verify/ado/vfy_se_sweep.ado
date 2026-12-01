*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_se_sweep, [sen(string asis) fromglobals]: the sweep count a reproduced_se_n states (sen(): an integer, a description, or
*! empty), as the count readers of every language read it. r(name) is the text the port-mc-3se detail names: a
*! whole number of one or more -- a text of ASCII digits ("400", "9007199254740993") carried as its digits (leading
*! zeros dropped: the whole number of the digits, above 2^53 too), a numeric text with a fraction or an exponent
*! ("400.0", "4e2") as the digits of the whole number the double holds, or the first word of sen() when that word
*! is a run of ASCII digits ("3 seeds" -> 3) -- else `count not stated` (the field empty, a description without a
*! leading count, a negative or zero count, a fraction, digits that are not ASCII). r(n) is the double nearest
*! that count, . where none. The README of the companion repository MetaEconomics/AIDataEditorDatabase
*! (https://github.com/MetaEconomics/AIDataEditorDatabase) sets no minimum on the count and nothing is refused on it. The
*! field's ends are stripped of the module's whitespace table (ASCII whitespace, the information separators U+001C to
*! U+001F and the Unicode whitespace of the token rule: the set Python's str.strip() strips), as the validator's count
*! readers strip them. sen() is taken as typed (asis) and read as written after one pair of outer double quotes is
*! dropped (vfy_asis), the strip above applied to that content; fromglobals (internal: the other verify programs'
*! way of handing the field over) replaces sen() by the global VERIFY_ARG_SEN, read in Mata and cleared. The field
*! is read, stripped and tested in Mata (st_local, [M-5] st_local(); ustrregexm, [M-5] ustrregexm()), never written
*! into a quoted expression of a command line: a field may hold a double quote, a backtick, a dollar sign or the
*! pair "', and a leading word in quotes ("3" seeds) is no run of digits.
*! The leading word of a description is its text before the first ASCII space (the validator's split(" ", 1)).
program define vfy_se_sweep, rclass
    version 14
    syntax, [sen(string asis) fromglobals]
    if "`fromglobals'" != "" {
        mata: st_local("sen", st_global("VERIFY_ARG_SEN")); st_global("VERIFY_ARG_SEN", "")
    }
    else {
        vfy_asis, text(`macval(sen)')
        mata: st_local("sen", st_global("r(s)"))
    }
    * kind: digits (s is ASCII digits), numeric (a numeric text), first (the leading word is ASCII digits, in s),
    * none; s carries the digits or the numeric text, nothing else reaches a macro
    mata: vfy_sweep_read(st_local("sen"))
    local name ""
    if "`kind'" == "digits" | "`kind'" == "first" {
        local name "`s'"
    }
    else if "`kind'" == "numeric" {
        tempname v
        scalar `v' = real("`s'")
        if !missing(`v') & `v' == floor(`v') & `v' >= 1 {
            * the digits of the whole number the double holds, as vfy_dec writes them (the %w.0f display below
            * 2^53, the double's binary decomposition at or above it)
            vfy_dec fixed, x(`v') dec(0)
            local name "`r(s)'"
        }
    }
    * the digits of the field, the leading zeros dropped; a count of zero is none
    while strlen("`name'") > 1 & substr("`name'", 1, 1) == "0" {
        local name = substr("`name'", 2, .)
    }
    if "`name'" == "0" local name ""
    if "`name'" == "" {
        return scalar n = .
        return local name "count not stated"
        exit
    }
    return scalar n = real("`name'")
    return local name "`name'"
end

mata:
mata set matastrict on
// the field's ends stripped of the whitespace table; the caller's locals kind and s set: digits where the text is
// ASCII digits (s the text), numeric where it is a numeric text (s the text), first where the leading word -- the
// text before the first ASCII space, as the validator's split(" ", 1) cuts it -- is ASCII digits (s that word),
// else none (s empty)
void vfy_sweep_read(string scalar sen)
{
    string scalar ws, s, first
    real scalar k
    ws = "[\t\n\x0B\f\r\x1C-\x1F \x{85}\x{A0}\x{1680}\x{2000}-\x{200A}\x{2028}\x{2029}\x{202F}\x{205F}\x{3000}]"
    s = ustrregexra(sen, "^" + ws + "+|" + ws + "+\z", "")
    if (ustrregexm(s, "^[0-9]+\z") == 1) {
        st_local("kind", "digits")
        st_local("s", s)
        return
    }
    if (ustrregexm(s, "^[-+]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][-+]?[0-9]+)?\z") == 1) {
        st_local("kind", "numeric")
        st_local("s", s)
        return
    }
    k = strpos(s, " ")
    first = (k > 0 ? substr(s, 1, k - 1) : s)
    if (strlen(first) > 0 & ustrregexm(first, "^[0-9]+\z") == 1) {
        st_local("kind", "first")
        st_local("s", first)
        return
    }
    st_local("kind", "none")
    st_local("s", "")
}
end
