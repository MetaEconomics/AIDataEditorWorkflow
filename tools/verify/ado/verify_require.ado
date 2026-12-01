*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! verify_require, [root(path)]: the gate a verify script runs first. VERIFY_LIB (or root()) names the Workflow
*! checkout that holds this library, the ado program found on the adopath is the one under it
*! (tools/verify/ado/verify_require.ado), the ledger validator is there, and a .PIN there (if any) reads as the full
*! 40-hex commit or the word unpinned under the one rule of every language (vfy_pin_file: ASCII spaces, tabs and
*! carriage returns stripped at both ends, nothing else; empty after that is unpinned): r(root) is the root as
*! VERIFY_LIB or root() gives it with every backslash turned into a forward slash, not otherwise normalised (a
*! symlinked path comes back as written).
*! Otherwise the stop is displayed by name -- VERIFY-LIBRARY-MISSING or VERIFY-PIN-INVALID -- and the program
*! exits 97.
program define verify_require, rclass
    version 14
    syntax, [root(string)]
    if `"`root'"' == "" local root : environment VERIFY_LIB
    local why ""
    if "`root'" == "" local why "VERIFY-LIBRARY-MISSING VERIFY_LIB is not set: it names the Workflow checkout root that holds tools/verify"
    else {
        local root = subinstr("`root'", "\", "/", .)
        mata: st_local("isdir", strofreal(direxists(st_local("root"))))
        if !`isdir' local why "VERIFY-LIBRARY-MISSING VERIFY_LIB='`root'' is not a directory"
        else {
            local lib "`root'/tools/verify/ado/verify_require.ado"
            local val "`root'/tools/ledger/ledger_validate.py"
            capture confirm file "`lib'"
            if _rc local why "VERIFY-LIBRARY-MISSING `lib' is not a file"
            else {
                capture confirm file "`val'"
                if _rc local why "VERIFY-LIBRARY-MISSING `val' is not a file"
                else {
                    quietly findfile verify_require.ado
                    local here = subinstr("`r(fn)'", "\", "/", .)
                    if substr("`here'", 1, 1) != "/" & substr("`here'", 2, 1) != ":" {
                        local here = subinstr("`c(pwd)'", "\", "/", .) + "/" + "`here'"
                    }
                    mata: st_local("same", strofreal(vfy_same_path(st_local("here"), st_local("lib"))))
                    if !`same' local why "VERIFY-LIBRARY-MISSING the program on the adopath is `here', not the library under VERIFY_LIB (`lib'): add the checkout's tools/verify/ado to the adopath"
                    else {
                        capture noisily vfy_pin_file, root("`root'")
                        if _rc local why "VERIFY-PIN-INVALID"
                    }
                }
            }
        }
    }
    if "`why'" == "" {
        return local root "`root'"
        exit
    }
    if "`why'" != "VERIFY-PIN-INVALID" display as error _asis "`why'"
    exit 97
end

mata:
mata set matastrict on
// two paths name the same file when their forms agree once `/./` and `//` are folded and a `..` is resolved
string scalar vfy_fold_path(string scalar p)
{
    string rowvector parts, out
    real scalar i
    parts = tokens(subinstr(p, "/", " / "), " ")
    out = J(1, 0, "")
    for (i = 1; i <= cols(parts); i++) {
        if (parts[i] == "/" | parts[i] == ".") continue
        if (parts[i] == "..") {
            if (cols(out) > 0) out = out[1..cols(out) - 1]
            continue
        }
        out = out, parts[i]
    }
    return("/" + invtokens(out, "/"))
}

real scalar vfy_same_path(string scalar a, string scalar b)
{
    return(vfy_fold_path(a) == vfy_fold_path(b))
}
end
