*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! verify_compare, port(string) [token(string) decimals(#) class(string asis) se(#) semethod(string asis)
*! sen(string asis) fromglobals]: the legs in the order of the README of the companion repository
*! MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase) -- half-unit, port-mc-3se (where se() is
*! given; sen() the sweep count behind the error, verify_mc), relative-0.1pct, printed-truncation, prose-approx
*! (an approximate print), bound (where the print states one) -- and the first met -> r(status) REPRODUCED /
*! DIFFERS, r(leg) (`-` when none), r(parsed) (the number read, the bound's operator and limit, or `-`),
*! r(decimals), r(detail). port() is a number or a range min..max; a range, a bound and a token this reader does
*! not read go to the python step, whose COMPARE line decides. A port value that is NaN or a missing value (the
*! extended missing values .a to .z among them) is the kind `nan` (vfy_port): DIFFERS with no leg, the detail
*! naming it (`the port value NaN is not a number and meets no numeric leg`); the text Inf or -Inf, which this
*! module holds as no number, is the kind `none`: DIFFERS with the detail `the port value is not a number`.
*! class(), semethod() and sen() are taken as typed (asis) and read as written after one pair of outer double
*! quotes is dropped (vfy_asis): class(" sign-glyph ") is the class with its blanks, no class of this module;
*! semethod("mc-se:paper-n-100 ") keeps its trailing blank. fromglobals (internal: verify_cell's way of handing the
*! texts over) replaces token(), class(), semethod() and sen() by the globals VERIFY_ARG_TOKEN, VERIFY_ARG_CLASS,
*! VERIFY_ARG_SEMETHOD and VERIFY_ARG_SEN, read in Mata and cleared. The user's option is the one quoted expression
*! the token, the class, the method token or the count is ever part of; from there on the four texts, the print
*! as read and every detail are read, tested and joined in Mata (st_local, st_global: [M-5] st_local(), [M-5]
*! st_global()), handed to vfy_parse_token, vfy_pyargs, vfy_as_read, vfy_argfile, vfy_leg and vfy_pyrepr (the class
*! quoted as Python's repr writes it, on an empty print) through the globals VERIFY_ARG_TOKEN, VERIFY_ARG_CLASS,
*! VERIFY_ARG_SEMETHOD, VERIFY_ARG_SEN, VERIFY_ARG_TEXT, VERIFY_ARG_ARG and VERIFY_ARG_ASREAD, and the detail is
*! returned from Mata (return add, [P] return), never written into a quoted
*! expression of a command line: a class, a method token, a count text or a detail may hold a double quote, a
*! backtick, a dollar sign or the pair "'.
program define verify_compare, rclass
    version 14
    syntax, port(string) [token(string) decimals(integer -9999) class(string asis) se(string) semethod(string asis) sen(string asis) fromglobals]
    * every VERIFY_ARG_* global cleared at this public entry (after the four fromglobals reads): a callee's
    * fromglobals reads what a caller set and nothing left by an earlier call that stopped after setting one
    if "`fromglobals'" != "" {
        mata: st_local("token", st_global("VERIFY_ARG_TOKEN")); st_local("class", st_global("VERIFY_ARG_CLASS")); st_local("semethod", st_global("VERIFY_ARG_SEMETHOD")); st_local("sen", st_global("VERIFY_ARG_SEN"))
        mata: st_global("VERIFY_ARG_TOKEN", ""); st_global("VERIFY_ARG_CLASS", ""); st_global("VERIFY_ARG_SEMETHOD", ""); st_global("VERIFY_ARG_SEN", ""); st_global("VERIFY_ARG_ASREAD", ""); st_global("VERIFY_ARG_TEXT", ""); st_global("VERIFY_ARG_METHOD", ""); st_global("VERIFY_ARG_ARG", "")
    }
    else {
        mata: st_global("VERIFY_ARG_TOKEN", ""); st_global("VERIFY_ARG_CLASS", ""); st_global("VERIFY_ARG_SEMETHOD", ""); st_global("VERIFY_ARG_SEN", ""); st_global("VERIFY_ARG_ASREAD", ""); st_global("VERIFY_ARG_TEXT", ""); st_global("VERIFY_ARG_METHOD", ""); st_global("VERIFY_ARG_ARG", "")
        vfy_asis, text(`macval(class)')
        mata: st_local("class", st_global("r(s)"))
        vfy_asis, text(`macval(semethod)')
        mata: st_local("semethod", st_global("r(s)"))
        vfy_asis, text(`macval(sen)')
        mata: st_local("sen", st_global("r(s)"))
    }
    mata: st_local("cempty", strofreal(strlen(st_local("class")) == 0)); st_local("tempty", strofreal(strlen(st_local("token")) == 0))
    if `cempty' local class plain
    return local status "DIFFERS"
    return local leg "-"
    return local parsed "-"
    return local decimals "-"
    vfy_port, port(`"`port'"')
    local kind "`r(kind)'"
    local repr "`r(repr)'"
    if "`kind'" == "none" {
        return local detail "the port value is not a number"
        exit
    }
    if `tempty' {
        * an empty print yields no reading: the line the python step writes for it, the empty print and the class
        * quoted as Python's repr writes them (vfy_pyrepr; the empty print is two single quotes, char(39))
        mata: st_global("VERIFY_ARG_TEXT", st_local("class"))
        vfy_pyrepr, fromglobals
        mata: st_local("crepr", st_global("r(s)"))
        mata: st_rclear(); st_global("r(detail)", "the print " + char(39) + char(39) + " yields no numeric reading under class " + st_local("crepr") + " and states no bound")
        return add
        exit
    }
    local found = 0
    if "`kind'" == "number" | "`kind'" == "nan" {
        tempname x
        scalar `x' = r(x)
        mata: st_global("VERIFY_ARG_TOKEN", st_local("token")); st_global("VERIFY_ARG_CLASS", st_local("class"))
        vfy_parse_token, fromglobals
        local found = r(found)
    }
    if !`found' {
        tempfile af
        local decopt ""
        if `decimals' != -9999 local decopt "decimals(`decimals')"
        mata: st_global("VERIFY_ARG_TOKEN", st_local("token")); st_global("VERIFY_ARG_CLASS", st_local("class")); st_global("VERIFY_ARG_SEMETHOD", st_local("semethod")); st_global("VERIFY_ARG_SEN", st_local("sen"))
        vfy_pyargs, file("`af'") cmd(compare) repr(`repr') `decopt' se(`se') fromglobals
        vfy_pyline, argsfile("`af'") head(COMPARE) what(verify_compare)
        vfy_field, key(status) next(leg)
        return local status "`r(value)'"
        vfy_field, key(leg) next(parsed)
        return local leg "`r(value)'"
        vfy_field, key(parsed) next(decimals)
        return local parsed "`r(value)'"
        vfy_field, key(decimals) next(detail)
        return local decimals "`r(value)'"
        * the detail returned from r() as vfy_field set it (return add, [P] return): it may hold a double quote
        vfy_field, key(detail) as(detail)
        return add
        exit
    }
    * the number read is held in a scalar: every leg compares the double, never its macro text; the text as read is
    * taken from r() in Mata (it may hold a currency mark, a glyph or a bracket)
    tempname val
    scalar `val' = r(val)
    mata: st_local("text", st_global("r(text)"))
    local cls "`r(cls)'"
    local tdec = r(dec)
    local d = cond(`decimals' == -9999, `tdec', `decimals')
    mata: st_global("VERIFY_ARG_TEXT", st_local("text"))
    vfy_as_read, val(`val') dec(`tdec') given(`=cond(`decimals' == -9999, 0, 1)') fromglobals
    mata: st_local("asread", st_global("r(s)"))
    vfy_dec repr, x(`val')
    return local parsed "`r(s)'"
    return local decimals "`d'"
    local details ""
    local met ""
    local metdetail ""
    foreach leg in half-unit port-mc-3se relative-0.1pct printed-truncation prose-approx bound {
        if "`met'" != "" continue
        if "`leg'" == "bound" {
            * the last leg, after every numeric leg on the number read: the bound the print states (the python
            * step's read_bound), skipped where the print states none -- a token read as a number under sign-glyph
            * (<1 as -1) can state one; the port value goes as its serialisation, NaN among them
            * the python step is asked only where the print can state one: a token of number characters alone
            * (digits, the point, the comma, plus, hyphen-minus, the minus and dash glyphs of the token rule, the
            * table's whitespace, percent, per mille, brackets, a slash) names no operator phrase and reads no bound
            * (this module's own rule; the validator's bound reader returns none on every such token); the test is
            * Mata's (ustrregexm, [M-5] ustrregexm()) on the token's contents
            local numchars "0-9.,+\-%()\[\]/\x{2030}\x{2212}\x{2010}-\x{2015}\x{02D7}\x{FE63}\x{FF0D} \t\x{A0}\x{2009}\x{202F}\x{2002}\x{2003}\x{3000}"
            mata: st_local("numonly", strofreal(ustrregexm(st_local("token"), "[^" + st_local("numchars") + "]") != 1))
            if `numonly' continue
            tempfile bf
            vfy_argfile, file("`bf'") clear args(bound `repr')
            mata: st_global("VERIFY_ARG_ARG", st_local("token"))
            vfy_argfile, file("`bf'") fromglobals
            vfy_pyline, argsfile("`bf'") head(BOUND) what(verify_compare)
            vfy_field, key(ok) next(parsed)
            local bok "`r(value)'"
            vfy_field, key(detail)
            mata: st_local("bdetail", st_global("r(value)"))
            if "`bok'" == "true" {
                local met "bound"
                local metdetail : copy local bdetail
            }
            else if "`bok'" == "false" {
                mata: st_local("details", st_local("details") + (strlen(st_local("details")) == 0 ? "" : "; ") + st_local("bdetail"))
            }
            continue
        }
        if "`leg'" == "port-mc-3se" & "`se'" == "" continue
        if "`leg'" == "prose-approx" & "`cls'" != "prose-approx" continue
        mata: st_global("VERIFY_ARG_ASREAD", st_local("asread")); st_global("VERIFY_ARG_SEMETHOD", st_local("semethod")); st_global("VERIFY_ARG_SEN", st_local("sen"))
        vfy_leg, leg(`leg') port(`x') val(`val') dec(`d') se(`se') fromglobals
        if r(ok) {
            local met "`leg'"
            mata: st_local("metdetail", st_global("r(detail)"))
            continue
        }
        mata: st_local("details", st_local("details") + (strlen(st_local("details")) == 0 ? "" : "; ") + st_global("r(detail)"))
    }
    if "`met'" != "" {
        return local status "REPRODUCED"
        return local leg "`met'"
        mata: st_rclear(); st_global("r(detail)", st_local("metdetail"))
        return add
        exit
    }
    mata: st_rclear(); st_global("r(detail)", st_local("details"))
    return add
end
