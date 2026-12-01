*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_pyargs, file(path) cmd(string) repr(string) [token(string) decimals(integer -9999) class(string asis)
*! se(string) semethod(string asis) sen(string asis) fromglobals]: writes the arguments file of a python-step
*! subcommand (printed, mc, compare) on a port value or token this module's reader does not read: the subcommand,
*! the port value's serialisation, the token verbatim, then the options given; class(), semethod() and sen() are
*! taken as typed (asis) and written as read after one pair of outer double quotes is dropped (vfy_asis);
*! fromglobals (the other verify programs' way of handing the texts over) replaces token(), class(), semethod()
*! and sen() by the globals VERIFY_ARG_TOKEN, VERIFY_ARG_CLASS, VERIFY_ARG_SEMETHOD and VERIFY_ARG_SEN, read in
*! Mata and cleared. The four texts are read and tested for emptiness in Mata (st_local, [M-5] st_local()) and
*! handed to vfy_argfile through the global VERIFY_ARG_ARG, never written into a quoted expression of a command
*! line, since any of them may hold a double quote, a backtick, a dollar sign or the pair "'. Internal to the
*! verify ado programs.
program define vfy_pyargs
    version 14
    syntax, file(string) cmd(string) repr(string) [token(string) decimals(integer -9999) class(string asis) se(string) semethod(string asis) sen(string asis) fromglobals]
    if "`fromglobals'" != "" {
        mata: st_local("token", st_global("VERIFY_ARG_TOKEN")); st_local("class", st_global("VERIFY_ARG_CLASS")); st_local("semethod", st_global("VERIFY_ARG_SEMETHOD")); st_local("sen", st_global("VERIFY_ARG_SEN"))
        mata: st_global("VERIFY_ARG_TOKEN", ""); st_global("VERIFY_ARG_CLASS", ""); st_global("VERIFY_ARG_SEMETHOD", ""); st_global("VERIFY_ARG_SEN", "")
    }
    else {
        vfy_asis, text(`macval(class)')
        mata: st_local("class", st_global("r(s)"))
        vfy_asis, text(`macval(semethod)')
        mata: st_local("semethod", st_global("r(s)"))
        vfy_asis, text(`macval(sen)')
        mata: st_local("sen", st_global("r(s)"))
    }
    mata: st_local("tempty", strofreal(strlen(st_local("token")) == 0)); st_local("cempty", strofreal(strlen(st_local("class")) == 0)); st_local("mempty", strofreal(strlen(st_local("semethod")) == 0)); st_local("nempty", strofreal(strlen(st_local("sen")) == 0)); st_local("sempty", strofreal(strlen(st_local("se")) == 0))
    vfy_argfile, file("`file'") clear args(`cmd' `repr')
    if `tempty' vfy_argfile, file("`file'") emptyarg
    else {
        mata: st_global("VERIFY_ARG_ARG", st_local("token"))
        vfy_argfile, file("`file'") fromglobals
    }
    if `decimals' != -9999 vfy_argfile, file("`file'") args(--decimals `decimals')
    if !`cempty' {
        * the class as one verbatim line (a class text with a space inside is one argument)
        vfy_argfile, file("`file'") args(--class)
        mata: st_global("VERIFY_ARG_ARG", st_local("class"))
        vfy_argfile, file("`file'") fromglobals
    }
    if !`sempty' {
        vfy_argfile, file("`file'") args(--se `se' --se-method)
        if `mempty' vfy_argfile, file("`file'") emptyarg
        else {
            mata: st_global("VERIFY_ARG_ARG", st_local("semethod"))
            vfy_argfile, file("`file'") fromglobals
        }
    }
    if !`nempty' {
        vfy_argfile, file("`file'") args(--se-n)
        mata: st_global("VERIFY_ARG_ARG", st_local("sen"))
        vfy_argfile, file("`file'") fromglobals
    }
end
