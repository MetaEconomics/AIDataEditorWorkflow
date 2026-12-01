*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! verify_printed, port(string) token(string) [decimals(#) class(string asis)]: the numeric legs in the order of
*! the README of the companion repository MetaEconomics/AIDataEditorDatabase
*! (https://github.com/MetaEconomics/AIDataEditorDatabase) -- half-unit, relative-0.1pct, printed-truncation, prose-approx (an approximate print only) ->
*! r(ok) 1/0, r(leg) (empty when none), r(detail). A range-valued port() (min..max) or a token this reader does
*! not read goes to the python step (verify_printed there), whose PRINTED line decides. class() is taken as typed
*! (asis) and read as written after one pair of outer double quotes is dropped (vfy_asis). The user's options are
*! the one quoted expression the token and the class are ever part of; from there on the token, the class, the
*! print as read and every detail are read, tested and joined in Mata (st_local, st_global: [M-5] st_local(),
*! [M-5] st_global()), handed to vfy_parse_token, vfy_pyargs, vfy_as_read and vfy_leg through the globals
*! VERIFY_ARG_TOKEN, VERIFY_ARG_CLASS, VERIFY_ARG_TEXT and VERIFY_ARG_ASREAD, and the detail is returned from Mata
*! (return add, [P] return), never written into a quoted expression of a command line: a class or a detail may
*! hold a double quote, a backtick, a dollar sign or the pair "'.
program define verify_printed, rclass
    version 14
    syntax, port(string) token(string) [decimals(integer -9999) class(string asis)]
    * every VERIFY_ARG_* global cleared at this public entry: a callee's fromglobals reads what a caller set and
    * nothing left by an earlier call that stopped after setting one (st_global, [M-5] st_global())
    mata: st_global("VERIFY_ARG_TOKEN", ""); st_global("VERIFY_ARG_CLASS", ""); st_global("VERIFY_ARG_SEMETHOD", ""); st_global("VERIFY_ARG_SEN", ""); st_global("VERIFY_ARG_ASREAD", ""); st_global("VERIFY_ARG_TEXT", ""); st_global("VERIFY_ARG_METHOD", ""); st_global("VERIFY_ARG_ARG", "")
    vfy_asis, text(`macval(class)')
    mata: st_local("class", st_global("r(s)"))
    mata: st_local("cempty", strofreal(strlen(st_local("class")) == 0))
    if `cempty' local class plain
    return scalar ok = 0
    return local leg ""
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
        mata: st_global("VERIFY_ARG_TOKEN", st_local("token")); st_global("VERIFY_ARG_CLASS", st_local("class"))
        vfy_parse_token, fromglobals
        local found = r(found)
    }
    if !`found' {
        tempfile af
        local decopt ""
        if `decimals' != -9999 local decopt "decimals(`decimals')"
        * the four texts vfy_pyargs reads set here, the method and the count empty: this program takes none
        mata: st_global("VERIFY_ARG_TOKEN", st_local("token")); st_global("VERIFY_ARG_CLASS", st_local("class")); st_global("VERIFY_ARG_SEMETHOD", ""); st_global("VERIFY_ARG_SEN", "")
        vfy_pyargs, file("`af'") cmd(printed) repr(`repr') `decopt' fromglobals
        vfy_pyline, argsfile("`af'") head(PRINTED) what(verify_printed)
        vfy_field, key(ok) next(leg)
        return scalar ok = ("`r(value)'" == "true")
        vfy_field, key(leg) next(detail)
        return local leg = cond("`r(value)'" == "-", "", "`r(value)'")
        * the detail returned from r() as vfy_field set it (return add, [P] return): it may hold a double quote
        vfy_field, key(detail) as(detail)
        return add
        exit
    }
    * the number read is held in a scalar; the text as read is taken from r() in Mata (it may hold a currency
    * mark, a glyph or a bracket)
    tempname val
    scalar `val' = r(val)
    mata: st_local("text", st_global("r(text)"))
    local cls "`r(cls)'"
    local tdec = r(dec)
    local d = cond(`decimals' == -9999, `tdec', `decimals')
    mata: st_global("VERIFY_ARG_TEXT", st_local("text"))
    vfy_as_read, val(`val') dec(`tdec') given(`=cond(`decimals' == -9999, 0, 1)') fromglobals
    mata: st_local("asread", st_global("r(s)"))
    local details ""
    local met ""
    local metdetail ""
    foreach leg in half-unit relative-0.1pct printed-truncation prose-approx {
        if "`met'" != "" continue
        if "`leg'" == "prose-approx" & "`cls'" != "prose-approx" continue
        * the three texts vfy_leg reads set here, the method and the count empty: this program takes none
        mata: st_global("VERIFY_ARG_ASREAD", st_local("asread")); st_global("VERIFY_ARG_SEMETHOD", ""); st_global("VERIFY_ARG_SEN", "")
        vfy_leg, leg(`leg') port(`x') val(`val') dec(`d') fromglobals
        if r(ok) {
            local met "`leg'"
            mata: st_local("metdetail", st_global("r(detail)"))
            continue
        }
        mata: st_local("details", st_local("details") + (strlen(st_local("details")) == 0 ? "" : "; ") + st_global("r(detail)"))
    }
    if "`met'" != "" {
        return scalar ok = 1
        return local leg "`met'"
        mata: st_rclear(); st_global("r(detail)", st_local("metdetail"))
        return add
        exit
    }
    mata: st_rclear(); st_global("r(detail)", st_local("details"))
    return add
end
