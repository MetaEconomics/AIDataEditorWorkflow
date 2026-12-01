*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_field, key(string) [next(string) as(name)]: the value of ` key=` on the output line of the python step
*! vfy_pyline last returned (the global VERIFY_PYLINE), up to ` next=` (or the end of the line when next() is
*! empty), in r(value) or, with as(), in r(<name>) in its place (so that a caller's `return add` returns it under
*! that name and nothing else). The line is read from the global and cut in Mata, and the value placed in r() from
*! Mata (st_global, [M-5] st_global(); return add, [P] return): a value may hold a double quote or the pair "', and
*! no line is written into a command line. Internal to the verify ado programs.
program define vfy_field, rclass
    version 14
    syntax, key(string) [next(string) as(name)]
    mata: vfy_field_cut(st_global("VERIFY_PYLINE"), " " + st_local("key") + "=", st_local("next"), st_local("as"))
    return add
end

mata:
mata set matastrict on
// r(value), or r(<as>) where as is given: the text after the first keyeq, up to the first ` next=` after it where
// next is given, else to the end; empty where keyeq does not occur; r() is cleared first and holds that one result
void vfy_field_cut(string scalar line, string scalar keyeq, string scalar next, string scalar as)
{
    real scalar p, q
    string scalar s
    s = ""
    p = strpos(line, keyeq)
    if (p > 0) {
        s = substr(line, p + strlen(keyeq), .)
        if (strlen(next) > 0) {
            q = strpos(s, " " + next + "=")
            if (q > 0) s = substr(s, 1, q - 1)
        }
    }
    st_rclear()
    st_global("r(" + (strlen(as) > 0 ? as : "value") + ")", s)
}
end
