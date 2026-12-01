*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! verify_pin, [root(path)]: the library's pin for the VERIFY-VERDICT line, in r(pin): the 40-hex output of
*! `git -C <root> rev-parse HEAD` (run through shell into a tempfile) where the root is a git checkout, else the
*! first line of the file <root>/.PIN when it exists, read under the one rule of every language (vfy_pin_file:
*! ASCII spaces, tabs and carriage returns stripped at both ends, nothing else; an empty line after that is
*! unpinned; the full 40-hex commit or the word unpinned is the pin; any other line stops by name,
*! VERIFY-PIN-INVALID) -- else the word `unpinned`. The root is root()
*! when given, else VERIFY_LIB when set, else the repository root three directories above this ado file.
program define verify_pin, rclass
    version 14
    syntax, [root(string)]
    if `"`root'"' == "" local root : environment VERIFY_LIB
    if "`root'" == "" {
        quietly findfile verify_pin.ado
        local here = subinstr("`r(fn)'", "\", "/", .)
        local root = substr("`here'", 1, strrpos("`here'", "/") - 1)
        forvalues k = 1/3 {
            local root = substr("`root'", 1, strrpos("`root'", "/") - 1)
        }
        * a relative ado path (adopath ++ "tools/verify/ado") resolves against the working directory
        if substr("`root'", 1, 1) != "/" & substr("`root'", 2, 1) != ":" {
            local pwd = subinstr("`c(pwd)'", "\", "/", .)
            local root = cond("`root'" == "", "`pwd'", "`pwd'/`root'")
        }
    }
    tempfile out
    if "`c(os)'" == "Windows" {
        shell git -C "`root'" rev-parse HEAD > "`out'" 2>NUL
    }
    else {
        shell git -C "`root'" rev-parse HEAD > "`out'" 2>/dev/null
    }
    local sha ""
    tempname fh
    capture file open `fh' using "`out'", read text
    if _rc == 0 {
        file read `fh' line
        if r(eof) == 0 local sha `"`macval(line)'"'
        file close `fh'
    }
    mata: st_local("sha", strtrim(st_local("sha")))
    if ustrregexm("`sha'", "^[0-9a-f]{40}$") {
        return local pin "`sha'"
        exit
    }
    vfy_pin_file, root("`root'")
    if `"`r(pin)'"' != "" {
        return local pin `"`r(pin)'"'
        exit
    }
    return local pin "unpinned"
end
