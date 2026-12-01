*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_tok, [token(string) fromglobals]: a token field of a line in r(tok): `-` when empty; bare when every character may stand
*! bare -- printable ASCII other than the double quote and the backslash (so no space, no control character), or a
*! non-ASCII character outside the table in vfy_tok_escaped below (the Unicode whitespace of the Basic Multilingual
*! Plane and the format characters of the plane it lists; the table alone decides, and a format character it does
*! not list stands bare) -- else in double quotes in JSON string form: \\ \" \n \t \r \b \f by name, the other
*! control characters and DEL as \u00XX, every character of the table as \uXXXX, every other character as it is.
*! The one rule of every language's serialiser. fromglobals (the other verify programs' way of handing the token
*! over) replaces token() by the global VERIFY_ARG_TOKEN, read in Mata and cleared. Internal to the verify ado
*! programs.
program define vfy_tok, rclass
    version 14
    syntax, [token(string) fromglobals]
    if "`fromglobals'" != "" {
        mata: st_local("token", st_global("VERIFY_ARG_TOKEN")); st_global("VERIFY_ARG_TOKEN", "")
    }
    * the token is read and serialised in Mata and r(tok) set from Mata (st_local, st_global: [M-5] st_local(),
    * [M-5] st_global(); return add, [P] return): the field ends in a double quote where it is quoted, and a token
    * may hold a quote
    mata: st_rclear(); st_global("r(tok)", strlen(st_local("token")) == 0 ? "-" : vfy_tok_json(st_local("token")))
    return add
end

mata:
mata set matastrict on
// the code points of a UTF-8 string (a byte that opens no sequence stands for itself)
real rowvector vfy_tok_cps(string scalar s)
{
    real scalar i, n, cp, k
    real rowvector b, cps
    b = ascii(s)
    n = cols(b)
    cps = J(1, 0, .)
    i = 1
    while (i <= n) {
        cp = b[i]; k = 1
        if (b[i] >= 240 & b[i] < 248 & i + 3 <= n) {
            cp = mod(b[i], 8) * 262144 + mod(b[i + 1], 64) * 4096 + mod(b[i + 2], 64) * 64 + mod(b[i + 3], 64); k = 4
        }
        else if (b[i] >= 224 & b[i] < 240 & i + 2 <= n) {
            cp = mod(b[i], 16) * 4096 + mod(b[i + 1], 64) * 64 + mod(b[i + 2], 64); k = 3
        }
        else if (b[i] >= 192 & b[i] < 224 & i + 1 <= n) {
            cp = mod(b[i], 32) * 64 + mod(b[i + 1], 64); k = 2
        }
        cps = cps, cp
        i = i + k
    }
    return(cps)
}

// the UTF-8 bytes of a code point, one char() per byte
string scalar vfy_tok_glyph(real scalar cp)
{
    if (cp < 128) return(char(cp))
    if (cp < 2048) return(char(192 + floor(cp / 64)) + char(128 + mod(cp, 64)))
    if (cp < 65536) return(char(224 + floor(cp / 4096)) + char(128 + mod(floor(cp / 64), 64)) + char(128 + mod(cp, 64)))
    return(char(240 + floor(cp / 262144)) + char(128 + mod(floor(cp / 4096), 64)) + char(128 + mod(floor(cp / 64), 64)) + char(128 + mod(cp, 64)))
}

// the Unicode whitespace characters outside ASCII (the Basic Multilingual Plane's: NEL, the no-break space, the
// Ogham space mark, the en quad to the hair space, the line and paragraph separators, the narrow no-break space,
// the medium mathematical space, the ideographic space)
real scalar vfy_tok_whitespace(real scalar cp)
{
    return(cp == 133 | cp == 160 | cp == 5760 | (cp >= 8192 & cp <= 8202) | cp == 8232 | cp == 8233 | cp == 8239 | cp == 8287 | cp == 12288)
}

// every character a bare token may not carry beyond the control characters, the double quote, the backslash and
// DEL: the whitespace above and the format characters of the plane listed here (the soft hyphen, the Arabic letter
// mark, the Mongolian vowel separator, the zero-width and directional marks, the word joiner and its neighbours,
// the byte order mark, the interlinear annotation characters); the plane's other format characters (the Arabic
// number signs U+0600-U+0605, U+06DD, U+070F, U+0890, U+0891, U+08E2) and every character beyond the plane, the
// tag characters among them, are outside the table and stand bare
real scalar vfy_tok_escaped(real scalar cp)
{
    return(vfy_tok_whitespace(cp) | cp == 173 | cp == 1564 | cp == 6158 | (cp >= 8203 & cp <= 8207) | (cp >= 8234 & cp <= 8238) | (cp >= 8288 & cp <= 8292) | (cp >= 8294 & cp <= 8303) | cp == 65279 | (cp >= 65529 & cp <= 65531))
}

// the \uXXXX escape of a code point of the plane
string scalar vfy_tok_uesc(real scalar cp)
{
    string scalar h
    h = strlower(inbase(16, cp))
    return(char(92) + "u" + (4 - strlen(h)) * "0" + h)
}

// the token as a line field: bare, or a JSON string where a character may not stand bare
string scalar vfy_tok_json(string scalar s)
{
    real scalar i, c, quote
    real rowvector cps
    string scalar out
    cps = vfy_tok_cps(s)
    quote = 0
    for (i = 1; i <= cols(cps); i++) {
        c = cps[i]
        if (c <= 32 | c == 34 | c == 92 | c == 127 | vfy_tok_escaped(c)) quote = 1
    }
    if (!quote) return(s)
    out = char(34)
    for (i = 1; i <= cols(cps); i++) {
        c = cps[i]
        if (c == 92) out = out + char(92) + char(92)
        else if (c == 34) out = out + char(92) + char(34)
        else if (c == 10) out = out + char(92) + "n"
        else if (c == 9) out = out + char(92) + "t"
        else if (c == 13) out = out + char(92) + "r"
        else if (c == 8) out = out + char(92) + "b"
        else if (c == 12) out = out + char(92) + "f"
        else if (c < 32 | c == 127 | vfy_tok_escaped(c)) out = out + vfy_tok_uesc(c)
        else out = out + vfy_tok_glyph(c)
    }
    return(out + char(34))
}
end
