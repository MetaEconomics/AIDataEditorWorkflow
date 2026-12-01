*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! verify_smoke, ledger(path) [port(string) out(path) label(string)]: every cell of a ledger through verify_cell with
*! one stand-in port value (1 unless port() gives one; a number or a range min..max): verify_read_cells loads the
*! ledger (the cells are the dataset in memory afterwards) -- a refused ledger displays `REFUSED [<label> ]<why>` and returns
*! r(refused) 1 with no SMOKE line; a python step that fails on a ledger that is not refused is one stop under the
*! value_id `-` -- then `verify_cell, obs(k) port(...)` on every observation 1/_N in the ledger's order under
*! capture, every error displayed as one line `SMOKE-STOP <value_id> r(<rc>)` (and appended to out() when given) and
*! counted, and the SMOKE line closes the run: `SMOKE [<label> ]cells=<n> reproduced=<n> differs=<n> na=<n>
*! stops=<n>` -> r(refused), r(cells), r(reproduced), r(differs), r(na), r(stops), r(line). A library in order gives
*! stops=0 on every ledger the validator accepts; the statuses on a stand-in value carry no verdict. The label, the
*! refusal text and every line are read, tested and joined in Mata (st_local, st_global: [M-5] st_local(), [M-5]
*! st_global()), displayed and written from the global VERIFY_LINE (verify_emit) and r(line) is set from Mata
*! (return add, [P] return), never written into a quoted expression of a command line: a label or a refusal text
*! may hold a double quote, a backtick, a dollar sign or the pair "'.
program define verify_smoke, rclass
    version 14
    syntax, ledger(string) [port(string) out(string) label(string)]
    * every VERIFY_ARG_* global cleared at this public entry: a callee's fromglobals reads what a caller set and
    * nothing left by an earlier call that stopped after setting one (st_global, [M-5] st_global())
    mata: st_global("VERIFY_ARG_TOKEN", ""); st_global("VERIFY_ARG_CLASS", ""); st_global("VERIFY_ARG_SEMETHOD", ""); st_global("VERIFY_ARG_SEN", ""); st_global("VERIFY_ARG_ASREAD", ""); st_global("VERIFY_ARG_TEXT", ""); st_global("VERIFY_ARG_METHOD", ""); st_global("VERIFY_ARG_ARG", "")
    if "`port'" == "" local port 1
    * the label and its trailing blank joined in Mata: a label may hold a quote
    mata: st_local("head", strlen(st_local("label")) == 0 ? "" : st_local("label") + " ")
    local cells = 0
    local nr = 0
    local nd = 0
    local nn = 0
    local stops = 0
    capture noisily verify_read_cells, ledger(`"`ledger'"') clear
    local rc = _rc
    * the refusal text may hold backquotes: it is read and joined in Mata, never expanded in an expression
    local hasref = 0
    if `rc' == 498 {
        mata: st_local("hasref", strofreal(strlen(st_global("VERIFY_REFUSED")) > 0))
    }
    if `hasref' {
        * the line is built, displayed, written and returned from Mata (verify_emit; return add, [P] return) and
        * never written into a command line
        mata: st_global("VERIFY_LINE", "REFUSED " + st_local("head") + st_global("VERIFY_REFUSED"))
        verify_emit, out(`"`out'"') show
        return scalar refused = 1
        return scalar cells = 0
        return scalar reproduced = 0
        return scalar differs = 0
        return scalar na = 0
        return scalar stops = 0
        mata: st_rclear(); st_global("r(line)", st_global("VERIFY_LINE"))
        return add
        exit
    }
    if `rc' {
        mata: st_global("VERIFY_LINE", "SMOKE-STOP - r(" + st_local("rc") + ")")
        verify_emit, out(`"`out'"') show
        local stops = 1
    }
    else {
        local cells = r(N)
    }
    forvalues k = 1/`cells' {
        * the value_id read in Mata (st_sdata, [M-5] st_data()): it is the ledger's text
        mata: st_local("id", st_sdata(`k', "value_id"))
        capture noisily verify_cell, obs(`k') port(`"`port'"') out(`"`out'"')
        local rc = _rc
        if `rc' {
            mata: st_global("VERIFY_LINE", "SMOKE-STOP " + st_local("id") + " r(" + st_local("rc") + ")")
            verify_emit, out(`"`out'"') show
            local ++stops
            continue
        }
        if "`r(status)'" == "REPRODUCED" local ++nr
        else if "`r(status)'" == "DIFFERS" local ++nd
        else if "`r(status)'" == "NA" local ++nn
    }
    * the SMOKE line built in Mata from the counts and the label, displayed and written from the global and
    * returned from Mata (return add, [P] return)
    mata: st_global("VERIFY_LINE", "SMOKE " + st_local("head") + "cells=" + st_local("cells") + " reproduced=" + st_local("nr") + " differs=" + st_local("nd") + " na=" + st_local("nn") + " stops=" + st_local("stops"))
    verify_emit, out(`"`out'"') show
    return scalar refused = 0
    return scalar cells = `cells'
    return scalar reproduced = `nr'
    return scalar differs = `nd'
    return scalar na = `nn'
    return scalar stops = `stops'
    mata: st_rclear(); st_global("r(line)", st_global("VERIFY_LINE"))
    return add
end
