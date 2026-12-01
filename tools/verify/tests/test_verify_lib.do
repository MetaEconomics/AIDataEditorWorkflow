*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! The selftest of tools/verify/ado (Stata): every row of tests/leg_fixtures.tsv (the table the Python module
*! writes from its own calls to the ledger validator) through verify_compare (status, leg, parsed, decimals,
*! detail) and through verify_cell (the whole line), by the options and again from a record of a dataset, obs();
*! then the digits, the legs, the lines, the NA reasons, the verdict, the pin and its refusals, verify_require,
*! the clock, the ledger reader.
*!
*! Run where Stata is present, from the repository root:
*!     stata -b do tools/verify/tests/test_verify_lib.do
*! Prints one line per check, VERIFY-SELFCHECK PASS|FAIL <what>, then
*! VERIFY-SELFTEST stata rows=<n> pass=<n> fail=<n> checks=<n> failed=<n> and stops with an error on any
*! failure (assert). This file is the pin of the Stata module; it is not run where Stata is absent.
version 14
clear all
set more off
local root "`c(pwd)'"
adopath ++ "`root'/tools/verify/ado"
local tests "`root'/tools/verify/tests"
local tab = char(9)

* a double built from its significand and a power of two by exact doubling or halving in Mata: the selftest's own
* rule, so that no power operator is relied on; a product by two is exact: vfy_test_ldexp(M, e) -> the scalar `r(x)'
mata:
real scalar vfy_test_ldexp(real scalar m, real scalar e)
{
    real scalar x, i
    x = m
    if (e > 0) {
        for (i = 1; i <= e; i++) x = x * 2
    }
    else if (e < 0) {
        for (i = 1; i <= -e; i++) x = x / 2
    }
    return(x)
}
// the UTF-8 string of a list of hex code points separated by spaces ("0061 0600 0062"), as the expect file of the
// pyrepr check writes a token; empty for an empty list
string scalar vfy_test_utf8(string scalar hexlist)
{
    string rowvector hs
    string scalar out, h
    real scalar i, j, cp
    hs = tokens(hexlist)
    out = ""
    for (i = 1; i <= cols(hs); i++) {
        h = hs[i]
        cp = 0
        for (j = 1; j <= strlen(h); j++) cp = cp * 16 + strpos("0123456789abcdef", substr(h, j, 1)) - 1
        if (cp < 128) out = out + char(cp)
        else if (cp < 2048) out = out + char(192 + floor(cp / 64)) + char(128 + mod(cp, 64))
        else if (cp < 65536) out = out + char(224 + floor(cp / 4096)) + char(128 + mod(floor(cp / 64), 64)) + char(128 + mod(cp, 64))
        else out = out + char(240 + floor(cp / 262144)) + char(128 + mod(floor(cp / 4096), 64)) + char(128 + mod(floor(cp / 64), 64)) + char(128 + mod(cp, 64))
    }
    return(out)
}
end
capture program drop vfy_test_pow2
program define vfy_test_pow2, rclass
    * r(x) = sign * M * 2^e by exact doubling or halving
    syntax, m(string) e(integer)
    tempname x
    mata: st_numscalar("`x'", vfy_test_ldexp(strtoreal("`m'"), `e'))
    return scalar x = `x'
end
capture program drop vfy_split
program define vfy_split
    * the tab-separated fields of the line held in the global vfy_line (set from Mata by the caller: a global's
    * contents are read and set in Mata as they are, [M-5] st_global(), and a text that stands on no command
    * line is never macro-expanded, the expansion being a step of a line's execution: the technical note of
    * [U] 18.3.7 Macro increment and decrement functions), empty fields kept, in the globals vfy_f1 ... vfy_fK and
    * vfy_k; the caller reads them through
    * Mata st_global, so a field may carry a backquote, a quote or the pair "' (the pair that closes a compound
    * double quote, [U] 18.3.5)
    mata: vfy_test_split()
end
mata:
// a text for an SMCL display with its braces displayed as braces ({c -(}, {c )-}: [P] smcl), as verify_emit writes it
string scalar vfy_test_smcl_safe(string scalar s)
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
// the fixture row's results against its expected fields, in Mata (a detail or a line may hold a double quote or
// the pair "'): the caller's local ok is 1 where verify_compare's r(status), r(leg), r(parsed), r(decimals) and
// r(detail) (its whitespace runs folded to one space) equal the row's; the decimals read from the row's line
void vfy_test_compare_ok()
{
    string scalar xdec, got
    real scalar ok
    xdec = ustrregexrf(st_local("xline"), "^.* decimals=([^ ]+) detail=.*$", "$1")
    got = ustrtrim(ustrregexra(st_global("r(detail)"), "\s+", " "))
    ok = st_global("r(status)") == st_local("xstatus") & st_global("r(leg)") == st_local("xleg") & st_global("r(parsed)") == st_local("xparsed") & st_global("r(decimals)") == xdec & got == st_local("xdetail")
    st_local("ok", strofreal(ok))
}
// the one line verify_cell wrote to the log against the row's line: the caller's local ok is kept 1 only where the
// log holds exactly that line; the line read is left in the global vfy_gotline for the failure message
void vfy_test_line_ok(string scalar path)
{
    string colvector lines
    real scalar ok
    lines = cat(path)
    st_global("vfy_gotline", rows(lines) >= 1 ? lines[1] : "")
    ok = (rows(lines) == 1 ? lines[1] == st_local("xline") : 0)
    st_local("ok", strofreal(st_local("ok") == "1" & ok))
}
// the row's flags for the counts after the loop, from the fields held in the locals (read in Mata, never expanded):
// an se_n given; REPRODUCED on port-mc-3se with one; the detail naming a count; the count rows; the whitespace
// rows; the paper-n rows (the method holds paper-n-, or is mc-se, at the error 0.001), named and alone
void vfy_test_row_flags()
{
    string scalar sen, sem, xdetail, xstatus, xleg, se
    real scalar sweep, met, named, count_row, ws_row, paper_row
    sen = st_local("sen"); sem = st_local("sem"); xdetail = st_local("xdetail")
    xstatus = st_local("xstatus"); xleg = st_local("xleg"); se = st_local("se")
    sweep = strlen(sen) > 0
    met = sweep & xstatus == "REPRODUCED" & xleg == "port-mc-3se"
    named = sweep & strpos(xdetail, "(reproduced_se_n ") > 0
    count_row = (sen == "400.0" & strpos(xdetail, "(reproduced_se_n 400)") > 0) | ((sen == "-5" | sen == uchar(1635) + " seeds") & strpos(xdetail, "(reproduced_se_n count not stated)") > 0)
    ws_row = (sem == uchar(160) + "mc-se" & xstatus == "REPRODUCED" & strpos(xdetail, "(reproduced_se_n 400)") > 0) | ((sen == uchar(160) + "12" | sen == char(11) + "12" | sen == uchar(12288) + "12 seeds") & xstatus == "REPRODUCED" & strpos(xdetail, "(reproduced_se_n 12)") > 0)
    paper_row = (strpos(sem, "paper-n-") > 0 | sem == "mc-se") & se == "0.001"
    st_local("f_sweep", strofreal(sweep))
    st_local("f_sweep_met", strofreal(met))
    st_local("f_sweep_named", strofreal(named))
    st_local("f_count_row", strofreal(count_row))
    st_local("f_ws_row", strofreal(ws_row))
    st_local("f_paper_row", strofreal(paper_row))
    st_local("f_paper_named", strofreal(paper_row & strpos(xdetail, ", paper-n 100)") > 0))
    st_local("f_paper_alone", strofreal(paper_row & strpos(xdetail, "3 x 0.001 (reproduced_se_n ") > 0))
}
// 1 where a field of the row holds a dollar sign, a backtick or the pair "' (the characters a compound-quoted
// option cannot carry: the pair closes the quote, [U] 18.3.5, and a dollar sign or a backtick opens a macro
// reference on the line): such a row reaches verify_compare the way verify_cell hands it over, through the
// globals, and verify_cell from a record (obs()); the caller's local special is set
void vfy_test_row_special()
{
    string scalar all
    all = st_local("token") + char(1) + st_local("class") + char(1) + st_local("sem") + char(1) + st_local("sen")
    st_local("special", strofreal(strpos(all, char(36)) > 0 | strpos(all, char(96)) > 0 | strpos(all, char(34) + char(39)) > 0))
}
// the row's fields appended to the table fxrows (port, token, decimals, class, se, se_method, se_n, status, line,
// note) for the record path after the loop
void vfy_test_row_keep()
{
    external string matrix fxrows
    fxrows = fxrows \ (st_local("port"), st_local("token"), st_local("decimals"), st_local("class"), st_local("se"), st_local("sem"), st_local("sen"), st_local("xstatus"), st_local("xline"), st_local("note"))
}
// the dataset of the fixture rows as the ledger reader (verify_read_cells) lays a ledger out: one observation per
// row, the string variables of the reader, the print in printed, printed_parsed empty, the decimals, the class, the
// error, its method and its count as the row gives them (st_addvar, st_sstore: [M-5] st_addvar(), [M-5] st_store())
void vfy_test_rows_dataset()
{
    external string matrix fxrows
    string rowvector names
    real scalar n
    n = rows(fxrows)
    names = ("value_id", "printed", "printed_parsed", "printed_decimals", "comparison_class", "reproduced", "reproduced_se", "reproduced_se_method", "se_n", "status", "exhibit", "location", "appearance_index")
    st_addobs(n)
    (void) st_addvar("str2045", names)
    st_sstore(., "value_id", J(n, 1, "fx"))
    st_sstore(., "printed", fxrows[., 2])
    st_sstore(., "printed_parsed", J(n, 1, ""))
    st_sstore(., "printed_decimals", fxrows[., 3])
    st_sstore(., "comparison_class", fxrows[., 4])
    st_sstore(., "reproduced", J(n, 1, ""))
    st_sstore(., "reproduced_se", fxrows[., 5])
    st_sstore(., "reproduced_se_method", fxrows[., 6])
    st_sstore(., "se_n", fxrows[., 7])
    st_sstore(., "status", J(n, 1, ""))
    st_sstore(., "exhibit", J(n, 1, ""))
    st_sstore(., "location", J(n, 1, ""))
    st_sstore(., "appearance_index", J(n, 1, ""))
}
// the row k of the table into the caller's locals port, token, decimals, class, se, sem, sen, xstatus, xline and note
void vfy_test_row_get(real scalar k)
{
    external string matrix fxrows
    st_local("port", fxrows[k, 1])
    st_local("token", fxrows[k, 2])
    st_local("decimals", fxrows[k, 3])
    st_local("class", fxrows[k, 4])
    st_local("se", fxrows[k, 5])
    st_local("sem", fxrows[k, 6])
    st_local("sen", fxrows[k, 7])
    st_local("xstatus", fxrows[k, 8])
    st_local("xline", fxrows[k, 9])
    st_local("note", fxrows[k, 10])
}
// the expected line of a mapped row on the record route, built in the caller's locals xline and xstatus: the python
// oracle's COMPARE line on the row under the class the record reader maps it to (the global VERIFY_PYLINE, as
// vfy_pyline left it: status, leg, parsed, decimals, detail), its fields in the place of the table line's, the
// port= and printed= fields the table line's own (the same port value and print); the mark PASS where the status is
// REPRODUCED, FAIL where it is DIFFERS (cell_line's one grammar)
void vfy_test_mapped_line()
{
    string scalar cl, tl, status, leg, parsed, dec, detail, port, printed, mark
    cl = st_global("VERIFY_PYLINE")
    tl = st_local("xline")
    status = ustrregexrf(cl, "^COMPARE status=([^ ]+) leg=.*$", "$1")
    leg = ustrregexrf(cl, "^COMPARE status=[^ ]+ leg=([^ ]+) parsed=.*$", "$1")
    parsed = ustrregexrf(cl, "^COMPARE status=[^ ]+ leg=[^ ]+ parsed=([^ ]+) decimals=.*$", "$1")
    dec = ustrregexrf(cl, "^COMPARE status=[^ ]+ leg=[^ ]+ parsed=[^ ]+ decimals=([^ ]+) detail=.*$", "$1")
    detail = substr(cl, strpos(cl, " detail=") + strlen(" detail="), .)
    port = ustrregexrf(tl, "^VERIFY-CELL fx (PASS|FAIL) status=[^ ]+ leg=[^ ]+ port=([^ ]+) printed=.*$", "$2")
    printed = ustrregexrf(tl, "^VERIFY-CELL fx (PASS|FAIL) status=[^ ]+ leg=[^ ]+ port=[^ ]+ printed=(.*) parsed=[^ ]+ decimals=[^ ]+ detail=.*$", "$2")
    mark = (status == "REPRODUCED" ? "PASS" : "FAIL")
    st_local("xstatus", status)
    st_local("xline", "VERIFY-CELL fx " + mark + " status=" + status + " leg=" + leg + " port=" + port + " printed=" + printed + " parsed=" + parsed + " decimals=" + dec + " detail=" + detail)
}
// the first line of the file opening with prefix, else empty (the version line of the pyrepr expect file, wherever
// it stands among the comment lines)
string scalar vfy_test_first_line(string scalar path, string scalar prefix)
{
    string colvector lines
    real scalar i
    lines = cat(path)
    for (i = 1; i <= rows(lines); i++) {
        if (substr(lines[i], 1, strlen(prefix)) == prefix) return(lines[i])
    }
    return("")
}
// the smoke log's VERIFY-CELL line read in Mata: the value id, the status and the parsed form into the locals
// sid, sstat and spar (empty on any other line); the line itself never meets the macro processor
void vfy_test_smoke_line(string scalar line)
{
    st_local("sid", "")
    st_local("sstat", "")
    st_local("spar", "")
    if (ustrregexm(line, "^VERIFY-CELL (\S+) (PASS|FAIL) status=(\S+) leg=\S+ port=\S+ printed=.* parsed=(\S+) decimals=") == 1) {
        st_local("sid", ustrregexs(1))
        st_local("sstat", ustrregexs(3))
        st_local("spar", ustrregexs(4))
    }
}
void vfy_test_split()
{
    string scalar s
    real scalar k, p
    s = st_global("vfy_line")
    k = 0
    while (1) {
        k++
        p = strpos(s, char(9))
        if (p == 0) {
            st_global("vfy_f" + strofreal(k), s)
            break
        }
        st_global("vfy_f" + strofreal(k), substr(s, 1, p - 1))
        s = substr(s, p + 1, .)
    }
    st_global("vfy_k", strofreal(k))
}
end

local checks = 0
local failed = 0
local failures ""
capture program drop chk
program define chk
    args cond what
    if `cond' == 0 {
        display as error "CHECK FAIL: `what'"
        display as text "VERIFY-SELFCHECK FAIL `what'"
        global VFY_FAILED = $VFY_FAILED + 1
        global VFY_FAILURES "$VFY_FAILURES; `what'"
    }
    else display as text "VERIFY-SELFCHECK PASS `what'"
    global VFY_CHECKS = $VFY_CHECKS + 1
