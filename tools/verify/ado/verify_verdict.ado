*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! verify_verdict, [file(path) out(path)]: counts the lines of the log file() -- this library's VERIFY-CELL lines
*! (PASS with status=REPRODUCED, FAIL with status=DIFFERS) under reproduced= and differs=, the VERIFY-NA lines
*! under na=, a scaffold's pin lines (CONFIRMED | CONTRADICTED with status=pin) under pin=, written only where
*! present -- or, with no file, the running counts verify_cell and verify_na keep in the globals
*! VERIFY_N_REPRODUCED, VERIFY_N_DIFFERS, VERIFY_N_NA -- and displays the VERIFY-VERDICT line with the library's
*! pin (verify_pin) and the clock's stamp (appended to out() when given) -> r(reproduced), r(differs), r(na),
*! r(total), r(pins), r(pin).
program define verify_verdict, rclass
    version 14
    syntax, [file(string) out(string)]
    local nr = 0
    local nd = 0
    local nn = 0
    local np = 0
    if "`file'" != "" {
        tempname fh
        file open `fh' using "`file'", read text
        file read `fh' line
        while r(eof) == 0 {
            * the line is matched in Mata (st_local, [M-5] st_local(); ustrregexm, [M-5] ustrregexm()), never written
            * into a quoted expression: a line's detail may hold a double quote or the pair "'
            mata: vfy_verdict_kind(st_local("line"))
            if "`kind'" == "pass" local ++nr
            else if "`kind'" == "fail" local ++nd
            else if "`kind'" == "pin" local ++np
            else if "`kind'" == "na" local ++nn
            file read `fh' line
        }
        file close `fh'
    }
    else {
        if "$VERIFY_N_REPRODUCED" != "" local nr = $VERIFY_N_REPRODUCED
        if "$VERIFY_N_DIFFERS" != "" local nd = $VERIFY_N_DIFFERS
        if "$VERIFY_N_NA" != "" local nn = $VERIFY_N_NA
    }
    verify_pin
    local pin `"`r(pin)'"'
    verify_utc
    local total = `nr' + `nd' + `nn'
    local pintext ""
    if `np' > 0 local pintext " pin=`np'"
    local line `"VERIFY-VERDICT reproduced=`nr' differs=`nd' na=`nn' total=`total'`pintext' lib=`pin' at=`r(utc)'"'
    mata: st_global("VERIFY_LINE", st_local("line"))
    verify_emit, out(`"`out'"') show
    return scalar reproduced = `nr'
    return scalar differs = `nd'
    return scalar na = `nn'
    return scalar total = `nr' + `nd' + `nn'
    return scalar pins = `np'
    return local pin `"`pin'"'
end

mata:
mata set matastrict on
// the caller's local kind: pass, fail, pin, na by the line's opening, else other
void vfy_verdict_kind(string scalar line)
{
    string scalar kind
    kind = "other"
    if (ustrregexm(line, "^VERIFY-CELL \S+ PASS status=REPRODUCED leg=") == 1) kind = "pass"
    else if (ustrregexm(line, "^VERIFY-CELL \S+ FAIL status=DIFFERS leg=") == 1) kind = "fail"
    else if (ustrregexm(line, "^VERIFY-CELL \S+ (CONFIRMED|CONTRADICTED) status=pin leg=") == 1) kind = "pin"
    else if (ustrregexm(line, "^VERIFY-NA \S+ reason=") == 1) kind = "na"
    st_local("kind", kind)
}
end
