*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! verify_mc, port(string) token(string) se(#) [semethod(string asis) sen(string asis)]: the port-mc-3se leg, within three
*! times the port's own resampling error; sen() (the ledger's reproduced_se_n, a count or a description) is the
*! sweep count behind the error, named in r(detail) as vfy_se_sweep reads it (the README of the companion repository
*! MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase) sets no minimum
*! on it); where semethod()'s :<detail> ends in the word paper-n-<m> (vfy_se_paper_count) the detail names the
*! count, `, paper-n <m>`, and nothing else -> r(ok) 1/0, r(leg) = port-mc-3se, r(detail). A range-valued
*! port() or a token this reader does not read goes to the python step (verify_mc there). semethod() and sen() are
*! taken as typed (asis) and read as written after one pair of outer double quotes is dropped (vfy_asis). The
*! user's options are the one quoted expression the token, the method token and the count are ever part of; from
*! there on the three texts and the print as read are read in Mata (st_local, st_global: [M-5] st_local(), [M-5]
*! st_global()), handed to vfy_parse_token, vfy_pyargs and vfy_leg through the globals VERIFY_ARG_TOKEN,
*! VERIFY_ARG_CLASS, VERIFY_ARG_SEMETHOD, VERIFY_ARG_SEN and VERIFY_ARG_ASREAD, and the detail is returned from
*! Mata (return add, [P] return), never written into a quoted expression of a command line: a method token, a
*! count text or a detail may hold a double quote, a backtick, a dollar sign or the pair "'.
program define verify_mc, rclass
    version 14
    syntax, port(string) token(string) se(string) [semethod(string asis) sen(string asis)]
    * every VERIFY_ARG_* global cleared at this public entry: a callee's fromglobals reads what a caller set and
    * nothing left by an earlier call that stopped after setting one (st_global, [M-5] st_global())
    mata: st_global("VERIFY_ARG_TOKEN", ""); st_global("VERIFY_ARG_CLASS", ""); st_global("VERIFY_ARG_SEMETHOD", ""); st_global("VERIFY_ARG_SEN", ""); st_global("VERIFY_ARG_ASREAD", ""); st_global("VERIFY_ARG_TEXT", ""); st_global("VERIFY_ARG_METHOD", ""); st_global("VERIFY_ARG_ARG", "")
    vfy_asis, text(`macval(semethod)')
    mata: st_local("semethod", st_global("r(s)"))
    vfy_asis, text(`macval(sen)')
    mata: st_local("sen", st_global("r(s)"))
    return scalar ok = 0
    return local leg "port-mc-3se"
    vfy_port, port(`"`port'"')
    local kind "`r(kind)'"
    local repr "`r(repr)'"
    if "`kind'" == "none" {
        return local detail "the port value is not a number"
        exit
    }
    local found = 0
    if "`kind'" == "number" | "`kind'" == "nan" {
        tempname x
        scalar `x' = r(x)
        mata: st_global("VERIFY_ARG_TOKEN", st_local("token")); st_global("VERIFY_ARG_CLASS", "plain")
        vfy_parse_token, fromglobals
        local found = r(found)
    }
    if !`found' {
        tempfile af
        mata: st_global("VERIFY_ARG_TOKEN", st_local("token")); st_global("VERIFY_ARG_CLASS", ""); st_global("VERIFY_ARG_SEMETHOD", st_local("semethod")); st_global("VERIFY_ARG_SEN", st_local("sen"))
        vfy_pyargs, file("`af'") cmd(mc) repr(`repr') se(`se') fromglobals
        vfy_pyline, argsfile("`af'") head(MC) what(verify_mc)
        vfy_field, key(ok) next(leg)
        return scalar ok = ("`r(value)'" == "true")
        * the detail returned from r() as vfy_field set it (return add, [P] return): it may hold a double quote
        vfy_field, key(detail) as(detail)
        return add
        exit
    }
    * the number read is held in a scalar; the text as read is taken from r() in Mata (it may hold a currency
    * mark, a glyph or a bracket) and handed to vfy_leg as the print the detail names
    tempname val
    scalar `val' = r(val)
    local tdec = r(dec)
    mata: st_global("VERIFY_ARG_ASREAD", st_global("r(text)")); st_global("VERIFY_ARG_SEMETHOD", st_local("semethod")); st_global("VERIFY_ARG_SEN", st_local("sen"))
    vfy_leg, leg(port-mc-3se) port(`x') val(`val') dec(`tdec') se(`se') fromglobals
    return scalar ok = r(ok)
    * r(detail) returned as vfy_leg set it (return add, [P] return)
    return add
end
