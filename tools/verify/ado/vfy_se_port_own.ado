*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_se_port_own, [method(string asis) fromglobals]: r(ok) = 1 when a reproduced_se_method token names the port's own resampling error (the
*! families the README of the companion repository MetaEconomics/AIDataEditorDatabase
*! (https://github.com/MetaEconomics/AIDataEditorDatabase) names: mc / mc-* / mcse-*, monte-carlo, bootstrap, seed, posterior, with any :<detail>; a family
*! token followed by - and a suffix whose first word is printed, regression, cluster, robust, delta-on-printed or
*! t-stat is not, nor are those heads themselves), else 0. The head's ends are stripped of the module's whitespace table
*! (ASCII whitespace, the information separators U+001C to U+001F and the Unicode whitespace of the token rule: the set
*! Python's str.strip() strips), as the validator's se_method_port_own strips them; the :<detail> is read as written.
*! method() is taken as typed (asis) and read as written after one pair of outer double quotes is dropped (vfy_asis);
*! fromglobals (internal: the other verify programs' way of handing the token over) replaces method() by the global
*! VERIFY_ARG_METHOD, read in Mata and cleared. The token is read from its macro and tested in Mata (st_local, [M-5]
*! st_local(); ustrregexra, [M-5] ustrregexm()), never written into a quoted expression of a command line: a token may
*! hold a double quote, a backtick, a dollar sign or the pair "'.
program define vfy_se_port_own, rclass
    version 14
    syntax, [method(string asis) fromglobals]
    if "`fromglobals'" != "" {
        mata: st_local("method", st_global("VERIFY_ARG_METHOD")); st_global("VERIFY_ARG_METHOD", "")
    }
    else {
        vfy_asis, text(`macval(method)')
        mata: st_local("method", st_global("r(s)"))
    }
    mata: st_local("ok", strofreal(vfy_se_port_own_ok(st_local("method"))))
    return scalar ok = `ok'
end

mata:
mata set matastrict on
// 1 where the head of the token (the text before any colon, its ends stripped of the whitespace table) is a family
// name, or a family name, a hyphen and a suffix whose first word is not an excluded word; the flag is set in the
// loops and read after them (this module's rule)
real scalar vfy_se_port_own_ok(string scalar method)
{
    string scalar head, ws, suffix, pre
    string rowvector excluded, families, prefixes
    real scalar k, i, j, verdict
    head = method
    k = strpos(head, ":")
    if (k > 0) head = substr(head, 1, k - 1)
    ws = "[\t\n\x0B\f\r\x1C-\x1F \x{85}\x{A0}\x{1680}\x{2000}-\x{200A}\x{2028}\x{2029}\x{202F}\x{205F}\x{3000}]"
    head = ustrregexra(head, "^" + ws + "+|" + ws + "+\z", "")
    excluded = ("printed", "regression", "cluster", "robust", "delta-on-printed", "t-stat")
    families = ("mc", "monte-carlo", "bootstrap", "seed", "posterior")
    prefixes = ("monte-carlo", "mcse", "mc", "bootstrap", "seed", "posterior")
    // 0 undecided, 1 yes, -1 no
    verdict = 0
    for (i = 1; i <= cols(excluded); i++) {
        if (head == excluded[i]) verdict = -1
    }
    if (verdict == 0) {
        for (i = 1; i <= cols(families); i++) {
            if (head == families[i]) verdict = 1
        }
    }
    if (verdict == 0) {
        for (i = 1; i <= cols(prefixes); i++) {
            if (verdict != 0) continue
            pre = prefixes[i] + "-"
            if (substr(head, 1, strlen(pre)) == pre) {
                suffix = substr(head, strlen(pre) + 1, .)
                if (strlen(suffix) == 0) {
                    verdict = -1
                    continue
                }
                verdict = 1
                for (j = 1; j <= cols(excluded); j++) {
                    if (suffix == excluded[j]) verdict = -1
                    if (substr(suffix, 1, strlen(excluded[j] + "-")) == excluded[j] + "-") verdict = -1
                }
            }
        }
    }
    return(verdict == 1)
}
end
