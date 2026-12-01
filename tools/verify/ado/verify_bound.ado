*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! verify_bound, port(#) [text(string) fromglobals]: the bound leg by the python step (the ledger validator's
*! read_bound and bound_holds) -> r(ok) 1 / 0 / . where the reader reads no bound, r(parsed) (the operator glued to
*! its limit, `-` where none), r(detail). fromglobals (internal: the other verify programs' way of handing the
*! print over) replaces text() by the global VERIFY_ARG_TEXT, read in Mata and cleared; the print is tested for
*! emptiness in Mata (st_local, [M-5] st_local()) and handed to vfy_argfile through the global VERIFY_ARG_ARG,
*! never written into a quoted expression of a command line: a print may hold a double quote, a backtick, a dollar
*! sign or the pair "'.
program define verify_bound, rclass
    version 14
    syntax, port(string) [text(string) fromglobals]
    * every VERIFY_ARG_* global cleared at this public entry (after the fromglobals read): a callee's fromglobals
    * reads what a caller set and nothing left by an earlier call that stopped after setting one
    if "`fromglobals'" != "" {
        mata: st_local("text", st_global("VERIFY_ARG_TEXT"))
    }
    mata: st_global("VERIFY_ARG_TOKEN", ""); st_global("VERIFY_ARG_CLASS", ""); st_global("VERIFY_ARG_SEMETHOD", ""); st_global("VERIFY_ARG_SEN", ""); st_global("VERIFY_ARG_ASREAD", ""); st_global("VERIFY_ARG_TEXT", ""); st_global("VERIFY_ARG_METHOD", ""); st_global("VERIFY_ARG_ARG", "")
    vfy_port, port(`"`port'"')
    if "`r(kind)'" != "number" {
        return scalar ok = 0
        return local parsed "-"
        return local detail "bound: the port value is not a number"
        exit
    }
    tempfile af
    vfy_argfile, file("`af'") clear args(bound `r(repr)')
    mata: st_local("tempty", strofreal(strlen(st_local("text")) == 0))
    if `tempty' vfy_argfile, file("`af'") emptyarg
    else {
        mata: st_global("VERIFY_ARG_ARG", st_local("text"))
        vfy_argfile, file("`af'") fromglobals
    }
    vfy_pyline, argsfile("`af'") head(BOUND) what(verify_bound)
    vfy_field, key(ok) next(parsed)
    local okf "`r(value)'"
    vfy_field, key(parsed) next(detail)
    local parsed "`r(value)'"
    return scalar ok = cond("`okf'" == "true", 1, cond("`okf'" == "false", 0, .))
    return local parsed "`parsed'"
    * the detail returned from r() as vfy_field set it (return add, [P] return): it may hold a double quote
    vfy_field, key(detail) as(detail)
    return add
end