end
global VFY_CHECKS = 0
global VFY_FAILED = 0
global VFY_FAILURES ""

* ---- the fixture table
tempname fh
file open `fh' using "`tests'/leg_fixtures.tsv", read text
file read `fh' line
local header = 0
local rows = 0
local pass = 0
local fail = 0
local sweep = 0
local sweep_met = 0
local sweep_named = 0
local count_rows = 0
local ws_rows = 0
local paper_rows = 0
local paper_named = 0
local paper_alone = 0
local paper_seq ""
local paper_notes ""
local special_rows = 0
mata: fxrows = J(0, 10, "")
while r(eof) == 0 {
    mata: st_local("skip", strofreal(substr(st_local("line"), 1, 1) == "#" | strlen(st_local("line")) == 0))
    if `skip' == 0 {
        if !`header' {
            local header = 1
        }
        else {
            mata: st_global("vfy_line", st_local("line"))
            vfy_split
            * port token decimals class se se_method se_n status leg parsed detail line note
            mata: st_local("port", st_global("vfy_f1"))
            mata: st_local("token", st_global("vfy_f2"))
            mata: st_local("decimals", st_global("vfy_f3"))
            mata: st_local("class", st_global("vfy_f4"))
            mata: st_local("se", st_global("vfy_f5"))
            mata: st_local("sem", st_global("vfy_f6"))
            mata: st_local("sen", st_global("vfy_f7"))
            mata: st_local("xstatus", st_global("vfy_f8"))
            mata: st_local("xleg", st_global("vfy_f9"))
            mata: st_local("xparsed", st_global("vfy_f10"))
            mata: st_local("xdetail", st_global("vfy_f11"))
            mata: st_local("xline", st_global("vfy_f12"))
            mata: st_local("note", st_global("vfy_f13"))
            local ++rows
            mata: vfy_test_row_keep()
            if "`decimals'" == "" local decopt ""
            else local decopt "decimals(`decimals')"
            * class, se_method and se_n in compound quotes: the fields as the table carries them, outer blanks included
            * (a field holding a double quote inside, `"plain"`, `printed-se:"x"`, `"3" seeds`, is one quoted string
            * under the compound pair, the layer the program drops, and reaches it as written; the results, the
            * expected fields and the line are compared in Mata, never expanded: a detail or a line may hold the pair "');
            * a row whose field holds a dollar sign, a backtick or the pair "' can stand in no compound-quoted option:
            * it reaches verify_compare through the globals, as verify_cell hands it over, and verify_cell from a
            * record of the dataset built after this loop (the path a smoke run takes)
            mata: vfy_test_row_special()
            if `special' {
                mata: st_global("VERIFY_ARG_TOKEN", st_local("token")); st_global("VERIFY_ARG_CLASS", st_local("class")); st_global("VERIFY_ARG_SEMETHOD", st_local("sem")); st_global("VERIFY_ARG_SEN", st_local("sen"))
                verify_compare, port(`port') `decopt' se(`se') fromglobals
                mata: vfy_test_compare_ok()
                local ++special_rows
            }
            else {
                verify_compare, port(`port') token(`"`token'"') `decopt' class(`"`class'"') se(`se') semethod(`"`sem'"') sen(`"`sen'"')
                mata: vfy_test_compare_ok()
                * the whole line of verify_cell, under the value_id fx
                tempfile fxlog
                verify_outfile, path("`fxlog'")
                verify_cell, id(fx) port(`port') token(`"`token'"') `decopt' class(`"`class'"') se(`se') semethod(`"`sem'"') sen(`"`sen'"') out("`fxlog'")
                local ok = `ok' & ("`r(status)'" == "`xstatus'")
                mata: vfy_test_line_ok(st_local("fxlog"))
            }
            mata: vfy_test_row_flags()
            if `f_sweep' {
                local ++sweep
                if `f_sweep_met' local ++sweep_met
                if `f_sweep_named' local ++sweep_named
            }
            if `f_count_row' local ++count_rows
            if `f_ws_row' local ++ws_rows
            if `f_paper_row' {
                local ++paper_rows
                local paper_seq "`paper_seq' `xstatus'/`xleg'"
                if `f_paper_named' local ++paper_named
                if `f_paper_alone' local ++paper_alone
                mata: st_local("paper_notes", st_local("paper_notes") + "|" + st_local("note"))
            }
            if `ok' local ++pass
            else {
                local ++fail
                mata: displayas("error"); printf("%s\n", vfy_test_smcl_safe("FIXTURE FAIL row " + st_local("rows") + " (" + st_local("note") + "): expected " + st_local("xstatus") + " " + st_local("xleg") + " " + st_local("xparsed") + " -- " + st_local("xdetail") + " | line: " + st_global("vfy_gotline")))
            }
        }
    }
    file read `fh' line
}
file close `fh'
local hit = `fail' == 0 & `pass' == `rows' & `rows' == 133
chk `hit' "fixture table"
chk `=`special_rows' == 4' "the rows no compound-quoted option carries (a dollar sign, a backtick, the pair of a double and a single quote) reach verify_compare through the globals"
local hit = `sweep' == 32 & `sweep_met' == 20 & `sweep_named' == 32
chk `hit' "the sweep rows of the table"
chk `=`count_rows' == 3' "the count rows: 400.0 names 400, a negative count and digits that are not ASCII name none"
chk `=`ws_rows' == 4' "the whitespace rows: the ends of the method head and of the count stripped of the table, the count named 12"
local hit = `paper_rows' == 13 & `paper_named' == 4 & `paper_alone' == 13 & strtrim("`paper_seq'") == "DIFFERS/- DIFFERS/- DIFFERS/- DIFFERS/- DIFFERS/- DIFFERS/- DIFFERS/- DIFFERS/- DIFFERS/- DIFFERS/- DIFFERS/- DIFFERS/- DIFFERS/-"
* below, the Database README is the README of the companion repository MetaEconomics/AIDataEditorDatabase (https://github.com/MetaEconomics/AIDataEditorDatabase)
chk `hit' "the paper-n rows of the table: the Database README's row, the port's own error alone"
local want_notes "|port-mc-3se: the port's error alone misses, no paper-n word|port-mc-3se: paper-n 100 named, the port's error alone misses|port-mc-3se: paper-n 100 named beside a count not stated, the port's error alone|port-mc-3se: paper-n not a whole number is not named, the port's error alone|port-mc-3se: paper-n 100 as a later word of the detail is named, the port's error alone|port-mc-3se: paper-n-1.5 is not a whole-digits word and is not named, the port's error alone|port-mc-3se: paper-n-1_000 is not a whole-digits word and is not named, the port's error alone|port-mc-3se: paper-n-2.5e3 is not a whole-digits word and is not named, the port's error alone|port-mc-3se: two paper-n words name no count|port-mc-3se: a paper-n word in digits that are not ASCII names no count|port-mc-3se: paper-n-007 names 7, the whole number its digits spell|port-mc-3se: paper-n-000100 names 100, the digits without their leading zeros|port-mc-3se: paper-n-000 names 0"
local hit = `"`paper_notes'"' == `"`want_notes'"'
chk `hit' "the paper-n rows' notes"

* ---- the fixture rows from a record: the dataset laid out as verify_read_cells lays a ledger out (its string
* variables, the print in printed, printed_parsed empty, the decimals, the class, the error, its method and its
* count as the row gives them), EVERY row through verify_cell, obs(k) with the row's port value -- the path a smoke
* run takes, the record's texts read in Mata (st_sdata) -- and the line compared whole with the expected line. For
* a row whose class is bound, token-reading or two-step-rounding, the record reader reads the print under plain
* where printed_parsed is empty (verify_cell; the python module's _cell_args), so its expected line is not the
* table's: it is the python oracle's COMPARE line on the row's port value, print, decimals, error, method and
* count under the class plain, set in the table line's place (vfy_test_mapped_line); such a row is counted under
* obs_mapped beside the others, its line checked all the same (one row of the table: 0.635 against `0.635` under
* token-reading, DIFFERS in the table, REPRODUCED on the half-unit leg from a record)
clear
mata: vfy_test_rows_dataset()
local obs_rows = 0
local obs_pass = 0
local obs_mapped = 0
local obs_mapped_status ""
forvalues k = 1/`=_N' {
    mata: vfy_test_row_get(`k')
    mata: st_local("mapped", strofreal(anyof(("bound", "token-reading", "two-step-rounding"), st_local("class"))))
    if `mapped' {
        local ++obs_mapped
        * the oracle's line under plain: the python step's compare on the row, the texts handed to vfy_pyargs
        * through the globals (the token, the method and the count may hold a quote)
        vfy_port, port(`"`port'"')
        local mrepr "`r(repr)'"
        if "`decimals'" == "" local decopt ""
        else local decopt "decimals(`decimals')"
        tempfile mf
        mata: st_global("VERIFY_ARG_TOKEN", st_local("token")); st_global("VERIFY_ARG_CLASS", "plain"); st_global("VERIFY_ARG_SEMETHOD", st_local("sem")); st_global("VERIFY_ARG_SEN", st_local("sen"))
        vfy_pyargs, file("`mf'") cmd(compare) repr(`mrepr') `decopt' se(`se') fromglobals
        vfy_pyline, argsfile("`mf'") head(COMPARE) what(record-route-oracle)
        mata: vfy_test_mapped_line()
        local obs_mapped_status "`obs_mapped_status' `class'/`xstatus'"
    }
    local ++obs_rows
    tempfile olog
    verify_outfile, path("`olog'")
    verify_cell, obs(`k') port(`port') out("`olog'")
    local ok = ("`r(status)'" == "`xstatus'")
    mata: vfy_test_line_ok(st_local("olog"))
    if `ok' local ++obs_pass
    else {
        mata: displayas("error"); printf("%s\n", vfy_test_smcl_safe("RECORD FAIL row " + st_local("k") + " (" + st_local("note") + "): expected " + st_local("xline") + " | line: " + st_global("vfy_gotline")))
    }
}
local hit = `obs_rows' == `rows' & `obs_pass' == `obs_rows' & `obs_mapped' == 1 & "`obs_mapped_status'" == " token-reading/REPRODUCED"
chk `hit' "the fixture rows from a record (obs): every row's line as expected -- the table's line, or for the one token-reading row the oracle's line under plain, REPRODUCED"
clear

* ---- the decimal arithmetic
vfy_dec repr, x(0.1175)
local hit = "`r(s)'" == "0.1175"
chk `hit' "repr"
vfy_dec repr, x(-0.25)
local hit = "`r(s)'" == "-0.25"
chk `hit' "repr negative"
vfy_dec repr, x(45.0)
local r1 "`r(s)'"
vfy_dec repr, x(1000)
local r2 "`r(s)'"
vfy_dec repr, x(0)
local hit = "`r1'" == "45" & "`r2'" == "1000" & "`r(s)'" == "0"
chk `hit' "repr: the digits alone on a whole number"
vfy_dec repr, x(-0)
local r1 "`r(s)'"
vfy_dec repr, x(1e22)
local r2 "`r(s)'"
vfy_dec repr, x(1.5e-7)
local hit = "`r1'" == "0" & "`r2'" == "1e+22" & "`r(s)'" == "1.5e-07"
chk `hit' "repr: a zero of either sign is 0, the exponent form"
vfy_dec frepr, x(1)
local r1 "`r(s)'"
vfy_dec frepr, x(0.1)
local hit = "`r1'" == "1.0" & "`r(s)'" == "0.1"
chk `hit' "the validator's float form of the prose-approx unit"
vfy_port, port(0.41..0.42)
local k1 "`r(kind)'"
local p1 "`r(repr)'"
vfy_port, port(Inf)
local k2 "`r(kind)'"
vfy_port, port(0.42..0.41)
local k3 "`r(kind)'"
vfy_port, port(45.0)
local hit = "`k1'" == "range" & "`p1'" == "0.41..0.42" & "`k2'" == "none" & "`k3'" == "none" & "`r(kind)'" == "number" & "`r(repr)'" == "45"
chk `hit' "the port reader: a range, a value that is not a number, a whole number"
vfy_dec fixed, x(-0.001) dec(2)
local hit = "`r(s)'" == "0.00"
chk `hit' "fixed folds the signed zero"
vfy_dec fixed, x(0.4137) dec(3)
local hit = "`r(s)'" == "0.414"
chk `hit' "fixed"
* the validator's fixed() at a negative decimal: the exact decimal digits rounded half to even, the nearest double
* displayed (8e15 at the place -15 is 8000000000000000)
vfy_dec fixed, x(8e15) dec(-15)
local f1 "`r(s)'"
vfy_dec fixed, x(8500000100000000) dec(-15)
local f2 "`r(s)'"
vfy_dec fixed, x(8.5e15) dec(-15)
local f3 "`r(s)'"
vfy_dec fixed, x(9.5e15) dec(-15)
local f4 "`r(s)'"
vfy_dec fixed, x(-4e14) dec(-15)
local f5 "`r(s)'"
vfy_dec fixed, x(25) dec(-1)
local f6 "`r(s)'"
vfy_dec fixed, x(35) dec(-1)
local hit = "`f1'" == "8000000000000000" & "`f2'" == "9000000000000000" & "`f3'" == "8000000000000000" & "`f4'" == "10000000000000000" & "`f5'" == "0" & "`f6'" == "20" & "`r(s)'" == "40"
chk `hit' "fixed at a negative decimal"
* the exact decimal digits of a double at or above 2^53 (vfy_dec_whole: the binary decomposition M * 2^e, M's
* digits doubled e times); the oracle is Python's int(float(x)), and each x is written as that decomposition, never
* as a decimal literal of the engine
tempname pw1
vfy_test_pow2, m(4656612873077393) e(31)
scalar `pw1' = r(x)
vfy_dec fixed, x(`pw1') dec(0)
local d1 "`r(s)'"
tempname pw2
vfy_test_pow2, m(5820766091346741) e(34)
scalar `pw2' = r(x)
vfy_dec fixed, x(`pw2') dec(0)
local d2 "`r(s)'"
tempname pw3
vfy_test_pow2, m(8402566836762659) e(65)
scalar `pw3' = r(x)
vfy_dec fixed, x(`pw3') dec(0)
local d3 "`r(s)'"
tempname pw4
vfy_test_pow2, m(1) e(53)
scalar `pw4' = r(x)
vfy_dec fixed, x(`pw4') dec(0)
local d4 "`r(s)'"
tempname pw5
vfy_test_pow2, m(1) e(60)
scalar `pw5' = r(x)
vfy_dec fixed, x(`pw5') dec(0)
local d5 "`r(s)'"
tempname pw6
vfy_test_pow2, m(1681218273811815) e(946)
scalar `pw6' = r(x)
vfy_dec fixed, x(`pw6') dec(0)
local d6 "`r(s)'"
local hit = "`d1'" == "10000000000000000905969664" & "`d2'" == "100000000000000004764729344" & "`d3'" == "309999999999999986587086119803813888" & "`d4'" == "9007199254740992" & "`d5'" == "1152921504606846976" & "`d6'" == "1000000000000000052504760255204420248704468581108159154915854115511802457988908195786371375080447864043704443832883878176942523235360430575644792184786706982848387200926575803737830233794788090059368953234970799945081119038967640880074652742780142494579258788820056842838115669472196386865459400540160"
chk `hit' "the digits of a double at or above 2^53: 1e25, 1e26, 3.1e35, 2^53, 2^60, 1e300"
* fixed at a negative decimal on them (the digits rounded half to even at the place, the nearest double, that
* double's digits), the sign kept, and at two decimals on 2^53
tempname pw7
vfy_test_pow2, m(4656612873077393) e(31)
scalar `pw7' = r(x)
vfy_dec fixed, x(`pw7') dec(-25)
local f1 "`r(s)'"
tempname pw8
vfy_test_pow2, m(4656612873077393) e(31)
scalar `pw8' = r(x)
vfy_dec fixed, x(`pw8') dec(-24)
local f2 "`r(s)'"
tempname pw9
vfy_test_pow2, m(5820766091346741) e(34)
scalar `pw9' = r(x)
vfy_dec fixed, x(`pw9') dec(-26)
local f3 "`r(s)'"
tempname pw10
vfy_test_pow2, m(8402566836762659) e(65)
scalar `pw10' = r(x)
vfy_dec fixed, x(`pw10') dec(-34)
local f4 "`r(s)'"
tempname pw11
vfy_test_pow2, m(8402566836762659) e(65)
scalar `pw11' = r(x)
vfy_dec fixed, x(`pw11') dec(-35)
local f5 "`r(s)'"
tempname pw12
vfy_test_pow2, m(1) e(53)
scalar `pw12' = r(x)
vfy_dec fixed, x(`pw12') dec(-15)
local f6 "`r(s)'"
tempname pw13
vfy_test_pow2, m(1) e(53)
scalar `pw13' = r(x)
vfy_dec fixed, x(`pw13') dec(-16)
local f7 "`r(s)'"
tempname pw14
vfy_test_pow2, m(1) e(60)
scalar `pw14' = r(x)
vfy_dec fixed, x(`pw14') dec(-18)
local f8 "`r(s)'"
tempname pw15
vfy_test_pow2, m(1) e(60)
scalar `pw15' = r(x)
vfy_dec fixed, x(`pw15') dec(-16)
local f9 "`r(s)'"
tempname pw16
vfy_test_pow2, m(1681218273811815) e(946)
scalar `pw16' = r(x)
vfy_dec fixed, x(`pw16') dec(-300)
local f10 "`r(s)'"
tempname pw17
vfy_test_pow2, m(1681218273811815) e(946)
scalar `pw17' = r(x)
vfy_dec fixed, x(`pw17') dec(-299)
local f11 "`r(s)'"
tempname pw18
vfy_test_pow2, m(8402566836762659) e(65)
scalar `pw18' = -r(x)
vfy_dec fixed, x(`pw18') dec(-34)
local f12 "`r(s)'"
tempname pw19
vfy_test_pow2, m(1) e(53)
scalar `pw19' = r(x)
vfy_dec fixed, x(`pw19') dec(2)
local f13 "`r(s)'"
local hit = "`f1'" == "10000000000000000905969664" & "`f2'" == "10000000000000000905969664" & "`f3'" == "100000000000000004764729344" & "`f4'" == "309999999999999986587086119803813888" & "`f5'" == "299999999999999990590098323753926656" & "`f6'" == "9000000000000000" & "`f7'" == "10000000000000000" & "`f8'" == "1000000000000000000" & "`f9'" == "1150000000000000000" & "`f10'" == "1000000000000000052504760255204420248704468581108159154915854115511802457988908195786371375080447864043704443832883878176942523235360430575644792184786706982848387200926575803737830233794788090059368953234970799945081119038967640880074652742780142494579258788820056842838115669472196386865459400540160" & "`f11'" == "1000000000000000052504760255204420248704468581108159154915854115511802457988908195786371375080447864043704443832883878176942523235360430575644792184786706982848387200926575803737830233794788090059368953234970799945081119038967640880074652742780142494579258788820056842838115669472196386865459400540160" & "`f12'" == "-309999999999999986587086119803813888" & "`f13'" == "9007199254740992.00"
chk `hit' "fixed at a negative decimal on a double at or above 2^53, and at two decimals on 2^53"
* the truncation on their shortest read-back digits
tempname pw20
vfy_test_pow2, m(4656612873077393) e(31)
scalar `pw20' = r(x)
vfy_dec trunc, x(`pw20') dec(-25)
local t1 "`r(s)'"
tempname pw21
vfy_test_pow2, m(8402566836762659) e(65)
scalar `pw21' = r(x)
vfy_dec trunc, x(`pw21') dec(-34)
local t2 "`r(s)'"
tempname pw22
vfy_test_pow2, m(8402566836762659) e(65)
scalar `pw22' = r(x)
vfy_dec trunc, x(`pw22') dec(0)
local t3 "`r(s)'"
tempname pw23
vfy_test_pow2, m(1) e(53)
scalar `pw23' = r(x)
vfy_dec trunc, x(`pw23') dec(-16)
local t4 "`r(s)'"
tempname pw24
vfy_test_pow2, m(1) e(60)
scalar `pw24' = r(x)
vfy_dec trunc, x(`pw24') dec(-16)
local t5 "`r(s)'"
tempname pw25
vfy_test_pow2, m(1681218273811815) e(946)
scalar `pw25' = r(x)
vfy_dec trunc, x(`pw25') dec(-300)
local t6 "`r(s)'"
tempname pw26
vfy_test_pow2, m(1) e(53)
scalar `pw26' = r(x)
vfy_dec trunc, x(`pw26') dec(2)
local t7 "`r(s)'"
local hit = "`t1'" == "10000000000000000000000000" & "`t2'" == "310000000000000000000000000000000000" & "`t3'" == "310000000000000000000000000000000000" & "`t4'" == "0" & "`t5'" == "1150000000000000000" & "`t6'" == "1000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000" & "`t7'" == "9007199254740992.00"
chk `hit' "truncation at a negative decimal on a double at or above 2^53"
* the half-unit leg at -34 decimals: a port of 1 against 3.1e+35 meets no leg, the value itself meets it, and
* the value against a print of 1 meets none (the three rows of the fixture table on 3.1e+35)
verify_compare, port(1) token("3.1e+35")
local c1 "`r(status)'/`r(leg)'/`r(parsed)'"
tempname pw27
vfy_test_pow2, m(8402566836762659) e(65)
scalar `pw27' = r(x)
verify_compare, port(`pw27') token("3.1e+35")
local c2 "`r(status)'/`r(leg)'/`r(parsed)'"
tempname pw28
vfy_test_pow2, m(8402566836762659) e(65)
scalar `pw28' = r(x)
verify_compare, port(`pw28') token("1")
local hit = "`c1'" == "DIFFERS/-/3.1e+35" & "`c2'" == "REPRODUCED/half-unit/3.1e+35" & "`r(status)'/`r(leg)'/`r(parsed)'" == "DIFFERS/-/1"
chk `hit' "compare: 1 against 3.1e+35 DIFFERS, 3.1e+35 against itself REPRODUCED half-unit, 3.1e+35 against 1 DIFFERS"
verify_compare, port(8500000100000000) token(8e15)
local hit = "`r(status)'" == "REPRODUCED" & "`r(leg)'" == "printed-truncation" & "`r(parsed)'" == "8000000000000000" & `"`r(detail)'"' == "printed-truncation at -15 decimal(s) against 8e15"
chk `hit' "compare: 8500000100000000 against 8e15 is REPRODUCED printed-truncation"
vfy_dec gap_le_half, a(0.1175) b(0.118) dec(3)
local g1 = r(ok)
vfy_dec gap_le_half, a(0.11751) b(0.118) dec(3)
local g2 = r(ok)
vfy_dec gap_le_half, a(0.11749) b(0.118) dec(3)
local g3 = r(ok)
local hit = `g1' & `g2' & !`g3'
chk `hit' "exact half-unit tie"
vfy_dec gap_le_half, a(-0.1175) b(-0.118) dec(3)
local g1 = r(ok)
vfy_dec gap_le_half, a(0.1175) b(-0.118) dec(3)
local g2 = r(ok)
local hit = `g1' & !`g2'
chk `hit' "tie with signs"
vfy_dec gap_le_half, a(12345.678901234567) b(12345.6789012345675) dec(12)
local g1 = r(ok)
vfy_dec gap_le_half, a(12345.678901234567) b(12345.6789012345675) dec(13)
local g2 = r(ok)
local hit = `g1' & !`g2'
chk `hit' "tie on long digits"
vfy_dec gap_le_half, a(0.95) b(1) dec(1)
local g1 = r(ok)
vfy_dec gap_le_half, a(0.949) b(1) dec(1)
local g2 = r(ok)
vfy_dec gap_le_half, a(0.005) b(0) dec(2)
local g3 = r(ok)
vfy_dec gap_le_half, a(49) b(100) dec(-2)
local hit = `g1' & !`g2' & `g3' & !r(ok)
chk `hit' "the tie on operands of unequal length"
vfy_dec trunc, x(-1.4500650) dec(2)
local hit = "`r(s)'" == "-1.45"
chk `hit' "truncation toward zero"
vfy_dec trunc, x(-0.0037) dec(2)
local hit = "`r(s)'" == "0.00"
chk `hit' "truncation of a tiny negative"
vfy_dec trunc, x(0.1189) dec(3)
local hit = "`r(s)'" == "0.118"
chk `hit' "truncation"
vfy_dec trunc, x(123456) dec(-5)
local hit = "`r(s)'" == "100000"
chk `hit' "truncation at a power of ten"
vfy_dec trunc, x(2.26e-05) dec(7)
local hit = "`r(s)'" == "0.0000226"
chk `hit' "truncation on an exponent"

* the values the readers return are compared with doubles built as M * 2^(e), a whole significand times an exact
* power of two, never with a decimal literal of the engine (the pin is the reader's digits, not the engine's reader)
* ---- reading tokens
tempname pw29
vfy_test_pow2, m(553942754166571) e(-52)
scalar `pw29' = r(x)
vfy_parse_token, token("(0.123)")
chk `=r(found) & r(val) == `pw29' & r(dec) == 3' "bracket wrapper"
vfy_parse_token, token("2.26E-05")
chk `=r(found) & r(dec) == 7' "exponent decimals"
tempname pw30
vfy_test_pow2, m(3125) e(5)
scalar `pw30' = r(x)
vfy_parse_token, token("1e5")
chk `=r(found) & r(dec) == -5 & r(val) == `pw30'' "exponent without a point"
vfy_parse_token, token("45%")
chk `=r(found) & r(val) == 45 & r(dec) == 0' "percent sign"
tempname pw31
vfy_test_pow2, m(6787065375935693) e(-39)
scalar `pw31' = r(x)
vfy_parse_token, token("12,345.6")
chk `=r(found) & r(val) == `pw31' & r(dec) == 1' "grouping commas"
tempname pw32
vfy_test_pow2, m(7385903388887613) e(-54)
scalar `pw32' = r(x)
vfy_parse_token, token("0.41***")
chk `=r(found) & r(val) == `pw32'' "significance marks"
local endash = uchar(8211)
vfy_parse_token, token("`endash'0.25")
chk `=r(found) == 0' "an en dash is not read plainly"
tempname pw33
vfy_test_pow2, m(1) e(-2)
scalar `pw33' = -r(x)
vfy_parse_token, token("`endash'0.25") class(sign-glyph)
chk `=r(found) & r(val) == `pw33'' "sign-glyph"
* the minus glyphs: U+2212 is the minus under plain (the validator's plain reader); the dash forms (U+2013, U+2012,
* U+2014, U+02D7, U+FE63, U+FF0D) are the minus under sign-glyph and leading-zero, from their code points (uchar())
local minus = uchar(8722)
local figdash = uchar(8210)
tempname pw34
vfy_test_pow2, m(3404721318292095) e(-54)
scalar `pw34' = -r(x)
vfy_parse_token, token("`minus'0.189")
chk `=r(found) & r(val) == `pw34' & r(dec) == 3' "the minus sign U+2212 is read plainly"
verify_compare, port(-0.189) token("`minus'0.189")
local hit = "`r(status)'" == "REPRODUCED" & "`r(leg)'" == "half-unit" & "`r(parsed)'" == "-0.189"
chk `hit' "compare: the minus sign U+2212"
verify_compare, port(-0.189) token("`minus'.189")
local hit = "`r(status)'" == "REPRODUCED" & "`r(leg)'" == "half-unit" & "`r(parsed)'" == "-0.189"
chk `hit' "compare: the minus sign U+2212 before a dropped leading zero"
verify_compare, port(-0.189) token("`endash'0.189") class(sign-glyph)
local hit = "`r(status)'" == "REPRODUCED" & "`r(leg)'" == "half-unit" & "`r(parsed)'" == "-0.189"
chk `hit' "compare: an en dash U+2013 under sign-glyph"
verify_compare, port(-0.189) token("`figdash'0.189") class(sign-glyph)
local hit = "`r(status)'" == "REPRODUCED" & "`r(leg)'" == "half-unit" & "`r(parsed)'" == "-0.189"
chk `hit' "compare: a figure dash U+2012 under sign-glyph"
verify_compare, port(-0.189) token("`figdash'.189") class(leading-zero)
local hit = "`r(status)'" == "REPRODUCED" & "`r(leg)'" == "half-unit" & "`r(parsed)'" == "-0.189"
chk `hit' "compare: a figure dash U+2012 under leading-zero, the leading zero restored"
verify_compare, port(-0.189) token("`figdash'0.189")
local hit = "`r(status)'" == "DIFFERS" & "`r(leg)'" == "-" & "`r(parsed)'" == "-"
chk `hit' "compare: a figure dash is not read plainly"
* the class name read as written: the option taken as typed, the quotes carrying the blanks to the program, one pair of
* outer quotes, the layer the option carries, dropped there (vfy_asis); a blank at either end makes it no class of the module
verify_compare, port(-0.189) token("`endash'0.189") class(" sign-glyph ")
local hit = "`r(status)'" == "DIFFERS" & "`r(leg)'" == "-" & "`r(parsed)'" == "-" & `"`r(detail)'"' == `"the print '`endash'0.189' yields no numeric reading under class ' sign-glyph ' and states no bound"'
chk `hit' "compare: sign-glyph between two spaces is no class, the en dash not read"
verify_compare, port(-0.189) token("`endash'0.189") class(`" sign-glyph "')
local hit = "`r(status)'" == "DIFFERS" & "`r(leg)'" == "-"
chk `hit' "compare: the same class in compound quotes"
verify_compare, port(-0.189) token("`endash'0.189") class("sign-glyph")
local hit = "`r(status)'" == "REPRODUCED" & "`r(leg)'" == "half-unit" & "`r(parsed)'" == "-0.189"
chk `hit' "compare: the class in quotes without blanks is the class"
vfy_asis, text(" sign-glyph ")
local hit = `"`r(s)'"' == " sign-glyph "
vfy_asis, text(`" sign-glyph "')
local hit = `hit' & `"`r(s)'"' == " sign-glyph "
vfy_asis, text(plain)
local hit = `hit' & "`r(s)'" == "plain"
vfy_asis, text(`""x""')
local s_probe `"`r(s)'"'
mata: st_local("hit", strofreal(st_local("hit") == "1" & st_local("s_probe") == char(34) + "x" + char(34)))
vfy_asis, text(`""')
local hit = `hit' & `"`r(s)'"' == ""
chk `hit' "vfy_asis: the one quote layer the option carries dropped, the content's own quotes and blanks kept"
* a pair is dropped only where it encloses the whole text as one quoted string: "a" b "c" opens and closes with a
* double quote and is not one pair (a double quote inside), so it reads as written; `"a"' b `"c"' likewise under the
* compound rule (the pair "' inside); "x" and `""plain""' are one pair each; the results are read in Mata, never
* expanded (a result may hold a double quote or the pair "')
vfy_asis, text("a" b "c")
mata: st_local("hit", strofreal(st_global("r(s)") == char(34) + "a" + char(34) + " b " + char(34) + "c" + char(34)))
vfy_asis, text(`"a"' b `"c"')
mata: st_local("hit", strofreal(st_local("hit") == "1" & st_global("r(s)") == char(96) + char(34) + "a" + char(34) + char(39) + " b " + char(96) + char(34) + "c" + char(34) + char(39)))
vfy_asis, text("x")
mata: st_local("hit", strofreal(st_local("hit") == "1" & st_global("r(s)") == "x"))
vfy_asis, text(`""plain""')
mata: st_local("hit", strofreal(st_local("hit") == "1" & st_global("r(s)") == char(34) + "plain" + char(34)))
vfy_asis, text(`"it's "x""')
mata: st_local("hit", strofreal(st_local("hit") == "1" & st_global("r(s)") == "it" + char(39) + "s " + char(34) + "x" + char(34)))
chk `hit' "vfy_asis: a pair is dropped only where it encloses the whole text as one quoted string; a quoted word among others reads as written"
* a class, a method token and a count with a double quote inside reach the readers as written and read as the
* oracle reads them (the fixture rows pin the status and the detail; here the reading by object): the class "plain"
* with its quotes is no class of the module, the method token printed-se:"x" is refused and quoted as Python's repr
* writes it (single quotes, the token's own double quotes kept), the count "3" seeds names no count
verify_compare, port(-0.189) token("`endash'0.189") class(`""plain""')
mata: st_local("hit", strofreal(st_global("r(status)") == "DIFFERS" & st_global("r(leg)") == "-" & strpos(st_global("r(detail)"), "under class " + char(39) + char(34) + "plain" + char(34) + char(39) + " and states no bound") > 0))
vfy_se_port_own, method(`"printed-se:"x""')
local hit = `hit' & r(ok) == 0
vfy_pyrepr, text(`"printed-se:"x""')
mata: st_local("hit", strofreal(st_local("hit") == "1" & st_global("r(s)") == char(39) + "printed-se:" + char(34) + "x" + char(34) + char(39)))
vfy_se_sweep, sen(`""3" seeds"')
mata: st_local("hit", strofreal(st_local("hit") == "1" & st_global("r(name)") == "count not stated" & st_numscalar("r(n)") == .))
vfy_se_paper_count, method(`"mc-se:"x".paper-n-100"')
mata: st_local("hit", strofreal(st_local("hit") == "1" & st_global("r(mtext)") == "100"))
chk `hit' "a double quote inside a class, a method token or a count is a character of the text: read as written in every reader"
local dashes_ok = 1
foreach cp in 8211 8212 8210 8722 727 65123 65293 {
    verify_compare, port(-0.189) token("`=uchar(`cp')'0.189") class(leading-zero)
    local dashes_ok = `dashes_ok' & "`r(status)'" == "REPRODUCED" & "`r(parsed)'" == "-0.189"
}
chk `dashes_ok' "every dash glyph of the validator's list is the minus under leading-zero"
tempname pw35
vfy_test_pow2, m(1) e(-1)
scalar `pw35' = r(x)
vfy_parse_token, token("about 0.5")
local hit = r(found) & "`r(cls)'" == "prose-approx" & r(val) == `pw35'
chk `hit' "a hedge"
vfy_parse_token, token("n.s.")
local f1 = r(found)
vfy_parse_token, token("less than 20 percent")
local hit = `f1' == 0 & r(found) == 0
chk `hit' "no reading"
* token-reading: the value of record is the recorded printed_parsed, never the print, so this reader reads none and the
* python step decides: a bare call records no printed_parsed (DIFFERS), the decimals given record the first reading
vfy_parse_token, token("0.635") class(token-reading)
chk `=r(found) == 0' "token-reading is not read locally"
verify_printed, port(0.635) token(0.635) class(token-reading)
local hit = r(ok) == 0 & "`r(leg)'" == "" & strpos(`"`r(detail)'"', "token-reading: printed_parsed '' is not a number") == 1
chk `hit' "printed: token-reading on a bare call is not met"
verify_printed, port(0.635) token(0.635) decimals(3) class(token-reading)
local hit = r(ok) == 1 & "`r(leg)'" == "half-unit" & `"`r(detail)'"' == "half-unit at 3 decimal(s) against 0.635"
chk `hit' "printed: token-reading at the given decimals"
vfy_parse_token, token("45%") class(percent-as-fraction)
chk `=r(found) == 0' "a class this reader leaves to the python step"
vfy_tok, token(0.414)
local t1 `"`r(tok)'"'
vfy_tok, token("less than 20 percent")
local t2 `"`r(tok)'"'
vfy_tok
local hit = `"`t1'"' == "0.414" & `"`t2'"' == `""less than 20 percent""' & "`r(tok)'" == "-"
chk `hit' "tokens bare and quoted"
* the characters named by their codes: bs a backslash, dq a double quote
local bs = char(92)
local dq = char(34)
local tabtok "0.414`=char(9)'(a)`=char(10)'`dq'b`dq' `bs'c"
vfy_tok, token(`"`tabtok'"')
local t1 `"`r(tok)'"'
local want1 "`dq'0.414`bs't(a)`bs'n`bs'`dq'b`bs'`dq' `bs'`bs'c`dq'"
vfy_tok, token(`"a`=char(13)'b"')
local t2 `"`r(tok)'"'
local want2 "`dq'a`bs'rb`dq'"
vfy_tok, token(`"a`=char(1)'b"')
local want3 "`dq'a`bs'u0001b`dq'"
local hit = `"`t1'"' == `"`want1'"' & `"`t2'"' == `"`want2'"' & `"`r(tok)'"' == `"`want3'"'
chk `hit' "tokens with control characters in JSON form"
* the one rule of every language's serialiser: bare only when every character is printable ASCII other than the
* double quote and the backslash or a non-ASCII character that is neither whitespace nor a format character; else
* JSON form with \uXXXX for every such character and DEL
local tok_ok = 1
foreach pair in "0085 133" "00a0 160" "2002 8194" "2009 8201" "2028 8232" "2029 8233" "202f 8239" "200b 8203" "feff 65279" "3000 12288" "00ad 173" {
    gettoken cp cpd : pair
    vfy_tok, token(`"a`=uchar(`cpd')'b"')
    if `"`r(tok)'"' != `"`dq'a`bs'u`cp'b`dq'"' local tok_ok = 0
}
vfy_tok, token(`"a`=char(127)'b"')
local t1 `"`r(tok)'"'
vfy_tok, token(`"a`bs'b"')
local t2 `"`r(tok)'"'
vfy_tok, token(`"a b"')
local t3 `"`r(tok)'"'
vfy_tok, token(`"`=uchar(8211)'0.25"')
local t4 `"`r(tok)'"'
vfy_tok, token(`"0.414`=uchar(183)'"')
local hit = `tok_ok' & `"`t1'"' == `"`dq'a`bs'u007fb`dq'"' & `"`t2'"' == `"`dq'a`bs'`bs'b`dq'"' & `"`t3'"' == `"`dq'a b`dq'"' & `"`t4'"' == `"`=uchar(8211)'0.25"' & `"`r(tok)'"' == `"0.414`=uchar(183)'"'
chk `hit' "tokens: the whitespace and format characters and DEL quoted with the escape, other non-ASCII characters bare"

* vfy_pyrepr against Python's repr on the token set of tests/pyrepr_expect.tsv (written by tests/pyrepr_expect.py from
* the Python named on its first line; the tokens built from their code points in Mata, the expected repr read from
* the file, none typed here): the quoting rule and every escape form -- \xhh, \uhhhh, \Uhhhhhhhh -- on a control,
* DEL, a C1 control, a format character inside and outside the token rule's table (U+0600), a private-use code
* point (U+E000), an unassigned code point, the line and paragraph separators, the ideographic space, a tag
* character beyond the plane, and the printable characters that stay as they are (a space, a middle dot, the minus
* sign, an emoji). Every read of a line's text goes through macval: a token may carry a backslash, a quote or a
* control character
* the version line of the expect file: the first line opening `# tokens`, wherever it stands among the comment
* lines, read in Mata from the file's lines (cat, [M-5] cat())
mata: st_local("pe_first", vfy_test_first_line(st_local("tests") + "/pyrepr_expect.tsv", "# tokens"))
tempname ph
file open `ph' using "`tests'/pyrepr_expect.tsv", read text
local pe_header = 0
local pr_n = 0
local pr_bad = 0
local pr_first ""
file read `ph' line
while r(eof) == 0 {
    mata: st_local("skip", strofreal(substr(st_local("line"), 1, 1) == "#" | strlen(st_local("line")) == 0))
    if `skip' == 0 {
        if !`pe_header' local pe_header = 1
        else {
            mata: st_global("vfy_line", st_local("line"))
            vfy_split
            mata: st_local("pr_cps", st_global("vfy_f1"))
            mata: st_local("pr_want", st_global("vfy_f2"))
            mata: st_local("pr_tok", vfy_test_utf8(st_local("pr_cps")))
            vfy_pyrepr, text(`"`macval(pr_tok)'"')
            * the repr may hold the pair "' (a token in single quotes whose last character is a double quote), the
            * close of a compound double quote, paired with the open `" ([U] 18.3.5 Double quotes): the result is
            * read, compared and shown in Mata, never written into a command line
            mata: st_global("vfy_pr_got", st_global("r(s)"))
            local ++pr_n
            mata: st_local("pr_eq", strofreal(st_global("vfy_pr_got") == st_local("pr_want")))
            if `pr_eq' == 0 {
                local ++pr_bad
                if "`pr_first'" == "" local pr_first "`pr_cps'"
                mata: errprintf("PYREPR DIFFERS %s: %s | %s\n", st_local("pr_cps"), st_global("vfy_pr_got"), st_local("pr_want"))
            }
        }
    }
    file read `ph' line
}
file close `ph'
local hit = `pr_n' >= 40 & `pr_bad' == 0 & substr(`"`macval(pe_first)'"', 1, 48) == "# tokens and Python's repr of each; unicodedata "
chk `hit' "pyrepr: `pr_n' tokens of tests/pyrepr_expect.tsv against Python's repr (`pr_bad' differ `pr_first')"
* the line of the python step the ado keeps for the session (the global VERIFY_PYREPR_ESCAPED, read in Mata): the
* ranges from U+0000-U+001F to U+10FFFF under the version of the step's unicodedata
mata: st_local("hit", strofreal(substr(st_global("VERIFY_PYREPR_ESCAPED"), 1, 20) == "ESCAPED unicodedata=" & strpos(st_global("VERIFY_PYREPR_ESCAPED"), " ranges=0000-001f,") > 0 & strpos(st_global("VERIFY_PYREPR_ESCAPED"), "-10ffff") > 0))
chk `hit' "pyrepr: the code points Python's repr escapes, as the python step prints them, run from U+0000-U+001F to U+10FFFF"

* ---- the legs
verify_printed, port(0.4137) token(0.414)
local hit = r(ok) & "`r(leg)'" == "half-unit"
chk `hit' "printed: half-unit"
verify_printed, port(0.1175) token(0.118)
local hit = r(ok) & "`r(leg)'" == "half-unit"
chk `hit' "printed: the tie"
verify_printed, port(0.1189) token(0.118)
local hit = r(ok) & "`r(leg)'" == "printed-truncation"
chk `hit' "printed: truncation, the relative leg not met"
verify_printed, port(1234.9) token(1234)
local l1 "`r(leg)'"
verify_compare, port(1234.9) token(1234)
local hit = "`l1'" == "relative-0.1pct" & "`r(leg)'" == "relative-0.1pct"
chk `hit' "printed: relative before truncation where both are met, as verify_compare"
verify_printed, port(1233.4) token(1234)
local hit = r(ok) & "`r(leg)'" == "relative-0.1pct"
chk `hit' "printed: relative"
verify_printed, port(0.05) token("5%") class(percent-as-fraction)
local hit = r(ok) & "`r(leg)'" == "half-unit" & `"`r(detail)'"' == "half-unit at 2 decimal(s) against 5%"
chk `hit' "printed: percent-as-fraction through the python step"
verify_printed, port(0.06) token("5%") class(percent-as-fraction)
local hit = !r(ok) & "`r(leg)'" == "" & strpos(`"`r(detail)'"', "half-unit at 2 decimal") > 0
chk `hit' "printed: percent-as-fraction not met through the python step"
verify_printed, port(0.41..0.42) token(0.414)
local hit = r(ok) & "`r(leg)'" == "half-unit"
chk `hit' "printed: a range through the python step"
verify_printed, port(0.95) token(1.0)
local o1 = r(ok)
local l1 "`r(leg)'"
verify_printed, port(0.949) token(1.0)
local o2 = r(ok)
verify_printed, port(49) token(1e2)
local o3 = r(ok)
verify_printed, port(0.005) token(0.00)
local hit = `o1' & "`l1'" == "half-unit" & !`o2' & !`o3' & r(ok) & "`r(leg)'" == "half-unit"
chk `hit' "printed: the tie at one decimal, an exponent print, a printed zero"
verify_printed, port(Inf) token(0.414)
local o1 = r(ok)
verify_compare, port(Inf) token(0.414)
local hit = !`o1' & "`r(status)'" == "DIFFERS" & "`r(leg)'" == "-" & `"`r(detail)'"' == "the port value is not a number"
chk `hit' "a port value this module cannot hold as a finite number (Inf) reads as none: DIFFERS, never a stop"
* the extended missing values are the kind nan, read as a NaN port value is (the fixture table's NaN row)
vfy_port, port(.a)
local ka "`r(kind)'"
local pa "`r(repr)'"
vfy_port, port(.z)
local kz "`r(kind)'"
verify_compare, port(.a) token(0.5)
local hit = "`ka'" == "nan" & "`pa'" == "NaN" & "`kz'" == "nan" & "`r(status)'" == "DIFFERS" & "`r(leg)'" == "-" & "`r(parsed)'" == "0.5" & `"`r(detail)'"' == "half-unit: the port value NaN is not a number and meets no numeric leg; relative-0.1pct: the port value NaN is not a number and meets no numeric leg; printed-truncation: the port value NaN is not a number and meets no numeric leg"
chk `hit' "an extended missing value (.a, .z) as the port value is the kind nan: DIFFERS with the NaN detail, never a stop"
verify_compare, port(0.41..0.42) token(0.414)
local hit = "`r(status)'" == "REPRODUCED" & "`r(leg)'" == "half-unit" & "`r(parsed)'" == "0.414" & "`r(decimals)'" == "3"
chk `hit' "compare on a range through the python step"
verify_compare, port(0.42..0.41) token(0.414)
local hit = "`r(status)'" == "DIFFERS" & `"`r(detail)'"' == "the port value is not a number"
chk `hit' "a range whose ends are out of order is not a port value"
verify_compare, port(45.0) token("44.9")
local hit = "`r(status)'" == "DIFFERS" & `"`r(detail)'"' == "half-unit at 1 decimal(s) against 44.9; relative-0.1pct: |45 - 44.9| / |44.9|; printed-truncation at 1 decimal(s) against 44.9"
chk `hit' "a whole port value written as its digits in the detail"
verify_printed, port(0.42) token("about 0.5")
local hit = r(ok) & "`r(leg)'" == "prose-approx"
chk `hit' "printed: prose-approx"
verify_printed, port(0.42) token(0.5)
local hit = !r(ok) & "`r(leg)'" == "" & strpos(`"`r(detail)'"', "prose-approx") == 0
chk `hit' "printed: no hedge"
verify_printed, port(-0.414) token(0.414)
local hit = !r(ok) & strpos(`"`r(detail)'"', "sign flip") > 0
chk `hit' "printed: sign flip"
verify_printed, port(0.4151) token(0.414) decimals(2)
local hit = r(ok) & "`r(leg)'" == "half-unit" & `"`r(detail)'"' == "half-unit at 2 decimal(s) against 0.414 (printed_parsed, read as recorded)"
chk `hit' "printed: given decimals, the detail of the oracle"
verify_bound, port(12.5) text("less than 20 percent")
local hit = r(ok) == 1 & "`r(parsed)'" == "<20" & `"`r(detail)'"' == "bound: 12.5 <20"
chk `hit' "bound met"
verify_bound, port(25) text("less than 20 percent")
local hit = r(ok) == 0 & "`r(parsed)'" == "<20"
chk `hit' "bound not met"
verify_bound, port(0.5) text("0.5")
local hit = r(ok) == . & "`r(parsed)'" == "-"
chk `hit' "no bound read"
verify_mc, port(0.41) token(0.414) se(0.002) semethod(mc-se)
local hit = r(ok) & "`r(leg)'" == "port-mc-3se"
chk `hit' "mc met"
verify_mc, port(0.41) token(0.414) se(0.002) semethod(printed-se)
local hit = !r(ok) & strpos(`"`r(detail)'"', "not the port's own") > 0
chk `hit' "mc refused by method"
verify_mc, port(0.41) token(0.414) se(0) semethod(mc-se)
local hit = !r(ok) & strpos(`"`r(detail)'"', "zero") > 0
chk `hit' "mc refused at zero"
verify_mc, port(0.41) token(0.414) se(pending) semethod(mc-se)
local hit = !r(ok) & strpos(`"`r(detail)'"', "pending") > 0
chk `hit' "mc refused pending"
local mcd3 "port-mc-3se: |0.41 - 0.414| <= 3 x 0.002 (reproduced_se_n 3)"
local mcdn "port-mc-3se: |0.41 - 0.414| <= 3 x 0.002 (reproduced_se_n count not stated)"
verify_mc, port(0.41) token(0.414) se(0.002) semethod(mc-se) sen(3)
local hit = r(ok) & `"`r(detail)'"' == "`mcd3'"
chk `hit' "mc: a sweep of 3, the count named"
verify_mc, port(0.41) token(0.414) se(0.002) semethod(mc-se) sen(1)
local hit = r(ok) & `"`r(detail)'"' == "port-mc-3se: |0.41 - 0.414| <= 3 x 0.002 (reproduced_se_n 1)"
chk `hit' "mc: a sweep of 1"
verify_mc, port(0.41) token(0.414) se(0.002) semethod(mc-se) sen(400)
local hit = r(ok) & `"`r(detail)'"' == "port-mc-3se: |0.41 - 0.414| <= 3 x 0.002 (reproduced_se_n 400)"
chk `hit' "mc: a sweep of 400"
verify_mc, port(0.41) token(0.414) se(0.002) semethod(mc-se) sen(400.0)
local hit = r(ok) & `"`r(detail)'"' == "port-mc-3se: |0.41 - 0.414| <= 3 x 0.002 (reproduced_se_n 400)"
chk `hit' "mc: 400.0 names 400"
verify_mc, port(0.41) token(0.414) se(0.002) semethod(mc-se) sen(-5)
local hit = r(ok) & `"`r(detail)'"' == "`mcdn'"
chk `hit' "mc: a negative count is no count"
verify_mc, port(0.41) token(0.414) se(0.002) semethod(mc-se) sen(`=uchar(1635)' seeds)
local hit = r(ok) & `"`r(detail)'"' == "`mcdn'"
chk `hit' "mc: digits that are not ASCII are no count"
verify_mc, port(0.41) token("0.414`=uchar(183)'") se(0.002) semethod(mc-se) sen(12)
local hit = !r(ok) & "`r(leg)'" == "port-mc-3se" & strpos(`"`r(detail)'"', "no numeric reading") > 0
chk `hit' "mc: a token this reader does not read goes to the python step"
verify_mc, port(0.41) token(0.414) se(0.002) semethod(mc-se) sen(3 seeds)
local hit = r(ok) & `"`r(detail)'"' == "`mcd3'"
chk `hit' "mc: a count in words names its leading number"
verify_mc, port(0.41) token(0.414) se(0.002) semethod(bootstrap-se) sen(the bootstrap draws)
local hit = r(ok) & `"`r(detail)'"' == "`mcdn'"
chk `hit' "mc: a description without a count, the count not stated"
verify_mc, port(0.41) token(0.414) se(0.002) semethod(mc-se)
local hit = r(ok) & `"`r(detail)'"' == "`mcdn'"
chk `hit' "mc: no count, the count not stated"
verify_mc, port(0.41) token(0.414) se(0.002) semethod(mc-se) sen(2.5)
local hit = r(ok) & `"`r(detail)'"' == "`mcdn'"
chk `hit' "mc: a count that is not whole is not stated"
verify_mc, port(0.41) token(0.414) se(0.001) semethod(mc-se) sen(3)
local hit = !r(ok) & `"`r(detail)'"' == "port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n 3)"
chk `hit' "mc: beyond three errors names the count too"
vfy_se_sweep, sen(3 seeds)
local c1 = r(n)
local n1 "`r(name)'"
vfy_se_sweep, sen(the bootstrap draws)
local c2 = r(n)
local n2 "`r(name)'"
vfy_se_sweep
local c3 = r(n)
local n3 "`r(name)'"
vfy_se_sweep, sen(12)
local c4 = r(n)
local n4 "`r(name)'"
vfy_se_sweep, sen(2.5)
local hit = `c1' == 3 & `c2' == . & `c3' == . & `c4' == 12 & r(n) == .
chk `hit' "sweep count"
vfy_se_sweep, sen(400.0)
local c1 = r(n)
vfy_se_sweep, sen(-5)
local c2 = r(n)
vfy_se_sweep, sen(0)
local c3 = r(n)
vfy_se_sweep, sen(`=uchar(1635)')
local hit = `c1' == 400 & `c2' == . & `c3' == . & r(n) == .
chk `hit' "sweep count: whole and positive, ASCII digits"
local hit = "`n1'" == "3" & "`n2'" == "count not stated" & "`n3'" == "count not stated" & "`n4'" == "12" & "`r(name)'" == "count not stated"
chk `hit' "sweep count named"
* a count above 2^53: a text of digits is carried as its digits, a double as the whole number it holds
vfy_se_sweep, sen(9007199254740993)
local n1 "`r(name)'"
vfy_se_sweep, sen(0400)
local n2 "`r(name)'"
vfy_se_sweep, sen(0)
local n3 "`r(name)'"
vfy_se_sweep, sen(1e16)
local hit = "`n1'" == "9007199254740993" & "`n2'" == "400" & "`n3'" == "count not stated" & "`r(name)'" == "10000000000000000"
chk `hit' "sweep count: the digits of the field, the whole number a double holds"
* a count text with an exponent at or above 2^53: the digits of the whole number the double holds, from the
* double's binary decomposition (the oracle Python's int(float(x)))
vfy_se_sweep, sen(4e30)
local n1 "`r(name)'"
vfy_se_sweep, sen(1e25)
local hit = "`n1'" == "4000000000000000079538499354624" & "`r(name)'" == "10000000000000000905969664"
chk `hit' "sweep count: a double at or above 2^53 as the digits it holds"
verify_mc, port(0.41) token(0.414) se(0.002) semethod(mc-se) sen(9007199254740993)
local hit = r(ok) & `"`r(detail)'"' == "port-mc-3se: |0.41 - 0.414| <= 3 x 0.002 (reproduced_se_n 9007199254740993)"
chk `hit' "mc: a count above 2^53 as digits"
vfy_se_paper_count, method(mc-se:paper-n-100)
local m1 = r(m)
vfy_se_paper_count, method(mc-sd:batch-means.paper-n-100)
local m2 = r(m)
vfy_se_paper_count, method(mc-se:x_paper-n-7)
local hit = `m1' == 100 & `m2' == 100 & r(m) == 7 & "`r(mtext)'" == "7"
chk `hit' "paper count"
* the words split at . and _ alone: a space inside a word makes it not a paper-n word (the other three languages' rule)
vfy_se_paper_count, method("mc-se:x paper-n-7")
local m1 = r(m)
local t1 "`r(mtext)'"
vfy_se_paper_count, method("mc-se:paper-n-7 x")
local m2 = r(m)
vfy_se_paper_count, method("mc-se:a b.paper-n-9")
local hit = `m1' == . & "`t1'" == "" & `m2' == . & r(m) == 9 & "`r(mtext)'" == "9"
chk `hit' "paper count: a space is not a word separator (mc-se:x paper-n-7 names none; mc-se:a b.paper-n-9 names 9)"
* the one rule: exactly one paper-n word, the last, ASCII digits, nothing after -- two words and digits that are
* not ASCII name none; the digits above 2^53 are carried as text
vfy_se_paper_count, method(mc-se:paper-n-5.paper-n-7)
local m1 = r(m)
vfy_se_paper_count, method(mc-se:paper-n-100_paper-n-100)
local m2 = r(m)
vfy_se_paper_count, method(`"mc-se:paper-n-`=uchar(1635)'"')
local m3 = r(m)
vfy_se_paper_count, method(mc-se:paper-n-9007199254740993)
local hit = `m1' == . & `m2' == . & `m3' == . & "`r(mtext)'" == "9007199254740993"
chk `hit' "paper count: one word, the last, ASCII digits"
vfy_se_paper_count, method(mc-se:paper-n-007)
local z1 "`r(mtext)'"
local z1m = r(m)
vfy_se_paper_count, method(mc-se:paper-n-000100)
local z2 "`r(mtext)'"
vfy_se_paper_count, method(mc-se:paper-n-000)
local z3 "`r(mtext)'"
local hit = "`z1'" == "7" & `z1m' == 7 & "`z2'" == "100" & "`z3'" == "0"
chk `hit' "paper count: the leading zeros dropped (the whole number the digits spell)"
verify_mc, port(0.41) token(0.414) se(0.001) semethod(mc-se:paper-n-5.paper-n-7) sen(400)
local hit = !r(ok) & `"`r(detail)'"' == "port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n 400)"
chk `hit' "mc: two paper-n words name no count"
vfy_se_paper_count, method(mc-se:paper-n-1.5)
local m1 = r(m)
vfy_se_paper_count, method(mc-se:paper-n-1_000)
local m2 = r(m)
vfy_se_paper_count, method(mc-se:paper-n-2.5e3)
local m3 = r(m)
vfy_se_paper_count, method(mc-se:paper-n-100.batch-means)
local hit = `m1' == . & `m2' == . & `m3' == . & r(m) == .
chk `hit' "paper count: a whole number of ASCII digits with nothing after it, else none"
vfy_se_paper_count, method(mc-se:paper-n-many)
local m1 = r(m)
vfy_se_paper_count, method(mc-se)
local m2 = r(m)
vfy_se_paper_count, method(mc-se:batch-means)
local m3 = r(m)
vfy_se_paper_count
local hit = `m1' == . & `m2' == . & `m3' == . & r(m) == .
chk `hit' "no paper count"
local alone400 "port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n 400)"
local alonenot "port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n count not stated)"
local paper400 "port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n 400, paper-n 100)"
local papernot "port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n count not stated, paper-n 100)"
verify_mc, port(0.41) token(0.414) se(0.001) semethod(mc-se) sen(400)
local hit = !r(ok) & `"`r(detail)'"' == `"`alone400'"'
chk `hit' "mc: the port's error alone misses"
verify_mc, port(0.41) token(0.414) se(0.001) semethod(mc-se:paper-n-100) sen(400)
local hit = !r(ok) & "`r(leg)'" == "port-mc-3se" & `"`r(detail)'"' == `"`paper400'"'
chk `hit' "mc: paper-n 100 named, the port's error alone misses"
verify_mc, port(0.41) token(0.414) se(0.001) semethod(mc-sd:batch-means.paper-n-100) sen(400 runs)
local hit = !r(ok) & `"`r(detail)'"' == `"`paper400'"'
chk `hit' "mc: paper-n as a later word of the detail, the port's count in words"
verify_mc, port(0.41) token(0.414) se(0.001) semethod(mc-se:paper-n-100)
local hit = !r(ok) & `"`r(detail)'"' == `"`papernot'"'
chk `hit' "mc: paper-n stated, the port's count not"
verify_mc, port(0.41) token(0.414) se(0.001) semethod(mc-se:paper-n-100) sen(the runs)
local hit = !r(ok) & `"`r(detail)'"' == `"`papernot'"'
chk `hit' "mc: paper-n stated, the port's count a description"
verify_mc, port(0.41) token(0.414) se(0.001) semethod(mc-se:paper-n-many) sen(400)
local hit = !r(ok) & `"`r(detail)'"' == `"`alone400'"'
chk `hit' "mc: paper-n not a whole number is not named"
verify_mc, port(0.41) token(0.414) se(0.001) semethod(mc-se:paper-n-1.5) sen(400)
local d1 `"`r(detail)'"'
verify_mc, port(0.41) token(0.414) se(0.001) semethod(mc-se:paper-n-1_000) sen(400)
local d2 `"`r(detail)'"'
verify_mc, port(0.41) token(0.414) se(0.001) semethod(mc-se:paper-n-2.5e3) sen(400)
local hit = `"`d1'"' == `"`alone400'"' & `"`d2'"' == `"`alone400'"' & `"`r(detail)'"' == `"`alone400'"'
chk `hit' "mc: paper-n-1.5, paper-n-1_000 and paper-n-2.5e3 name no count"
verify_mc, port(0.41) token(0.414) se(0.001) semethod(mc-se:paper-n-0) sen(400)
local hit = !r(ok) & `"`r(detail)'"' == "port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n 400, paper-n 0)"
chk `hit' "mc: paper-n zero is named"
verify_mc, port(0.41) token(0.414) se(0.001) semethod(mc-se:paper-n-1600) sen(400)
local hit = !r(ok) & `"`r(detail)'"' == "port-mc-3se: |0.41 - 0.414| <= 3 x 0.001 (reproduced_se_n 400, paper-n 1600)"
chk `hit' "mc: paper-n 1600 named, the port's error alone"
verify_mc, port(0.41) token(0.414) se(0.003) semethod(mc-se:paper-n-100) sen(400)
local hit = r(ok) & `"`r(detail)'"' == "port-mc-3se: |0.41 - 0.414| <= 3 x 0.003 (reproduced_se_n 400, paper-n 100)"
chk `hit' "mc: met on the port's own error, paper-n named"
verify_mc, port(0.41) token(0.414) se(0.001) semethod(printed-se:paper-n-100) sen(400)
local hit = !r(ok) & strpos(`"`r(detail)'"', "port-mc-3se refused: ") == 1
chk `hit' "mc: paper-n under a token that is not the port's own"
verify_compare, port(0.41) token(0.414) se(0.001) semethod(mc-se:paper-n-100) sen(400)
local hit = "`r(status)'" == "DIFFERS" & "`r(leg)'" == "-" & `"`r(detail)'"' == `"half-unit at 3 decimal(s) against 0.414; `paper400'; relative-0.1pct: |0.41 - 0.414| / |0.414|; printed-truncation at 3 decimal(s) against 0.414"'
chk `hit' "compare: the port's own error alone, paper-n named"
verify_compare, port(0.41) token(0.414) se(0.001) semethod(mc-se:paper-n-100)
local hit = "`r(status)'" == "DIFFERS" & "`r(leg)'" == "-"
chk `hit' "compare: the port's count empty"
verify_compare, port(0.404) token("41%") class(percent-as-fraction) se(0.001) semethod(mc-se:paper-n-100) sen(400)
local hit = "`r(status)'" == "DIFFERS" & "`r(leg)'" == "-" & strpos(`"`r(detail)'"', "3 x 0.001 (reproduced_se_n 400, paper-n 100)") > 0
chk `hit' "the port's own error alone through the python step"
* the method's :<detail> read as written: a trailing blank inside the quotes reaches the program, and paper-n-100
* followed by a blank is not a whole-digits word, so no article count is named
verify_mc, port(0.41) token(0.414) se(0.002) semethod("mc-se:paper-n-100 ") sen(400)
local hit = r(ok) & `"`r(detail)'"' == "port-mc-3se: |0.41 - 0.414| <= 3 x 0.002 (reproduced_se_n 400)"
chk `hit' "mc: paper-n-100 with a trailing blank names no count, the port's count alone"
verify_compare, port(0.41) token(0.414) se(0.002) semethod("mc-se:paper-n-100 ") sen(400)
local hit = "`r(status)'" == "REPRODUCED" & "`r(leg)'" == "port-mc-3se" & `"`r(detail)'"' == "port-mc-3se: |0.41 - 0.414| <= 3 x 0.002 (reproduced_se_n 400)"
chk `hit' "compare: the method token's trailing blank kept"
vfy_se_paper_count, method("mc-se:paper-n-100 ")
local hit = "`r(mtext)'" == "" & missing(r(m))
vfy_se_paper_count, method("mc-se:paper-n-100")
local hit = `hit' & "`r(mtext)'" == "100"
chk `hit' "vfy_se_paper_count: the detail read as written, the blank after the digits"
verify_cell, id(x9) port(0.41) token(0.414) se(0.001) semethod(mc-se:paper-n-100) sen(400)
local s1 "`r(status)'"
verify_cell, id(x9) port(0.41) token(0.414) se(0.003) semethod(mc-se:paper-n-100) sen(400)
local hit = "`s1'" == "DIFFERS" & "`r(status)'" == "REPRODUCED"
chk `hit' "verify_cell with paper-n named"
* the running counts the verdict reads without a file start afresh for the lines below
macro drop VERIFY_N_REPRODUCED VERIFY_N_DIFFERS
verify_compare, port(0.404) token("41%") class(percent-as-fraction) se(0.002) semethod(mc-se) sen(12)
local hit = "`r(status)'" == "REPRODUCED" & "`r(leg)'" == "port-mc-3se" & strpos(`"`r(detail)'"', "(reproduced_se_n 12)") > 0
chk `hit' "se_n through the python step"
verify_compare, port(0.404) token("41%") class(percent-as-fraction) se(0.002) semethod(mc-se) sen(3 seeds)
local hit = "`r(status)'" == "REPRODUCED" & strpos(`"`r(detail)'"', "(reproduced_se_n 3)") > 0
chk `hit' "se_n in words through the python step"
local own = 1
foreach m in mc-sd-over-seeds bootstrap:cluster seed mcse-x {
    vfy_se_port_own, method(`m')
    local own = `own' & r(ok)
}
chk `own' "port-own heads"
local notown = 1
foreach m in bootstrap-cluster mc-printed mcse bootstrapped "mc-" se {
    vfy_se_port_own, method(`m')
    local notown = `notown' & !r(ok)
}
chk `notown' "heads that are not the port's own"
verify_compare, port(0.45) token("45%") class(percent-as-fraction)
local hit = "`r(status)'" == "REPRODUCED" & "`r(leg)'" == "half-unit"
chk `hit' "percent-as-fraction through python"

* ---- the lines
tempfile logf
verify_outfile, path("`logf'")
capture confirm file "`logf'"
chk `=_rc == 0' "outfile"
verify_cell, id(x1) port(0.4137) token(0.414) out("`logf'")
local s1 "`r(status)'"
verify_cell, id(x2) port(12.5) token("less than 20 percent") out("`logf'")
local s2 "`r(status)'"
* an empty print: the DIFFERS line the other modules write, the leg goes on
verify_compare, port(1013) token("")
local hit = "`r(status)'" == "DIFFERS" & "`r(leg)'" == "-" & `"`r(detail)'"' == "the print '' yields no numeric reading under class 'plain' and states no bound"
chk `hit' "compare: an empty print reads none"
verify_compare, port(1013) token("1,013")
local hit = "`r(status)'" == "REPRODUCED" & "`r(leg)'" == "half-unit"
chk `hit' "compare: a thousands comma reads"
verify_cell, id(x4) port(0.1194) token(0.118) out("`logf'")
local s3 "`r(status)'"
verify_cell, id(x5) port(1) token("n.s.") out("`logf'")
local s4 "`r(status)'"
verify_cell, id(x6) port(-0.25) token("`endash'0.25") class(sign-glyph) out("`logf'")
local s5 "`r(status)'"
verify_na, id(x7) reason(NONRUNNABLE:SOFTWARE-UNAVAILABLE:toolname) detail("the routine's software") out("`logf'")
local s6 "`r(status)'"
verify_cell, id(x8) port(45) token("45%") out("`logf'")
local s7 "`r(status)'"
verify_cell, id(x9) port(1000) token("1,000") out("`logf'")
local s8 "`r(status)'"
verify_cell, id(x10) port(0) token(0) out("`logf'")
local s9 "`r(status)'"
verify_cell, id(x14) port(0.4137) token(`"`tabtok'"') out("`logf'")
local s10 "`r(status)'"
verify_cell, id(x15) port(0.41..0.42) token(0.414) out("`logf'")
local s11 "`r(status)'"
local hit = "`s1' `s2' `s3' `s4' `s5' `s6' `s7' `s8' `s9' `s10' `s11'" == "REPRODUCED REPRODUCED DIFFERS DIFFERS REPRODUCED NA REPRODUCED REPRODUCED REPRODUCED DIFFERS REPRODUCED"
chk `hit' "cell statuses"
file open `fh' using "`logf'", read text
local i = 0
file read `fh' line
while r(eof) == 0 {
    local ++i
    local l`i' `"`macval(line)'"'
    file read `fh' line
}
file close `fh'
local hit = `"`l1'"' == "VERIFY-CELL x1 PASS status=REPRODUCED leg=half-unit port=0.4137 printed=0.414 parsed=0.414 decimals=3 detail=half-unit at 3 decimal(s) against 0.414"
chk `hit' "line 1"
local pfx `"VERIFY-CELL x2 PASS status=REPRODUCED leg=bound port=12.5 printed="less than 20 percent" parsed=<20 decimals=- detail=bound: 12.5 <20"'
local hit = substr(`"`l2'"', 1, strlen(`"`pfx'"')) == `"`pfx'"'
chk `hit' "line 2"
local pfx "VERIFY-CELL x4 FAIL status=DIFFERS leg=- port=0.1194 printed=0.118 parsed=0.118 decimals=3 detail="
local hit = substr(`"`l3'"', 1, strlen(`"`pfx'"')) == `"`pfx'"'
chk `hit' "line 3"
local pfx "VERIFY-CELL x5 FAIL status=DIFFERS leg=- port=1 printed=n.s. parsed=- decimals=- detail="
local hit = substr(`"`l4'"', 1, strlen(`"`pfx'"')) == `"`pfx'"'
chk `hit' "line 4"
local hit = strpos(`"`l5'"', "VERIFY-CELL x6 PASS status=REPRODUCED leg=half-unit port=-0.25 printed=`endash'0.25 parsed=-0.25 decimals=2 detail=") == 1
chk `hit' "line 5"
local hit = `"`l6'"' == "VERIFY-NA x7 reason=NONRUNNABLE:SOFTWARE-UNAVAILABLE:toolname detail=the routine's software"
chk `hit' "line 6"
local hit = strpos(`"`l7'"', "VERIFY-CELL x8 PASS status=REPRODUCED leg=half-unit port=45 printed=45% parsed=45 decimals=0 ") == 1 & strpos(`"`l8'"', "VERIFY-CELL x9 PASS status=REPRODUCED leg=half-unit port=1000 printed=1,000 parsed=1000 decimals=0 ") == 1 & strpos(`"`l9'"', "VERIFY-CELL x10 PASS status=REPRODUCED leg=half-unit port=0 printed=0 parsed=0 decimals=0 ") == 1
chk `hit' "whole numbers written as their digits"
local pfx `"VERIFY-CELL x14 FAIL status=DIFFERS leg=- port=0.4137 printed=`want1' parsed=- decimals=- detail=the print '0.414`bs't(a)`bs'n"'
local hit = substr(`"`macval(l10)'"', 1, strlen(`"`pfx'"')) == `"`pfx'"' & strpos(`"`macval(l10)'"', char(9)) == 0
chk `hit' "a token with control characters stays one line"
local hit = strpos(`"`l11'"', "VERIFY-CELL x15 PASS status=REPRODUCED leg=half-unit port=0.41..0.42 printed=0.414 parsed=0.414 decimals=3 ") == 1
chk `hit' "a range port value written min..max"
local marks = 1
forvalues j = 1/11 {
    if strpos(`"`macval(l`j')'"', " REPRODUCED ") > 0 | strpos(`"`macval(l`j')'"', " DIFFERS ") > 0 local marks = 0
}
chk `marks' "the cell lines carry PASS or FAIL only"
capture verify_na, id(x) reason(WHATEVER)
chk `=_rc == 198' "verify_na refuses"
local goodn = 1
foreach r in NOT-A-CALCULATION NO-PRODUCING-CODE OUT-OF-SCOPE NONRUNNABLE:PACKAGE-DATA-ABSENT {
    capture verify_na, id(x) reason(`r')
    local goodn = `goodn' & (_rc == 0)
}
chk `goodn' "the README's reasons"
local badn = 1
foreach r in NONRUNNABLE NONRUNNABLE:Other DIFFERS NONRUNNABLE:SOFTWARE-UNAVAILABLE:Upper UNLISTED-REASON {
    capture verify_na, id(x) reason(`r')
    local badn = `badn' & (_rc == 198)
}
chk `badn' "refused reasons"
verify_verdict, file("`logf'") out("`logf'")
chk `=r(reproduced) == 7 & r(differs) == 3 & r(na) == 1 & r(total) == 11 & r(pins) == 0' "verdict from the file"
verify_verdict
chk `=r(reproduced) == 7 & r(differs) == 3 & r(na) == 6' "verdict from the running counts"
* the lines are displayed as written (display _asis): a detail or a refused reason holding braces is no SMCL
* directive, the line carries the braces, and the refusal names the reason with its braces at code 198
tempfile blog
capture noisily verify_na, id(x) reason(NOT-A-CALCULATION) detail("{bf}a{c -(}b{foo}") out("`blog'")
local rc1 = _rc
capture noisily verify_cell, id(x) port(0.41) token("{bf}0.414{foo}") out("`blog'")
local rc2 = _rc
file open `fh' using "`blog'", read text
file read `fh' b1
file read `fh' b2
file close `fh'
local hit = `rc1' == 0 & `"`macval(b1)'"' == "VERIFY-NA x reason=NOT-A-CALCULATION detail={bf}a{c -(}b{foo}"
chk `hit' "a detail with braces is displayed as written and carried raw"
local hit = `rc2' == 0 & strpos(`"`macval(b2)'"', " printed={bf}0.414{foo} ") > 0
chk `hit' "a printed token with braces is displayed as written and carried raw"
capture noisily verify_na, id(x) reason({bf}WHATEVER{foo})
chk `=_rc == 198' "a refused reason with braces is named as written"
file open `fh' using "`logf'", read text
file read `fh' line
while r(eof) == 0 {
    local last `"`macval(line)'"'
    file read `fh' line
}
file close `fh'
local hit = ustrregexm(`"`last'"', "^VERIFY-VERDICT reproduced=7 differs=3 na=1 total=11 lib=([0-9a-f]{40}|unpinned) at=[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
chk `hit' "verdict line"
verify_pin
local pin "`r(pin)'"
local hit = ustrregexm(`"`last'"', " lib=`pin' at=")
chk `hit' "the verdict line carries the pin"
tempfile glog
file open `fh' using "`glog'", write text
file write `fh' "VERIFY-CELL a REPRODUCED status=REPRODUCED leg=- port=1 printed=- parsed=- decimals=- detail=" _n
file write `fh' "VERIFY-CELL a FAIL leg=- port=1 printed=- parsed=- decimals=- detail=" _n
file write `fh' "VERIFY-CELL a PASS status=DIFFERS leg=- port=1 printed=- parsed=- decimals=- detail=" _n
file write `fh' "VERIFY-CELL a FAIL status=DIFFERS leg=- port=1 printed=- parsed=- decimals=- detail=" _n
file write `fh' "VERIFY-CELL t1 CONFIRMED status=pin leg=pin:differs port=0.36 printed=0.414 parsed=0.36 decimals=3 detail=pin=1" _n
file write `fh' "VERIFY-CELL t2 CONTRADICTED status=pin leg=pin:reproduced port=0.5 printed=0.414 parsed=0.414 decimals=3 detail=pin=0" _n
file write `fh' "VERIFY-CELL t3 PASS status=pin leg=pin:differs port=0.36 printed=0.414 parsed=0.36 decimals=3 detail=pin=1" _n
file close `fh'
tempfile plog
verify_outfile, path("`plog'")
verify_verdict, file("`glog'") out("`plog'")
chk `=r(reproduced) == 0 & r(differs) == 1 & r(na) == 0 & r(pins) == 2' "the verdict reads the one grammar only; a scaffold's pin lines are counted apart"
file open `fh' using "`plog'", read text
file read `fh' line
file close `fh'
local hit = strpos(`"`macval(line)'"', " total=1 pin=2 lib=") > 0
chk `hit' "pin= on the verdict line where a scaffold's lines are present"
* one meaning per mark: PASS is REPRODUCED and FAIL is DIFFERS, with or without an observation (its recorded status is not compared)
clear
input str8 value_id str8 printed str8 printed_parsed str8 printed_decimals str8 comparison_class str8 reproduced str8 reproduced_se str8 reproduced_se_method str8 se_n str12 status
"c1" "0.414" "0.414" "3" "plain" "0.4137" "" "" "" "DIFFERS"
"c1" "0.414" "0.414" "3" "plain" "0.4137" "" "" "" "REPRODUCED"
end
tempfile mlog
verify_outfile, path("`mlog'")
verify_cell, obs(1) port(0.5) out("`mlog'")
verify_cell, obs(1) port(0.4137) out("`mlog'")
verify_cell, obs(2) port(0.4137) out("`mlog'")
verify_cell, obs(2) port(0.5) out("`mlog'")
file open `fh' using "`mlog'", read text
local i = 0
file read `fh' line
while r(eof) == 0 {
    local ++i
    local m`i' `"`macval(line)'"'
    file read `fh' line
}
file close `fh'
local hit = strpos(`"`m1'"', "VERIFY-CELL c1 FAIL status=DIFFERS ") == 1 & strpos(`"`m2'"', "VERIFY-CELL c1 PASS status=REPRODUCED ") == 1 & strpos(`"`m3'"', "VERIFY-CELL c1 PASS status=REPRODUCED ") == 1 & strpos(`"`m4'"', "VERIFY-CELL c1 FAIL status=DIFFERS ") == 1
chk `hit' "PASS for REPRODUCED and FAIL for DIFFERS whatever the observation's recorded status"
verify_pin, root("`root'")
local pin "`r(pin)'"
tempfile gitout
shell git -C "`root'" rev-parse HEAD > "`gitout'" 2>/dev/null
local gsha ""
capture file open `fh' using "`gitout'", read text
if _rc == 0 {
    file read `fh' line
    if r(eof) == 0 local gsha = strtrim(`"`macval(line)'"')
    file close `fh'
}
if ustrregexm("`gsha'", "^[0-9a-f]{40}$") {
    local hit = "`pin'" == "`gsha'"
    chk `hit' "the pin is the checkout's head"
}
else {
    capture confirm file "`root'/.PIN"
    local hit = "`pin'" == "unpinned" | _rc == 0
    chk `hit' "the pin without a checkout"
}
local plainroot "`c(tmpdir)'/verify_pin_stata"
capture mkdir "`plainroot'"
capture erase "`plainroot'/.PIN"
verify_pin, root("`plainroot'")
local hit = "`r(pin)'" == "unpinned"
chk `hit' "pin: unpinned"
local pindir "`c(tmpdir)'/verify_pin_stata_dir"
capture mkdir "`pindir'"
capture mkdir "`pindir'/.PIN"
verify_pin, root("`pindir'")
local hit = "`r(pin)'" == "unpinned"
chk `hit' "pin: a directory named .PIN is no pin file and reads unpinned"
local full "0123456789abcdef0123456789abcdef01234567"
file open `fh' using "`plainroot'/.PIN", write text replace
file write `fh' "`full'" _n "second line" _n
file close `fh'
verify_pin, root("`plainroot'")
local hit = "`r(pin)'" == "`full'"
chk `hit' "pin: the first line of .PIN"
file open `fh' using "`plainroot'/.PIN", write text replace
file write `fh' "unpinned" _n
file close `fh'
verify_pin, root("`plainroot'")
local hit = "`r(pin)'" == "unpinned"
chk `hit' "pin: the word unpinned"
* the specimens are written through Mata fopen/fwrite, byte for byte
mata:
void vfy_test_write_bytes(string scalar path, string scalar bytes)
{
    real scalar fh
    unlink(path)
    fh = fopen(path, "w")
    fwrite(fh, bytes)
    fclose(fh)
}
end
* the one rule of the four readers: ASCII spaces, tabs and carriage returns are stripped at both ends of the first
* line and nothing else; an empty line after that reads as unpinned (the file is read as bytes)
local tab = char(9)
local cr = char(13)
local lf = char(10)
mata: vfy_test_write_bytes(st_local("plainroot") + "/.PIN", " " + st_local("full") + " " + char(9) + char(10) + "second line" + char(10))
verify_pin, root("`plainroot'")
local p1 "`r(pin)'"
mata: vfy_test_write_bytes(st_local("plainroot") + "/.PIN", st_local("full") + char(13) + char(10))
verify_pin, root("`plainroot'")
local p2 "`r(pin)'"
mata: vfy_test_write_bytes(st_local("plainroot") + "/.PIN", char(9) + char(9) + char(10))
verify_pin, root("`plainroot'")
local p3 "`r(pin)'"
mata: vfy_test_write_bytes(st_local("plainroot") + "/.PIN", " unpinned" + char(10))
verify_pin, root("`plainroot'")
local p4 "`r(pin)'"
mata: vfy_test_write_bytes(st_local("plainroot") + "/.PIN", st_local("full"))
verify_pin, root("`plainroot'")
local hit = "`p1'" == "`full'" & "`p2'" == "`full'" & "`p3'" == "unpinned" & "`p4'" == "unpinned" & "`r(pin)'" == "`full'"
chk `hit' "pin: a line ' <sha> \t' reads the sha, '\t\t' and ' unpinned' read unpinned"
local refused = 1
local nbad = 0
foreach bad in `"`=char(12)'`full'"' `"`=uchar(65279)'`full'"' `"`=char(11)'`full'"' `"`=uchar(160)'`full'"' `"`=uchar(12288)'`full'"' `"`=uchar(160)'unpinned"' `"`=char(12)'"' `"`=char(11)'"' `"`=uchar(160)'"' `"`=uchar(12288)'"' `"`=uchar(65279)'"' {
    mata: vfy_test_write_bytes(st_local("plainroot") + "/.PIN", st_local("bad") + char(10))
    capture verify_pin, root("`plainroot'")
    local refused = `refused' & (_rc == 97)
    local ++nbad
}
local hit = `refused' & `nbad' == 11
chk `hit' "pin refused by name: a form feed, a byte order mark, a vertical tab, U+00A0 or U+3000 before the sha or alone, U+00A0 before unpinned"
* a line that no macro expansion could carry whole: a compound-quote closer (bytes 34 39), a backtick macro form
* (`full'), a NUL byte before the sha, and a line above 4,096 bytes; each is refused by name (the line is read,
* stripped and compared in Mata and never expanded in a Stata expression)
local refused = 1
local nbad = 0
mata: vfy_test_write_bytes(st_local("plainroot") + "/.PIN", char(34) + char(39) + char(10))
capture verify_pin, root("`plainroot'")
local refused = `refused' & (_rc == 97)
local ++nbad
mata: vfy_test_write_bytes(st_local("plainroot") + "/.PIN", "abc" + char(34) + char(39) + " " + st_local("full") + char(10))
capture verify_pin, root("`plainroot'")
local refused = `refused' & (_rc == 97)
local ++nbad
mata: vfy_test_write_bytes(st_local("plainroot") + "/.PIN", char(96) + "full" + char(39) + char(10))
capture verify_pin, root("`plainroot'")
local refused = `refused' & (_rc == 97)
local ++nbad
mata: vfy_test_write_bytes(st_local("plainroot") + "/.PIN", char(0) + st_local("full") + char(10))
capture verify_pin, root("`plainroot'")
local refused = `refused' & (_rc == 97)
local ++nbad
mata: vfy_test_write_bytes(st_local("plainroot") + "/.PIN", st_local("full") + char(0) + char(10))
capture verify_pin, root("`plainroot'")
local refused = `refused' & (_rc == 97)
local ++nbad
mata: vfy_test_write_bytes(st_local("plainroot") + "/.PIN", 4100 * "a" + char(10))
capture verify_pin, root("`plainroot'")
local refused = `refused' & (_rc == 97)
local ++nbad
local hit = `refused' & `nbad' == 6
chk `hit' "pin refused by name: a compound-quote closer, a backtick macro form, a NUL before or after the sha, a line above 4,096 bytes"
* the line is read whole: the sha behind 4,100 spaces reads as the sha, and the word behind 4,100 tabs as unpinned
mata: vfy_test_write_bytes(st_local("plainroot") + "/.PIN", 4100 * " " + st_local("full") + " " + char(10) + "second line" + char(10))
verify_pin, root("`plainroot'")
local p5 "`r(pin)'"
mata: vfy_test_write_bytes(st_local("plainroot") + "/.PIN", 4100 * char(9) + "unpinned" + char(10))
verify_pin, root("`plainroot'")
local hit = "`p5'" == "`full'" & "`r(pin)'" == "unpinned"
chk `hit' "pin: the line is read whole, the sha behind 4,100 spaces and the word behind 4,100 tabs"
local refused = 1
foreach bad in abc v1.2.3 0123456789ab 0123456789ABCDEF0123456789ABCDEF01234567 {
    file open `fh' using "`plainroot'/.PIN", write text replace
    file write `fh' "`bad'" _n
    file close `fh'
    capture verify_pin, root("`plainroot'")
    local refused = `refused' & (_rc == 97)
}
chk `refused' "pin refused by name: abc, v1.2.3, a short form, upper case"
* a line of braces is refused by name with its braces displayed as braces (the stop's text through errprintf, a
* brace as the directive that displays it), code 97 and no other error
mata: vfy_test_write_bytes(st_local("plainroot") + "/.PIN", "{bf}abc{c -(}{foo}" + char(10))
capture noisily verify_pin, root("`plainroot'")
chk `=_rc == 97' "pin refused by name: a line of SMCL braces, displayed as written"
capture mkdir "`plainroot'/{x}"
mata: vfy_test_write_bytes(st_local("plainroot") + "/{x}/.PIN", "abc" + char(10))
capture noisily verify_pin, root("`plainroot'/{x}")
chk `=_rc == 97' "pin refused by name under a root path holding braces, the path displayed as written"
* verify_require: the gate (the stop is displayed by name, the return code is 97); root() stands in for
* VERIFY_LIB, which this do-file cannot set in the environment
verify_require, root("`root'")
local hit = _rc == 0 & "`r(root)'" == "`root'"
chk `hit' "verify_require: the checkout"
local envlib : environment VERIFY_LIB
if "`envlib'" == "" {
    capture verify_require
    chk `=_rc == 97' "verify_require: VERIFY_LIB unset"
}
capture verify_require, root("`c(tmpdir)'/verify_none_stata")
chk `=_rc == 97' "verify_require: no directory"
capture verify_require, root("`c(tmpdir)'")
chk `=_rc == 97' "verify_require: no library there"
local co "`c(tmpdir)'/verify_co_stata"
capture mkdir "`co'"
capture mkdir "`co'/tools"
capture mkdir "`co'/tools/verify"
capture mkdir "`co'/tools/verify/ado"
capture mkdir "`co'/tools/ledger"
copy "`root'/tools/verify/ado/verify_require.ado" "`co'/tools/verify/ado/verify_require.ado", replace
copy "`root'/tools/ledger/ledger_validate.py" "`co'/tools/ledger/ledger_validate.py", replace
capture erase "`co'/.PIN"
capture verify_require, root("`co'")
chk `=_rc == 97' "verify_require: the program on the adopath is not the one under VERIFY_LIB"
* with the copy's ado directory first on the adopath, the program found is the copy's and the .PIN there is read
adopath ++ "`co'/tools/verify/ado"
capture verify_require, root("`co'")
local hit = _rc == 0 & "`r(root)'" == "`co'"
file open `fh' using "`co'/.PIN", write text replace
file write `fh' "v1.2.3" _n
file close `fh'
capture verify_require, root("`co'")
local hit = `hit' & _rc == 97
file open `fh' using "`co'/.PIN", write text replace
file write `fh' "abc" _n
file close `fh'
capture verify_require, root("`co'")
local hit = `hit' & _rc == 97
file open `fh' using "`co'/.PIN", write text replace
file write `fh' "unpinned" _n
file close `fh'
capture verify_require, root("`co'")
local hit = `hit' & _rc == 0
adopath - "`co'/tools/verify/ado"
chk `hit' "verify_require: a copy of the checkout; a .PIN that is not the full commit is refused, unpinned admitted"
verify_utc
local hit = ustrregexm("`r(utc)'", "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\z")
chk `hit' "utc stamp"
vfy_rel, a(1.001) b(1)
local r1 = r(rel)
vfy_rel, a(2) b(-4)
local r2 = r(rel)
vfy_rel, a(1) b(0)
local hit = abs(`r1' - 0.001) < 1e-12 & `r2' == 1.5 & r(rel) > 1e300
chk `hit' "vfy_rel"

* ---- the ledger
verify_read_cells, ledger("`tests'/fixtures/case_ok/ledger/ledger.json") clear
chk `=r(N) == 12 & value_id[1] == "t1_c1" & value_id[3] == "txt_share" & value_id[5] == "fig_a" & value_id[6] == "t3_c1" & value_id[10] == "t3_c4" & value_id[11] == "t4_c1" & value_id[12] == "t4_c2"' "read_cells ids"
chk `=exhibit[3] == "text" & exhibit[5] == "Figure 1" & exhibit[6] == "Table 3" & exhibit[12] == "Table 4" & location[3] == "article:body:p5" & location[11] == "article:body:p8" & appearance_index[5] == "12" & appearance_index[6] == "5" & appearance_index[11] == "10" & appearance_index[12] == "11"' "read_cells appearances"
tempname pw36
vfy_test_pow2, m(2769713770832855) e(-51)
scalar `pw36' = r(x)
chk `=printed_decimals_num[4] == 2 & reproduced_num[4] == `pw36' & reproduced_num[2] == . & strpos(reproduced[2], "min") > 0' "read_cells fields"
capture confirm variable se_n
chk `=_rc == 0 & se_n[1] == "" & se_n[5] == "" & se_n[10] == ""' "read_cells carries se_n"
verify_cell, obs(1) port(0.4137)
local c1 "`r(status)'"
verify_cell, obs(3) port(12.5)
local c2 "`r(status)'"
verify_cell, obs(4) port(1.2349)
local c3 "`r(status)'"
verify_cell, obs(5) port(0.42)
local c4 "`r(status)'"
verify_cell, obs(1) port(0.5)
local c5 "`r(status)'"
local hit = "`c1' `c2' `c3' `c4' `c5'" == "REPRODUCED REPRODUCED REPRODUCED REPRODUCED DIFFERS"
chk `hit' "cells through verify_cell"
* the rows with an empty printed_parsed read their print: `1,013` as 1013 (the flag class, through the python
* step), the U+2212 print as its negative number; the empty print and the prose print yield no reading (DIFFERS,
* never a stop); the NOT-REPRODUCIBLE row compares all the same
local minus = uchar(8722)
verify_cell, obs(6) port(1013)
local e1 "`r(status)'"
verify_cell, obs(6) port(1)
local hit = printed[6] == "1,013" & printed_parsed[6] == "" & "`e1'" == "REPRODUCED" & "`r(status)'" == "DIFFERS"
chk `hit' "a cell with an empty printed_parsed reads its print"
verify_cell, obs(7) port(-0.189)
local e2 "`r(status)'"
verify_cell, obs(7) port(0.189)
local hit = printed[7] == "`minus'0.189" & printed_parsed[7] == "-0.189" & "`e2'" == "REPRODUCED" & "`r(status)'" == "DIFFERS"
chk `hit' "a cell printed with the minus sign U+2212"
verify_cell, obs(8) port(0.3)
local hit = printed[8] == "" & status[8] == "DIFFERS" & "`r(status)'" == "DIFFERS"
chk `hit' "a cell with an empty print"
verify_cell, obs(9) port(0.33)
local hit = printed_parsed[9] == "" & status[9] == "NOT-REPRODUCIBLE" & reproduced_num[9] == . & "`r(status)'" == "DIFFERS"
chk `hit' "a prose print with an empty printed_parsed"
verify_cell, obs(10) port(-0.25)
local e3 "`r(status)'"
verify_cell, obs(10) port(0.31)
local hit = printed[10] == "`minus'0.25" & printed_parsed[10] == "" & "`e3'" == "REPRODUCED" & "`r(status)'" == "DIFFERS"
chk `hit' "a U+2212 print read with an empty printed_parsed"
* the two rows whose texts carry double quotes reach the dataset as written: the python step's tab-separated file
* carries every text raw and unquoted, and verify_read_cells imports it with bindquotes(nobind) stripquotes(no)
* ([D] import delimited), so no double quote binds a field or is stripped from it; the count `"3" seeds` names no
* count where `3 seeds` would name 3; the print `"0.25"` with its quotes yields no reading where `0.25` would read;
* the count `a "x"' b` (an odd quote, the pair "') is carried as written. The texts are read from the data and
* compared in Mata (st_sdata, [M-5] st_data()): a text holding a quote or the pair "' stands on no command line
mata: st_local("q1", strofreal(st_sdata(11, "printed") == "0.520" & st_sdata(11, "printed_parsed") == "0.520" & st_sdata(11, "reproduced_se_method") == "mc-se" & st_sdata(11, "se_n") == char(34) + "3" + char(34) + " seeds"))
verify_cell, obs(11) port(0.5213)
local q2 "`r(status)'"
mata: st_local("q3", strofreal(strpos(st_global("r(detail)"), "<= 3 x 0.002 (reproduced_se_n count not stated)") > 0))
verify_cell, obs(11) port(1)
local hit = `q1' & "`q2'" == "REPRODUCED" & `q3' & "`r(status)'" == "DIFFERS"
chk `hit' "a cell whose count text carries double quotes"
* the same cell's error, method and count through verify_compare: the count as recorded names none, `3 seeds` names 3
local qse = reproduced_se[11]
local qsem = reproduced_se_method[11]
mata: st_global("VERIFY_ARG_TOKEN", st_sdata(11, "printed_parsed")); st_global("VERIFY_ARG_CLASS", "plain"); st_global("VERIFY_ARG_SEMETHOD", st_local("qsem")); st_global("VERIFY_ARG_SEN", st_sdata(11, "se_n"))
verify_compare, port(0.5213) decimals(3) se(`qse') fromglobals
mata: st_local("q4", strofreal(st_global("r(status)") == "REPRODUCED" & strpos(st_global("r(detail)"), "(reproduced_se_n count not stated)") > 0))
verify_compare, port(0.5213) token(0.520) decimals(3) se(`qse') semethod(`qsem') sen(3 seeds)
mata: st_local("q5", strofreal(st_global("r(status)") == "REPRODUCED" & strpos(st_global("r(detail)"), "(reproduced_se_n 3)") > 0))
local hit = `q4' & `q5'
chk `hit' "the quoted count names no count, the bare one names 3"
mata: st_local("q6", strofreal(st_sdata(12, "printed") == char(34) + "0.25" + char(34) & st_sdata(12, "printed_parsed") == "" & st_sdata(12, "status") == "DIFFERS" & st_sdata(12, "se_n") == "a " + char(34) + "x" + char(34) + char(39) + " b"))
verify_cell, obs(12) port(0.25)
local q7 "`r(status)'"
mata: st_local("q8", strofreal(strpos(st_global("r(detail)"), "yields no numeric reading under class") > 0))
verify_cell, obs(12) port(0.31)
local q9 "`r(status)'"
mata: st_global("VERIFY_ARG_TOKEN", st_sdata(12, "printed")); st_global("VERIFY_ARG_CLASS", "plain"); st_global("VERIFY_ARG_SEMETHOD", ""); st_global("VERIFY_ARG_SEN", "")
verify_compare, port(0.25) fromglobals
local q10 "`r(status)'"
verify_compare, port(0.25) token(0.25)
local hit = `q6' & "`q7'" == "DIFFERS" & `q8' & "`q9'" == "DIFFERS" & "`q10'" == "DIFFERS" & "`r(status)'" == "REPRODUCED"
chk `hit' "a print carrying double quotes yields no reading; the bare one reads"
* a relative ledger path resolves against the working directory, not the library's root
verify_read_cells, ledger("tools/verify/tests/fixtures/case_ok/ledger/ledger.json") clear
local hit = r(N) == 12
chk `hit' "read_cells on a relative path"
verify_read_cells, ledger("`tests'/fixtures/case_ok/ledger/ledger.json") ids(t1_c1 fig_a) clear
local n1 = r(N)
verify_read_cells, ledger("`tests'/fixtures/case_ok/ledger/ledger.json") exhibit("Table 2") clear
local n2 = r(N)
verify_read_cells, ledger("`tests'/fixtures/case_ok/ledger/ledger.json") section(appendix) clear
local hit = `n1' == 2 & `n2' == 1 & r(N) == 1
chk `hit' "read_cells filters"
* a refusal whose text carries backquotes (the validator's S2 names `notice`) reaches error 498 as text
capture verify_read_cells, ledger("`tests'/fixtures/case_no_notice/ledger/ledger.json") clear
local hit = _rc == 498
chk `hit' "read_cells refuses a ledger without the notice, by name"
capture verify_read_cells, ledger("`tests'/leg_fixtures.tsv") clear
chk `=_rc == 498' "a refused ledger is named"
verify_read_cells, ledger("`root'/tools/ledger/summary_fixtures/resampling/ledger/ledger.json") ids(tab1_mc) clear
chk `=r(N) == 1 & se_n[1] == "400" & reproduced_se_method[1] == "mc-se"' "read_cells se_n from the ledger"
verify_cell, obs(1) port(0.4137)
local m1 "`r(status)'"
verify_cell, obs(1) port(0.4137) sen(3)
local hit = "`m1'" == "REPRODUCED" & "`r(status)'" == "REPRODUCED"
chk `hit' "a cell's se_n through verify_cell"
local cse = reproduced_se[1]
local csem = reproduced_se_method[1]
local csen = se_n[1]
verify_compare, port(0.41) token(0.414) se(`cse') semethod(`csem') sen(`"`csen'"')
local hit = "`r(status)'" == "REPRODUCED" & strpos(`"`r(detail)'"', "(reproduced_se_n 400)") > 0
chk `hit' "a cell's se_n named in the detail"
verify_cell, id(x8) port(0.41) token(0.414) se(0.002) semethod(mc-se) sen(3)
local v1 "`r(status)'"
verify_cell, id(x8) port(0.41) token(0.414) se(0.001) semethod(mc-se) sen(12)
local hit = "`v1'" == "REPRODUCED" & "`r(status)'" == "DIFFERS"
chk `hit' "verify_cell with sen()"

* ---- the row-feeding smoke: every row of case_ok through verify_cell with the stand-in value, no stop, the
* statuses and parsed forms pinned (the bound holds at 1, every other row differs), the SMOKE line last in the
* log; every fixture ledger of the validator; a refused ledger
tempfile smoke_log
verify_smoke, ledger("`tests'/fixtures/case_ok/ledger/ledger.json") port(1) out("`smoke_log'") label(case_ok)
local hit = r(refused) == 0 & r(cells) == 12 & r(reproduced) == 1 & r(differs) == 11 & r(na) == 0 & r(stops) == 0
chk `hit' "smoke over case_ok: the counts"
local hit = "`r(line)'" == "SMOKE case_ok cells=12 reproduced=1 differs=11 na=0 stops=0"
chk `hit' "smoke over case_ok: the SMOKE line"
local sids ""
local sstatus ""
local sparsed ""
local nlines = 0
local last ""
local hit_minus = 0
local hit_comma = 0
local hit_qprint = 0
local hit_qcount = 0
tempname sh
file open `sh' using "`smoke_log'", read text
file read `sh' line
while r(eof) == 0 {
    local ++nlines
    * the line may hold a quote-bearing print or count: it is read, matched and searched in Mata, never expanded
    mata: st_global("vfy_smoke_last", st_local("line"))
    mata: vfy_test_smoke_line(st_local("line"))
    if "`sid'" != "" {
        local sids "`sids' `sid'"
        local sstatus "`sstatus' `sstat'"
        local sparsed "`sparsed' `spar'"
    }
    mata: st_local("hit_minus", strofreal(st_local("hit_minus") == "1" | strpos(st_local("line"), "printed=" + uchar(8722) + "0.25 parsed=-0.25") > 0))
    mata: st_local("hit_comma", strofreal(st_local("hit_comma") == "1" | strpos(st_local("line"), "printed=1,013 parsed=1013 decimals=0") > 0))
    * the quoted print on its line (written in quotes with the escape, the token rule) and the quoted count named
    * as not stated: the line and the texts compared in Mata, the quotes from their code (char(34), char(39))
    mata: st_local("hit_qprint", strofreal(st_local("hit_qprint") == "1" | strpos(st_local("line"), "printed=" + char(34) + char(92) + char(34) + "0.25" + char(92) + char(34) + char(34) + " parsed=- decimals=- detail=the print " + char(39) + char(34) + "0.25" + char(34) + char(39) + " yields no numeric reading") > 0))
    mata: st_local("hit_qcount", strofreal(st_local("hit_qcount") == "1" | strpos(st_local("line"), "<= 3 x 0.002 (reproduced_se_n count not stated)") > 0))
    file read `sh' line
}
file close `sh'
local hit = "`sids'" == " t1_c1 t1_c2 txt_share t2_c1 fig_a t3_c1 t3_c2 t3_c3 t3_txt t3_c4 t4_c1 t4_c2"
local hit = `hit' & "`sstatus'" == " DIFFERS DIFFERS REPRODUCED DIFFERS DIFFERS DIFFERS DIFFERS DIFFERS DIFFERS DIFFERS DIFFERS DIFFERS"
local hit = `hit' & "`sparsed'" == " 0.414 0.414 <20 1.23 0.5 1013 -0.189 - - -0.25 0.52 -"
chk `hit' "smoke over case_ok: the statuses and parsed forms"
mata: st_local("last_ok", strofreal(st_global("vfy_smoke_last") == "SMOKE case_ok cells=12 reproduced=1 differs=11 na=0 stops=0"))
local hit = `nlines' == 13 & `last_ok' & `hit_minus' & `hit_comma' & `hit_qprint' & `hit_qcount'
chk `hit' "smoke over case_ok: the log's lines, the U+2212 print, the thousands comma, the quoted print and the quoted count"
local fxdirs : dir "`root'/tools/ledger/summary_fixtures" dirs "*"
foreach fx of local fxdirs {
    capture confirm file "`root'/tools/ledger/summary_fixtures/`fx'/ledger/ledger.json"
    if _rc continue
    verify_smoke, ledger("`root'/tools/ledger/summary_fixtures/`fx'/ledger/ledger.json") port(1)
    local hit = r(stops) == 0 & r(refused) == 0 & r(cells) == _N & r(cells) == r(reproduced) + r(differs) + r(na)
    chk `hit' "smoke over the fixture ledger `fx'"
}
verify_smoke, ledger("`tests'/fixtures/case_no_notice/ledger/ledger.json") port(1) label(nn)
mata: st_local("okline", strofreal(strpos(st_global("r(line)"), "REFUSED nn the ledger validator refuses ") == 1))
local hit = r(refused) == 1 & r(cells) == 0 & r(stops) == 0 & `okline'
chk `hit' "smoke over a refused ledger"

display as text "VERIFY-SELFTEST stata rows=`rows' pass=`pass' fail=`fail' checks=$VFY_CHECKS failed=$VFY_FAILED"
if $VFY_FAILED > 0 display as error "FAILED: $VFY_FAILURES"
assert $VFY_FAILED == 0
