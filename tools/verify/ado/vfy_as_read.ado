*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_as_read, val(#) dec(#) given(0|1) [text(string) fromglobals]: the print as the validator names it in a
*! detail, in r(s): the token's text; with the decimals given (given(1)), the number of record at the token's own
*! decimals, marked (printed_parsed, read as recorded). fromglobals (the other verify programs' way of handing the
*! text over) replaces text() by the global VERIFY_ARG_TEXT, read in Mata and cleared; the text is returned from
*! Mata (st_global, [M-5] st_global(); return add, [P] return), never written into a quoted expression of a command
*! line: a print may hold a currency mark, a glyph or a bracket. Internal to the verify ado programs.
program define vfy_as_read, rclass
    version 14
    syntax, val(string) dec(integer) given(integer) [text(string) fromglobals]
    if "`fromglobals'" != "" {
        mata: st_local("text", st_global("VERIFY_ARG_TEXT")); st_global("VERIFY_ARG_TEXT", "")
    }
    if !`given' {
        mata: st_rclear(); st_global("r(s)", st_local("text"))
        return add
        exit
    }
    vfy_dec fixed, x(`val') dec(`dec')
    return local s "`r(s)' (printed_parsed, read as recorded)"
end
