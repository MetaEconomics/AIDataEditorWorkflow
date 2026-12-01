*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_pyline, argsfile(path) head(string) what(string): runs the python step on the arguments file and returns
*! its one output line opening with `head ` in r(line) and in the global VERIFY_PYLINE, the line vfy_field reads;
*! error 498 naming what() where there is none. Internal to the verify ado programs.
program define vfy_pyline, rclass
    version 14
    syntax, argsfile(string) head(string) what(string)
    vfy_python, argsfile("`argsfile'")
    local n = r(n)
    * the first line opening with `head ` is found and returned in Mata (st_global, [M-5] st_global(); return add,
    * [P] return) and held in the global VERIFY_PYLINE for vfy_field: a line carries a detail that may hold a double
    * quote or the pair "', and no line is written into a quoted expression of a command line
    mata: vfy_pyline_pick(`n', st_local("head") + " ")
    if `found' == 0 {
        display as error _asis "`what': the python step failed"
        exit 498
    }
    return add
end

mata:
mata set matastrict on
// the caller's local found is 1 and r(line) and the global VERIFY_PYLINE are the first of r(line1) ... r(lineN)
// opening with key, else found is 0 and both are empty; r() is cleared before r(line) is set
void vfy_pyline_pick(real scalar n, string scalar key)
{
    real scalar i
    string scalar line, pick
    pick = ""
    st_local("found", "0")
    for (i = 1; i <= n; i++) {
        line = st_global("r(line" + strofreal(i) + ")")
        if (substr(line, 1, strlen(key)) == key) {
            pick = line
            st_local("found", "1")
            break
        }
    }
    st_rclear()
    st_global("r(line)", pick)
    st_global("VERIFY_PYLINE", pick)
}
end
