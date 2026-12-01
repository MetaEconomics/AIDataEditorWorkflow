*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! verify_utc: the stamp YYYY-MM-DDTHH:MM:SSZ in r(utc), taken through the python step from the same clock
*! function the other modules use (this module's own rule: one clock for every language's stamp).
program define verify_utc, rclass
    version 14
    tempfile af
    vfy_argfile, file("`af'") clear args(utc)
    vfy_python, argsfile("`af'")
    local s ""
    forvalues i = 1/`=r(n)' {
        mata: st_local("pyl", strtrim(st_global("r(line`i')")))
        if ustrregexm("`macval(pyl)'", "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$") local s "`macval(pyl)'"
    }
    if "`s'" == "" {
        display as error _asis "verify_utc: the python step returned no stamp"
        exit 498
    }
    return local utc "`s'"
end
