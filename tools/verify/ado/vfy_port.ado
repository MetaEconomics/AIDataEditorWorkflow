*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_port, port(string): a port value as this module reads it -> r(kind) `number` (a real, held in the scalar
*! r(x)), `range` (the text min..max, both ends real and min below max, in r(min) and r(max)), `nan` (the text
*! NaN or a missing value, the extended missing values .a to .z among them: not a number, held as missing in r(x),
*! repr NaN, so that the legs name it), or `none`;
*! r(repr) is the value's one serialisation (vfy_dec repr for a number, min..max for a range, NaN for `nan`). A
*! port value this module cannot hold otherwise (the text Inf or -Inf) reads as `none`.
program define vfy_port, rclass
    version 14
    syntax, port(string)
    local p = strtrim(`"`port'"')
    return local kind "none"
    return local repr "-"
    local k = strpos("`p'", "..")
    if `k' > 0 {
        local lo = substr("`p'", 1, `k' - 1)
        local hi = substr("`p'", `k' + 2, .)
        tempname a b
        capture scalar `a' = real("`lo'")
        if _rc exit
        capture scalar `b' = real("`hi'")
        if _rc exit
        if !missing(`a') & !missing(`b') & `a' < `b' {
            vfy_dec repr, x(`a')
            local ra "`r(s)'"
            vfy_dec repr, x(`b')
            return local kind "range"
            return local repr "`ra'..`r(s)'"
            return scalar min = `a'
            return scalar max = `b'
        }
        exit
    }
    tempname x
    if "`p'" == "NaN" | "`p'" == "." {
        scalar `x' = .
        return local kind "nan"
        return local repr "NaN"
        return scalar x = `x'
        exit
    }
    capture scalar `x' = `p'
    if _rc exit
    if missing(`x') {
        return local kind "nan"
        return local repr "NaN"
        return scalar x = `x'
        exit
    }
    vfy_dec repr, x(`x')
    return local kind "number"
    return local repr "`r(s)'"
    return scalar x = `x'
end
