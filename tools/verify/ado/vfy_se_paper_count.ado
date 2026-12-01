*! SPDX-License-Identifier: MIT
*! Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
*! NOT-EXECUTED: no Stata run of this file is recorded (tools/verify/README.md, Selftests).
*! Engine version(s) it is written for: Stata 14.
*! vfy_se_paper_count, [method(string asis) fromglobals]: the article's own replication count a reproduced_se_method token's
*! :<detail> states as the word paper-n-<m>, one rule in every language: the detail's words are separated by . or
*! _ and by nothing else (a space inside a word makes it not a paper-n word: mc-se:x paper-n-7 -> none); exactly
*! one of them opens with paper-n-; it is the last word, with nothing after it to the end of the
*! detail; its remainder is ASCII digits and nothing else. r(mtext) is those digits as text (mc-se:paper-n-100 ->
*! 100; mc-sd:batch-means.paper-n-100 -> 100; paper-n-007 -> 7, the leading zeros dropped) and r(m) the double nearest them; r(mtext) is empty and r(m) is .
*! where the word is absent or not read so (mc-se:paper-n-many, paper-n-1.5, paper-n-1_000, paper-n-2.5e3, two
*! paper-n- words, digits that are not ASCII, a line break after the digits -> none). method() is taken as typed
*! (asis) and read as written after one pair of outer double quotes is dropped (vfy_asis): a blank after the digits
*! (mc-se:paper-n-100 followed by a space) makes the word not a whole-digits word, and no count is named;
*! fromglobals (internal: the other verify programs' way of handing the token over) replaces method() by the global
*! VERIFY_ARG_METHOD, read in Mata and cleared. The token and its detail are read and tested in Mata (st_local,
*! [M-5] st_local(); ustrregexm, [M-5] ustrregexm()), never written into a quoted expression of a command line: a
*! token may hold a double quote, a backtick, a dollar sign or the pair "'.
program define vfy_se_paper_count, rclass
    version 14
    syntax, [method(string asis) fromglobals]
    if "`fromglobals'" != "" {
        mata: st_local("method", st_global("VERIFY_ARG_METHOD")); st_global("VERIFY_ARG_METHOD", "")
    }
    else {
        vfy_asis, text(`macval(method)')
        mata: st_local("method", st_global("r(s)"))
    }
    return scalar m = .
    return local mtext ""
    mata: st_local("k", strofreal(strpos(st_local("method"), ":")))
    if `k' == 0 exit
    mata: st_local("detail", substr(st_local("method"), `k' + 1, .))
    * the words of the detail, split at . and _ alone (Mata, byte by byte: a space stays inside its word); the loop
    * counts the paper-n- words and keeps the last word; the verdict is read after it, in nw, hits, hit and last
    mata: vfy_paper_words(st_local("detail"))
    if `hits' != 1 | `hit' != `nw' exit
    * the digits after paper-n- of the last word, where the word is the detail's tail and the digits are ASCII and
    * nothing else; the leading zeros dropped (the test and the digits in Mata; the digits alone reach a macro)
    mata: vfy_paper_digits(st_local("detail"), st_local("last"))
    if `named' {
        return scalar m = real("`v'")
        return local mtext "`v'"
    }
end

mata:
mata set matastrict on
// the detail's words split at every . and _ (byte by byte; both are single bytes that occur inside no UTF-8
// sequence), empty words kept as Python's str.split keeps them: the locals nw (the word count), hits (the words
// opening with paper-n-), hit (the index of the last such word) and last (the last word) are set for the caller
void vfy_paper_words(string scalar detail)
{
    string scalar cur, c, lastw
    real scalar i, n, nw, hits, hit
    cur = ""
    lastw = ""
    nw = 0
    hits = 0
    hit = 0
    n = strlen(detail)
    for (i = 1; i <= n + 1; i++) {
        c = (i <= n ? substr(detail, i, 1) : "")
        if (i > n | c == "." | c == "_") {
            nw++
            if (substr(cur, 1, 8) == "paper-n-") {
                hits++
                hit = nw
            }
            lastw = cur
            cur = ""
        }
        else cur = cur + c
    }
    st_local("nw", strofreal(nw))
    st_local("hits", strofreal(hits))
    st_local("hit", strofreal(hit))
    st_local("last", lastw)
}

// the caller's local named is 1 where the last word w is the tail of the detail and its remainder after paper-n- is
// one or more ASCII digits and nothing else; then v holds those digits with the leading zeros dropped
void vfy_paper_digits(string scalar detail, string scalar w)
{
    string scalar v, tail
    v = substr(w, 9, .)
    tail = substr(detail, strlen(detail) - strlen(w) + 1, .)
    if (strlen(v) > 0 & ustrregexm(v, "^[0-9]+\z") == 1 & tail == w) {
        while (strlen(v) > 1 & substr(v, 1, 1) == "0") v = substr(v, 2, .)
        st_local("named", "1")
        st_local("v", v)
        return
    }
    st_local("named", "0")
    st_local("v", "")
}
end
