*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_asis, text(string asis) [wrapper]: the content of a text option read as written -> r(s). The verify programs take
*! class(), semethod(), sen(), method(), text() and arg() as typed ([P] syntax's asis: the argument with its quotes
*! and its leading and trailing blanks) and hand the macro here without re-quoting it, text(`macval(x)'); the one
*! quote layer the option carries -- a compound pair `"..."' or a plain pair "..." that encloses the whole text as
*! one quoted string -- is dropped, and what remains is the content as written, blanks and all: class(" sign-glyph ")
*! reads as the class ` sign-glyph `, semethod("mc-se:paper-n-100 ") as the token with its trailing blank,
*! class(plain) as plain, class(`""x""') as "x" with its own quotes. A pair is one quoted string only where its
*! own closing mark occurs nowhere inside it: a plain pair with no double quote inside ("a" b "c" is not one pair
*! and reads as written, its quotes kept), a compound pair with no "' inside. No other pair is dropped and no blank
*! is stripped here; the readers that strip (the token's ends, the method head, the count) strip after this.
*! `wrapper` is accepted and names the same one pass (the argument lines of the python step and the repr text,
*! where the content's own quotes are characters of the content). The pass runs in Mata on the local's contents
*! (st_local, [M-5] st_local()) and the result is placed in r(s) from Mata (st_global, [M-5] st_global(); return
*! add, [P] return): the text is never written into a command line, so a quote, a backtick, a dollar sign or the
*! pair "' inside it is a character of the text and nothing else (this module's rule: a text that stands on no
*! command line is never macro-expanded, the expansion being a step of a line's execution: the technical note of
*! [U] 18.3.7 Macro increment and decrement functions). An asis macro is never re-quoted when passed on. Internal to the verify ado programs.
program define vfy_asis, rclass
    version 14
    syntax, [text(string asis) wrapper]
    mata: st_rclear(); st_global("r(s)", vfy_asis_strip(st_local("text")))
    return add
end

mata:
mata set matastrict on
// the quote characters by their codes, so that no quote is written in this file's own text: 96 and 34 open a
// compound pair, 34 and 39 close it, 34 alone opens and closes a plain pair; one pass: the quote layer the
// option carries, dropped only where the pair encloses the whole text as one quoted string (its closing mark
// occurs nowhere inside it)
string scalar vfy_asis_strip(string scalar s)
{
    real scalar n
    n = strlen(s)
    if (n >= 4) {
        if (substr(s, 1, 2) == char(96) + char(34) & substr(s, n - 1, 2) == char(34) + char(39)) {
            if (strpos(substr(s, 3, n - 4), char(34) + char(39)) == 0) return(substr(s, 3, n - 4))
        }
    }
    if (n >= 2) {
        if (substr(s, 1, 1) == char(34) & substr(s, n, 1) == char(34)) {
            if (strpos(substr(s, 2, n - 2), char(34)) == 0) return(substr(s, 2, n - 2))
        }
    }
    return(s)
}
end
