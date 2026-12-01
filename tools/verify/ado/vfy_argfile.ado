*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_argfile, file(path) [clear] [args(string)] [arg(string asis)] [emptyarg] [fromglobals]: the arguments file the python
*! step reads (vfy_python). `clear` starts the file; each call appends one argument per line, UTF-8 text as the
*! macro holds it, a backslash, a newline and a carriage return in an argument written as \\, \n and \r -- no
*! quoting of any other kind. args() takes space-separated plain words at once (a subcommand, option names and
*! plain values); arg() one argument verbatim (a token, a path, a method: taken as typed, asis, the caller's compound
*! wrapper dropped and nothing else, vfy_asis, and written from Mata); emptyarg one empty argument; fromglobals
*! (the other verify programs' way of handing the argument over) replaces arg() by the global VERIFY_ARG_ARG, read
*! in Mata and cleared. Internal to the verify ado programs.
program define vfy_argfile
    version 14
    syntax, file(string) [clear args(string) arg(string asis) emptyarg fromglobals]
    if "`fromglobals'" != "" {
        mata: st_local("arg", st_global("VERIFY_ARG_ARG")); st_global("VERIFY_ARG_ARG", "")
    }
    else {
        vfy_asis, text(`macval(arg)') wrapper
        mata: st_local("arg", st_global("r(s)"))
    }
    mata: st_local("aempty", strofreal(strlen(st_local("arg")) == 0))
    tempname fh
    if "`clear'" != "" file open `fh' using "`file'", write text replace
    else file open `fh' using "`file'", write text append
    if "`args'" != "" {
        foreach w of local args {
            file write `fh' "`w'" _n
        }
    }
    file close `fh'
    * the argument line is escaped and written in Mata (fopen in append mode, fput: [M-5] fopen()), the text never
    * written into a quoted expression of a command line: an argument may hold a double quote or the pair "'
    if !`aempty' mata: vfy_arg_put(st_local("file"), vfy_arg_escape(st_local("arg")))
    else if "`emptyarg'" != "" mata: vfy_arg_put(st_local("file"), "")
end

mata:
mata set matastrict on
// the three escapes of an argument line: a backslash doubled, a newline as backslash-n, a carriage return as
// backslash-r (the characters named by their codes: Mata reads a string literal as it stands)
string scalar vfy_arg_escape(string scalar s)
{
    s = subinstr(s, char(92), char(92) + char(92), .)
    s = subinstr(s, char(10), char(92) + "n", .)
    s = subinstr(s, char(13), char(92) + "r", .)
    return(s)
}

// one line appended to the file: the text, then the new-line of the platform (fput)
void vfy_arg_put(string scalar path, string scalar line)
{
    real scalar fh
    fh = fopen(path, "a")
    fput(fh, line)
    fclose(fh)
}
end
