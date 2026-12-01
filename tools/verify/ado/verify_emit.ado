*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! verify_emit, [out(path) show error]: the line held in the global VERIFY_LINE (set by the caller in Mata, st_global,
*! [M-5] st_global()) displayed as written -- as text with show, as an error with error -- and appended to the log
*! file out() when given (UTF-8 text, one line per call). The line is read from the global, displayed and written in
*! Mata and never written into a command line: a VERIFY-CELL line, a VERIFY-NA line or a refusal text may hold a
*! double quote, a backtick or the pair "'. The display is Mata's printf after displayas ([M-5] printf(), [M-5]
*! displayas()), whose output is read as SMCL: the line's braces are written as the directives that display a brace,
*! {c -(} and {c )-} ([P] smcl), so a brace in a printed token, a detail or a reason displays as a brace and no run of
*! the line is read as a directive. The log line is written with fput after fopen in append mode ([M-5] fopen(): the
*! text, then the new-line of the platform). Internal to the verify ado programs.
program define verify_emit
    version 14
    syntax, [out(string) show error]
    if "`show'" != "" mata: displayas("text"); printf("%s\n", vfy_emit_smcl_safe(st_global("VERIFY_LINE")))
    if "`error'" != "" mata: displayas("error"); printf("%s\n", vfy_emit_smcl_safe(st_global("VERIFY_LINE")))
    if "`out'" != "" mata: vfy_emit_put(st_local("out"), st_global("VERIFY_LINE"))
end

mata:
mata set matastrict on
// a text for an SMCL display with its braces displayed as braces: { as {c -(}, } as {c )-}, the other bytes as they are
string scalar vfy_emit_smcl_safe(string scalar s)
{
    real scalar i
    string scalar out, c
    out = ""
    for (i = 1; i <= strlen(s); i++) {
        c = substr(s, i, 1)
        if (c == "{") out = out + "{c -(}"
        else if (c == "}") out = out + "{c )-}"
        else out = out + c
    }
    return(out)
}

// one line appended to the file: the text, then the new-line of the platform (fput)
void vfy_emit_put(string scalar path, string scalar line)
{
    real scalar fh
    fh = fopen(path, "a")
    fput(fh, line)
    fclose(fh)
}
end
