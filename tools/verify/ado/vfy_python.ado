*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_python, argsfile(path): one shell step `python3 -m tools.verify @<argsfile>` with the repository root on
*! PYTHONPATH (VERIFY_LIB when set, else three directories above this ado file); the arguments are the file's lines,
*! one per line, written by vfy_argfile -- no argument passes through the shell. The output lines are read back
*! into r(line1) ... r(lineN), r(n) and r(rc), from Mata. Internal to the verify ado programs.
program define vfy_python, rclass
    version 14
    syntax, argsfile(string)
    local root : environment VERIFY_LIB
    if "`root'" == "" {
        quietly findfile vfy_python.ado
        local here = subinstr("`r(fn)'", "\", "/", .)
        local root = substr("`here'", 1, strrpos("`here'", "/") - 1)
        forvalues k = 1/3 {
            local root = substr("`root'", 1, strrpos("`root'", "/") - 1)
        }
        * this program's rule: a name that opens with neither / nor a drive letter (the name findfile returns for an
        * ado path given relative, adopath ++ "tools/verify/ado") is joined to c(pwd) (the search path holds the
        * current directory as the entry `.`, [P] sysdir)
        if substr("`root'", 1, 1) != "/" & substr("`root'", 2, 1) != ":" {
            local pwd = subinstr("`c(pwd)'", "\", "/", .)
            local root = cond("`root'" == "", "`pwd'", "`pwd'/`root'")
        }
    }
    local py : environment VERIFY_PYTHON
    if "`py'" == "" local py python3
    tempfile out
    if "`c(os)'" == "Windows" {
        shell cd /d "`root'" && `py' -m tools.verify "@`argsfile'" > "`out'"
    }
    else {
        shell PYTHONPATH="`root'" `py' -m tools.verify "@`argsfile'" > "`out'"
    }
    * the output lines are read in Mata (cat, [M-5] cat(): the lines of the file, their new-line characters removed)
    * and placed in r(line1) ... r(lineN) from Mata (st_global, [M-5] st_global(); return add, [P] return): a line
    * of the python step carries a detail that may hold a double quote or the pair "', and no line is written into
    * a quoted expression of a command line; a file that cannot be read is r(n) 0, r(rc) 1
    mata: st_local("outok", strofreal(fileexists(st_local("out"))))
    if !`outok' {
        return scalar n = 0
        return scalar rc = 1
        exit
    }
    mata: vfy_python_lines(st_local("out"))
    return add
    return scalar rc = 0
end

mata:
mata set matastrict on
// r(line1) ... r(lineN) the lines of the file and r(n) their count, set after r() is cleared
void vfy_python_lines(string scalar path)
{
    string colvector lines
    real scalar i
    lines = cat(path)
    st_rclear()
    for (i = 1; i <= rows(lines); i++) {
        st_global("r(line" + strofreal(i) + ")", lines[i])
    }
    st_numscalar("r(n)", rows(lines))
}
end
