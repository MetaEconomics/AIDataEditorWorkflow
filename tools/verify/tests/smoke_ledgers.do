*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! smoke_ledgers.do -- the row-feeding smoke over a list of ledgers (the Stata part of a test set that runs over a list
*! of ledgers where Stata is present): for every line `<case><TAB><ledger path>` of the list file, `verify_smoke, ledger()
*! port() out() label(<case>)` displays the VERIFY-CELL lines and one `SMOKE <case> cells=<n> reproduced=<n>
*! differs=<n> na=<n> stops=<n>` line (a refused ledger `REFUSED <case> <why>`), then `SMOKE-ALL ledgers=<n>
*! stops=<n> refused=<n>` closes the run; the do-file ends with error 1 where a stop was counted.
*!
*! Run where Stata is present, from the repository root (the root is VERIFY_LIB when set, else the working directory):
*!     stata -b do tools/verify/tests/smoke_ledgers.do <list.tsv> [<port>] [<log>]
*! A relative ledger path in the list is read against the list file's directory. Blank lines and lines opening
*! with `#` are skipped.
version 14
clear all
set more off
args list_file port out
if `"`list_file'"' == "" {
    display as error "usage: do tools/verify/tests/smoke_ledgers.do <list.tsv> [<port>] [<log>]"
    exit 198
}
if "`port'" == "" local port 1
local root : environment VERIFY_LIB
if "`root'" == "" local root "`c(pwd)'"
adopath ++ "`root'/tools/verify/ado"
local list_file = subinstr(`"`list_file'"', "\", "/", .)
if substr(`"`list_file'"', 1, 1) != "/" & substr(`"`list_file'"', 2, 1) != ":" {
    local list_file = subinstr("`c(pwd)'", "\", "/", .) + "/" + `"`list_file'"'
}
local base = substr(`"`list_file'"', 1, max(strrpos(`"`list_file'"', "/") - 1, 0))
if `"`base'"' == "" local base "/"
local stops = 0
local refused = 0
local ledgers = 0
* the list read into locals first: verify_smoke replaces the dataset in memory
tempname fh
file open `fh' using `"`list_file'"', read text
file read `fh' line
while r(eof) == 0 {
    local ln = ustrtrim(`"`macval(line)'"')
    if `"`macval(ln)'"' != "" & substr(`"`macval(ln)'"', 1, 1) != "#" {
        local p = strpos(`"`macval(line)'"', char(9))
        if `p' == 0 {
            display as error `"smoke_ledgers: a list line is `<case><TAB><ledger path>`, not `macval(line)'"'
            exit 198
        }
        local ++ledgers
        local case`ledgers' = ustrtrim(substr(`"`macval(line)'"', 1, `p' - 1))
        local rest = substr(`"`macval(line)'"', `p' + 1, .)
        local q = strpos(`"`macval(rest)'"', char(9))
        if `q' > 0 local rest = substr(`"`macval(rest)'"', 1, `q' - 1)
        local ledger`ledgers' = ustrtrim(`"`macval(rest)'"')
        if substr(`"`ledger`ledgers''"', 1, 1) != "/" & substr(`"`ledger`ledgers''"', 2, 1) != ":" {
            local ledger`ledgers' `"`base'/`ledger`ledgers''"'
        }
    }
    file read `fh' line
}
file close `fh'
forvalues i = 1/`ledgers' {
    local outopt ""
    if `"`out'"' != "" local outopt `"out(`"`out'"')"'
    capture noisily verify_smoke, ledger(`"`ledger`i''"') port(`port') label(`"`case`i''"') `outopt'
    if _rc {
        * the program itself stopped (its own capture names every cell's stop): one stop, named by its code
        local line "SMOKE-STOP `case`i'' r(`=_rc')"
        display as text "`line'"
        if `"`out'"' != "" verify_emit, out(`"`out'"') line(`"`line'"')
        local ++stops
        continue
    }
    local stops = `stops' + r(stops)
    local refused = `refused' + r(refused)
}
local line "SMOKE-ALL ledgers=`ledgers' stops=`stops' refused=`refused'"
display as text "`line'"
if `"`out'"' != "" verify_emit, out(`"`out'"') line(`"`line'"')
if `stops' > 0 exit 1
