*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_leg, leg(name) port(#) val(#) dec(#) [asread(string) se(string) semethod(string asis) sen(string asis)
*! fromglobals]: one numeric leg on a read token -> r(ok) 1/0, r(detail); the arithmetic of the ledger validator as
*! vfy_dec states it: half-unit (the value printed at dec decimals equals the print, or the exact decimal gap of
*! the shortest read-back digits is at most half a unit), printed-truncation (the digits truncated toward zero at
*! dec decimals equal the print), relative-0.1pct, prose-approx (within one unit of the last digit), port-mc-3se
*! (within three times the port's own error: positive, below the print's magnitude, under a port-own token; the
*! sweep count sen() -- the ledger's reproduced_se_n, an integer, a description, or empty -- is named in the detail
*! as vfy_se_sweep reads it, nothing refused on it; the leg is the row of the README of the companion repository
*! MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase), the port's own error
*! alone; where the method's :<detail> carries exactly one word paper-n-<m>, the last word, ASCII digits and
*! nothing after them (vfy_se_paper_count) the detail names the count, `, paper-n <m>`, and nothing else). A sign
*! flip against the print meets none. port() and val() are numbers or scalar names; this module's rule: every
*! double a leg compares is held in a scalar from the moment it is read, and no comparison reads a double back
*! from macro text. asread() is the print as the detail names it. semethod() and sen() are taken as typed (asis)
*! and read as written after one pair of outer double quotes is dropped (vfy_asis). fromglobals (internal: the
*! other verify programs' way of handing the texts over) replaces asread(), semethod() and sen() by the globals
*! VERIFY_ARG_ASREAD, VERIFY_ARG_SEMETHOD and VERIFY_ARG_SEN, read in Mata and cleared, and the texts go on to
*! vfy_se_port_own, vfy_pyrepr, vfy_se_sweep and vfy_se_paper_count the same way (VERIFY_ARG_METHOD,
*! VERIFY_ARG_TEXT, VERIFY_ARG_SEN). The print, the method token, its repr and every detail are read, tested and
*! built in Mata (st_local, st_global: [M-5] st_local(), [M-5] st_global()) and the detail is returned from Mata
*! (return add, [P] return), never written into a quoted expression of a command line: a token, a repr or a
*! print may hold a double quote, a backtick, a dollar sign or the pair "' ([U] 18.3.5 Double quotes).
program define vfy_leg, rclass
    version 14
    syntax, leg(string) port(string) val(string) dec(integer) [asread(string) se(string) semethod(string asis) sen(string asis) fromglobals]
    if "`fromglobals'" != "" {
        mata: st_local("asread", st_global("VERIFY_ARG_ASREAD")); st_local("semethod", st_global("VERIFY_ARG_SEMETHOD")); st_local("sen", st_global("VERIFY_ARG_SEN"))
        mata: st_global("VERIFY_ARG_ASREAD", ""); st_global("VERIFY_ARG_SEMETHOD", ""); st_global("VERIFY_ARG_SEN", "")
    }
    else {
        vfy_asis, text(`macval(semethod)')
        mata: st_local("semethod", st_global("r(s)"))
        vfy_asis, text(`macval(sen)')
        mata: st_local("sen", st_global("r(s)"))
    }
    tempname r v
    scalar `r' = `port'
    scalar `v' = `val'
    vfy_dec repr, x(`r')
    local rrepr "`r(s)'"
    return scalar ok = 0
    if missing(`r') {
        mata: st_rclear(); st_global("r(detail)", st_local("leg") + ": the port value NaN is not a number and meets no numeric leg")
        return add
        exit
    }
    if `v' != 0 & `r' != 0 & ((`r' > 0) != (`v' > 0)) {
        mata: st_rclear(); st_global("r(detail)", st_local("leg") + ": the port value " + st_local("rrepr") + " is of the opposite sign to the print " + st_local("asread") + ": a sign flip meets no numeric leg")
        return add
        exit
    }
    if "`leg'" == "half-unit" {
        vfy_dec fixed, x(`r') dec(`dec')
        local fr "`r(s)'"
        vfy_dec fixed, x(`v') dec(`dec')
        local fv "`r(s)'"
        local ok = ("`fr'" == "`fv'")
        if !`ok' {
            vfy_dec repr, x(`v')
            vfy_dec gap_le_half, a(`rrepr') b(`r(s)') dec(`dec')
            local ok = r(ok)
        }
        return scalar ok = `ok'
        mata: st_rclear(); st_global("r(detail)", "half-unit at " + st_local("dec") + " decimal(s) against " + st_local("asread"))
        return add
        exit
    }
    if "`leg'" == "printed-truncation" {
        vfy_dec trunc, x(`r') dec(`dec')
        local tr "`r(s)'"
        vfy_dec fixed, x(`v') dec(`dec')
        return scalar ok = ("`tr'" == "`r(s)'")
        mata: st_rclear(); st_global("r(detail)", "printed-truncation at " + st_local("dec") + " decimal(s) against " + st_local("asread"))
        return add
        exit
    }
    if "`leg'" == "relative-0.1pct" {
        if `v' == 0 {
            return scalar ok = (`r' == 0)
            return local detail "relative-0.1pct against a printed zero"
            exit
        }
        return scalar ok = (abs(`r' - `v') / abs(`v') <= 0.001)
        mata: st_rclear(); st_global("r(detail)", "relative-0.1pct: |" + st_local("rrepr") + " - " + st_local("asread") + "| / |" + st_local("asread") + "|")
        return add
        exit
    }
    if "`leg'" == "prose-approx" {
        tempname unit
        scalar `unit' = 10^(-`dec')
        vfy_dec frepr, x(`unit')
        local urepr "`r(s)'"
        return scalar ok = (abs(`r' - `v') <= `unit' * (1 + 1e-9))
        mata: st_rclear(); st_global("r(detail)", "prose-approx: within " + st_local("urepr") + " of " + st_local("asread"))
        return add
        exit
    }
    if "`leg'" == "port-mc-3se" {
        local why ""
        tempname cse
        mata: st_local("sepending", strofreal(st_local("se") == "pending")); st_local("seempty", strofreal(strlen(st_local("se")) == 0))
        if `sepending' local why "reproduced_se is pending"
        else {
            capture scalar `cse' = `se'
            if _rc | `seempty' local why "reproduced_se is not a number"
            else if missing(`cse') local why "reproduced_se is not a number"
            else if `cse' <= 0 local why "reproduced_se is zero or negative"
            else {
                mata: st_global("VERIFY_ARG_METHOD", st_local("semethod"))
                vfy_se_port_own, fromglobals
                if !r(ok) {
                    * the refused token quoted as Python's repr writes it (vfy_pyrepr), the detail of the python step
                    mata: st_global("VERIFY_ARG_TEXT", st_local("semethod"))
                    vfy_pyrepr, fromglobals
                    mata: st_local("mrepr", st_global("r(s)"))
                    mata: st_local("why", "reproduced_se_method " + st_local("mrepr") + " is not the port's own resampling error")
                }
                else if abs(`cse') >= abs(`v') local why "reproduced_se at or above the magnitude of the printed value"
            }
        }
        mata: st_local("whyempty", strofreal(strlen(st_local("why")) == 0))
        if !`whyempty' {
            mata: st_rclear(); st_global("r(detail)", "port-mc-3se refused: " + st_local("why"))
            return add
            exit
        }
        mata: st_global("VERIFY_ARG_SEN", st_local("sen"))
        vfy_se_sweep, fromglobals
        local cnt "`r(name)'"
        mata: st_global("VERIFY_ARG_METHOD", st_local("semethod"))
        vfy_se_paper_count, fromglobals
        local mm "`r(mtext)'"
        local paper ""
        if "`mm'" != "" local paper ", paper-n `mm'"
        vfy_dec repr, x(`cse')
        local cserepr "`r(s)'"
        return scalar ok = (abs(`r' - `v') <= 3 * `cse')
        mata: st_rclear(); st_global("r(detail)", "port-mc-3se: |" + st_local("rrepr") + " - " + st_local("asread") + "| <= 3 x " + st_local("cserepr") + " (reproduced_se_n " + st_local("cnt") + st_local("paper") + ")")
        return add
        exit
    }
    display as error _asis "vfy_leg: not a leg: `leg'"
    exit 198
end
