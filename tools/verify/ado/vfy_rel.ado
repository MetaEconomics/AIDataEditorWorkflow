*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_rel, a(#) b(#): |a - b| / max(|b|, the smallest positive normal double) in r(rel): the relative difference
*! the detail fields print.
program define vfy_rel, rclass
    version 14
    syntax, a(string) b(string)
    local a = `a'
    local b = `b'
    return scalar rel = abs(`a' - `b') / max(abs(`b'), 2.2250738585072014e-308)
end
