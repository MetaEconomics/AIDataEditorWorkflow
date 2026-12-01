*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! verify_read_cells, ledger(path) [ids(string) exhibit(string) section(string)] clear: the ledger's values as the
*! dataset in memory, one observation per cell, the string variables value_id, printed, printed_parsed,
*! printed_decimals, comparison_class, reproduced (a number, or a range as its JSON object), reproduced_se,
*! reproduced_se_method, se_n (the ledger's reproduced_se_n), status, exhibit, location, appearance_index, with reproduced_num and
*! printed_decimals_num beside them; r(N) the count. The python step validates the ledger first and writes a
*! temporary tab-separated file this program imports with no double quote bound or stripped (bindquotes(nobind)
*! stripquotes(no), [D] import delimited), every text as the ledger carries it; a refused ledger is error 498
*! naming the validator's checks, the refusal's text left in the global VERIFY_REFUSED (empty on every other exit,
*! so a caller under capture can tell the validator's refusal from a python step that failed).
program define verify_read_cells, rclass
    version 14
    syntax, ledger(string) [ids(string) exhibit(string) section(string)] clear
    * every VERIFY_ARG_* global cleared at this public entry: a callee's fromglobals reads what a caller set and
    * nothing left by an earlier call that stopped after setting one (st_global, [M-5] st_global())
    mata: st_global("VERIFY_ARG_TOKEN", ""); st_global("VERIFY_ARG_CLASS", ""); st_global("VERIFY_ARG_SEMETHOD", ""); st_global("VERIFY_ARG_SEN", ""); st_global("VERIFY_ARG_ASREAD", ""); st_global("VERIFY_ARG_TEXT", ""); st_global("VERIFY_ARG_METHOD", ""); st_global("VERIFY_ARG_ARG", "")
    global VERIFY_REFUSED ""
    tempfile tsv
    * a relative ledger path is the script's, against the working directory, never the library's root
    local ledger = subinstr(`"`ledger'"', "\", "/", .)
    if substr(`"`ledger'"', 1, 1) != "/" & substr(`"`ledger'"', 2, 1) != ":" {
        local ledger = subinstr("`c(pwd)'", "\", "/", .) + "/" + `"`ledger'"'
    }
    tempfile af
    * the path, the exhibit and the output name handed to vfy_argfile through the global VERIFY_ARG_ARG (set in
    * Mata, st_global, [M-5] st_global()), never written into a quoted expression of a command line: an exhibit
    * name may hold a quote
    vfy_argfile, file("`af'") clear args(read-cells)
    mata: st_global("VERIFY_ARG_ARG", st_local("ledger"))
    vfy_argfile, file("`af'") fromglobals
    if "`ids'" != "" vfy_argfile, file("`af'") args(--ids `ids')
    mata: st_local("xempty", strofreal(strlen(st_local("exhibit")) == 0))
    if !`xempty' {
        vfy_argfile, file("`af'") args(--exhibit)
        mata: st_global("VERIFY_ARG_ARG", st_local("exhibit"))
        vfy_argfile, file("`af'") fromglobals
    }
    if "`section'" != "" vfy_argfile, file("`af'") args(--section `section')
    vfy_argfile, file("`af'") args(--tsv)
    mata: st_global("VERIFY_ARG_ARG", st_local("tsv"))
    vfy_argfile, file("`af'") fromglobals
    vfy_python, argsfile("`af'")
    local n = r(n)
    local done = 0
    local refused ""
    forvalues i = 1/`n' {
        mata: st_local("pyl", st_global("r(line`i')")); st_local("pyk", substr(st_local("pyl"), 1, 8))
        mata: st_local("isref", strofreal(st_local("pyk") == "REFUSED " & strlen(st_local("refused")) == 0)); st_local("iscells", strofreal(substr(st_local("pyk"), 1, 6) == "CELLS "))
        if `isref' {
            mata: st_local("refused", substr(st_local("pyl"), 9, .))
        }
        if `iscells' local done = 1
    }
    mata: st_local("hasref", strofreal(strlen(st_local("refused")) > 0))
    if `hasref' {
        * the refusal text is set in the global, displayed and written from Mata (st_global, [M-5] st_global();
        * verify_emit) and never written into a command line: it may hold a quote or the pair "'
        mata: st_global("VERIFY_REFUSED", st_local("refused")); st_global("VERIFY_LINE", "verify_read_cells: " + st_local("refused"))
        verify_emit, error
        exit 498
    }
    if !`done' {
        display as error _asis "verify_read_cells: the python step failed"
        exit 498
    }
    * the file's texts reach the dataset as written: the python step writes every field raw, no field quoted, and a
    * text may carry a double quote (a count `"3" seeds`, a print `"0.25"`, the pair "'), so the import binds no
    * double quote and strips none: bindquotes(nobind) and stripquotes(no), the two options [D] import delimited
    * gives for a file whose double quotes are characters of the data
    import delimited using "`tsv'", delimiter(tab) varnames(1) stringcols(_all) encoding(utf-8) bindquotes(nobind) stripquotes(no) clear
    foreach v in value_id printed printed_parsed printed_decimals comparison_class reproduced reproduced_se reproduced_se_method se_n status exhibit location appearance_index {
        capture confirm variable `v'
        if _rc generate str1 `v' = ""
    }
    generate double reproduced_num = real(reproduced)
    generate double printed_decimals_num = real(printed_decimals)
    return scalar N = _N
end
