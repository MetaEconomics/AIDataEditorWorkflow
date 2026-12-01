*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! verify_na, id(string) reason(string) [detail(string) out(path)]: the VERIFY-NA line -> r(status) = NA. The
*! reason is one of the tokens of the README of the companion repository MetaEconomics/AIDataEditorDatabase
*! (https://github.com/MetaEconomics/AIDataEditorDatabase) -- NOT-A-CALCULATION, NO-PRODUCING-CODE, OUT-OF-SCOPE,
*! NEEDS-ORIGINAL-SOFTWARE, or NONRUNNABLE:<label> with a runnability label (PACKAGE-DATA-ABSENT, PACKAGE-CODE-ABSENT, COMPUTE-TOO-HIGH,
*! SOFTWARE-UNAVAILABLE:<name> in lower case) -- else the call refuses by name (error 198). The reason is tested in
*! Mata (st_local, [M-5] st_local(); ustrregexm, [M-5] ustrregexm()) and the refusal is displayed from the global
*! VERIFY_LINE (verify_emit), never written into a quoted expression of a command line: a reason that is no token
*! may hold a double quote, a backtick, a dollar sign or the pair "'.
program define verify_na, rclass
    version 14
    syntax, id(string) reason(string) [detail(string) out(string)]
    * every VERIFY_ARG_* global cleared at this public entry: a callee's fromglobals reads what a caller set and
    * nothing left by an earlier call that stopped after setting one (st_global, [M-5] st_global())
    mata: st_global("VERIFY_ARG_TOKEN", ""); st_global("VERIFY_ARG_CLASS", ""); st_global("VERIFY_ARG_SEMETHOD", ""); st_global("VERIFY_ARG_SEN", ""); st_global("VERIFY_ARG_ASREAD", ""); st_global("VERIFY_ARG_TEXT", ""); st_global("VERIFY_ARG_METHOD", ""); st_global("VERIFY_ARG_ARG", "")
    mata: st_local("ok", strofreal(vfy_na_token_ok(st_local("reason"))))
    if !`ok' {
        mata: st_global("VERIFY_LINE", "verify_na: reason " + char(39) + st_local("reason") + char(39) + " is not a token of the Database README: one of NOT-A-CALCULATION, NO-PRODUCING-CODE, OUT-OF-SCOPE, NEEDS-ORIGINAL-SOFTWARE, NONRUNNABLE:<label>")
        verify_emit, error
        exit 198
    }
    * the detail folded to one line and the line built in Mata, displayed and written from the global VERIFY_LINE
    * (verify_emit): a detail may hold a double quote or the pair "', and no line is written into a command line
    mata: st_global("VERIFY_LINE", "VERIFY-NA " + st_local("id") + " reason=" + st_local("reason") + " detail=" + ustrtrim(ustrregexra(st_local("detail"), "[\t\n\x0B\f\r\x1C-\x1F \x{85}\x{A0}\x{1680}\x{2000}-\x{200A}\x{2028}\x{2029}\x{202F}\x{205F}\x{3000}]+", " ")))
    verify_emit, out(`"`out'"') show
    {
        if "$VERIFY_N_NA" == "" global VERIFY_N_NA = 0
        global VERIFY_N_NA = $VERIFY_N_NA + 1
    }
    return local status "NA"
end

mata:
mata set matastrict on
// 1 where the reason is one of the Database README's tokens: the four plain tokens, or NONRUNNABLE: followed by a
// runnability label (the three plain labels, or SOFTWARE-UNAVAILABLE: followed by a lower-case name)
real scalar vfy_na_token_ok(string scalar reason)
{
    string scalar label
    if (anyof(("NOT-A-CALCULATION", "NO-PRODUCING-CODE", "OUT-OF-SCOPE", "NEEDS-ORIGINAL-SOFTWARE"), reason)) return(1)
    if (substr(reason, 1, 12) != "NONRUNNABLE:") return(0)
    label = substr(reason, 13, .)
    if (anyof(("PACKAGE-DATA-ABSENT", "PACKAGE-CODE-ABSENT", "COMPUTE-TOO-HIGH"), label)) return(1)
    if (substr(label, 1, 21) != "SOFTWARE-UNAVAILABLE:") return(0)
    return(ustrregexm(substr(label, 22, .), "^[a-z0-9][a-z0-9._+-]*\z") == 1)
}
end
