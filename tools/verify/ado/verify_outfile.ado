*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! verify_outfile, path(path): the log file the caller names -- its directory created, the file touched -- in r(path).
program define verify_outfile, rclass
    version 14
    syntax, path(string)
    local p = subinstr("`path'", "\", "/", .)
    local k = strrpos("`p'", "/")
    if `k' > 0 {
        local d = substr("`p'", 1, `k' - 1)
        capture mkdir "`d'"
    }
    tempname fh
    file open `fh' using `"`path'"', write text append
    file close `fh'
    return local path `"`path'"'
end
