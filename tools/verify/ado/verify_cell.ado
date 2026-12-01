*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! verify_cell, id(string) port(string) token(string) [decimals(#) class(string asis) se(#) semethod(string asis)
*! sen(string asis) out(path)]: verify_compare, then the VERIFY-CELL line displayed (and appended to the log out()
*! when given) -> r(status); the line carries PASS where the status is REPRODUCED (the port's value meets the
*! print) and FAIL where it is DIFFERS, the status itself in status= after the mark. port() is a number or a range
*! min..max. sen() is the sweep count behind the error (the ledger's reproduced_se_n). In place of id() and
*! token(), obs(#) names an observation of the dataset verify_read_cells loaded: its value_id, its recorded
*! printed_parsed and printed_decimals (the number of record), its reproduced_se, reproduced_se_method and se_n
*! where none are given; its recorded status is not compared. The running counts the verdict reads without a file
*! are kept in the globals VERIFY_N_REPRODUCED, VERIFY_N_DIFFERS, VERIFY_N_NA. class(), semethod() and sen() are
*! taken as typed (asis) and read as written after one pair of outer double quotes is dropped (vfy_asis), as
*! verify_compare takes them. The user's options are the one quoted expression the token, the class, the method
*! token or the count is ever part of; a record's texts are read from the data in Mata (st_sdata, [M-5]
*! st_data()); from there on the four texts, the detail and the line are read, tested and joined in Mata
*! (st_local, st_global: [M-5] st_local(), [M-5] st_global()), handed to vfy_parse_token, verify_bound,
*! verify_compare and vfy_tok through the globals VERIFY_ARG_TOKEN, VERIFY_ARG_CLASS, VERIFY_ARG_SEMETHOD,
*! VERIFY_ARG_SEN and VERIFY_ARG_TEXT (each program's fromglobals option), the line is displayed and written from
*! the global VERIFY_LINE (verify_emit) and the detail is returned from Mata (return add, [P] return), never
*! written into a quoted expression of a command line: a class, a method token, a count text, a detail or a line
*! may hold a double quote, a backtick, a dollar sign or the pair "'.
program define verify_cell, rclass
    version 14
    syntax, port(string) [id(string) token(string) obs(integer 0) decimals(integer -9999) class(string asis) se(string) semethod(string asis) sen(string asis) out(string)]
    * every VERIFY_ARG_* global cleared at this public entry: a callee's fromglobals reads what a caller set and
    * nothing left by an earlier call that stopped after setting one (st_global, [M-5] st_global())
    mata: st_global("VERIFY_ARG_TOKEN", ""); st_global("VERIFY_ARG_CLASS", ""); st_global("VERIFY_ARG_SEMETHOD", ""); st_global("VERIFY_ARG_SEN", ""); st_global("VERIFY_ARG_ASREAD", ""); st_global("VERIFY_ARG_TEXT", ""); st_global("VERIFY_ARG_METHOD", ""); st_global("VERIFY_ARG_ARG", "")
    vfy_asis, text(`macval(class)')
    mata: st_local("class", st_global("r(s)"))
    vfy_asis, text(`macval(semethod)')
    mata: st_local("semethod", st_global("r(s)"))
    vfy_asis, text(`macval(sen)')
    mata: st_local("sen", st_global("r(s)"))
    mata: st_local("cempty", strofreal(strlen(st_local("class")) == 0))
    if `cempty' local class plain
    if `obs' > 0 {
        * the record's value_id, class and printed_parsed read into the macros and tested in Mata (st_sdata, [M-5]
        * st_data()), never through an expression: a recorded class is the ledger's text; an empty class, bound,
        * token-reading and two-step-rounding read as plain, prose-approx as itself where the print reads, every
        * other as written
        mata: st_local("id", st_sdata(`obs', "value_id")); st_local("ccls", st_sdata(`obs', "comparison_class")); st_local("pp", st_sdata(`obs', "printed_parsed"))
        mata: st_local("ccls_pa", strofreal(st_local("ccls") == "prose-approx")); st_local("ccls_plain", strofreal(anyof(("", "bound", "token-reading", "two-step-rounding"), st_local("ccls"))))
        mata: st_local("tempty", strofreal(strlen(st_local("token")) == 0)); st_local("ppempty", strofreal(strlen(st_local("pp")) == 0))
        if `tempty' {
            local found = 0
            if !`ppempty' {
                mata: st_global("VERIFY_ARG_TOKEN", st_local("pp")); st_global("VERIFY_ARG_CLASS", "plain")
                vfy_parse_token, fromglobals
                local found = r(found)
            }
            if `found' {
                local token : copy local pp
                local class = cond(`ccls_pa', "prose-approx", "plain")
            }
            else {
                mata: st_local("token", st_sdata(`obs', "printed"))
                if !`ppempty' {
                    mata: st_global("VERIFY_ARG_TEXT", st_local("pp"))
                    verify_bound, port(0) fromglobals
                    if !missing(r(ok)) local token : copy local pp
                }
                if `ccls_plain' local class plain
                else local class : copy local ccls
            }
        }
        * a token the record leaves empty, or one the readers above emptied, is the print as the ledger carries it
        mata: st_local("tempty", strofreal(strlen(st_local("token")) == 0))
        if `tempty' mata: st_local("token", st_sdata(`obs', "printed"))
        * a recorded text that real() reads as a missing value (empty, a word, a dot, an extended missing value such as .a) leaves the field unset: missing() decides, not a test against the system missing value alone
        if `decimals' == -9999 & !missing(real(printed_decimals[`obs'])) local decimals = real(printed_decimals[`obs'])
        mata: st_local("seempty", strofreal(strlen(st_local("se")) == 0)); st_local("mempty", strofreal(strlen(st_local("semethod")) == 0)); st_local("nempty", strofreal(strlen(st_local("sen")) == 0))
        if `seempty' & !missing(real(reproduced_se[`obs'])) {
            local se = reproduced_se[`obs']
            * the record's texts read into the macros in Mata (st_sdata, [M-5] st_data()), never through an expression
            if `mempty' mata: st_local("semethod", st_sdata(`obs', "reproduced_se_method"))
            if `nempty' mata: st_local("sen", st_sdata(`obs', "se_n"))
        }
    }
    mata: st_global("VERIFY_ARG_TOKEN", st_local("token")); st_global("VERIFY_ARG_CLASS", st_local("class")); st_global("VERIFY_ARG_SEMETHOD", st_local("semethod")); st_global("VERIFY_ARG_SEN", st_local("sen"))
    verify_compare, port(`"`port'"') decimals(`decimals') se(`se') fromglobals
    local status "`r(status)'"
    local leg "`r(leg)'"
    local parsed "`r(parsed)'"
    local dec "`r(decimals)'"
    * one line: every run of whitespace (ASCII whitespace and the Unicode whitespace of vfy_tok's table) is one space
    * (ustrregexra, ustrtrim in Mata: [M-5] ustrregexm(), [M-5] ustrtrim())
    mata: st_local("detail", ustrtrim(ustrregexra(st_global("r(detail)"), "[\t\n\x0B\f\r\x1C-\x1F \x{85}\x{A0}\x{1680}\x{2000}-\x{200A}\x{2028}\x{2029}\x{202F}\x{205F}\x{3000}]+", " ")))
    vfy_port, port(`"`port'"')
    local pr "`r(repr)'"
    mata: st_global("VERIFY_ARG_TOKEN", st_local("token"))
    vfy_tok, fromglobals
    mata: st_local("tok", st_global("r(tok)"))
    local mark = cond("`status'" == "REPRODUCED", "PASS", "FAIL")
    mata: st_global("VERIFY_LINE", "VERIFY-CELL " + st_local("id") + " " + st_local("mark") + " status=" + st_local("status") + " leg=" + st_local("leg") + " port=" + st_local("pr") + " printed=" + st_local("tok") + " parsed=" + st_local("parsed") + " decimals=" + st_local("dec") + " detail=" + st_local("detail"))
    verify_emit, out(`"`out'"') show
    if "`status'" == "REPRODUCED" {
        if "$VERIFY_N_REPRODUCED" == "" global VERIFY_N_REPRODUCED = 0
        global VERIFY_N_REPRODUCED = $VERIFY_N_REPRODUCED + 1
    }
    if "`status'" == "DIFFERS" {
        if "$VERIFY_N_DIFFERS" == "" global VERIFY_N_DIFFERS = 0
        global VERIFY_N_DIFFERS = $VERIFY_N_DIFFERS + 1
    }
    return local status "`status'"
    return local leg "`leg'"
    return local parsed "`parsed'"
    mata: st_rclear(); st_global("r(detail)", st_local("detail"))
    return add
end
