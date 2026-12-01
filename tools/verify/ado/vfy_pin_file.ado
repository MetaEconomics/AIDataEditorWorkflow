*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_pin_file, root(path): the first line of <root>/.PIN when the file exists, read as bytes up to the first line
*! feed (Mata's fread in chunks until the line feed or the end of the file, the line whole, whatever its length) with
*! the ASCII spaces, tabs and carriage returns (bytes 32, 9, 13) stripped at both ends and nothing else (not a form
*! feed, a vertical tab, U+00A0, U+3000, a NUL or a byte order mark) -- the one rule of the four readers -- validated,
*! in r(pin): the full 40-hex commit or the word unpinned; empty where the file is absent (a directory of that name
*! is no file) or the line is empty after the strip; otherwise the stop by name VERIFY-PIN-INVALID (error 97). The
*! line is read, stripped and compared in Mata, and its text reaches a macro only when it is the commit or the word:
*! no byte of a .PIN line is expanded in a Stata expression, so a line holding a quote, a backtick or a NUL is refused
*! like any other. The stop names the line through Mata's errprintf: as written when every byte is printable ASCII
*! (32 to 126), else as the hex of its bytes (`00 30 31 ...`); a line above 80 bytes is named by its byte count and
*! its first 80 bytes. errprintf is printf after displayas("error") ([M-5] errprintf()), and [M-5] printf() displays
*! the SMCL directives in its text (the entry's example displays {c |} and {hline} as the rule characters, and names
*! the unassigned-expression display as the one that does not honor SMCL), so the stop's text is written with its
*! braces as the directives that display a brace ({c -(}, {c )-}) and a brace in the line or in the path displays as
*! a brace; the ado programs display their lines and stops with _asis. Internal to the verify ado programs.
program define vfy_pin_file, rclass
    version 14
    syntax, root(string)
    return local pin ""
    capture confirm file "`root'/.PIN"
    if _rc exit
    mata: st_local("vfy_pin_isdir", strofreal(direxists(st_local("root") + "/.PIN")))
    if `vfy_pin_isdir' exit
    mata: vfy_pin_first_line(st_local("root") + "/.PIN")
    if `vfy_pin_empty' exit
    if `vfy_pin_valid' {
        return local pin "`vfy_pin_first'"
        exit
    }
    exit 97
end

mata:
mata set matastrict on
// the first line of the file as bytes, up to the first line feed (the line whole: chunks of 4096 bytes until the
// line feed or the end of the file), the ASCII space, tab and carriage return (32, 9, 13) stripped at both ends and
// nothing else; sets the caller's locals vfy_pin_empty (1 where the file cannot be opened or nothing is left after
// the strip), vfy_pin_valid (1 where what is left is the full 40-hex commit or the word unpinned) and, in that
// case alone, vfy_pin_first (the text); otherwise prints the stop by name, VERIFY-PIN-INVALID, naming the line as
// written when every byte is printable ASCII and by the hex of its bytes otherwise (a NUL among them, which no
// macro can hold), the first 80 bytes and the byte count where the line is longer
void vfy_pin_first_line(string scalar path)
{
    real scalar fh, k, a, b, i, n, hex40, printable
    real rowvector codes
    string matrix s
    string scalar line, shown, hexd
    st_local("vfy_pin_empty", "1")
    st_local("vfy_pin_valid", "0")
    st_local("vfy_pin_first", "")
    fh = _fopen(path, "r")
    if (fh < 0) return
    // the first line whole: chunks until a line feed or the end of the file (the other readers read the line whole)
    line = ""
    k = 0
    while (k == 0) {
        s = fread(fh, 4096)
        if (rows(s) == 0 | cols(s) == 0) break
        line = line + s[1, 1]
        k = strpos(line, char(10))
        if (strlen(s[1, 1]) < 4096) break
    }
    (void) _fclose(fh)
    if (k > 0) line = substr(line, 1, k - 1)
    codes = ascii(line)
    a = 1
    b = cols(codes)
    // the bound is tested apart from the subscript so that no out-of-range subscript is formed
    while (a <= b) {
        if (codes[a] != 32 & codes[a] != 9 & codes[a] != 13) break
        a++
    }
    while (b >= a) {
        if (codes[b] != 32 & codes[b] != 9 & codes[b] != 13) break
        b--
    }
    if (b < a) return
    st_local("vfy_pin_empty", "0")
    codes = codes[a..b]
    line = substr(line, a, b - a + 1)
    n = cols(codes)
    hex40 = (n == 40)
    if (hex40) hex40 = all((codes :>= 48 :& codes :<= 57) :| (codes :>= 97 :& codes :<= 102))
    if (hex40 | line == "unpinned") {
        st_local("vfy_pin_valid", "1")
        st_local("vfy_pin_first", line)
        return
    }
    printable = all(codes :>= 32 :& codes :<= 126)
    shown = ""
    hexd = "0123456789abcdef"
    for (i = 1; i <= min((n, 80)); i++) {
        if (printable) shown = shown + vfy_pin_smcl_safe(substr(line, i, 1))
        else shown = shown + (i > 1 ? " " : "") + substr(hexd, floor(codes[i] / 16) + 1, 1) + substr(hexd, mod(codes[i], 16) + 1, 1)
    }
    if (n > 80) shown = shown + sprintf(" ... (%g bytes)", n)
    if (!printable) shown = "the bytes " + shown
    // [M-5] printf() displays the SMCL directives in its text (errprintf is printf after displayas("error"), [M-5]
    // errprintf()), so the stop's text is written with its braces as the directives that display a brace ({c -(} and
    // {c )-}) and a brace in the line or in the path displays as a brace
    errprintf("VERIFY-PIN-INVALID the first line of %s is '%s', neither the full 40-hex commit nor the word unpinned (ASCII spaces, tabs and carriage returns stripped at both ends, nothing else)\n", vfy_pin_smcl_safe(path), shown)
}

// a text for an SMCL display with its braces displayed as braces: { as {c -(}, } as {c )-}, the other bytes as they are
string scalar vfy_pin_smcl_safe(string scalar s)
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
end
