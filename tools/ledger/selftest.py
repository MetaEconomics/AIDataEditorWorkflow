#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""selftest.py -- writer + validator + chain-function selftest on synthetic cases.

The ledger vocabulary under test is the `## Ledger layout` section of the README of the
companion repository MetaEconomics/AIDataEditorDatabase
(https://github.com/MetaEconomics/AIDataEditorDatabase), carried with the additions of this workflow's own (WORKFLOW.md 7.0) in the VOCABULARY
block the three ledger modules share (ledger_writer.py,
ledger_validate.py, gen_database_md.py). This selftest asserts the block is one text in
the three files, that the status readers are one text in the validator and the chain
function, and that every field, status, label, reason, leg, class
and se-method token is read as the README states it.

Builds a toy case folder in a temporary directory, assembles its ledger with
ledger_writer.py from two fragments (exercising upsert, rename_values, drop, the
`printed` fill from the first appearance and canonical ordering), validates it with
ledger_validate.py (expect VALID, with C2/C3/C4 CONSISTENT against a booked
card/database.md), then runs negative controls each of which the validator MUST catch:
S2 (the README's field set, in its order; a field outside it named), S1 / S26
(the optional top-level `enumeration` array), S5, S23, S6, S14, S15, S13, C3, C2, C6;
S16 on every field of the vocabulary (a status outside the README, a bare NONRUNNABLE,
a label outside the four, a status_reason off a NOT-REPRODUCIBLE cell, a port value
beside a status that names none and the reverse, a reason off a DIFFERS cell, a leg or
class outside the lists, the port-mc-3se leg on an error that is not the port's own, an
engine value departing with no reason, beyond three times `engine_se` where one is recorded); S12 (a REPRODUCED cell whose named leg does not hold, a DIFFERS cell within
half a unit of its print, a `printed` that is not the first appearance's string); and
S17 -- a vocabulary cell holding a token outside the layout is REJECTED by name, and the
marker form opening a free-text cell is warned.

Then the chain function's readers (the print reader, the unit-word readings, the
middle dot, the exponent form, the log-string reader, the fixed rendering family, the
status readers and the comparison legs over a table of prints and port values), the
print anchors (anchor_selftest), the eligibility and printed-champion rules
(eligibility_selftest, printed_champion_selftest, printed_base_eligibility_selftest,
range_base_eligibility_selftest), the baseline columns (baseline_runtime_selftest),
the statement token guard (statement_token_selftest), the
7.1 Summary emitter over synthetic one-value ledgers and the ledger fixtures under
summary_fixtures/ (summary_selftest: each fixture's block byte-exact against the
summary.md beside it, the four counts summing to the total, the Summary's earliest
print discrepancy the appearance derive() selects), the fixtures themselves as ledgers
in the README's shape (fixture_validity_selftest: the fields in order, byte for byte the
writer's assembly of their rows, VALID -- or INVALID only through the S12 / S16 refusals
of their named control rows), the synthetic chain fixtures of `ledger_validate.py
--selftest`, and the count cells of tools/ledger/README.md.

Run: python3 tools/ledger/selftest.py     (exit 0 iff every check behaves)
"""

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_database_md  # noqa: E402
import ledger_validate  # noqa: E402
import ledger_writer    # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append(ok)
    print("LEDGER-SELFTEST %-38s %s%s" % (name, "PASS" if ok else "FAIL",
                                          (" -- " + detail) if detail else ""))


def skip(name, reason):
    """A check the platform cannot run (counted in the total, never a FAIL)."""
    RESULTS.append(True)
    print("LEDGER-SELFTEST %-38s SKIP -- %s" % (name, reason))


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=1)
        f.write("\n")


def validate(case):
    rep = ledger_validate.Report()
    ledger_validate.validate(case, rep)
    return rep


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def R(vid, label, reproduced, status=None, printed="", **kw):
    """A values row in the README's shape (the validator's chain-fixture builder): REPRODUCED
    on the half-unit leg by default where a port value is given, IN-PROGRESS where none; a
    DIFFERS row books vs_print_reason BUG unless told otherwise; `printed`, `printed_parsed`
    and `printed_decimals` are filled by settle() from the row's earliest appearance."""
    return ledger_validate._chain_row(vid, label, reproduced, status, printed, **kw)


def settle(ledger):
    """Fill the print-side companions of every values row from its earliest appearance
    (ledger_validate._chain_settle); returns the ledger."""
    return ledger_validate._chain_settle(ledger)


DATABASE_MD = """| field | value |
|---|---|
| earliest_nonrunnable | none |
| earliest_logdifference | none |
| earliest_rundifference | body |
| dropobs_eligible | yes |
| largest_dropobs_change | 0.096 |
| improvement_eligible | yes |
| largest_reimplementation_gain | 10.9 |
"""

FRAG_PORT = {
    "values": [
        {"value_id": "t1_beta", "label": "coefficient, Table 1 column (1)", "status": "REPRODUCED",
         "declares_runnable": "yes", "reproduced": 2.31, "reproduced_se": "n/a:deterministic",
         "reproduced_se_method": "none", "tolerance": 1e-9, "comparison_leg": "half-unit",
         "comparison_class": "plain", "printed_parsed": "2.31", "printed_decimals": 2,
         "log_checkable": "yes", "logged": "2.3100"},
        {"value_id": "tmp_t2_theta", "label": "structural parameter, Table 2", "status": "DIFFERS",
         "reproduced": 0.502, "reproduced_se": "n/a:deterministic", "reproduced_se_method": "none",
         "tolerance": 0, "vs_print_reason": "TYPO"},
    ],
    "appearances": [
        {"appearance_id": "article_body_p12_1", "value_id": "t1_beta",
         "doc": "article", "section": "body", "page": "12", "seq": 1,
         "element": "Table 1", "location": "t1_r1_c1", "detail": "column (1), row beta",
         "published": "2.31", "inferential": [{"stat": "SE", "printed": "0.14"}]},
        {"appearance_id": "article_abstract_p1_1", "value_id": "t1_beta",
         "doc": "article", "section": "abstract", "page": "1", "seq": 1,
         "element": "text", "location": "txt_p1_l1_n1", "detail": "\"a coefficient of 2.31\"",
         "published": "2.31", "inferential": []},
    ],
    "alternatives": [
        {"alternative_id": "reimpl_t1_beta", "value_id": "t1_beta",
         "exercise": "reimplementation",
         "variant": "vectorized inner loop replaces per-row recomputation",
         "value": 2.31, "seconds": 1.1, "baseline_seconds": 12.0,
         "machine": "single node, python3+numpy, single-threaded BLAS",
         "runs": 1, "statistic": "single"},
        {"alternative_id": "dropobs_t2_theta_rank1", "value_id": "tmp_t2_theta",
         "exercise": "dropobs",
         "variant": "refit: drop unit 17, influence rank 1",
         "value": 0.55, "seconds": None, "baseline_seconds": None,
         "machine": None, "runs": None, "statistic": None},
        # the champion: a refit over t1_beta, whose reproduction agrees with its print
        # (change 0.096); the refit over t2_theta above sits over a value whose
        # reproduction DIFFERS from its print and is no candidate (no reproducing base)
        {"alternative_id": "dropobs_t1_beta_rank1", "value_id": "t1_beta",
         "exercise": "dropobs",
         "variant": "refit: drop unit 206, influence rank 1",
         "value": 2.53176, "seconds": None, "baseline_seconds": None,
         "machine": None, "runs": None, "statistic": None},
    ],
}

FRAG_AUTHORED = {
    "rename_values": {"tmp_t2_theta": "t2_theta"},
    "values": [
        {"value_id": "t2_theta", "label": "structural parameter, Table 2 column (3)", "status": "DIFFERS",
         "reproduced": 0.502, "reproduced_se": "n/a:deterministic", "reproduced_se_method": "none",
         "tolerance": 0, "vs_print_reason": "TYPO"},
    ],
    "appearances": [
        {"appearance_id": "article_body_p14_1", "value_id": "t2_theta",
         "doc": "article", "section": "body", "page": "14", "seq": 1,
         "element": "Table 2", "location": "t2_r1_c3", "detail": "column (3), row theta",
         "published": "0.61", "inferential": []},
    ],
}


def anchor_selftest(root, check):
    """The print anchors (WORKFLOW.md 7.2: "All three earliest_* selections run over
    NUMERIC anchors only ... qualitative claims never enter an earliest_* or largest_*
    selection"; WORKFLOW.md 2: an anchor is "a specific number with coordinates", the
    print-side anchors including "in-text numeric claims (\"about 5 percent\")"): a
    numeric anchor is an appearance whose print STATES the value's own quantity --
    gen_database_md.states_a_number, the stated-number rule: in digits, every print the
    reader parses or refuses by class and any print that is a number once a leading hedge
    or sign and a trailing unit, percent or marker are stripped ("50 percent", "roughly 65
    percent", "slightly above 3 years", "(0.12, 0.34)", "p < 0.01"); in number words, when
    what remains after that stripping is number words and nothing else ("nine", "one half",
    "about minus nine", "sixteen observations") -- and a qualitative claim (a figure caption,
    "positive and significant", "Yes", a check mark) or a sentence, caption or title in
    which a number or a number word counts something else ("in all 5 cases", "Ninety-five
    percent confidence bands shown with dashed lines.") states none for the value.
    Parseability governs COMPARISON, never anchoring:
    the earliest run-difference member that states a number anchors earliest_rundifference
    with that appearance's own cells, its print VERBATIM in `_published_rounded` whether
    or not the reader parses it (7.2's row, restated: the print is copied as printed, and a
    published string the reader cannot parse as a number is kept out of the numeric
    comparison); the earliest appearance
    stating a number anchors a NONRUNNABLE value's earliest_nonrunnable; a value whose
    appearances state no number anchors nothing (none, the sidecar note). One fixture per
    shape, the chain function and the validator on each; the validator's twin of
    states_a_number asserted by inspect.getsource, its fourteen regexes by pattern, AND on the
    same table."""
    import inspect
    G = gen_database_md
    V = ledger_validate
    san = getattr(G, "states_a_number", None)
    vsan = getattr(V, "states_a_number", None)
    check("anchor twin: states_a_number is one function in both files (inspect.getsource)",
          san is not None and vsan is not None and inspect.getsource(san) == inspect.getsource(vsan),
          "absent in %s" % ("both" if san is None and vsan is None else "the chain function" if san is None
                            else "the validator") if san is None or vsan is None else "sources differ")
    ad_g, ad_v = getattr(G, "audit_description", None), getattr(V, "audit_description", None)
    check("anchor twin: audit_description is one function in both files (inspect.getsource)",
          ad_g is not None and ad_v is not None and inspect.getsource(ad_g) == inspect.getsource(ad_v),
          "absent in %s" % ("both" if ad_g is None and ad_v is None else "the chain function" if ad_g is None
                            else "the validator's copy alone") if ad_g is None or ad_v is None else "sources differ")
    for rx in ("ANCHOR_HEDGE_RE", "ANCHOR_STAT_RE", "ANCHOR_UNIT_RE", "ANCHOR_BRACKETS_RE", "NUMBER_WORDS_RE",
               "ANCHOR_LETTERS_RE", "ANCHOR_LABEL_RE", "ANCHOR_NOUN_RE", "ANCHOR_CLAUSE_RE", "FIGURE_READING_RE",
               "ANCHOR_DATE_RE", "ANCHOR_LIST_RE", "ANCHOR_THOUSANDS_RE", "ANCHOR_NAMED_UNIT_RE"):
        g_rx, v_rx = getattr(G, rx, None), getattr(V, rx, None)
        check("anchor twin: %s is the same pattern in both files" % rx,
              g_rx is not None and v_rx is not None and g_rx.pattern == v_rx.pattern and g_rx.flags == v_rx.flags,
              "absent" if g_rx is None or v_rx is None else "patterns differ")
    check("anchor: the chain function carries no numeric_anchor / anchor_appearances / year_range_tail (the "
          "year-range tail is the validator's S24 grammar alone; the anchor test is states_a_number)",
          all(getattr(G, n, None) is None for n in ("numeric_anchor", "anchor_appearances", "year_range_tail",
                                                      "printed_appearances")),
          ", ".join(n for n in ("numeric_anchor", "anchor_appearances", "year_range_tail", "printed_appearances")
                    if getattr(G, n, None) is not None))
    # the table, on both copies (the behaviour, not only the source): what states a number
    for raw, want in (("0.228", "digits"), ("(0.17)", "digits"), ("0.123***", "digits"), (".0010*", "digits"),
                      ("50 percent", "digits"), ("roughly 65 percent", "digits"), ("about 5 percent", "digits"),
                      ("€40.67", "digits"), ("$1,000", "digits"),
                      ("20 percent", "digits"), ("0.25 percentage points", "digits"), ("slightly above 3 years", "digits"),
                      ("1·234", "digits"), ("0.123a", "digits"), ("-90", "digits"), ("–90", "digits"),
                      ("1990–2000", "digits"),
                      # stated-number rule: digits in any glyph with no words left around them state a number
                      ("(0.12, 0.34)", "digits"), ("[N=1,234]", "digits"), ("t=2.3", "digits"), ("p < 0.01", "digits"),
                      ("<.01", "digits"), ("$ 40", "digits"), ("‐0.5", "digits"), ("1∙234", "digits"),
                      ("12/34 (35%)", "digits"), ("1,000 observations", "digits"), ("1.2E-05", "digits"),
                      # stated-number rule: a range with its joiner, a comparative or a rate word after the unit, a direction verb
                      # before the hedge and a trailing parenthetical annotation leave the digits the value's quantity
                      ("50 to 65 years", "digits"), ("8–12 percent lower", "digits"), ("declines by about 10 percent", "digits"),
                      ("increase by approximately 20 percent", "digits"), ("risen by 4%", "digits"),
                      ("0.5 percentage points per year", "digits"), ("2.04 (pixel read)", "digits"),
                      ("0.33 / 0.71 / 1.49 (row of three cells)", "digits"), ("0.123 (0.017)", "digits"),
                      ("nine", "number word"), ("sixteen observations", "number word"), ("one half", "number word"),
                      ("about minus nine", "number word"), ("two thirds", "number word"), ("a quarter", "number word"),
                      # stated-number rule: number words and nothing else once the hedge and the unit are stripped
                      ("three-fourths", "number word"), ("about seven times", "number word"), ("up to a third", "number word"),
                      ("Sixty percent", "number word"), ("five hundred basis points", "number word"),
                      ("three units", "number word"), ("half", "number word"), ("twenty times larger", "number word"),
                      ("about one-half a percentage point per year", "number word"), ("five-fold (claim in words)", "number word"),
                      ("positive and significant", ""), ("Yes", ""), ("✓", ""), ("n.s.", ""), ("<*", ""),
                      # stated-number rule: a sentence, caption or title in which a number or a number word counts
                      # something else states no number for the value
                      ("the rate function under two parameterizations of the toy model", ""),
                      ("Ninety percent bands drawn as dotted lines.", ""),
                      ("Shares of toy plants younger than five years (figure)", ""),
                      ("we find support for all three aspects of the toy model", ""),
                      ("toy readings taken more than four times a week", ""),
                      ("eleven toy periods give a better fit than the others", ""),
                      ("the second-highest toy share is for exports", ""),
                      ("rejection of the toy null in all 4 runs", ""),
                      ("fell by about 15% within 30 years", ""), ("Figure 4: Histogram of Toy Scores", ""),
                      ("March 2004", ""), ("Table 2, column 3", ""), ("turning-point kink of the toy q0=0.4 curve", ""),
                      ("curve value 12 (vector read)", ""), ("cut by more than a factor of 3", ""),
                      ("0.5 percentage points per year in the toy sample", ""),
                      ("between 50 and 65 of the toy respondents", ""), ("8–12 percent lower in the toy sample", ""),
                      ("Panel A of the toy figure", ""), ("declines", ""), ("", ""), (None, ""),
                      # label rule: a label ending in = or : or a bare noun phrase of at
                      # most three words before the first number, a trailing-dot mantissa, a second number
                      # after the quantity and a rate word do not undo the digits; a prose sentence around
                      # an incidental count, a date, an exhibit designator and a long label still state none
                      ("1.E-04", "digits"), ("\u22127.E-05", "digits"), ("slope = 0.000", "digits"),
                      ("posterior mean 0.0061", "digits"), ("posterior mean: about 0.0061", "digits"),
                      ("7.7%, significant at 5%", "digits"), ("2.6 per century", "digits"), ("NZ$6,215", "digits"),
                      ("$2,975 per toy buyer", "digits"), ("mean = 1.E-04", "digits"),
                      ("We generate 12 separate toy draws", ""), ("Toy compound Q: \u221231.7 (2.9) listed beneath column (iv)", ""),
                      ("just 6 toy estimates of 23 clear the 10 percent level", ""),
                      ("Model 3", ""), ("in the year 2038", ""), ("curve level 3.170037 (pixel read)", ""),
                      # the label rule's edges: (a) an exhibit, panel, column or year designator with a letter or digit
                      # ordinal is no label; (b) a date with an appositive is a date; (c) a sentence around an
                      # incidental count states nothing whatever clause follows; (d) a list of several numbers
                      # states several and anchors nothing -- with synthetic controls on each edge
                      ("Panel B: 0.42", ""), ("Table A: 0.5", ""), ("Column IV: 0.5", ""), ("Year: 2011", ""),
                      ("Table 3: 0.5", ""), ("Model A: 0.5", ""), ("Row C 0.37", ""), ("Panel D 0.41 (toy)", ""),
                      ("toy baseline share: 0.41873", "digits"), ("toy slope = 0.41873, significant at 5%", "digits"),
                      ("the toy mean = 0.41873", ""), ("When phi = 0.7, the toy responses agree", ""),
                      ("1996, the year of the reform", ""), ("after 1879", ""), ("5 Nov, 2001", ""),
                      ("since 1998", ""), ("Nov 5, 2038", ""), ("March 1877", ""), ("1998, when the toy reform began", ""),
                      # a four-digit year followed by a comma and ANY clause is a date, and these
                      # strings read as stated
                      ("1996, our sample year", ""), ("1996, their sample year", ""), ("1996, its first year", ""),
                      ("2011, we drop the rest", ""), ("Month: 2011", ""), ("Model B: 0.5", ""), ("Table 3: coefficient 0.5", ""),
                      ("Column VIII: 0.5", ""), ("Panel A2: 0.5", ""), ("Q3: 0.5", ""), ("N = 200", "digits"), ("1.", "digits"),
                      ("1.e-4", "digits"), ("share = 45%", "digits"),
                      # a unit token whose letters carry digits ("tCO2", "tCO2e") is a unit; a one-letter
                      # period designator with digits ("Q4", "M12") is no unit and the date stays a date
                      ("around $5.6/tCO2", "digits"), ("12 tCO2e", "digits"), ("2012:Q4", ""), ("2007:M12", ""),
                      ("we drop 3 outliers, then refit", ""), ("averaged across 10,000 industries", ""),
                      ("Dropped 3 toy outliers, then refit", ""), ("contained 2.5 toy defects", ""),
                      ("reaching 23 billion", "digits"), ("climbed 37 percent", "digits"), ("MZN 4,870", "digits"),
                      ("91, 116, 146, 214, 224, and 239", ""), ("4.31, 6.93, and 5.82", ""), ("0.31374; 0.44713; 0.52137", ""),
                      ("(71, 22, 7)", ""), ("18%, 21%, 24%", ""),
                      # a pair, an interval and a thousands shape -- with or without a space after the separator --
                      # stay one number (the stated-number rule), never a list
                      ("50713 and 14,930", "digits"), ("[-11,712,-217341]", "digits"), ("\u00a323,517,904", "digits"),
                      ("9, 317, 488", "digits"), ("$ 1,347,000", "digits"), ("1, 234, 567, 890", "digits"),
                      # a comma list of one-to-three-digit members without "and" is a list once it runs past the
                      # four groups a thousands shape can carry (the residue)
                      ("91, 116, 146, 214, 224, 239", ""),
                      ("(0.243137, 0.133713) -- the toy pair (its display cut at six places from 0.24313708)", ""),
                      ("p < 0.000373, toy rank test, n = 71", "digits"), ("\u22122.5, toy q-value = 0.12831", "digits"),
                      # the label rule promotes these audit descriptions to stated numbers: FIGURE_READING_RE
                      # keeps them at the plain stated-number reading, and S25 names them
                      ("plotted point 0.07132 (read at figure precision)", ""), ("curve peak 0.57 (deterministic regeneration)", ""),
                      ("density bar 0.17131 (render read)", ""), ("curve point 1.03713 (audit reading at figure precision)", "")):
        for label, fn in (("chain function", san), ("validator", vsan)):
            got = fn(raw) if fn is not None else None
            check("states_a_number(%r) -> %r [%s]" % (raw, want, label), got == want,
                  "absent" if fn is None else repr(got))

    def val(vid, reproduced, status=None, logc="no", logged="", **kw):
        return R(vid, "Table 1 " + vid, reproduced, status, log_checkable=logc, logged=logged, **kw)

    def ap(vid, sec, page, seq, location, published, detail="col 1", doc="article", element="Table 1", inferential=None):
        return dict(appearance_id="%s_%s_p%s_%d" % (doc, sec, page, seq), value_id=vid, doc=doc, section=sec,
                    page=page, seq=seq, element=element, location=location, detail=detail, published=published,
                    inferential=inferential or [])

    def case(name, values, apps, alts=()):
        cd = os.path.join(root, name)
        os.makedirs(os.path.join(cd, "ledger"))
        os.makedirs(os.path.join(cd, "card"))
        led = settle(dict(values=values, appearances=apps, alternatives=list(alts)))
        with open(os.path.join(cd, "ledger", "ledger.json"), "w", encoding="utf-8") as f:
            json.dump(led, f, indent=1)
        open(os.path.join(cd, "card", "findings.md"), "w").close()
        fields, rep = G.derive(cd)
        with open(os.path.join(cd, "card", "database.md"), "w", encoding="utf-8") as f:
            f.write(G.render(fields))
        return cd, fields, rep, led

    def lines(rep, prefix):
        return [x for x in rep.errors + rep.warnings if x.startswith(prefix)]

    NR = "NONRUNNABLE:PACKAGE-DATA-ABSENT"
    V2 = val("v2", 1.2345)
    A2 = ap("v2", "body", "12", 1, "t1_r2_c1", "1.23")
    RD = ("earliest_rundifference_published_rounded", "earliest_rundifference_published_inferential",
          "earliest_rundifference_alternative_full")
    CAP = "Panel A of the toy figure"        # a qualitative print: it states no number
    # 0. the card's non-runnability class (WORKFLOW.md 7.2): a package-fact label on a value the
    #    package declares runnable books its section and makes reproduction_status package-gated (a
    #    package-undocumented exclusion); a project-limit label (a limit of this project, never the
    #    anchor) derives none, is VALID with none booked, is counted untested and makes
    #    reproduction_status incomplete, as does a NOT-REPRODUCIBLE row under NEEDS-ORIGINAL-SOFTWARE (a
    #    limit of this project); a documented restriction derives none and keeps it complete
    for tag, status, kw, want_nr, want_rs, note_words in (
            ("compute_too_high", "NONRUNNABLE:COMPUTE-TOO-HIGH", {}, "none", "incomplete", "limit of this project"),
            ("software_unavailable", "NONRUNNABLE:SOFTWARE-UNAVAILABLE:toyengine", {}, "none", "incomplete", "limit of this project"),
            ("code_absent", "NONRUNNABLE:PACKAGE-CODE-ABSENT", {}, "body", "package-gated", None),
            ("data_absent_declared", "NONRUNNABLE:PACKAGE-DATA-ABSENT", dict(declares_runnable="no"), "none", "complete", "documented restriction"),
            ("needs_original_software", "NOT-REPRODUCIBLE", dict(status_reason="NEEDS-ORIGINAL-SOFTWARE"), "none", "incomplete",
             "null-reproduced value(s) whose status is not NONRUNNABLE:<label>"),
            ("needs_original_software_declared", "NOT-REPRODUCIBLE",
             dict(status_reason="NEEDS-ORIGINAL-SOFTWARE", declares_runnable="no"), "none", "complete", None)):
        cd, f, r, led = case("class_" + tag, [val("v1", None, status, **kw), V2],
                             [ap("v1", "body", "11", 1, "t1_r1_c1", "0.9"), A2])
        rep = validate(cd)
        d = G.derive_summary(led)
        check("class: one %s row (declares_runnable=%s) derives earliest_nonrunnable %r, reproduction_status %r%s; the card "
              "it renders is VALID (C1 / S20 / S21 silent)" % (status, kw.get("declares_runnable", "yes"), want_nr, want_rs,
                                                               "; the sidecar names the %s" % note_words if note_words else ""),
              f["earliest_nonrunnable"] == want_nr and f["reproduction_status"] == want_rs
              and (note_words is None or any(note_words in n for n in r["notes"]))
              and not rep.errors and not lines(rep, "C1") and not lines(rep, "S20") and not lines(rep, "S21"),
              "%r %r notes=%r; %s" % (f["earliest_nonrunnable"], f["reproduction_status"], r["notes"][:3], "; ".join(rep.errors[:3])))
        check("class: the Summary reads the %s row as %s" % (status, "untested, not blocked" if want_rs == "incomplete"
                                                              else "blocked" + (", tallied non-runnable" if want_nr == "body" else ", not tallied")),
              (d["untested"], d["blocked"], d["nonrunnable"]) == ((1, 0, 0) if want_rs == "incomplete" else (0, 1, 1 if want_nr == "body" else 0)),
              repr((d["untested"], d["blocked"], d["nonrunnable"])))
    # 0b. reproduction_status takes the README's domain and derivation from the appearance-named values rows:
    #     an IN-PROGRESS row makes it incomplete; a DIFFERS row is a recomputed value (a port value of
    #     record: a finding, not a gap) and keeps it complete; a NOT-A-CALCULATION row counts for
    #     nothing; a NO-PRODUCING-CODE row the package declares runnable is a package-undocumented
    #     exclusion (package-gated), the same row under declares_runnable no a documented one
    #     (complete); an OUT-OF-SCOPE row is open (incomplete: the chain function names no exclusion
    #     class for it), the same row under declares_runnable no a documented exclusion (complete); a
    #     NEEDS-ORIGINAL-SOFTWARE row reads the same (a limit of this project);
    #     the card the chain renders VALIDATES on S21 in each case, and a card booking a value of the location domain fails S21
    for tag, rows, want_rs in (
            ("in_progress", [val("v1", None, "IN-PROGRESS"), V2], "incomplete"),
            ("differs", [val("v1", 0.95, "DIFFERS", vs_print_reason="BUG"), V2], "complete"),
            ("not_a_calculation", [val("v1", None, "NOT-REPRODUCIBLE", status_reason="NOT-A-CALCULATION"), V2], "complete"),
            ("out_of_scope", [val("v1", None, "NOT-REPRODUCIBLE", status_reason="OUT-OF-SCOPE"), V2], "incomplete"),
            ("no_producing_code", [val("v1", None, "NOT-REPRODUCIBLE", status_reason="NO-PRODUCING-CODE"), V2], "package-gated"),
            ("no_producing_code_declared", [val("v1", None, "NOT-REPRODUCIBLE", status_reason="NO-PRODUCING-CODE",
                                               declares_runnable="no"), V2], "complete"),
            ("out_of_scope_declared", [val("v1", None, "NOT-REPRODUCIBLE", status_reason="OUT-OF-SCOPE",
                                          declares_runnable="no"), V2], "complete"),
            ("needs_original_software", [val("v1", None, "NOT-REPRODUCIBLE", status_reason="NEEDS-ORIGINAL-SOFTWARE"), V2],
             "incomplete"),
            ("needs_original_software_declared", [val("v1", None, "NOT-REPRODUCIBLE", status_reason="NEEDS-ORIGINAL-SOFTWARE",
                                                     declares_runnable="no"), V2], "complete")):
        cd, f, r, led = case("repstatus_" + tag, rows, [ap("v1", "body", "11", 1, "t1_r1_c1", "0.9"), A2])
        rep = validate(cd)
        check("reproduction_status: %s -> %r, the card it renders VALID on S21" % (tag, want_rs),
              f["reproduction_status"] == want_rs and r["basis"]["reproduction_status"].startswith("ledger: ")
              and not lines(rep, "S21 reproduction_status") and not lines(rep, "S20 reproduction_status"),
              "%r %r; %s" % (f["reproduction_status"], r["basis"]["reproduction_status"],
                             "; ".join(lines(rep, "S21") + lines(rep, "S20"))[:300]))
        if tag == "in_progress":
            with open(os.path.join(cd, "card", "database.md"), "w", encoding="utf-8") as fh:
                fh.write(G.render(dict(f, reproduction_status="body")))
            rep2 = validate(cd)
            check("reproduction_status: a card booking the location domain ('body') fails S21 against the README's domain",
                  any(x.startswith("S21 reproduction_status booked 'body' but the chain derives 'incomplete'") for x in rep2.errors),
                  "; ".join(lines(rep2, "S21"))[:300])
    # 0c. extension_found / extension_type are read from the ledger's extension rows alone: yes iff an
    #     extension row exists, the type from the earliest-appearing extension's variant; a ledger without
    #     one derives no whatever findings.md says, and a card booking yes over it fails S21
    EXT = dict(alternative_id="extension_v2_ci", value_id="v2", exercise="extension",
               variant="extension_type:uncertainty; a CI on the Table 1 value",
               value=1.2345, seconds=None, baseline_seconds=None, machine=None, runs=None, statistic=None)
    cd, f, r, led = case("extension_row_yes", [val("v1", 0.9), V2], [ap("v1", "body", "11", 1, "t1_r1_c1", "0.9"), A2], [EXT])
    rep = validate(cd)
    check("extension_found: an extension row derives yes with its nature, the card VALID on S21 / C8",
          f["extension_found"] == "yes" and f["extension_type"] == "uncertainty"
          and r["basis"]["extension_found"] == "ledger: 1 extension row(s)"
          and not lines(rep, "S21 extension") and not lines(rep, "S20 extension") and not lines(rep, "C8"),
          "%r %r %r; %s" % (f["extension_found"], f["extension_type"], r["basis"].get("extension_found"),
                            "; ".join(lines(rep, "S21") + lines(rep, "C8"))[:300]))
    cd, f, r, led = case("extension_row_none", [val("v1", 0.9), V2], [ap("v1", "body", "11", 1, "t1_r1_c1", "0.9"), A2])
    check("extension_found: no extension row derives no (extension_type blank)",
          f["extension_found"] == "no" and f["extension_type"] == "" and r["basis"]["extension_found"] == "ledger: no extension row",
          "%r %r %r" % (f["extension_found"], f["extension_type"], r["basis"].get("extension_found")))
    with open(os.path.join(cd, "card", "database.md"), "w", encoding="utf-8") as fh:
        fh.write(G.render(dict(f, extension_found="yes", extension_type="uncertainty")))
    rep = validate(cd)
    check("extension_found: a card booking yes over a ledger with no extension row fails S21",
          any(x.startswith("S21 extension_found booked 'yes' but the chain derives 'no'") for x in rep.errors),
          "; ".join(lines(rep, "S21"))[:300])
    # 1. a NONRUNNABLE value whose only appearance is a caption: it states no number, so it
    #    anchors nothing -- earliest_nonrunnable none with the sidecar note; C1 / S21 silent
    cd, f, r, led = case("caption_only", [val("v1", None, NR), V2],
                         [ap("v1", "introduction", "2", 1, "f1_1", CAP, "Figure 1", element="Figure 1"), A2])
    rep = validate(cd)
    check("anchor: a NONRUNNABLE value whose only appearance is a caption anchors nothing (none, noted: 7.2 "
          "numeric anchors only); C1 / S21 silent",
          f["earliest_nonrunnable"] == "none"
          and any("states no number" in n and "v1" in n for n in r["notes"])
          and not rep.errors and not lines(rep, "C1") and not lines(rep, "S21"),
          "%r notes=%r; %s" % (f["earliest_nonrunnable"], r["notes"][:2], "; ".join(rep.errors[:2])))
    # 2. the same value with a caption in the introduction and a number in the body: the
    #    earliest appearance stating a number anchors (body), never the earlier caption
    cd, f, r, led = case("caption_then_number", [val("v1", None, NR), V2],
                         [ap("v1", "introduction", "2", 1, "f1_1", CAP, "Figure 1", element="Figure 1"), A2,
                          ap("v1", "body", "14", 1, "t3_r1_c1", "0.9", "col 1", element="Table 3")])
    rep = validate(cd)
    check("anchor: a caption in the introduction beside a number in the body: earliest_nonrunnable body (the "
          "earliest appearance stating a number), C1 consistent",
          f["earliest_nonrunnable"] == "body" and "article_body_p14_1" in r["basis"]["earliest_nonrunnable"]
          and not rep.errors and not lines(rep, "C1") and not lines(rep, "S21"),
          "%r %r; %s" % (f["earliest_nonrunnable"], r["basis"]["earliest_nonrunnable"], "; ".join(rep.errors[:2])))
    # 3. a DIFFERS value printed as a qualitative claim alone, DIFFERS: a member of the 7.1 tally (failed 1, its
    #    location the claim) that anchors no cell (none, the companions blank, noted)
    QUAL = "DIFFERS"
    cd, f, r, led = case("qualitative_alone", [val("v1", -0.42, QUAL), V2],
                         [A2, ap("v1", "body", "13", 1, "txt_p13_l1_n1", "positive and significant", "the text", element="text")])
    d = G.derive_summary(led)
    rep = validate(cd)
    check("anchor: a DIFFERS value printed as a qualitative claim is a tally member (failed 1, its location the claim) that "
          "anchors no cell (none, the companions blank, the member noted); C2 / S21 / S12 silent",
          f["earliest_rundifference"] == "none" and all(f[k] == "" for k in RD)
          and (d["failed"], d["print_discrepancies"]) == (1, 1)
          and d["earliest"]["print"]["published"] == "positive and significant"
          and any("states no number" in n and "v1" in n for n in r["notes"])
          and not rep.errors and not lines(rep, "C2") and not lines(rep, "S21") and not lines(rep, "S12"),
          "%r %r f=%d notes=%r; %s" % (f["earliest_rundifference"], [f[k] for k in RD], d["failed"],
                                      r["notes"][:2], "; ".join(rep.errors[:2])))
    # 4. the qualitative member beside a later member stating a number: the number anchors
    #    (appendix) with its own cells
    cd, f, r, led = case("qualitative_then_number", [val("v1", -0.42, QUAL), V2,
                                                     val("v3", 0.276, "DIFFERS")],
                         [A2, ap("v1", "body", "13", 1, "txt_p13_l1_n1", "positive and significant", "the text", element="text"),
                          ap("v3", "appendix", "A2", 1, "ta1_r1_c1", "0.228", "col 1", doc="appendix", element="Table A1")])
    rep = validate(cd)
    check("anchor: a qualitative member beside a later member stating a number: the number anchors (appendix, "
          "its own cells), C2 / S21 consistent",
          f["earliest_rundifference"] == "appendix" and f["earliest_rundifference_published_rounded"] == "0.228"
          and f["earliest_rundifference_alternative_full"] == "0.276"
          and not rep.errors and not lines(rep, "C2") and not lines(rep, "S21"),
          "%r %r %r; %s" % (f["earliest_rundifference"], f["earliest_rundifference_published_rounded"],
                            f["earliest_rundifference_alternative_full"], "; ".join(rep.errors[:2])))
    # 5. `50 percent` under a DIFFERS status states a number: it anchors, its print verbatim in
    #    _published_rounded (the reader compares nothing on it: 7.2's exemption is from
    #    comparison, not from the cell), the inferential row and the reproduced value beside
    cd, f, r, led = case("percent_words", [val("v1", 0.42, "DIFFERS"),
                                           V2],
                         [ap("v1", "introduction", "2", 1, "txt_p2_l1_n1", "50 percent", "the text", element="text",
                             inferential=[{"stat": "SE", "printed": "(4 percentage points)"}]), A2])
    rep = validate(cd)
    check("anchor: `50 percent` under a DIFFERS status states a number and anchors (introduction), the print verbatim, "
          "the inferential and reproduced companions its own; C2 / S21 consistent",
          f["earliest_rundifference"] == "introduction" and f["earliest_rundifference_published_rounded"] == "50 percent"
          and f["earliest_rundifference_published_inferential"] == "SE=(4 percentage points)"
          and f["earliest_rundifference_alternative_full"] == "0.42"
          and not rep.errors and not lines(rep, "C2") and not lines(rep, "S21"),
          "%r %r %r; %s" % (f["earliest_rundifference"], f["earliest_rundifference_published_rounded"],
                            f["earliest_rundifference_alternative_full"], "; ".join(rep.errors[:2])))
    # 6. a hedged claim and a currency-led print state a number (7.2's "about 5 percent"):
    #    each anchors verbatim, whatever the reader makes of it
    for tag, pub, rep_ in (("hedged", "roughly 65 percent", 0.40), ("currency", "€40.67", 38.2)):
        cd, f, r, led = case("states_" + tag, [val("v1", rep_, "DIFFERS"),
                                                V2],
                             [ap("v1", "introduction", "2", 1, "txt_p2_l1_n1", pub, "the text", element="text"), A2])
        rep = validate(cd)
        check("anchor: %r under a DIFFERS status states a number and anchors verbatim (introduction); C2 / S21 consistent" % pub,
              f["earliest_rundifference"] == "introduction" and f["earliest_rundifference_published_rounded"] == pub
              and f["earliest_rundifference_alternative_full"] == G.fmt_num(rep_)
              and not rep.errors and not lines(rep, "C2") and not lines(rep, "S21"),
              "%r %r; %s" % (f["earliest_rundifference"], f["earliest_rundifference_published_rounded"],
                             "; ".join(rep.errors[:2])))
    # 7. a number WORD states a number: `nine` under
    #    DIFFERS anchors verbatim, and the sidecar counts the anchors stated in words
    cd, f, r, led = case("number_word", [val("v1", 7.0, "DIFFERS"), V2],
                         [ap("v1", "introduction", "2", 1, "txt_p2_l1_n1", "nine", "the text", element="text"), A2])
    rep = validate(cd)
    check("anchor: a number word (`nine`) under a DIFFERS status states a number and anchors verbatim; the sidecar counts "
          "the anchor stated in words; C2 / S21 consistent",
          f["earliest_rundifference"] == "introduction" and f["earliest_rundifference_published_rounded"] == "nine"
          and any("number word" in n and "earliest_rundifference" in n for n in r["notes"])
          and not rep.errors and not lines(rep, "C2") and not lines(rep, "S21"),
          "%r %r notes=%r; %s" % (f["earliest_rundifference"], f["earliest_rundifference_published_rounded"],
                                  r["notes"][:2], "; ".join(rep.errors[:2])))
    # 8. a year-range tail is a LEDGER defect, not a shape the chain function discounts: the
    #    hyphen form reads as minus ninety and is a member (the chain function keeps
    #    its reading); the validator names the tail (S24, a warning), a defect to delete from the ledger
    cd, f, r, led = case("year_tail_s24", [val("v1", -0.146, "DIFFERS"), V2],
                         [ap("v1", "abstract", "1", 1, "txt_p1_l1_n1", "-90", "the toy coefficient for 1980-90", element="text"), A2])
    rep = validate(cd)
    check("anchor: a year-range tail keeps the chain function's reading (a member, abstract, -90 verbatim) and the "
          "validator names it (S24, a warning, no error); C2 / S21 silent",
          f["earliest_rundifference"] == "abstract" and f["earliest_rundifference_published_rounded"] == "-90"
          and not rep.errors and any(w.startswith("S24 1 appearance is the tail of a year range") for w in rep.warnings)
          and not lines(rep, "C2") and not lines(rep, "S21"),
          "%r %r; %s" % (f["earliest_rundifference"], f["earliest_rundifference_published_rounded"],
                         "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S24")[:1]) or "no S24 line"))
    yrt = getattr(V, "year_range_tail", None)
    for published, detail, element, want in (
            ("–90", "the toy coefficient for 1980–90", "text", True),
            ("-90", "the toy coefficient for 1980-90", "text", True),
            ("−90", "1980−90", "text", True),
            ("- 2000", "toy inflow, 1990 - 2000", "Figure 2", True),
            ("-2006", "toy rates, 1997-2006", "text", True),
            ("–33", "the toy outcome, 1929–33", "Table 8", True),
            ("–12", "col 2", "Table 4 (1982–2012 2000–12)", True),
            ("-90", "the coefficient is -90 in the base year", "text", False),
            ("1990–2000", "the 1990–2000 window", "text", False),
            ("–90", "the 1980–1990 window", "text", False),
            ("–90", "col 3", "Table 4", False),
            ("90", "the 1980–90 window", "text", False),
            ("-0.146", "the toy coefficient for 1980–90 is -0.146", "text", False)):
        loc = ("txt_p1_l1_n1" if element == "text" else "f2_1" if element.startswith("Figure 2")
               else "t8_r1_c1" if element.startswith("Table 8") else "t4_r1_c" + detail[-1])
        app = dict(appearance_id="article_body_p1_1", value_id="v1", doc="article", section="body", page="1",
                   seq=1, element=element, location=loc, detail=detail, published=published, inferential=[])
        got = yrt(app) if yrt is not None else None
        check("S24 year_range_tail %r beside %r -> %r" % (published, (element + " / " + detail)[:40], want),
              got is want, "absent" if yrt is None else repr(got))
    # 9. the largest_* companions read the champion value's earliest appearance stating a
    #    number (verbatim), never an earlier caption; a hedged number is such an appearance
    alts = [dict(alternative_id="dropobs_v1_rank1", value_id="v1", exercise="dropobs",
                 variant="refit: drop obs 206 (influence rank 1)", value=1.26,
                 seconds=None, baseline_seconds=None, machine=None, runs=None, statistic=None)]
    cd, f, r, led = case("companion_past_caption", [val("v1", 1.2345)],
                         [ap("v1", "introduction", "2", 1, "f1_1", CAP, "Figure 1", element="Figure 1"),
                          ap("v1", "body", "12", 1, "t1_r2_c1", "1.23", "col 1")], alts)
    check("anchor: largest_dropobs_published_rounded is the champion value's earliest appearance stating a number "
          "(1.23), never the earlier caption",
          f["largest_dropobs_published_rounded"] == "1.23" and "article_body_p12_1" in r["basis"]["largest_dropobs_published_rounded"],
          "%r %r" % (f["largest_dropobs_published_rounded"], r["basis"]["largest_dropobs_published_rounded"]))
    cd, f, r, led = case("companion_hedged", [val("v1", 1.2345, comparison_leg="recorded-status", comparison_class="recorded-status")],
                         [ap("v1", "introduction", "2", 1, "txt_p2_l1_n1", "about 1.25", "the text", element="text"),
                          ap("v1", "body", "12", 1, "t1_r2_c1", "1.23", "col 1")], alts)
    check("anchor: a hedged number in the introduction states a number: largest_dropobs_published_rounded carries it "
          "verbatim (`about 1.25`)",
          f["largest_dropobs_published_rounded"] == "about 1.25",
          "%r" % f["largest_dropobs_published_rounded"])
    # 10. the stated-number rule: a caption in which a number word counts something else states
    #     no number for the value (none, noted); a sentence around an incidental count under
    #     a DIFFERS status is a tally member that anchors nothing (none, the companions blank, noted); a
    #     pair print states its digits (no words around them) and anchors verbatim
    CAPW = "Ninety-five percent confidence bands shown with dashed lines."
    cd, f, r, led = case("caption_number_word", [val("v1", None, NR), V2],
                         [ap("v1", "introduction", "2", 1, "f1_1", CAPW, "Figure 1", element="Figure 1"), A2])
    rep = validate(cd)
    check("anchor (stated-number rule): a caption in which a number word counts something else states no number: a NONRUNNABLE "
          "value with that caption alone anchors nothing (none, noted); C1 / S21 silent",
          f["earliest_nonrunnable"] == "none"
          and any("states no number" in n and "v1" in n for n in r["notes"])
          and not rep.errors and not lines(rep, "C1") and not lines(rep, "S21"),
          "%r notes=%r; %s" % (f["earliest_nonrunnable"], r["notes"][:2], "; ".join(rep.errors[:2])))
    SENT = "rejection of the toy null hypothesis in all 5 cases"
    cd, f, r, led = case("incidental_count", [val("v1", 0.42, "DIFFERS"), V2],
                         [A2, ap("v1", "body", "13", 1, "txt_p13_l1_n1", SENT, "the text", element="text")])
    d = G.derive_summary(led)
    rep = validate(cd)
    check("anchor (stated-number rule): a sentence around an incidental count under DIFFERS is a tally member (failed 1) that "
          "anchors nothing (none, the companions blank, noted); C2 / S21 / S12 silent",
          f["earliest_rundifference"] == "none" and all(f[k] == "" for k in RD)
          and (d["failed"], d["print_discrepancies"]) == (1, 1)
          and any("states no number" in n and "v1" in n for n in r["notes"])
          and not rep.errors and not lines(rep, "C2") and not lines(rep, "S21") and not lines(rep, "S12"),
          "%r %r f=%d notes=%r; %s" % (f["earliest_rundifference"], [f[k] for k in RD], d["failed"],
                                      r["notes"][:2], "; ".join(rep.errors[:2])))
    cd, f, r, led = case("pair_print", [val("v1", 0.42, "DIFFERS"), V2],
                         [ap("v1", "introduction", "2", 1, "txt_p2_l1_n1", "(0.12, 0.34)", "the text", element="text"), A2])
    rep = validate(cd)
    check("anchor (stated-number rule): a pair print `(0.12, 0.34)` states its digits (no words around them) and anchors verbatim "
          "(introduction); C2 / S21 consistent",
          f["earliest_rundifference"] == "introduction" and f["earliest_rundifference_published_rounded"] == "(0.12, 0.34)"
          and f["earliest_rundifference_alternative_full"] == "0.42"
          and not rep.errors and not lines(rep, "C2") and not lines(rep, "S21"),
          "%r %r; %s" % (f["earliest_rundifference"], f["earliest_rundifference_published_rounded"],
                         "; ".join(rep.errors[:2])))


def baseline_runtime_selftest(root, check):
    """The baseline columns (gen_database_md.derive; the WORKFLOW.md 7.2 row
    `largest_{reimplementation, reformulation}_baseline`, the runtime of the
    baseline against which the gain is measured, which books no runtime sentinel but
    "`—` where no timed attempt exists" -- the two gain rows keep their
    One-if-no-qualifying-speedup sentence): the cell is the
    measured baseline runtime of the selected
    attempt, the baseline_seconds of the timed row over a reproducing base with
    the best baseline_seconds/seconds ratio, whether or not that ratio is a
    qualifying speedup (at or below 1 the gain cell takes the sentinel 1 and the
    baseline books the runtime), and blank where the exercise has no timed row
    over a reproducing base (nothing was measured; the gain books 1, the
    sidecar names the blank). One fixture per shape and per exercise -- a ratio
    below 1, a ratio of exactly 1, no timed row, a ratio over 1 as the control
    -- the validator on the chain function's own card, and 1 re-booked as the
    baseline beside a timed row (C4 and S21 refuse it) and beside none (C4 and
    S20 refuse it)."""
    G = gen_database_md

    def alt(aid, ex, seconds=None, baseline_seconds=None):
        row = dict(alternative_id=aid, value_id="v1", exercise=ex,
                   variant="vectorised loop", value=0.5,
                   seconds=None, baseline_seconds=None, machine=None, runs=None, statistic=None)
        if seconds is not None:
            row.update(seconds=seconds, baseline_seconds=baseline_seconds, machine="one node",
                       runs=3, statistic="median")
        return row

    def case(name, alts):
        cd = os.path.join(root, name)
        os.makedirs(os.path.join(cd, "ledger"))
        os.makedirs(os.path.join(cd, "card"))
        values = [R("v1", "Table 1 col 1", 0.5, log_checkable="no", logged="")]
        apps = [dict(appearance_id="article_body_p3_1", value_id="v1", doc="article", section="body",
                     page="3", seq=1, element="Table 1", location="t1_r1_c1", detail="col 1", published="0.50",
                     inferential=[{"stat": "SE", "printed": "(0.10)"}])]
        led = settle(dict(values=values, appearances=apps, alternatives=alts))
        with open(os.path.join(cd, "ledger", "ledger.json"), "w", encoding="utf-8") as f:
            json.dump(led, f, indent=1)
        with open(os.path.join(cd, "card", "findings.md"), "w", encoding="utf-8") as f:
            f.write("")
        fields, rep = G.derive(cd)
        with open(os.path.join(cd, "card", "database.md"), "w", encoding="utf-8") as f:
            f.write(G.render(fields))
        return cd, fields, rep

    def card(cd):
        with open(os.path.join(cd, "card", "database.md"), encoding="utf-8") as fh:
            return fh.read()

    def rebook(cd, field, old, new):
        text = card(cd)
        with open(os.path.join(cd, "card", "database.md"), "w", encoding="utf-8") as fh:
            fh.write(text.replace("| %s | %s |" % (field, old), "| %s | %s |" % (field, new)))

    def lines(rep, prefix):
        return [x for x in rep.errors + rep.warnings if x.startswith(prefix)]

    for ex, other in (("reimplementation", "reformulation"), ("reformulation", "reimplementation")):
        gain, base = "largest_%s_gain" % ex, "largest_%s_baseline" % ex
        o_gain, o_base = "largest_%s_gain" % other, "largest_%s_baseline" % other
        slow = "%s_v1_slow" % ex
        # (i) a ratio below 1: 12.5 s against baseline_seconds 10 (0.8) -- no qualifying speedup, so the
        #     gain books the WORKFLOW.md 7.2 sentinel 1 while the baseline books the measured runtime 10; the other
        #     exercise (no timed row) reads 1 / blank
        cd, f, r = case("%s_ratio_below_one" % ex, [alt(slow, ex, 12.5, 10)])
        check("baseline (%s): a timed row at ratio 0.8 (12.5 s against baseline_seconds 10) books the gain 1 and the "
              "baseline 10 -- the measured runtime -- the basis naming the row and the sentinel the gain keeps; the "
              "other exercise, with no timed row, reads 1 / blank" % ex,
              f["improvement_eligible"] == "yes" and f[gain] == "1" and f[base] == "10"
              and r["basis"][base] == "ledger: baseline_seconds of %s; best ratio <= 1, the gain books the WORKFLOW.md 7.2 sentinel 1" % slow
              and f[o_gain] == "1" and f[o_base] == "",
              "%r %r %r %r %r" % (f["improvement_eligible"], f[gain], f[base], r["basis"].get(base), f[o_base]))
        rep = validate(cd)
        check("baseline (%s): the validator accepts the runtime baseline beside the gain 1 on the chain function's "
              "card (no error, no C4 line, no S20-S22 line on the cell)" % ex,
              not rep.errors and not lines(rep, "C4") and not lines(rep, "S20 " + base)
              and not lines(rep, "S21 " + base),
              "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "C4")[:2]))
        rebook(cd, base, "10", "1")
        rep = validate(cd)
        check("baseline (%s): 1 re-booked as the baseline beside the timed row is refused -- C4 "
              "names the row's baseline_seconds, S21 the chain function's runtime" % ex,
              any(e.startswith("C4 %s booked 1 beside a timed %s row (%s, baseline_seconds 10)" % (base, ex, slow))
                  for e in rep.errors)
              and any(e.startswith("S21 %s booked '1' but the chain derives '10'" % base) for e in rep.errors),
              "; ".join(rep.errors[:3]))
        # (ii) a ratio of exactly 1: the variant timed identical to its baseline -- no qualifying speedup, the
        #      gain 1, the baseline the runtime
        cd, f, r = case("%s_ratio_exactly_one" % ex, [alt("%s_v1_same" % ex, ex, 10, 10)])
        check("baseline (%s): a ratio of exactly 1 (10 s against baseline_seconds 10) books the gain 1 and the "
              "baseline 10" % ex,
              f[gain] == "1" and f[base] == "10" and "best ratio <= 1" in r["basis"][base],
              "%r %r %r" % (f[gain], f[base], r["basis"].get(base)))
        rep = validate(cd)
        check("baseline (%s): the validator accepts the ratio-1 card" % ex,
              not rep.errors and not lines(rep, "C4"),
              "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "C4")[:2]))
        # (iii) no timed row: an untimed row of the exercise over the reproducing base forces yes and nothing
        #       was measured -- the gain 1, the baseline BLANK (the em dash on the card), the sidecar naming it
        cd, f, r = case("%s_no_timed_row" % ex, [alt("%s_v1_untimed" % ex, ex)])
        check("baseline (%s): improvement yes with no timed row books the gain 1 and the baseline BLANK, the basis "
              "and a sidecar note naming the WORKFLOW.md 7.2 baseline row, the card rendering the em dash" % ex,
              f["improvement_eligible"] == "yes" and f[gain] == "1" and f[base] == ""
              and r["basis"][base] == "ledger: no timed %s row over a reproducing base; the WORKFLOW.md 7.2 baseline row's "
                                      "em dash where no timed attempt exists" % ex
              and any(n == "%s: no timed %s row over a reproducing base -- nothing measured, the cell blank (the "
                           "WORKFLOW.md 7.2 baseline row's em dash where no timed attempt exists; the gain books 1)" % (base, ex)
                      for n in r["notes"])
              and "| %s | %s |" % (base, "\u2014") in card(cd),
              "%r %r %r %r" % (f[gain], f[base], r["basis"].get(base), [n for n in r["notes"] if n.startswith(base)]))
        rep = validate(cd)
        check("baseline (%s): the validator accepts the blank baseline beside the gain 1" % ex,
              not rep.errors and not lines(rep, "C4"),
              "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "C4")[:2]))
        rebook(cd, base, "\u2014", "1")
        rep = validate(cd)
        check("baseline (%s): 1 re-booked as the baseline beside no timed row is refused -- C4 "
              "refuses it, S20 names the missing basis" % ex,
              any(e.startswith("C4 %s booked 1 with no timed %s row over a reproducing base" % (base, ex))
                  for e in rep.errors)
              and any(e.startswith("S20 %s='1' has no basis: the ledger derives nothing (no timed %s row over a "
                                   "reproducing base" % (base, ex)) for e in rep.errors),
              "; ".join(rep.errors[:3]))
        # (iv) control: a ratio over 1 (5 s against baseline_seconds 10) -- the gain 2 and the baseline 10
        cd, f, r = case("%s_ratio_above_one" % ex, [alt("%s_v1_fast" % ex, ex, 5, 10)])
        check("baseline (%s): control -- a ratio of 2 books the gain 2 and the baseline 10" % ex,
              f[gain] == G.fmt_num(2.0) and f[base] == "10"
              and r["basis"][base] == "ledger: baseline_seconds of %s_v1_fast" % ex,
              "%r %r %r" % (f[gain], f[base], r["basis"].get(base)))
        rep = validate(cd)
        check("baseline (%s): control -- the validator accepts the ratio-2 card" % ex,
              not rep.errors and not lines(rep, "C4"),
              "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "C4")[:2]))


def statement_token_selftest(root, check):
    """clean_statement on an ENUMS field (gen_database_md; the WORKFLOW.md 7.2 rows'
    vocabularies): a token states the field only as the whole value, a marked
    whole value (the closing marker ends it) or followed by a separator that
    does not continue the statement -- the end, a bracket, a semicolon, a comma,
    a period, a colon. A value that continues in prose states no token (a bare
    prefix match is not a token: `no adjudication -- no such receipt is installed`),
    and derive() names the statement in the sidecar note (the cell itself is the
    ledger's: declares_runnable from the values rows' flags, never a findings fill).
    Controls: every accepted shape, a token with a bracketed remark, the
    earliest_* vocabulary, the validator on the prose card (no false `no`)."""
    G = gen_database_md
    accepted = [("declares_runnable", "yes", "yes"), ("declares_runnable", "no", "no"),
                ("reproduction_status", "package-gated", "package-gated"),
                ("declares_runnable", "**no**", "no"), ("declares_runnable", "`yes`", "yes"),
                ("declares_runnable", "no.", "no"), ("declares_runnable", "yes (WORKFLOW.md 7.2)", "yes"),
                ("declares_runnable", "no; the bundle carries no inputs", "no"),
                ("declares_runnable", "no -- the documentation names the data as confidential", "no"),
                ("declares_runnable", "no — the documentation names the data as confidential", "no"),
                ("declares_runnable", "No", "no"), ("declares_runnable", "`no`, per the documentation", "no"),
                ("declares_runnable", "no: the documentation says so", "no"),
                ("declares_runnable", "no [documentation L12]", "no"),
                ("declares_runnable", "`yes` stands.", "yes"),
                ("declares_runnable", "`no` / the data do not ship", "no"),
                ("declares_runnable", "**yes** as read from the toy bundle", "yes"),
                # the separator rule (a deny list): any glyph that is not a letter or a digit separates
                ("declares_runnable", "no ~ a remark after a tilde", "no"),
                ("declares_runnable", "no|data absent", "no"),
                ("declares_runnable", "no #4 in the toy list", "no"),
                ("declares_runnable", "no% of the toy", "no"),
                ("declares_runnable", "no » next", "no"),
                # separator rule: a separator of any glyph after the token, with or without spaces
                ("declares_runnable", "no – the data are held by the agency", "no"),
                ("declares_runnable", "no - the data are held by the agency", "no"),
                ("declares_runnable", "no—the data are held by the agency", "no"),
                ("declares_runnable", "no!", "no"), ("declares_runnable", "no?", "no"),
                ("declares_runnable", "no/", "no"), ("declares_runnable", "no\"", "no"),
                ("declares_runnable", "no” and so on", "no"), ("declares_runnable", "no¹", "no"),
                ("declares_runnable", "no† (footnote)", "no"), ("declares_runnable", "no{remark}", "no"),
                ("declares_runnable", "no / data absent (the extracts are not in the deposit)", "no"),
                ("precision_eligible", "no / no / no / no", "no"),
                ("appendix_source", "published / published", "published"),
                ("earliest_nonrunnable", "none\"; the rest of the sentence", "none"),
                ("earliest_nonrunnable", "body", "body"), ("earliest_nonrunnable", "none", "none"),
                ("earliest_nonrunnable", "none.", "none"), ("earliest_nonrunnable", "appendix.", "appendix"),
                ("earliest_nonrunnable", "`none` holds (the gap is declared by the toy)", "none"),
                ("earliest_rundifference", "**none** (nothing differs)", "none"),
                ("earliest_rundifference", "body, at the first table", "body"),
                ("manuscript_source", "published", "published"), ("appendix_source", "NA", "NA"),
                ("archive_status", "not downloaded", "not downloaded"),
                ("archive_status", "downloaded (checksum on file)", "downloaded"),
                ("archive_status", "defective", "defective"),
                ("extension_type", "sensitivity; see the note", "sensitivity"),
                ("dropobs_eligible", "yes (rule (a): a reproduced OLS point estimate)", "yes")]
    for field, raw, want in accepted:
        got = G.clean_statement(field, raw)
        check("token guard: %s %r reads %r" % (field, raw, want), got == want, "got %r" % (got,))
    refused = [("declares_runnable", "no adjudication — no such receipt is installed in this folder"),
               ("declares_runnable", "no adjudication -- no such receipt is installed in this folder"),
               ("declares_runnable", "no adjudication"),
               ("declares_runnable", "yes is the reading recorded two sections earlier"),
               ("declares_runnable", "yes for the tables, no for the figures"),
               ("declares_runnable", "yes per the summary row"),
               ("declares_runnable", "yes in the row; the block below was scanned against it"),
               ("declares_runnable", "none"), ("declares_runnable", "not recorded here"),
               # a word joined to the token without a separator is a prose continuation too
               ("declares_runnable", "no_adjudication"), ("declares_runnable", "no_run"),
               ("declares_runnable", "no*whatever"), ("earliest_nonrunnable", "body_prose"),
               ("earliest_nonrunnable", "no adjudication"),
               ("earliest_nonrunnable", "none holds (the gap is declared by the toy)"),
               # a letter or a digit joined to the token by whitespace or directly is a word
               ("declares_runnable", "no1"), ("declares_runnable", "noé"), ("declares_runnable", "yes 2 tables"),
               ("earliest_nonrunnable", "body wording"),
               ("earliest_rundifference", "none of the chains ran"),
               ("earliest_rundifference", "body and the next field = none"),
               ("improvement_eligible", "yes and a reproduced estimate handed to an optimiser"),
               ("archive_status", "downloaded according to the summary row"),
               ("archive_status", "downloaded although nothing here shows it"),
               ("extension_type", "sensitivity probe")]
    for field, raw in refused:
        got = G.clean_statement(field, raw)
        check("token guard: %s %r states no token (None)" % (field, raw), got is None, "got %r" % (got,))

    def case(name, findings):
        cd = os.path.join(root, name)
        led = {"values": [R("v1", "Table 1 col 1", 1.2347913, log_checkable="no", logged="")],
               "appearances": [{"appearance_id": "article_body_p12_1", "value_id": "v1", "doc": "article",
                                "section": "body", "page": "12", "seq": 1, "element": "Table 1",
                                "location": "t1_r1_c1", "detail": "col 1", "published": "1.23", "inferential": []}],
               "alternatives": []}
        write_json(os.path.join(cd, "ledger", "ledger.json"), settle(led))
        write_text(os.path.join(cd, "card", "findings.md"), findings)
        f, r = G.derive(cd)
        write_text(os.path.join(cd, "card", "database.md"), G.render(f))
        return cd, f, r
    cd, f, r = case("prose_after_token",
                    "- **declares_runnable**: no adjudication — no such receipt is installed in this folder.\n")
    check("token guard: derive() reads no token from 'no adjudication' and names the statement; declares_runnable is "
          "the ledger's (the row's flag yes)",
          f["declares_runnable"] == "yes" and r["basis"]["declares_runnable"].startswith("ledger")
          and f["earliest_rundifference"] == "none"
          and any(n.startswith("declares_runnable statement: findings.md L1 states") and "no WORKFLOW.md 7.2 token" in n
                  for n in r["notes"]),
          "%r %r" % (f["declares_runnable"], [n for n in r["notes"] if n.startswith("declares_runnable")]))
    rep = validate(cd)
    check("token guard: the validator reports no false `no` on the prose card (no S20 / S21 line on declares_runnable)",
          not any(l.startswith(("S20 declares_runnable", "S21 declares_runnable")) for l in rep.errors + rep.warnings),
          "; ".join(l for l in rep.errors + rep.warnings if "declares_runnable" in l)[:300])
    cd, f, r = case("token_with_remark",
                    "- **declares_runnable**: no (the documentation declares the data insufficient).\n")
    check("token guard: control -- a token with a bracketed remark states no (read as the cross-check: the ledger's yes "
          "stands, the disagreement noted)",
          f["declares_runnable"] == "yes" and r["basis"]["declares_runnable"].startswith("ledger")
          and any(n.startswith("declares_runnable: ledger derives 'yes'") and "findings.md states 'no'" in n for n in r["notes"]),
          "%r %r %r" % (f["declares_runnable"], r["basis"]["declares_runnable"], [n for n in r["notes"] if n.startswith("declares_runnable")]))
    # extension_found is read from the ledger's extension rows alone (the README's row): a findings
    # statement of the field, a refused one or a tags line books nothing over a ledger without an
    # extension row
    cd, f, r = case("extension_statement_not_a_basis",
                    "- tags: reviewed, extended\n- **extension_found**: yes\n")
    check("extension_found: a findings statement and a tags line book nothing over a ledger with no extension row (no)",
          f["extension_found"] == "no" and r["basis"]["extension_found"] == "ledger: no extension row"
          and any("extension_found: ledger derives 'no', findings.md states 'yes'" in n for n in r["notes"]),
          "%r %r %r" % (f["extension_found"], r["basis"]["extension_found"], [n for n in r["notes"] if "extension" in n][:2]))
    cd, f, r = case("earliest_prose_refused",
                    "- **declares_runnable**: no.\n- **earliest_nonrunnable**: no adjudication -- nothing checked\n")
    check("token guard: control -- 'no adjudication' on earliest_nonrunnable states nothing; the ledger derives none",
          f["earliest_nonrunnable"] == "none" and r["basis"]["earliest_nonrunnable"].startswith("ledger")
          and f["declares_runnable"] == "yes", "%r %r" % (f["earliest_nonrunnable"], r["basis"]["earliest_nonrunnable"]))
def printed_champion_selftest(root, check):
    """An exercise's champion (gen_database_md.derive's largest_change) is
    selected over alternatives whose value has at least one appearance STATING a
    number -- states_a_number, the print anchor (WORKFLOW.md 7.2: qualitative
    claims never enter a largest_* selection; the stated-number rule) -- because the WORKFLOW.md 7.2 rows
    `largest_<exercise>_change` (the formula over `_published_full`, "the value
    of the `_published_rounded`") together with `_published_rounded` ("the value of that
    quantity exactly as it appears in the article or appendix") require a
    printed champion (a change cell booked over a value with no appearance row,
    or a companion cell carrying an audit description of a figure element, is
    refused). One fixture per shape,
    the chain function and the validator on each: (1) an unprinted larger
    change beside a printed smaller one -- the printed row becomes the champion with
    its `_published_rounded`, the unprinted row named with its id and change;
    (2) only unprinted alternatives -- the exercise's eligibility cell is no by
    derivation (no row over a printed reproducing base; the basis names the
    rows), the change cell stays blank, the unprinted rows named in the notes
    and in the sidecar's unprinted_candidates; (3) a starred
    print (`0.028637***`) counts as printed; (4) a qualitative print (`positive
    and significant`) does not, while a numeric claim in words (`roughly 65
    percent`) states a number and does (the stated-number rule); (5) the run-difference family is
    untouched -- a words-class print under a DIFFERS status decides
    earliest_rundifference with its string in the companion cell (a
    control). Then the validator: C3 / C5 read the same
    predicate (a card booking the unprinted row is refused by S21 and never
    CONSISTENT), and S25 warns on an appearance whose `published` string is an
    audit description of a figure element (pixel read / vector read / no
    numeral / not printed / figure read / read graphically), whether or not it
    also states a number -- an annotated digit print (`2.04 (pixel read)`,
    which states a number under the stated-number rule) is named all the same -- and is quiet on
    a printed claim in words. Three shapes, cut down: a
    champion value with no appearance row at all, a champion whose only
    appearance is a vector-read description, a starred table cell."""
    G = gen_database_md

    def alt(aid, vid, ex, variant, value):
        return dict(alternative_id=aid, value_id=vid, exercise=ex, variant=variant, value=value,
                    seconds=None, baseline_seconds=None, machine=None, runs=None, statistic=None)

    def val(vid, label, reproduced, status=None, **kw):
        return R(vid, label, reproduced, status, log_checkable="no", logged="", **kw)
    RECORDED_STATUS = dict(comparison_leg="recorded-status", comparison_class="recorded-status")
    FLAGGED = dict(comparison_class="flag:non-numeric-print")
    TOKEN = dict(comparison_class="token-reading")

    def app(vid, section, page, seq, element, location, detail, published, inferential=()):
        return dict(appearance_id="article_%s_p%s_%d" % (section, page, seq), value_id=vid, doc="article",
                    section=section, page=page, seq=seq, element=element, location=location, detail=detail, published=published,
                    inferential=list(inferential))

    # the values: v1 printed in a table cell; vu with NO appearance row (a plotted point with no
    # printed digits); vf whose only appearance is a vector read of a curve; vs whose only print
    # is starred; vw printed as a numeric claim in words; vq printed as a qualitative claim; vd a
    # DIFFERS value whose earliest print is a claim in words in the abstract; vp an annotated
    # digit print (states a number under the stated-number rule)
    V = {"v1": (val("v1", "Table 1 col 1", 0.5),
                [app("v1", "body", "3", 1, "Table 1", "t1_r1_c1", "col 1", "0.50",
                     [{"stat": "SE", "printed": "(0.10)"}])]),
         "vu": (val("vu", "Figure 6 upper panel, the plotted effect at the 1977 point", 0.8, **RECORDED_STATUS), []),
         "vf": (val("vf", "Figure 5 toy trace, the first marker", 0.24171203, **FLAGGED),
                [app("vf", "body", "5", 1, "Figure 5", "f5_1", "toy trace, its first marker above the baseline",
                     "trace height 0.24171 (vector read; no tick marks or digits printed beside it)")]),
         "vs": (val("vs", "Toy table 2, column 2", 0.0286371),
                [app("vs", "body", "4", 1, "Table 2", "t2_r1_c2", "col 2", "0.028637***")]),
         "vw": (val("vw", "text, the share in words", 0.65, comparison_leg="prose-approx", comparison_class="prose-approx"),
                [app("vw", "introduction", "2", 1, "text", "txt_p2_l1_n1", "\"the toy share, roughly 65 percent\"",
                     "roughly 65 percent")]),
         "vq": (val("vq", "text, the toy effect's sign", 0.41, comparison_leg="qualitative", printed_parsed="positive"),
                [app("vq", "introduction", "7", 1, "text", "txt_p7_l1_n1", "\"a positive, significant toy effect\"",
                     "positive and significant")]),
         "vd": (val("vd", "text, the share claimed in the abstract", 0.3, "DIFFERS"),
                [app("vd", "abstract", "1", 1, "text", "txt_p1_l1_n1", "\"about a half of the firms\"", "about a half")]),
         "vp": (val("vp", "Figure 4 bar height", 2.04, **FLAGGED),
                [app("vp", "body", "6", 1, "Figure 4", "f4_3", "third bar", "2.04 (pixel read)")]),
         "vl": (val("vl", "text, the slope stated with its label", 0.4, printed_parsed="0.40", printed_decimals=2, **TOKEN),
                [app("vl", "body", "8", 1, "text", "txt_p8_l1_n1", "\"slope = 0.40\"", "slope = 0.40")]),
         # the label rule's edges: vb printed behind an exhibit designator with a letter ordinal, vn
         # printed as a list of several numbers, vr an audit description the label rule promotes to a stated number
         "vb": (val("vb", "Figure 3, panel B: a toy coefficient", 0.42, printed_parsed="0.42", printed_decimals=2, **TOKEN),
                [app("vb", "body", "9", 1, "Figure 3", "f3_1", "panel B, the label", "Panel B: 0.42")]),
         "vn": (val("vn", "text, the first of the toy list", 91.04173, printed_parsed="91", printed_decimals=0, **TOKEN),
                [app("vn", "body", "9", 2, "text", "txt_p9_l2_n1", "the list of six toy counts", "91, 116, 146, 214, 224, and 239")]),
         "vr": (val("vr", "Figure 8 plotted point, the toy hazard at the first date", 0.0713217, **FLAGGED),
                [app("vr", "body", "11", 1, "Figure 8", "f8_1", "first plotted point", "plotted point 0.07132 (read at figure precision)")])}

    def case(name, vids, alts, findings=""):
        cd = os.path.join(root, name)
        os.makedirs(os.path.join(cd, "ledger"))
        os.makedirs(os.path.join(cd, "card"))
        values = [V[x][0] for x in vids]
        apps = [a for x in vids for a in V[x][1]]
        apps.sort(key=G.appearance_order)
        led = settle(dict(values=values, appearances=apps, alternatives=alts))
        with open(os.path.join(cd, "ledger", "ledger.json"), "w", encoding="utf-8") as f:
            json.dump(led, f, indent=1)
        with open(os.path.join(cd, "card", "findings.md"), "w", encoding="utf-8") as f:
            f.write(findings)
        fields, rep = G.derive(cd)
        with open(os.path.join(cd, "card", "database.md"), "w", encoding="utf-8") as f:
            f.write(G.render(fields))
        return cd, fields, rep

    def lines(rep, prefix):
        return [x for x in rep.errors + rep.warnings if x.startswith(prefix)]

    def rebook(cd, field, old, new):
        """Re-book one cell of the rendered card (the defect under test); a card
        that does not carry the expected cell is kept unchanged, and the check
        that follows reports the difference."""
        db = os.path.join(cd, "card", "database.md")
        with open(db, encoding="utf-8") as fh:
            text = fh.read()
        with open(db, "w", encoding="utf-8") as fh:
            fh.write(text.replace("| %s | %s |" % (field, old), "| %s | %s |" % (field, new)))

    U_CHANGE = G.fmt_num(abs(1.0 - 0.8) / 0.8)          # the unprinted row's change, as the chain function renders it
    U_ALT = G.fmt_num(1.0)
    W_CHANGE = G.fmt_num(abs(0.72 - 0.65) / 0.65)       # the words-print row's change

    # 0. the predicate the rule reads is the print anchor (states_a_number), on these strings:
    #    an audit description states no number, a starred cell and a numeric claim in words do,
    #    an annotated digit print does (the stated-number rule)
    san = getattr(G, "states_a_number", None)
    check("printed champion: the chain function carries states_a_number and no `printed_appearances` helper",
          san is not None and getattr(G, "printed_appearances", None) is None,
          "absent" if san is None else "printed_appearances present")
    if san is not None:
        for pub, want, label in [("0.50", True, "a number"), ("0.028637***", True, "a starred number"), (".228", True, "a leading-dot number"),
                                 ("roughly 65 percent", True, "a numeric claim in words"), ("about a half", True, "a number word"),
                                 ("2.04 (pixel read)", True, "an annotated digit print (stated-number rule)"),
                                 ("positive and significant", False, "a qualitative claim"),
                                 ("trace height 0.24171 (vector read; no tick marks or digits printed beside it)", False,
                                  "an audit description of a figure element"),
                                 ("bar top near 0.377138 (pixel read; the axis prints no numeral)", False, "a pixel read stating no number"),
                                 ("not printed (no enumerated appearance)", False, "a not-printed note"),
                                 # the label rule: a label before the number, a trailing-dot mantissa,
                                 # a second number after the quantity and a rate word do not undo the digits
                                 ("slope = 0.000", True, "a label ending in = before the number (label rule)"),
                                 ("posterior mean 0.0061", True, "a bare noun phrase before the number (label rule)"),
                                 ("1.E-04", True, "a trailing-dot mantissa (label rule)"),
                                 ("7.7%, significant at 5%", True, "a second number after the quantity (label rule)"),
                                 ("2.6 per century", True, "the rate word behind the number (label rule)"),
                                 # the label rule's edges: a designator, a date, a sentence around a count
                                 # and a list of several numbers state none; an audit description the label rule promotes is S25's
                                 ("Panel B: 0.42", False, "an exhibit designator with a letter ordinal (label rule's edge)"),
                                 ("1996, the year of the reform", False, "a date with an appositive (label rule's edge)"),
                                 ("we drop 3 outliers, then refit", False, "a sentence around an incidental count (label rule's edge)"),
                                 ("91, 116, 146, 214, 224, and 239", False, "a list of several numbers (label rule's edge)"),
                                 ("plotted point 0.07132 (read at figure precision)", False,
                                  "an audit description the label rule promotes")]:
            got = bool(san(pub))
            check("printed champion: states_a_number reads %s -> %r" % (label, want), got is want, repr(san(pub)))
        pp = getattr(G, "parse_published", None)
        check("label rule: parse_published reads a trailing-dot mantissa at the place of its last digit (1.E-04 -> 0.0001 at 4)",
              pp is not None and pp("1.E-04") == (0.0001, 4) and pp("\u22127.E-05") == (-7e-05, 5)
              and G.published_class("1.E-04") == "number" and G.printed_digits("1.E-04") == "0.0001",
              "absent" if pp is None else repr((pp("1.E-04"), pp("\u22127.E-05"), G.published_class("1.E-04"),
                                                G.printed_digits("1.E-04"))))
        ad = getattr(G, "audit_description", None)
        check("printed champion: the chain function carries audit_description (the figure-reading token reader)",
              ad is not None and ad("2.04 (pixel read)") == "pixel read" and ad("roughly 65 percent") is None,
              "absent" if ad is None else repr((ad("2.04 (pixel read)"), ad("roughly 65 percent"))))
        check("S25: audit_description tokens the strings the label rule promotes -- a plotted point, a read at figure "
              "precision, an audit read, a render read, a deterministic regeneration",
              ad is not None and ad("plotted point 0.07132 (read at figure precision)") is not None
              and ad("curve point 1.03713 (audit reading at figure precision)") is not None
              and ad("curve peak 0.57 (deterministic regeneration)") is not None
              and ad("density bar 0.17131 (render read)") is not None and ad("toy slope = 0.41873") is None,
              "absent" if ad is None else repr((ad("plotted point 0.07132 (read at figure precision)"),
                                                ad("curve peak 0.57 (deterministic regeneration)"),
                                                ad("density bar 0.17131 (render read)"), ad("toy slope = 0.41873"))))

    # 1. an unprinted larger change (vu: 0.8 -> 1.0, 0.25) beside a printed smaller one (v1: 0.5 ->
    #    0.52, 0.04): the printed row becomes the champion with its _published_rounded; the unprinted row
    #    is named with its id and change
    rows1 = [alt("dropobs_vu_rank1", "vu", "dropobs", "refit: drop obs 412703 (influence rank 1)", 1.0),
             alt("dropobs_v1_rank1", "v1", "dropobs", "refit: drop obs 17 (influence rank 1)", 0.52)]
    cd, f, r = case("printed_smaller_beats_unprinted_larger", ["v1", "vu"], rows1)
    check("printed champion (1): the printed smaller change is the champion, never the unprinted larger one",
          f["dropobs_eligible"] == "yes" and f["largest_dropobs_change"] == G.fmt_num(abs(0.52 - 0.5) / 0.5)
          and f["largest_dropobs_published_rounded"] == "0.50" and f["largest_dropobs_published_inferential"] == "SE=(0.10)"
          and f["largest_dropobs_published_full"] == "0.5" and f["largest_dropobs_alternative_full"] == "0.52",
          "%r %r %r" % (f["dropobs_eligible"], f["largest_dropobs_change"], f["largest_dropobs_published_rounded"]))
    check("printed champion (1): the basis names the printed rule and the champion row",
          r["basis"]["largest_dropobs_change"] == "ledger: max over dropobs alternatives whose value has an appearance "
                                                  "stating a number (dropobs_v1_rank1)",
          repr(r["basis"]["largest_dropobs_change"]))
    check("printed champion (1): the unprinted row is named with its id and change beside the printed champion, "
          "in the notes as well as the sidecar",
          any(n.startswith("largest_dropobs_change: 1 dropobs row(s) over a reproducing base whose value has no "
                           "appearance stating a number") and "the printed champion decides the cell: dropobs_vu_rank1 "
              "(value vu, change %s)" % U_CHANGE in n for n in r["notes"])
          and r.get("unprinted_candidates") == [{"exercise": "dropobs", "alternative_id": "dropobs_vu_rank1",
                                                 "value_id": "vu", "change": U_CHANGE, "reproduced": "0.8",
                                                 "alternative_value": U_ALT}],
          "%r %r" % ([n for n in r["notes"] if n.startswith("largest_dropobs")], r.get("unprinted_candidates")))
    check("printed champion (1): eligibility reads the one predicate -- the printed row alone forces yes, the unprinted row "
          "named in the eligibility note as well",
          r["basis"]["dropobs_eligible"] == "ledger: 1 dropobs row(s) over a printed reproducing base"
          and any(n.startswith("dropobs_eligible: 1 dropobs row(s) vary a reproducing base that has no appearance stating a number")
                  and n.endswith("printed-champion rule: vu") for n in r["notes"]),
          repr(r["basis"]["dropobs_eligible"]))
    rep = validate(cd)
    check("printed champion (1): the validator's C3 and S21 read the printed champion (the card passes)",
          not rep.errors and not lines(rep, "C3") and not lines(rep, "S21 largest_dropobs") and not lines(rep, "S20 largest_dropobs")
          and any(i.startswith("C3 largest_dropobs_change CONSISTENT") for i in rep.info),
          "; ".join(rep.errors[:2]) or "; ".join(x for x in rep.info if x.startswith("C3"))[:200])
    rebook(cd, "largest_dropobs_change", G.fmt_num(abs(0.52 - 0.5) / 0.5), U_CHANGE)
    rep = validate(cd)
    check("printed champion (1): a card booking the unprinted row's change is refused by S21, and C3 reads the "
          "printed row alone (the booked cell is not the ledger's derivation: an error, never CONSISTENT)",
          any(e.startswith("S21 largest_dropobs_change booked '%s'" % U_CHANGE) for e in rep.errors)
          and not any(i.startswith("C3 largest_dropobs_change CONSISTENT") for i in rep.info)
          and any(e.startswith("C3 largest_dropobs_change booked %s but the ledger derives 0.04" % U_CHANGE)
                  for e in rep.errors),
          "; ".join(rep.errors[:3]) + " | " + "; ".join(x for x in rep.info if x.startswith("C3"))[:200])

    # 2. only unprinted alternatives (vu with no appearance row; vf whose only appearance is a vector
    #    read): the eligibility cell is no by derivation (no row over a printed reproducing
    #    base), the change cell stays blank, the rows named
    rows2 = [alt("dropobs_vu_rank1", "vu", "dropobs", "refit: drop obs 412703 (influence rank 1)", 1.0),
             alt("dropobs_vf_rank1", "vf", "dropobs", "refit: drop obs 21 (influence rank 1)", 0.24172588)]
    cd, f, r = case("only_unprinted_blank", ["vu", "vf"], rows2)
    check("printed champion (2): only unprinted alternatives -- no by derivation (the rows force nothing under the printed-champion "
          "rule; the basis names them), the change cell blank with its companions",
          f["dropobs_eligible"] == "no" and r["basis"]["dropobs_eligible"] == "ledger: 2 dropobs row(s), none over a printed "
                                                                                    "reproducing base (vu, vf) (the WORKFLOW.md 7.2 rows: no otherwise)"
          and f["largest_dropobs_change"] == "" and f["largest_dropobs_published_rounded"] == ""
          and f["largest_dropobs_published_full"] == "" and f["largest_dropobs_alternative_full"] == "",
          "%r %r %r" % (f["dropobs_eligible"], f["largest_dropobs_change"], f["largest_dropobs_published_rounded"]))
    check("printed champion (2): the unprinted rows are named with their ids and changes, largest first, the cell blank "
          "for want of a printed candidate (notes and sidecar)",
          any(n.startswith("largest_dropobs_change: 2 dropobs row(s) over a reproducing base whose value has no "
                           "appearance stating a number") and "no printed candidate exists, so the cell is blank: "
              "dropobs_vu_rank1 (value vu, change %s), dropobs_vf_rank1 (value vf, change " % U_CHANGE in n
              for n in r["notes"])
          and [x["alternative_id"] for x in r.get("unprinted_candidates", [])] == ["dropobs_vu_rank1", "dropobs_vf_rank1"]
          and not any(n.startswith("largest_dropobs_change: dropobs alternatives present but none") for n in r["notes"]),
          "%r %r" % ([n for n in r["notes"] if n.startswith("largest_dropobs")], r.get("unprinted_candidates")))
    rep = validate(cd)
    check("printed champion (2): the blank cell passes the validator (no error; S25 names the vector read)",
          not rep.errors and not lines(rep, "S21 largest_dropobs") and not lines(rep, "S20 largest_dropobs")
          and not lines(rep, "S20 dropobs_eligible") and not lines(rep, "S21 dropobs_eligible")
          and any(w.startswith("S25 1 appearance is an audit description of a figure element (vector read 1): "
                               "'article_body_p5_1';") for w in rep.warnings),
          "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:3]))
    rebook(cd, "largest_dropobs_change", "\u2014", U_CHANGE)
    rep = validate(cd)
    check("printed champion (2): a card booking the unprinted change has no basis (S20 names the printed rule)",
          any(e.startswith("S20 largest_dropobs_change='%s' has no basis: the ledger derives nothing (2 dropobs row(s) "
                           "over a reproducing base whose value has no appearance stating a number" % U_CHANGE) for e in rep.errors)
          and not lines(rep, "S20 dropobs_eligible") and not lines(rep, "S21 dropobs_eligible=no while"),
          "; ".join(rep.errors[:2]))

    # 3. a starred print counts as printed: the precision row over vs (0.0286371 -> 0.0316373) is the
    #    champion over the unprinted vu row (0.25), the print kept verbatim in the companion cell
    rows3 = [alt("precision_vu_x10", "vu", "precision", "10x draws", 1.0),
             alt("precision_vs_x10", "vs", "precision", "10x draws", 0.0316373)]
    cd, f, r = case("starred_print_counts", ["vs", "vu"], rows3)
    check("printed champion (3): a starred print counts -- the starred row becomes the champion, its print verbatim",
          f["improvement_eligible"] == "yes" and f["precision_eligible"] == "yes"
          and f["largest_precision_change"] == G.fmt_num(abs(0.0316373 - 0.0286371) / 0.0286371)
          and f["largest_precision_published_rounded"] == "0.028637***" and f["largest_precision_published_full"] == "0.0286371"
          and f["largest_precision_alternative_full"] == "0.0316373"
          and r["basis"]["largest_precision_change"] == "ledger: max over precision alternatives whose value has an "
                                                        "appearance stating a number (precision_vs_x10)",
          "%r %r %r" % (f["precision_eligible"], f["largest_precision_change"], f["largest_precision_published_rounded"]))
    rep = validate(cd)
    check("printed champion (3): C5 and S21 read the starred champion (the card passes)",
          not rep.errors and not lines(rep, "C5") and not lines(rep, "S21 largest_precision")
          and any(i.startswith("C5 largest_precision_change CONSISTENT") for i in rep.info),
          "; ".join(rep.errors[:2]) or "; ".join(x for x in rep.info if x.startswith("C5"))[:200])

    # 4. a qualitative print states no number: the multistart row over vq ("positive and
    #    significant"; 0.41 -> 0.52) is no candidate; the row over v1 (0.5 -> 0.51, 0.02) is the
    #    champion. A numeric claim in words ("roughly 65 percent") STATES a number (the stated-number rule) and its row
    #    is a candidate: the champion, the claim verbatim in the companion cell
    rows4 = [alt("multistart_vq", "vq", "multistart", "10 dispersed starts", 0.52),
             alt("multistart_v1_toy", "v1", "multistart", "10 dispersed starts", 0.51)]
    cd, f, r = case("qualitative_print_does_not_count", ["v1", "vq"], rows4)
    check("printed champion (4): a qualitative print states no number -- the row over it is no candidate",
          f["multistart_eligible"] == "yes" and f["largest_multistart_change"] == G.fmt_num(abs(0.51 - 0.5) / 0.5)
          and f["largest_multistart_published_rounded"] == "0.50"
          and any(n.startswith("largest_multistart_change: 1 multistart row(s) over a reproducing base whose value has no "
                               "appearance stating a number") and "multistart_vq (value vq, change " in n for n in r["notes"]),
          "%r %r %r" % (f["largest_multistart_change"], f["largest_multistart_published_rounded"],
                        [n for n in r["notes"] if n.startswith("largest_multistart")]))
    check("printed champion (4): eligibility reads the one predicate -- the qualitative-print value is a reproducing base "
          "the article states in words, so its row forces nothing and the printed row alone counts",
          r["basis"]["multistart_eligible"] == "ledger: 1 multistart row(s) over a printed reproducing base"
          and any(n.startswith("multistart_eligible: 1 multistart row(s) vary a reproducing base that has no appearance stating a number")
                  and n.endswith("printed-champion rule: vq") for n in r["notes"]),
          repr(r["basis"]["multistart_eligible"]))
    rep = validate(cd)
    check("printed champion (4): C5 and S21 read the printed champion; no S25 on a qualitative print",
          not rep.errors and not lines(rep, "C5") and not lines(rep, "S21 largest_multistart") and not lines(rep, "S25"),
          "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:3]))
    rebook(cd, "largest_multistart_change", G.fmt_num(abs(0.51 - 0.5) / 0.5), G.fmt_num(abs(0.52 - 0.41) / 0.41))
    rebook(cd, "largest_multistart_published_rounded", "0.50", "positive and significant")
    rep = validate(cd)
    check("printed champion (4): a card booking the qualitative-print row is refused by S21 on the change and on the companion "
          "string alike",
          any(e.startswith("S21 largest_multistart_change booked") for e in rep.errors)
          and any(e.startswith("S21 largest_multistart_published_rounded booked 'positive and significant'") for e in rep.errors),
          "; ".join(rep.errors[:3]))
    rows4b = [alt("multistart_vw", "vw", "multistart", "10 dispersed starts", 0.72),
              alt("multistart_v1_toy", "v1", "multistart", "10 dispersed starts", 0.51)]
    cd, f, r = case("words_print_stating_a_number_counts", ["v1", "vw"], rows4b)
    check("printed champion (4, control): a numeric claim in words states a number (stated-number rule) -- its row becomes the champion, "
          "the claim verbatim in the companion cell",
          f["largest_multistart_change"] == W_CHANGE and f["largest_multistart_published_rounded"] == "roughly 65 percent"
          and not r.get("unprinted_candidates"),
          "%r %r %r" % (f["largest_multistart_change"], f["largest_multistart_published_rounded"], r.get("unprinted_candidates")))
    rep = validate(cd)
    check("printed champion (4, control): C5, S21 and S25 are quiet on the words-print champion",
          not rep.errors and not lines(rep, "C5") and not lines(rep, "S21 largest_multistart") and not lines(rep, "S25"),
          "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:3]))

    # 5. the run-difference family is untouched: a words-class print under a DIFFERS status decides
    #    earliest_rundifference with its string in the companion cell (the expected cells written
    #    out, never read off the derivation), while the exercise cell reads the printed rule
    rows5 = [alt("dropobs_vu_rank1", "vu", "dropobs", "refit: drop obs 412703 (influence rank 1)", 1.0),
             alt("dropobs_v1_rank1", "v1", "dropobs", "refit: drop obs 17 (influence rank 1)", 0.52)]
    cd, f, r = case("rundifference_family_untouched", ["v1", "vu", "vd"], rows5)
    check("printed champion (5, control): the run-difference family is untouched -- the words-class DIFFERS print "
          "decides earliest_rundifference with its string in the companion cell",
          f["earliest_rundifference"] == "abstract" and f["earliest_rundifference_published_rounded"] == "about a half"
          and f["earliest_rundifference_published_inferential"] == "" and f["earliest_rundifference_alternative_full"] == "0.3"
          and r["basis"]["earliest_rundifference"] == "ledger: earliest disagreeing appearance article_abstract_p1_1",
          "%r %r %r" % (f["earliest_rundifference"], f["earliest_rundifference_published_rounded"],
                        f["earliest_rundifference_alternative_full"]))
    check("printed champion (5): on the same ledger the exercise cell reads the printed rule (the printed row the champion)",
          f["largest_dropobs_change"] == G.fmt_num(abs(0.52 - 0.5) / 0.5) and f["largest_dropobs_published_rounded"] == "0.50",
          "%r %r" % (f["largest_dropobs_change"], f["largest_dropobs_published_rounded"]))
    rep = validate(cd)
    check("printed champion (5): C2, C3 and S21 agree on the card", not rep.errors and not lines(rep, "C2")
          and not lines(rep, "C3") and not lines(rep, "S21"), "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:2]))

    # S25: an appearance whose `published` string is an audit description of a figure element is not
    # a printed claim -- ONE warning per case (the count, the tokens, the first ids), whether or not
    # the string also states a number; a printed claim in words draws none
    cd, f, r = case("s25_figure_reading_warns", ["v1", "vf"], [])
    rep = validate(cd)
    s25 = lines(rep, "S25")
    check("S25: an audit description of a figure element (a vector read, digits unprinted) warns once per case, naming the "
          "count, the token and the appearance, and is no error",
          not rep.errors and len(s25) == 1 and s25[0].startswith("S25 1 appearance is an audit description of a figure "
                                                                  "element (vector read 1): 'article_body_p5_1';")
          and s25[0] in rep.warnings, "; ".join(rep.errors[:2]) or repr(s25[:1]))
    cd, f, r = case("s25_words_print_quiet", ["v1", "vw", "vd"], [])
    rep = validate(cd)
    check("S25: a printed claim in words (roughly 65 percent; about a half) draws no S25 line",
          not lines(rep, "S25"), repr(lines(rep, "S25")[:1]))
    # the annotated digit print: it states a number (the stated-number rule) and is an audit description all the same --
    # S25 names it, and a dropobs row over it (2.04 -> 2.55, 0.25) is no champion candidate beside the
    # printed v1 row (0.04); the unprinted row is named in the sidecar note
    rows_p = [alt("dropobs_vp_rank1", "vp", "dropobs", "refit: drop obs 61 (influence rank 1)", 2.55),
              alt("dropobs_v1_rank1", "v1", "dropobs", "refit: drop obs 17 (influence rank 1)", 0.52)]
    cd, f, r = case("s25_annotated_digits_not_champion", ["v1", "vp"], rows_p)
    rep = validate(cd)
    check("S25: an annotated digit print (2.04 (pixel read)) is named -- one line, the pixel-read token -- and its row is no "
          "champion candidate (the printed row takes the cell, the audit row named in the sidecar note)",
          any(w.startswith("S25 1 appearance is an audit description of a figure element (pixel read 1): 'article_body_p6_1';")
              for w in rep.warnings)
          and f["largest_dropobs_change"] == G.fmt_num(abs(0.52 - 0.5) / 0.5) and f["largest_dropobs_published_rounded"] == "0.50"
          and [x["alternative_id"] for x in r.get("unprinted_candidates", [])] == ["dropobs_vp_rank1"]
          and not rep.errors and not lines(rep, "C3") and not lines(rep, "S21 largest_dropobs"),
          "%r %r %r %s" % (f["largest_dropobs_change"], f["largest_dropobs_published_rounded"], r.get("unprinted_candidates"),
                           "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S25")[:1])))
    # two audit descriptions among three appearance rows: one S25 line, the count and the tokens tallied
    cd, f, r = case("s25_three_rows_one_line", ["v1", "vf", "vp"], [])
    rep = validate(cd)
    check("S25: two audit descriptions on one ledger draw ONE line with the count and the token tally",
          len(lines(rep, "S25")) == 1 and lines(rep, "S25")[0].startswith("S25 2 appearances are audit descriptions of a "
                                                                          "figure element (pixel read 1, vector read 1): "
                                                                          "'article_body_p5_1', 'article_body_p6_1';"),
          repr(lines(rep, "S25")[:2]))
    # the label rule at the chain: "slope = 0.40" states 0.40 -- the row over vl (0.4 -> 0.6, 0.5) is the champion
    # over the printed v1 row (0.04), the label print verbatim in the companion cell
    rows_l = [alt("dropobs_vu_rank1", "vu", "dropobs", "refit: drop obs 412703 (influence rank 1)", 1.0),
              alt("dropobs_vl_rank1", "vl", "dropobs", "refit: drop obs 12 (influence rank 1)", 0.48),
              alt("dropobs_v1_rank1", "v1", "dropobs", "refit: drop obs 17 (influence rank 1)", 0.52)]
    cd, f, r = case("label_rule_print_counts", ["v1", "vu", "vl"], rows_l)
    rep = validate(cd)
    check("label rule: a label before the number does not undo the digits -- the row over 'slope = 0.40' (0.2) is the champion over "
          "the printed toy cell (0.04), the unprinted row (0.25) named, the print verbatim in the companion cell, C3 and S21 agree",
          f["largest_dropobs_change"] == G.fmt_num(abs(0.48 - 0.4) / 0.4) and f["largest_dropobs_published_rounded"] == "slope = 0.40"
          and [x["alternative_id"] for x in r.get("unprinted_candidates", [])] == ["dropobs_vu_rank1"]
          and not rep.errors and not lines(rep, "C3") and not lines(rep, "S25"),
          "%r %r %r %s" % (f["largest_dropobs_change"], f["largest_dropobs_published_rounded"], r.get("unprinted_candidates"),
                           "; ".join(rep.errors[:2])))
    # the label rule's edges at the chain: the rows over vb ("Panel B: 0.42" -> 0.63, 0.5), vn ("91, 116,
    # 146, 214, 224, and 239" -> 136.562595, 0.5) and vr ("plotted point 0.07132 (read at figure precision)" -> 0.10698255, 0.5)
    # are no champion candidates -- a designator print, a list print and a promoted audit description state no
    # number for the value; the printed v1 row (0.04) therefore takes the cell, the three rows named; S25 names vr
    rows_e = [alt("dropobs_vb_rank1", "vb", "dropobs", "refit: drop obs 23 (influence rank 1)", 0.63),
              alt("dropobs_vn_rank1", "vn", "dropobs", "refit: drop obs 29 (influence rank 1)", 136.562595),
              alt("dropobs_vr_rank1", "vr", "dropobs", "refit: drop obs 31 (influence rank 1)", 0.10698255),
              alt("dropobs_v1_rank1", "v1", "dropobs", "refit: drop obs 17 (influence rank 1)", 0.52)]
    cd, f, r = case("label_rule_edges_not_champions", ["v1", "vb", "vn", "vr"], rows_e)
    rep = validate(cd)
    check("label rule's edges: a designator print, a list print and a promoted audit description are no champion candidates -- "
          "the printed table cell takes the cell, the three rows named unprinted, S25 names the audit description, "
          "C3 and S21 agree",
          f["largest_dropobs_change"] == G.fmt_num(abs(0.52 - 0.5) / 0.5) and f["largest_dropobs_published_rounded"] == "0.50"
          and sorted(x["alternative_id"] for x in r.get("unprinted_candidates", [])) == ["dropobs_vb_rank1", "dropobs_vn_rank1",
                                                                                          "dropobs_vr_rank1"]
          and not rep.errors and not lines(rep, "C3") and not lines(rep, "S21 largest_dropobs")
          and any(w.startswith("S25 1 appearance is an audit description of a figure element (plotted point 1): "
                               "'article_body_p11_1';") for w in rep.warnings),
          "%r %r %r %s" % (f["largest_dropobs_change"], f["largest_dropobs_published_rounded"], r.get("unprinted_candidates"),
                           "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S25")[:1])))
    rebook(cd, "largest_dropobs_change", G.fmt_num(abs(0.52 - 0.5) / 0.5), G.fmt_num(abs(0.63 - 0.42) / 0.42))
    rebook(cd, "largest_dropobs_published_rounded", "0.50", "Panel B: 0.42")
    rep = validate(cd)
    check("label rule's edges: a card booking the designator-print row and its string is refused by S21 on the change "
          "and on the companion cell alike",
          any(e.startswith("S21 largest_dropobs_change booked '%s'" % G.fmt_num(abs(0.63 - 0.42) / 0.42)) for e in rep.errors)
          and any(e.startswith("S21 largest_dropobs_published_rounded booked 'Panel B: 0.42'") for e in rep.errors),
          "; ".join(rep.errors[:3]))
    rx = getattr(ledger_validate, "FIGURE_READING_RE", None)
    check("S25: the validator carries FIGURE_READING_RE, one pattern with the chain function's",
          rx is not None and getattr(G, "FIGURE_READING_RE", None) is not None and rx.pattern == G.FIGURE_READING_RE.pattern
          and rx.flags == G.FIGURE_READING_RE.flags, "absent" if rx is None else "patterns differ")
    if rx is not None:
        for text, want in [("bar top near 0.377138 (pixel read; the axis prints no numeral)", True),
                           ("trace height 0.24171 (vector read; no tick marks or digits printed beside it)", True),
                           ("not printed (no enumerated appearance)", True),
                           ("Pixel-read height of the third bar", True), ("figure read, the toy 2010 marker", True),
                           ("read graphically off the lower panel", True), ("not printed: the toy value nowhere in the text", True),
                           # further audit-description tokens: each string below carries none of the tokens above
                           ("toy arc (no printed value); scratch feature 0.032917", True),
                           ("heat-map tile (no printed digits)", True), ("unlabelled toy bar at height 57.2138 (plotted)", True),
                           ("toy arc meets the dotted guide a little under 1.17 (curve read)", True),
                           ("bend of the toy iso-line (figure geometry, drawn locus)", True),
                           ("shaded grey (a toy region; pixel/raster read)", True),
                           ("toy elasticity read only graphically", True), ("toy bar, before the vote: 3 (figure count)", True),
                           ("toy column at rank 7, 213 tall of 1,040 (vector-decoded; digits not printed)", True),
                           ("psi path (plot read, psi = 0.571037)", True), ("toy locus at the marked abscissa (figure anchor)", True),
                           ("digitised from the toy inset", True),
                           # the shapes the label rule promotes to stated numbers are audit
                           # descriptions all the same -- a plotted point, a read at figure precision, an audit read,
                           # a render read, a deterministic regeneration of the curve
                           ("plotted point 0.07132 (read at figure precision)", True),
                           ("curve point 1.03713 (audit reading at figure precision)", True),
                           ("curve peak 0.57 (deterministic regeneration)", True), ("toy series peak 541 (render read)", True),
                           ("density bar 0.17131 (render read)", True), ("regenerated curve, the toy minimum 0.00413706", True),
                           ("roughly 65 percent", False), ("about a half", False), ("one third", False),
                           ("n.s.", False), ("printed as a toy percentage", False), ("vectors of length 12", False),
                           ("The 80 percent toy interval excludes zero", False),
                           ("H0 rejected in every toy sample", False), ("Figure 2: Distribution of Frequencies", False),
                           ("0.27413 toy-mins/km", False), ("toy slope = 0.41873", False), ("Panel B: 0.42", False),
                           ("toy panel; never regenerated (the producer crashes)", False)]:
            check("S25 token table: %r -> %r" % (text, want), bool(rx.search(text)) is want, repr(rx.search(text)))
    check("S25: the warning switch and its rationale are carried (a warning while the switch is True)",
          getattr(ledger_validate, "S25_AUDIT_PROSE_WARN_ONLY", None) is True
          and isinstance(getattr(ledger_validate, "S25_AUDIT_PROSE_WHY", None), str),
          repr(getattr(ledger_validate, "S25_AUDIT_PROSE_WARN_ONLY", None)))

def printed_base_eligibility_selftest(root, check):
    """The `*_eligible` cells follow the printed-champion rule (gen_database_md.derive's
    eligibility(); the WORKFLOW.md 7.2 rows dropobs_ / improvement_ / multistart_ / precision_eligible
    -- "we can reproduce a reported value / a point estimate" of the class -- with "reported"
    read as printed as a number -- the printed-champion rule's own predicate). The rows that
    force `yes` are the rows over a
    reproducing base THAT HAS AN APPEARANCE STATING A NUMBER (printed_base: reproducing_base
    AND a printed appearance -- states_a_number and no audit description of a figure element
    -- the one predicate largest_change reads for a champion candidate, so the cell and the
    champion never read "reported value" two ways). A row over a reproducing base that has
    no appearance stating a number (words that state none, or a figure element read by the
    audit) is a record, kept on the ledger and named in the sidecar note, not evidence of
    eligibility; with no forcing row the cell is no with a basis naming the rows, and a
    findings statement of the call is the cross-check (it fills no cell; a differing one is
    noted and the validator's S21 error). One fixture per shape, the chain function and the
    validator on each:
    (i) a multistart row over a value whose only print is a claim in words, no statement of
    the cell: no, the row-naming basis, the change blank, the note, the sidecar's record;
    (ii) the same beside a findings yes: still no, the statement noted and refused by the
    validator; beside a findings no: the statement agrees; (iii) a dropobs row over a base printed as a number:
    yes, the champion; a printed row beside an unprinted one: yes by the printed
    row alone, the printed row the champion, both notes; (iv) improvement rows over an
    unprinted base alone, no statement: improvement no with the row-naming basis, the
    dependants no by the requires-rule of WORKFLOW.md 7.2, the gains and changes blank; (v) a
    figure-element appearance (an audit description whose print parses as no number) reads
    as unprinted, the same as words; a mixed ledger names both classes; the predicate's
    table; the validator reads the chain function's predicate (CHAIN_GEN_ATTRS names it)."""
    G = gen_database_md
    V = ledger_validate
    FIG = "toy bar at about 0.5137 (pixel read)"
    WORDS = "toy close to unity"

    def alt(aid, vid, ex, variant, value, timed=None):
        row = dict(alternative_id=aid, value_id=vid, exercise=ex, variant=variant, value=value,
                   seconds=None, baseline_seconds=None, machine=None, runs=None, statistic=None)
        if timed:
            row.update(timed)
        return row

    def val(vid, label, reproduced, status=None, **kw):
        return R(vid, label, reproduced, status, log_checkable="no", logged="", **kw)
    FLAGGED = dict(comparison_class="flag:non-numeric-print")

    def app(vid, section, page, seq, element, location, detail, published, inferential=()):
        return dict(appearance_id="article_%s_p%s_%d" % (section, page, seq), value_id=vid, doc="article",
                    section=section, page=page, seq=seq, element=element, location=location, detail=detail, published=published,
                    inferential=list(inferential))

    V_ = {"v1": (val("v1", "Table 1 col 1", 0.5),
                 [app("v1", "body", "3", 1, "Table 1", "t1_r1_c1", "col 1", "0.50",
                      [{"stat": "SE", "printed": "(0.10)"}])]),
          "vwords": (val("vwords", "text, the toy simulated p-value", 1.0, **FLAGGED),
                     [app("vwords", "body", "9", 1, "text", "txt_p9_l1_n1", "\"toy p-value, toy close to unity\"", WORDS)]),
          "vfig": (val("vfig", "Figure 5, the fourth toy bar", 0.52, **FLAGGED),
                   [app("vfig", "body", "5", 1, "Figure 5", "f5_4", "fourth toy bar", FIG)]),
          "vsix": (val("vsix", "Table 3 col 2, the toy coefficient", 0.006),
                   [app("vsix", "body", "4", 1, "Table 3", "t3_r1_c2", "col 2", "0.006",
                        [{"stat": "SE", "printed": "(0.002)"}])]),
          "vnull": (val("vnull", "Table 1 col 2", None, "IN-PROGRESS"),
                    [app("vnull", "body", "6", 1, "Table 1", "t1_r1_c2", "col 2", "0.70")])}

    def case(name, vids, alts, findings=""):
        cd = os.path.join(root, name)
        os.makedirs(os.path.join(cd, "ledger"))
        os.makedirs(os.path.join(cd, "card"))
        values = [V_[x][0] for x in vids]
        apps = [a for x in vids for a in V_[x][1]]
        apps.sort(key=G.appearance_order)
        led = settle(dict(values=values, appearances=apps, alternatives=alts))
        with open(os.path.join(cd, "ledger", "ledger.json"), "w", encoding="utf-8") as f:
            json.dump(led, f, indent=1)
        with open(os.path.join(cd, "card", "findings.md"), "w", encoding="utf-8") as f:
            f.write(findings)
        fields, rep = G.derive(cd)
        with open(os.path.join(cd, "card", "database.md"), "w", encoding="utf-8") as f:
            f.write(G.render(fields))
        return cd, fields, rep

    def lines(rep, prefix):
        return [x for x in rep.errors + rep.warnings if x.startswith(prefix)]

    def rebook(cd, field, old, new):
        db = os.path.join(cd, "card", "database.md")
        with open(db, encoding="utf-8") as fh:
            text = fh.read()
        with open(db, "w", encoding="utf-8") as fh:
            fh.write(text.replace("| %s | %s |" % (field, old), "| %s | %s |" % (field, new)))

    F_IMP = "- **improvement_eligible**: yes -- a reproduced simulated moment\n"
    GAINS = ("largest_reimplementation_gain", "largest_reimplementation_baseline",
             "largest_reformulation_gain", "largest_reformulation_baseline")
    UNPRINTED_NOTE = ("%s: %d %s row(s) vary a reproducing base that has no appearance stating a number -- each print is words that "
                      "state none, or a figure element the audit read; records, not evidence of eligibility under the "
                      "printed-champion rule: %s")
    RUN_RECORD_NOTE = ("%s: no, while the ledger holds %d %s row(s)%s that stand as the record of the runs made (nothing "
                       "is dropped; the cell is a judgement of eligibility, not a record of the runs): %s")

    # 0. the predicate: printed_base is carried by the chain function, reads reproducing_base AND a printed
    #    appearance, and the validator names it among the oracle attributes it reads
    pb = getattr(G, "printed_base", None)
    check("printed base: the chain function carries printed_base (the one predicate of eligibility and the champion)",
          pb is not None and getattr(G, "printed_appearance", None) is not None
          and "printed_base" in getattr(V, "CHAIN_GEN_ATTRS", ()),
          "absent" if pb is None else "printed_appearance absent" if getattr(G, "printed_appearance", None) is None
          else "CHAIN_GEN_ATTRS lacks printed_base")
    if pb is not None:
        one = lambda pub: [dict(appearance_id="a", value_id="x", doc="article", section="body", page="1",  # noqa: E731
                                seq=1, element="Table 1", location="t1_r1_c1", detail="col 1", published=pub, inferential=[])]
        table = [(dict(reproduced=0.5, status="REPRODUCED"), "0.50", True, "a reproducing base printed as a number"),
                 (dict(reproduced=0.3, status="REPRODUCED"), "0.30***", True, "a starred print: a number"),
                 (dict(reproduced=0.65, status="REPRODUCED"), "roughly 65 percent", True, "a numeric claim in words states a number (stated-number rule)"),
                 (dict(reproduced=1.0, status="REPRODUCED"), WORDS, False, "a claim in words stating no number: unprinted"),
                 (dict(reproduced=0.52, status="REPRODUCED"), FIG, False, "a figure element (an audit description, no number): unprinted"),
                 (dict(reproduced=2.04, status="REPRODUCED"), "2.04 (pixel read)", False, "an annotated digit print is an audit description: unprinted"),
                 (dict(reproduced=0.9, status="DIFFERS"), "0.50", False, "a differing value: no reproducing base"),
                 (dict(reproduced=None, status="IN-PROGRESS"), "0.50", False, "a null value: no base"),
                 (dict(reproduced=0.8, status="REPRODUCED"), None, False, "no appearance at all: a reproducing base, unprinted")]
        for v, pub, want, label in table:
            got = pb(v, one(pub) if pub is not None else [])
            check("printed base: %s -> %r" % (label, want), got is want, repr(got))
        check("printed base: the figure-element print parses as no number, states none and is an audit description",
              G.parse_published(FIG) is None and not G.states_a_number(FIG) and G.audit_description(FIG) is not None
              and G.parse_published(WORDS) is None and not G.states_a_number(WORDS),
              repr((G.parse_published(FIG), G.states_a_number(FIG), G.audit_description(FIG), G.states_a_number(WORDS))))

    # (i) a multistart row over the words-printed value beside a precision row over the printed v1 (improvement
    #     yes by that row), no statement of the multistart cell: no with the row-naming basis, the change blank,
    #     the note, the sidecar's record
    W_CHANGE = G.fmt_num(abs(0.98 - 1.0) / 1.0)
    forcing_p = alt("precision_v1_x10", "v1", "precision", "10x draws", 0.5001)
    rows_i = [alt("multistart_vwords_10start", "vwords", "multistart", "10 dispersed starts", 0.98),
              forcing_p]
    cd, f, r = case("words_base_multistart_silent", ["v1", "vwords"], rows_i, F_IMP)
    check("printed base (i): a multistart row whose base the article states in words forces nothing -- no, the basis "
          "naming the row's value, the change cell blank",
          f["multistart_eligible"] == "no" and f["largest_multistart_change"] == ""
          and r["basis"]["multistart_eligible"] == "ledger: 1 multistart row(s), none over a printed reproducing base "
                                                    "(vwords) (the WORKFLOW.md 7.2 rows: no otherwise)",
          "%r %r %r" % (f["multistart_eligible"], f["largest_multistart_change"], r["basis"]["multistart_eligible"]))
    check("printed base (i): the note names the value as stated in words, and the row stays on the record (the sidecar's "
          "unprinted_candidates, the champion note naming the blank)",
          UNPRINTED_NOTE % ("multistart_eligible", 1, "multistart", "vwords") in r["notes"]
          and r.get("unprinted_candidates") == [{"exercise": "multistart", "alternative_id": "multistart_vwords_10start",
                                                 "value_id": "vwords", "change": W_CHANGE, "reproduced": G.fmt_num(1.0),
                                                 "alternative_value": "0.98"}]
          and any(n.startswith("largest_%s_change: %d %s row(s)" % ("multistart", 1, "multistart")) and "no appearance" in n
                  and "blank" in n for n in r["notes"]),
          "%r %r" % ([n for n in r["notes"] if n.startswith(("multistart_eligible", "largest_multistart"))],
                     r.get("unprinted_candidates")))
    check("printed base (i): improvement yes by the precision row over the printed base alone (the unprinted multistart row "
          "is not evidence: named in the note)",
          f["improvement_eligible"] == "yes"
          and r["basis"]["improvement_eligible"] == "ledger: 1 improvement-class row(s) over a printed reproducing base"
          and UNPRINTED_NOTE % ("improvement_eligible", 1, "improvement-class", "vwords") in r["notes"],
          "%r %r" % (f["improvement_eligible"], r["basis"]["improvement_eligible"]))
    rep = validate(cd)
    check("printed base (i): the validator accepts the card the chain renders (no error; the unprinted rows an S21 note, "
          "never a demand for yes)",
          not rep.errors and not lines(rep, "S20 multistart_eligible") and not lines(rep, "S21 multistart_eligible")
          and any(i.startswith("S21 %s=no beside %d %s row(s), none over a printed reproducing base (%d over a reproducing base "
                               "that has no appearance stating a number): the chain function's derivation"
                               % ("multistart_eligible", 1, "multistart", 1)) for i in rep.info),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S2")[:2]) or "; ".join(x for x in rep.info if x.startswith("S21 multistart"))[:200])
    rebook(cd, "multistart_eligible", "no", "yes")
    rep = validate(cd)
    check("printed base (i): a card booking yes over unprinted-only rows with no statement is refused, the class named",
          any(e.startswith("S21 %s=yes but the ledger's %d %s row(s) sit over no printed reproducing base (%d over a "
                           "reproducing base that has no appearance stating a number: not evidence of eligibility "
                           "under the printed-champion rule)" % ("multistart_eligible", 1, "multistart", 1))
              for e in rep.errors), "; ".join(rep.errors[:2]))
    # (ii) the same beside a findings yes: no from the ledger, the change blank, the statement noted (the validator
    #      names the contradiction); beside a findings no: the statement agrees
    cd, f, r = case("words_base_multistart_stated_yes", ["v1", "vwords"], rows_i,
                    F_IMP + "- **multistart_eligible**: yes -- owed: a printed optimum awaits its run\n")
    check("printed base (ii): a findings yes over unprinted-only rows fills nothing -- no from the ledger, the change blank, "
          "the statement noted",
          f["multistart_eligible"] == "no" and f["largest_multistart_change"] == ""
          and r["basis"]["multistart_eligible"] == "ledger: 1 multistart row(s), none over a printed reproducing base "
                                                    "(vwords) (the WORKFLOW.md 7.2 rows: no otherwise)"
          and UNPRINTED_NOTE % ("multistart_eligible", 1, "multistart", "vwords") in r["notes"]
          and any(n.startswith("multistart_eligible: findings.md states yes while the ledger holds no multistart row over a "
                               "printed reproducing base") for n in r["notes"]),
          "%r %r %r" % (f["multistart_eligible"], r["basis"]["multistart_eligible"],
                        [n for n in r["notes"] if n.startswith("multistart_eligible")]))
    rep = validate(cd)
    check("printed base (ii): the validator names the statement of yes as contradicting the derivation (an error)",
          any(e.startswith("S21 multistart_eligible booked 'no' (ledger-derived) but findings.md L2 states 'yes'") for e in rep.errors)
          and not lines(rep, "S20 multistart"),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S20 multistart")[:1]))
    cd, f, r = case("words_base_multistart_stated_no", ["v1", "vwords"], rows_i,
                    F_IMP + "- **multistart_eligible**: no -- no printed value of the class is reproduced; retired\n")
    check("printed base (ii): a findings no over unprinted-only rows agrees with the ledger's no (the rows named in the basis)",
          f["multistart_eligible"] == "no"
          and r["basis"]["multistart_eligible"] == "ledger: 1 multistart row(s), none over a printed reproducing base "
                                                    "(vwords) (the WORKFLOW.md 7.2 rows: no otherwise)"
          and not any(n.startswith("multistart_eligible: findings.md states") for n in r["notes"]),
          "%r %r" % (f["multistart_eligible"], r["basis"]["multistart_eligible"]))
    rep = validate(cd)
    check("printed base (ii): the agreeing no draws no error and no warning",
          not rep.errors and not lines(rep, "S21 multistart") and not lines(rep, "S20 multistart"),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S21 multistart")[:1]))
    # (iii) a dropobs row over a base printed 0.006 (a number) forces yes and is the champion; a
    #       printed row beside an unprinted one forces yes alone and takes the cell, both notes drawn
    S_CHANGE = G.fmt_num(abs(0.0059 - 0.006) / 0.006)
    cd, f, r = case("printed_base_dropobs_regression", ["vsix"],
                    [alt("dropobs_vsix_rank1", "vsix", "dropobs", "refit: drop obs 23 (influence rank 1)", 0.0059)])
    check("printed base (iii): a dropobs row over a base printed as a number forces yes and is the champion",
          f["dropobs_eligible"] == "yes" and r["basis"]["dropobs_eligible"] == "ledger: 1 dropobs row(s) over a printed reproducing base"
          and f["largest_dropobs_change"] == S_CHANGE and f["largest_dropobs_published_rounded"] == "0.006"
          and f["largest_dropobs_published_full"] == "0.006" and f["largest_dropobs_alternative_full"] == "0.0059"
          and not any(n.startswith("dropobs_eligible:") for n in r["notes"]) and not r.get("unprinted_candidates"),
          "%r %r %r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"], f["largest_dropobs_change"], r["notes"][:2]))
    rep = validate(cd)
    check("printed base (iii): the card passes C3 / S20 / S21",
          not rep.errors and not lines(rep, "C3") and not lines(rep, "S20 dropobs") and not lines(rep, "S21 dropobs")
          and not lines(rep, "S21 largest_dropobs"), "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:2]))
    rows_m = [alt("dropobs_v1_rank1", "v1", "dropobs", "refit: drop obs 17 (influence rank 1)", 0.52),
              alt("dropobs_vwords_rank1", "vwords", "dropobs", "refit: drop obs 23 (influence rank 1)", 0.98)]
    cd, f, r = case("printed_beside_unprinted_dropobs", ["v1", "vwords"], rows_m)
    check("printed base (iii): a printed row beside an unprinted one forces yes alone (the basis counts one), the printed row "
          "is the champion, the unprinted row named in the eligibility note and in the champion note",
          f["dropobs_eligible"] == "yes" and r["basis"]["dropobs_eligible"] == "ledger: 1 dropobs row(s) over a printed reproducing base"
          and f["largest_dropobs_change"] == G.fmt_num(abs(0.52 - 0.5) / 0.5) and f["largest_dropobs_published_rounded"] == "0.50"
          and UNPRINTED_NOTE % ("dropobs_eligible", 1, "dropobs", "vwords") in r["notes"]
          and any("the printed champion decides the cell: dropobs_vwords_rank1 (value vwords, change %s)" % W_CHANGE in n
                  for n in r["notes"]),
          "%r %r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"], r["notes"][:3]))
    check("run records (iii): a yes cell draws no run-record note (the champion and the candidates notes carry the rows)",
          not any(": no, while the ledger holds" in n for n in r["notes"]),
          repr([n for n in r["notes"] if ": no, while the ledger holds" in n]))
    check("printed base (iii): one predicate -- the forcing rows are the champion candidates (printed_base on each row's value)",
          pb is not None and [pb(V_[x][0], V_[x][1]) for x in ("v1", "vwords")] == [True, False],
          repr([pb(V_[x][0], V_[x][1]) for x in ("v1", "vwords")] if pb is not None else "absent"))
    rep = validate(cd)
    check("printed base (iii): C3 and S21 agree with the chain on the mixed card",
          not rep.errors and not lines(rep, "C3") and not lines(rep, "S21 dropobs") and not lines(rep, "S20 dropobs"),
          "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:2]))
    rebook(cd, "dropobs_eligible", "yes", "no")
    rep = validate(cd)
    check("printed base (iii): a card booking no beside a printed reproducing base is refused (the forcing rows counted)",
          any(e.startswith("S21 %s=no while the ledger holds %d %s row(s) over a printed reproducing base"
                           % ("dropobs_eligible", 1, "dropobs")) for e in rep.errors), "; ".join(rep.errors[:2]))
    # (iv) improvement rows over the unprinted base alone, no statement: improvement no with the row-naming basis, the
    #      dependants no by the requires-rule of WORKFLOW.md 7.2, the gains and the change cells blank
    rows_iv = [alt("multistart_vwords_10start", "vwords", "multistart", "10 dispersed starts", 0.98),
               alt("precision_vwords_x10", "vwords", "precision", "10x draws", 1.1),
               alt("reimpl_vwords", "vwords", "reimplementation", "vectorised loop", 1.0,
                   {"seconds": 2.5, "baseline_seconds": 40.0, "machine": "one node", "runs": 5, "statistic": "median"})]
    cd, f, r = case("unprinted_improvement_rows_silent", ["v1", "vwords"], rows_iv)
    check("printed base (iv): improvement rows over an unprinted base alone force nothing -- improvement no with the "
          "row-naming basis, the dependants no by the requires-rule of WORKFLOW.md 7.2, the gains and the change cells blank",
          f["improvement_eligible"] == "no"
          and r["basis"]["improvement_eligible"] == "ledger: 3 improvement-class row(s), none over a printed reproducing base "
                                                     "(vwords) (the WORKFLOW.md 7.2 rows: no otherwise)"
          and f["multistart_eligible"] == "no" and f["precision_eligible"] == "no"
          and r["basis"]["multistart_eligible"] == "ledger: improvement_eligible=no; the WORKFLOW.md 7.2 row requires "
                                                    "improvement_eligible=yes for multistart_eligible"
          and all(f[g] == "" for g in GAINS) and f["largest_multistart_change"] == "" and f["largest_precision_change"] == ""
          and UNPRINTED_NOTE % ("improvement_eligible", 3, "improvement-class", "vwords") in r["notes"]
          and [x["alternative_id"] for x in r.get("unprinted_candidates", [])] == ["multistart_vwords_10start", "precision_vwords_x10"],
          "%r %r gains=%r %r" % (f["improvement_eligible"], r["basis"]["improvement_eligible"], [f[g] for g in GAINS],
                                 r.get("unprinted_candidates")))
    # the run-record note (nothing is dropped):
    # a `no` cell over rows that carry measured runs names the rows, their count and the measured quantity
    SPEEDUP = G.fmt_num(40.0 / 2.5)
    M_CHANGE = G.fmt_num(abs(0.98 - 1.0) / abs(1.0))
    P_CHANGE = G.fmt_num(abs(1.1 - 1.0) / abs(1.0))
    check("run records (iv): improvement no over a timed reimplementation row names the row and its speedup; the "
          "multistart and precision no by the requires-rule name their records and changes",
          RUN_RECORD_NOTE % ("improvement_eligible", 1, "reimplementation / reformulation", " (1 timed)",
                             "reimpl_vwords (reimplementation, speedup %s)" % SPEEDUP) in r["notes"]
          and RUN_RECORD_NOTE % ("multistart_eligible", 1, "multistart", "",
                                 "multistart_vwords_10start (multistart, change %s)" % M_CHANGE) in r["notes"]
          and RUN_RECORD_NOTE % ("precision_eligible", 1, "precision", "",
                                 "precision_vwords_x10 (precision, change %s)" % P_CHANGE) in r["notes"]
          and not any(n.startswith("dropobs_eligible: no, while") for n in r["notes"]),
          repr([n for n in r["notes"] if ": no, while" in n]))
    rows_rr = [alt("reimpl_vwords_t%d" % k, "vwords", "reimplementation", "toy variant %d" % k, 1.0,
                   {"seconds": 8.0 / (k + 1), "baseline_seconds": 8.0, "machine": "one node", "runs": 3, "statistic": "median"})
               for k in range(7)] + [alt("reform_vwords_untimed", "vwords", "reformulation", "toy closed form", 1.0)]
    cd_rr, f_rr, r_rr = case("run_records_eight_rows", ["v1", "vwords"], rows_rr)
    want_rr = RUN_RECORD_NOTE % ("improvement_eligible", 8, "reimplementation / reformulation", " (7 timed)",
                                 ", ".join("reimpl_vwords_t%d (reimplementation, speedup %s)" % (k, G.fmt_num(8.0 / (8.0 / (k + 1))))
                                           for k in (6, 5, 4, 3, 2, 1)) + "; and %d more" % 2)
    check("run records: eight improvement rows over an unprinted base -- improvement no, the note counts eight (seven timed), "
          "lists the six largest speedups first and counts the remainder; the gains blank",
          f_rr["improvement_eligible"] == "no" and all(f_rr[g] == "" for g in GAINS) and want_rr in r_rr["notes"],
          repr([n for n in r_rr["notes"] if n.startswith("improvement_eligible")]))
    rep = validate(cd_rr)
    check("run records: the note is the sidecar's, not a validator error -- the chain-rendered card is accepted",
          not rep.errors, "; ".join(rep.errors[:2]))
    rep = validate(cd)
    check("printed base (iv): the validator accepts the card (no error)", not rep.errors and not lines(rep, "S20 improvement")
          and not lines(rep, "S21 improvement") and not lines(rep, "S21 multistart") and not lines(rep, "S21 precision"),
          "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:2]))
    rebook(cd, "improvement_eligible", "no", "yes")
    rep = validate(cd)
    check("printed base (iv): a card booking improvement yes over unprinted-only rows with no statement is refused, the class named",
          any(e.startswith("S21 %s=yes but the ledger's %d " % ("improvement_eligible", 3))
              and ("sit over no printed reproducing base (%d over a reproducing base that has no appearance stating a number: not "
                   "evidence of eligibility under the printed-champion rule)" % (3)) in e for e in rep.errors),
          "; ".join(rep.errors[:2]))
    # (v) a figure-element appearance reads as unprinted, the same as words (improvement yes by a multistart row
    #     over the printed v1)
    forcing_m = alt("multistart_v1_10start", "v1", "multistart", "10 dispersed starts", 0.5002)
    cd, f, r = case("figure_element_base_precision", ["v1", "vfig"],
                    [alt("precision_vfig_x10", "vfig", "precision", "10x draws", 0.54), forcing_m], F_IMP)
    check("printed base (v): a precision row over a figure element (an audit description stating no number) forces nothing -- "
          "no, the basis and the note naming the value",
          f["precision_eligible"] == "no" and f["largest_precision_change"] == "" and f["improvement_eligible"] == "yes"
          and r["basis"]["precision_eligible"] == "ledger: 1 precision row(s), none over a printed reproducing base (vfig) "
                                                   "(the WORKFLOW.md 7.2 rows: no otherwise)"
          and UNPRINTED_NOTE % ("precision_eligible", 1, "precision", "vfig") in r["notes"],
          "%r %r" % (f["precision_eligible"], r["basis"]["precision_eligible"]))
    rep = validate(cd)
    check("printed base (v): the validator accepts the card (S25 names the audit description; no error)",
          not rep.errors and not lines(rep, "S20 precision") and not lines(rep, "S21 precision")
          and any(w.startswith("S25 %d appearance is an audit description of a figure element (pixel read %d): '%s';"
                                 % (1, 1, "article_body_p5_1")) for w in rep.warnings),
          "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:3]))
    # a mixed ledger: an unprinted reproducing base beside a null base -- the basis names both classes, the notes too
    rows_x = [alt("dropobs_vwords_rank1", "vwords", "dropobs", "refit: drop obs 23 (influence rank 1)", 0.98),
              alt("dropobs_vnull_rank1", "vnull", "dropobs", "refit: drop obs 31 (influence rank 1)", 0.71)]
    cd, f, r = case("unprinted_beside_null_base", ["vwords", "vnull"], rows_x)
    check("printed base (mixed): an unprinted reproducing base beside a null base -- no, the basis naming the value and "
          "counting the other class, both notes drawn",
          f["dropobs_eligible"] == "no"
          and r["basis"]["dropobs_eligible"] == "ledger: 2 dropobs row(s), none over a printed reproducing base (vwords; 1 over "
                                                 "no reproduced value) (the WORKFLOW.md 7.2 rows: no otherwise)"
          and UNPRINTED_NOTE % ("dropobs_eligible", 1, "dropobs", "vwords") in r["notes"]
          and any(n.startswith("dropobs_eligible: 1 dropobs row(s) sit over a value that is no reproducing base (1 over no "
                               "reproduced value") for n in r["notes"]),
          "%r %r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"], r["notes"][:3]))
    rep = validate(cd)
    check("printed base (mixed): the validator accepts the derived no, both classes named on an info line, no error or warning",
          not rep.errors and not lines(rep, "S21 dropobs") and not lines(rep, "S20 dropobs")
          and any(i.startswith("S21 %s=no beside %d %s row(s), none over a printed reproducing base (%d over a "
                               "reproducing base that has no appearance stating a number, %d over no "
                               "reproducing base)" % ("dropobs_eligible", 2, "dropobs", 1, 1)) for i in rep.info),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S21 dropobs")[:1]))


def range_base_eligibility_selftest(root, check):
    """A range-valued base is no printed reproducing base (gen_database_md.printed_base): a value
    whose `reproduced` is an interval {min, max}, not a number (the README's `reproduced` row:
    a range only under true mathematical indeterminacy; REPRODUCED on the half-unit leg where
    the range contains the print at its printed precision) -- can fill no
    `largest_*_published_full` (the WORKFLOW.md 7.2 full-precision companion of
    `_published_rounded`), the reading largest_change already applies to a champion's base
    (is_num(base)); the rows over it force no `*_eligible` cell (a record, not evidence of
    eligibility). With no forcing row the cell is the findings statement of record, else no
    with a basis naming the rows in the class's own words (N over a range-valued base, the
    value ids). One fixture per shape, the chain function and the validator on each: (i)
    precision rows over a range-valued base whose print the range holds, improvement yes by a
    timed row over a base printed and reproduced as a number, no statement of the cell:
    precision no, the basis naming the class, the change cells blank, the note; the validator
    accepts the card the chain renders (an S21 note names the class) and refuses a card
    booking yes there (S21, the class named); (ii) the same beside a findings no: the statement
    agrees with the derivation and the contradiction error never fires; beside a findings yes:
    the statement fills nothing and is refused as contradicting the derivation; (iii) the controls the
    rule does not move: precision rows over a base printed and reproduced as a number
    force yes and carry the champion; a range-valued value with no exercise row moves no cell;
    a range-valued value booked DIFFERS (its print beyond the range) is no reproducing base at
    all; the predicate's table; the validator's S11 admits the range on an info line; no
    predicate of its own lives in the validator (it applies the chain function's)."""
    G = gen_database_md
    V = ledger_validate

    def alt(aid, vid, ex, variant, value, timed=None):
        row = dict(alternative_id=aid, value_id=vid, exercise=ex, variant=variant, value=value,
                   seconds=None, baseline_seconds=None, machine=None, runs=None, statistic=None)
        if timed:
            row.update(timed)
        return row

    def val(vid, label, reproduced, status=None, **kw):
        return R(vid, label, reproduced, status, log_checkable="no", logged="", **kw)

    def app(vid, section, page, seq, element, location, detail, published, inferential=()):
        return dict(appearance_id="article_%s_p%s_%d" % (section, page, seq), value_id=vid, doc="article",
                    section=section, page=page, seq=seq, element=element, location=location, detail=detail, published=published,
                    inferential=list(inferential))

    R_SIM, R_IDLE = {"min": 0.58, "max": 0.66}, {"min": 1.7, "max": 1.9}
    V_ = {"vnum": (val("vnum", "Table 1 col 1", 0.5),
                   [app("vnum", "body", "3", 1, "Table 1", "t1_r1_c1", "col 1", "0.50",
                        [{"stat": "SE", "printed": "(0.10)"}])]),
          "vsim": (val("vsim", "Table 2 col 1 (toy)", dict(R_SIM)),
                   [app("vsim", "body", "7", 1, "Table 2", "t2_r1_c1", "col 1", "0.62")]),
          "vfar": (val("vfar", "Table 2 col 2 (toy)", dict(R_SIM), "DIFFERS", vs_print_reason="MC-ERROR"),
                   [app("vfar", "body", "8", 1, "Table 2", "t2_r1_c2", "col 2", "0.71")]),
          "vidle": (val("vidle", "Table 2 col 3 (toy)", dict(R_IDLE), comparison_leg="recorded-status", comparison_class="recorded-status"),
                    [app("vidle", "body", "9", 1, "Table 2", "t2_r1_c3", "col 3", "1.8")]),
          "vind": (val("vind", "Table 2 col 4 (toy)", dict(R_SIM)),
                   [app("vind", "body", "10", 1, "Table 2", "t2_r1_c4", "col 4", "0.62")])}

    def case(name, vids, alts, findings=""):
        cd = os.path.join(root, name)
        os.makedirs(os.path.join(cd, "ledger"))
        os.makedirs(os.path.join(cd, "card"))
        values = [V_[x][0] for x in vids]
        apps = [a for x in vids for a in V_[x][1]]
        apps.sort(key=G.appearance_order)
        led = settle(dict(values=values, appearances=apps, alternatives=alts))
        with open(os.path.join(cd, "ledger", "ledger.json"), "w", encoding="utf-8") as f:
            json.dump(led, f, indent=1)
        with open(os.path.join(cd, "card", "findings.md"), "w", encoding="utf-8") as f:
            f.write(findings)
        fields, rep = G.derive(cd)
        with open(os.path.join(cd, "card", "database.md"), "w", encoding="utf-8") as f:
            f.write(G.render(fields))
        return cd, fields, rep

    def lines(rep, prefix):
        return [x for x in rep.errors + rep.warnings if x.startswith(prefix)]

    def rebook(cd, field, old, new):
        db = os.path.join(cd, "card", "database.md")
        with open(db, encoding="utf-8") as fh:
            text = fh.read()
        with open(db, "w", encoding="utf-8") as fh:
            fh.write(text.replace("| %s | %s |" % (field, old), "| %s | %s |" % (field, new)))

    PREC = ("largest_precision_change", "largest_precision_published_rounded", "largest_precision_published_inferential",
            "largest_precision_published_full", "largest_precision_alternative_full")
    RANGE_NOTE = "%s: %d %s row(s) vary a range-valued base (reproduced an interval, not a number); records of the runs, not evidence of eligibility under the printed-champion rule: %s"
    RANGE_CLASS = "%d over a range-valued base (reproduced an interval, not a number)"
    TIMED = alt("reimpl_vnum", "vnum", "reimplementation", "vectorised loop", 0.5,
                {"seconds": 2.5, "baseline_seconds": 40.0, "machine": "one node", "runs": 5, "statistic": "median"})
    rows_sim = [TIMED,
                alt("precision_vsim_x10", "vsim", "precision", "10x toy draws", 0.64),
                alt("precision_vsim_x100", "vsim", "precision", "100x toy draws", 0.61)]

    # 0. the predicate's table: a range-valued base is no printed reproducing base, whatever its print; it stays a
    #    reproducing base (the Summary's envelope class and the base an exercise may vary are untouched)
    pb = getattr(G, "printed_base", None)
    check("range base: the chain function defines %s and %s" % ("printed_base", "reproducing_base"), pb is not None
          and getattr(G, "reproducing_base", None) is not None, "absent")
    if pb is not None:
        table = [("vsim", False, True, "a range-valued base whose print the range holds: reproducing_base True, printed_base False"),
                 ("vfar", False, False, "a range-valued value booked DIFFERS (the print beyond the range): no base"),
                 ("vind", False, True, "a second range-valued base holding its print reads the same: reproducing_base True, printed_base False"),
                 ("vnum", True, True, "a base printed and reproduced as a number: a printed reproducing base")]
        for vid, want_printed, want_base, label in table:
            got = (pb(V_[vid][0], V_[vid][1]), G.reproducing_base(V_[vid][0], V_[vid][1]))
            check("range base: %s -> printed_base %r, reproducing_base %r" % (label, want_printed, want_base),
                  got == (want_printed, want_base), repr(got))
        check("range base: a range-valued value with no appearance at all -> printed_base False, reproducing_base True",
              (pb(V_["vidle"][0], []), G.reproducing_base(V_["vidle"][0], [])) == (False, True),
              repr((pb(V_["vidle"][0], []), G.reproducing_base(V_["vidle"][0], []))))

    # (i) precision rows over the range-valued base, improvement yes by the timed row over the numeric base, no
    #     statement of the cell: precision no with the class-naming basis, the change cells blank, the note
    cd, f, r = case("range_base_precision_silent", ["vnum", "vsim"], rows_sim)
    want_basis = ("ledger: %d %s row(s), none over a printed reproducing base (%d over a range-valued base: %s) "
                  "(the WORKFLOW.md 7.2 rows: no otherwise)" % (2, "precision", 2, "vsim"))
    check("range base (i): precision rows over a range-valued base force nothing -- precision no, the basis naming the "
          "class and the value, every largest_precision cell blank",
          f["precision_eligible"] == "no" and r["basis"]["precision_eligible"] == want_basis and all(f[c] == "" for c in PREC),
          "%r %r %r" % (f["precision_eligible"], r["basis"]["precision_eligible"], [f[c] for c in PREC]))
    check("range base (i): improvement yes by the one timed row over the numeric base alone (the basis counts one), the "
          "range rows named in both eligibility notes",
          f["improvement_eligible"] == "yes"
          and r["basis"]["improvement_eligible"] == "ledger: 1 improvement-class row(s) over a printed reproducing base"
          and RANGE_NOTE % ("precision_eligible", 2, "precision", "vsim") in r["notes"]
          and RANGE_NOTE % ("improvement_eligible", 2, "improvement-class", "vsim") in r["notes"]
          and not any("no appearance stating a number" in n and n.startswith(("precision_eligible", "improvement_eligible"))
                      for n in r["notes"]),
          "%r %r %r" % (f["improvement_eligible"], r["basis"]["improvement_eligible"],
                        [n[:90] for n in r["notes"] if n.startswith(("precision_eligible", "improvement_eligible"))]))
    check("range base (i): the two rows stay listed (the run-record note carries both ids)",
          any(n.startswith("%s: no, while the ledger holds %d %s row(s)" % ("precision_eligible", 2, "precision")) and "precision_vsim_x10" in n
              and "precision_vsim_x100" in n for n in r["notes"]),
          repr([n[:90] for n in r["notes"] if n.startswith("precision_eligible: no,")]))
    rep = validate(cd)
    check("range base (i): the validator accepts the card the chain renders (no error; one S21 info line with the class words; "
          "the blank change cell read by C5 as unbooked)",
          not rep.errors and not lines(rep, "S20 precision_eligible") and not lines(rep, "S21 precision_eligible")
          and any(i.startswith("S21 %s=no beside %d %s row(s), none over a printed reproducing base (%d over a range-valued base "
                               "(reproduced an interval, not a number))" % ("precision_eligible", 2, "precision", 2)) for i in rep.info)
          and any(i.startswith("%s %s not booked" % ("C5", "largest_precision_change")) for i in rep.info),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S2")[:2]) or "; ".join(x for x in rep.info if "precision" in x)[:300])
    check("range base (i): the validator's S11 admits the range (the README's indeterminacy clause) on an info line -- "
          "no S11 error or warning on the case",
          not lines(rep, "S11") and any(i.startswith("S11 value 'vsim' reproduced is a range") for i in rep.info),
          "; ".join(lines(rep, "S11")[:2]) or "no S11 info line")
    rebook(cd, "precision_eligible", "no", "yes")
    rep = validate(cd)
    check("range base (i): a card booking precision yes over the range-valued rows with no statement is refused, the class named",
          any(e.startswith("S21 %s=yes but the ledger's %d %s row(s) sit over no printed reproducing base (%s: not evidence of "
                           "eligibility under the printed-champion rule)" % ("precision_eligible", 2, "precision", RANGE_CLASS % 2))
              for e in rep.errors),
          "; ".join(rep.errors[:2]) or "no error")
    # (ii) the same ledger beside a findings no: the statement agrees with the ledger's no (the basis naming the
    #      class); beside a findings yes: the statement fills nothing and contradicts the derivation
    F_NO = "- **%s**: no -- the toy moment comes out as a range, never as one number; retired\n" % "precision_eligible"
    cd, f, r = case("range_base_precision_stated_no", ["vnum", "vsim"], rows_sim, F_NO)
    check("range base (ii): a findings no beside the range-valued rows agrees with the ledger's no, the basis naming the "
          "class; no note on the statement",
          f["precision_eligible"] == "no" and r["basis"]["precision_eligible"] == want_basis
          and not any(n.startswith("precision_eligible: findings.md states") or ("ledger taken" in n and n.startswith("precision_eligible"))
                      for n in r["notes"]),
          "%r %r %r" % (f["precision_eligible"], r["basis"]["precision_eligible"],
                        [n[:90] for n in r["notes"] if n.startswith("precision_eligible")]))
    rep = validate(cd)
    check("range base (ii): validate() on the agreeing no -- no error, no warning on the cell, the contradiction error "
          "never fires",
          not rep.errors and not lines(rep, "S21 precision_eligible") and not lines(rep, "S20 precision_eligible")
          and not any("the statement contradicts the ledger" in e for e in rep.errors),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S21 precision")[:1]))
    F_YES = "- **%s**: yes -- owed: a seeded toy run is still to be made\n" % "precision_eligible"
    cd, f, r = case("range_base_precision_stated_yes", ["vnum", "vsim"], rows_sim, F_YES)
    check("range base (ii): a findings yes beside the range-valued rows fills nothing -- no from the ledger, the change cell "
          "blank, the statement noted",
          f["precision_eligible"] == "no" and f["largest_precision_change"] == ""
          and r["basis"]["precision_eligible"] == want_basis
          and any(n.startswith("precision_eligible: findings.md states yes while the ledger holds no precision row over a "
                               "printed reproducing base") for n in r["notes"]),
          "%r %r %r" % (f["precision_eligible"], f["largest_precision_change"], r["basis"]["precision_eligible"]))
    rep = validate(cd)
    check("range base (ii): the validator names the statement of yes as contradicting the derivation (an error)",
          any(e.startswith("S21 precision_eligible booked 'no' (ledger-derived) but findings.md L1 states 'yes'") for e in rep.errors)
          and not lines(rep, "S20 precision"),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S20 precision")[:1]) or "no S21 line")
    # (iii) the controls the rule does not move
    N_CHANGE = G.fmt_num(abs(0.48 - 0.5) / 0.5)
    cd, f, r = case("numeric_base_precision_control", ["vnum"],
                    [TIMED, alt("precision_vnum_x10", "vnum", "precision", "10x toy draws", 0.48)])
    check("range base (iii): a precision row over a base printed and reproduced as a number forces yes and carries the "
          "champion",
          f["precision_eligible"] == "yes" and r["basis"]["precision_eligible"] == "ledger: %d %s row(s) over a printed reproducing base" % (1, "precision")
          and f["largest_precision_change"] == N_CHANGE and f["largest_precision_published_rounded"] == "0.50"
          and f["largest_precision_published_full"] == G.fmt_num(0.5) and f["largest_precision_alternative_full"] == "0.48"
          and not any(n.startswith("precision_eligible:") for n in r["notes"]),
          "%r %r %r" % (f["precision_eligible"], r["basis"]["precision_eligible"], [f[c] for c in PREC]))
    rep = validate(cd)
    check("range base (iii): the numeric control's card passes C5 / S20 / S21",
          not rep.errors and not lines(rep, "C5") and not lines(rep, "S20 precision") and not lines(rep, "S21 precision")
          and not lines(rep, "S21 largest_precision"), "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:2]))
    cd0, f0, r0 = case("range_value_no_rows_reference", ["vnum"], [TIMED])
    cd, f, r = case("range_value_no_rows_control", ["vnum", "vidle"], [TIMED])
    moved = sorted(k for k in f if f[k] != f0.get(k))
    check("range base (iii): a range-valued value no exercise row varies moves no derived cell (the card equals the card "
          "without the value)", not moved and f["precision_eligible"] == "no"
          and r["basis"]["precision_eligible"] == "ledger: no %s rows (the WORKFLOW.md 7.2 rows: no otherwise)" % "precision",
          "%r %r" % (moved, r["basis"]["precision_eligible"]))
    rep = validate(cd)
    check("range base (iii): the no-rows control's card is clean on the eligibility cells",
          not rep.errors and not lines(rep, "S20 precision") and not lines(rep, "S21 precision"),
          "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:2]))
    cd, f, r = case("range_base_print_outside_control", ["vnum", "vfar"],
                    [TIMED, alt("precision_vfar_x10", "vfar", "precision", "10x toy draws", 0.6)])
    check("range base (iii): a precision row over a range-valued value whose print the range misses sits over no "
          "reproducing base at all (a DIFFERS value) -- no, the differs class named, not the range class",
          f["precision_eligible"] == "no" and f["largest_precision_change"] == ""
          and r["basis"]["precision_eligible"] == ("ledger: %d %s row(s), none over a reproducing base (%d over a value whose "
                                                   "reproduction differs from its print) (the WORKFLOW.md 7.2 rows: no otherwise)"
                                                   % (1, "precision", 1))
          and not any("range-valued" in n and n.startswith("precision_eligible") for n in r["notes"])
          and f["earliest_rundifference"] == "body",
          "%r %r %r" % (f["precision_eligible"], r["basis"]["precision_eligible"], f["earliest_rundifference"]))
    rep = validate(cd)
    check("range base (iii): the outside-print control's card draws the differs-class S21 info line, never the range words",
          not rep.errors and not any("range-valued" in x for x in rep.errors + rep.warnings + list(rep.info) if "precision_eligible" in x)
          and any(i.startswith("S21 %s=no beside %d %s row(s), none over a printed reproducing base (%d over no reproducing base)"
                               % ("precision_eligible", 1, "precision", 1)) for i in rep.info),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S21 precision")[:1]) or "no S21 line")
    # the one reader: no copy of the predicate lives in the validator; _chain_printed_base applies the chain
    # function's (CHAIN_GEN_ATTRS names it), so both give one verdict per value
    reader = getattr(V, "_chain_printed_base", None)
    check("range base: one predicate, %s, which %s hands to the validator -- the same verdict per fixture value from "
          "both" % ("printed_base", "_chain_printed_base"),
          pb is not None and reader is not None and not hasattr(V, "printed_base") and "printed_base" in getattr(V, "CHAIN_GEN_ATTRS", ())
          and all(reader(G, V_[x][0], V_[x][1]) is pb(V_[x][0], V_[x][1]) for x in ("vsim", "vfar", "vnum"))
          and reader(G, V_["vidle"][0], []) is pb(V_["vidle"][0], []) is False,
          "absent" if reader is None or pb is None else repr([(reader(G, V_[x][0], V_[x][1]), pb(V_[x][0], V_[x][1])) for x in ("vsim", "vfar", "vnum")]))


def eligibility_selftest(root, check):
    """The `*_eligible` cells (gen_database_md.derive; WORKFLOW.md 5b step 1 and
    the WORKFLOW.md 7.2 rows): a judgement of THIS audit -- "we can reproduce" a value the
    exercise applies to -- never a record of whether the exercise ran, and
    derived from the ledger alone (WORKFLOW.md 7.2: a findings statement of the
    call is the cross-check and fills no cell). One fixture per shape, the chain
    function and the validator on each: the flag yes with no rows (no, the
    statement noted as filling nothing; the validator names the contradiction),
    the flag no with no rows (no, nothing owed), rows over a reproducing base
    (yes, derived from the rows, over a findings no: the statement contradicts
    the ledger), rows over a value with no port value beside a findings no (no;
    the statement agrees), the same rows with findings.md silent (no: not
    evidence of eligibility; a booked yes differs from the derivation), the same
    rows beside a findings yes (no; the statement contradicts the derivation),
    no rows and no call (no), the improvement gains with no runtime record (the
    sentinel 1 beside a forcing row, blank where improvement is no), precision
    rows over a reproducing base forcing yes with the
    improvement cell following, and rows over a value whose
    status is DIFFERS: no reproducing base, so not evidence of eligibility (the
    three findings shapes as for a null base) and never the champion
    (largest_change and largest_gain skip them; a REPRODUCED value on any leg, a
    range containing its print among them, stays a base: reproducing_base's table,
    which reads the status and nothing else)."""
    G = gen_database_md

    def alt(aid, vid, ex, variant, value):
        return dict(alternative_id=aid, value_id=vid, exercise=ex, variant=variant, value=value,
                    seconds=None, baseline_seconds=None, machine=None, runs=None, statistic=None)

    def case(name, alts, findings, null_base=False, differs_base=False, starred_base=False):
        cd = os.path.join(root, name)
        os.makedirs(os.path.join(cd, "ledger"))
        os.makedirs(os.path.join(cd, "card"))
        values = [R("v1", "Table 1 col 1", 0.5, log_checkable="no", logged="")]
        apps = [dict(appearance_id="article_body_p3_1", value_id="v1", doc="article", section="body",
                     page="3", seq=1, element="Table 1", location="t1_r1_c1", detail="col 1", published="0.50",
                     inferential=[{"stat": "SE", "printed": "(0.10)"}])]
        if differs_base:
            # a value the port reproduces DIFFERENTLY from its print (0.9 against 0.50): a
            # run-difference member, no reproducing base
            values.append(R("v3", "Table 1 col 3", 0.9, "DIFFERS", log_checkable="no", logged=""))
            apps.append(dict(appearance_id="article_body_p3_%d" % (len(apps) + 1), value_id="v3",
                             doc="article", section="body", page="3", seq=len(apps) + 1, element="Table 1",
                             location="t1_r1_c3", detail="col 3", published="0.50", inferential=[]))
        if starred_base:
            # a value whose only print is starred (nothing compared: verified, not compared
            # under 7.1): a reproducing base -- no appearance contradicts it
            values.append(R("v4", "Table 1 col 4", 0.3, log_checkable="no", logged=""))
            apps.append(dict(appearance_id="article_body_p3_%d" % (len(apps) + 1), value_id="v4",
                             doc="article", section="body", page="3", seq=len(apps) + 1, element="Table 1",
                             location="t1_r1_c4", detail="col 4", published="0.30***", inferential=[]))
        if null_base:
            values.append(R("v2", "Table 1 col 2", None, "IN-PROGRESS"))
            apps.append(dict(appearance_id="article_body_p3_%d" % (len(apps) + 1), value_id="v2",
                             doc="article", section="body", page="3", seq=len(apps) + 1, element="Table 1",
                             location="t1_r1_c2", detail="col 2", published="0.70", inferential=[]))
        led = settle(dict(values=values, appearances=apps, alternatives=alts))
        with open(os.path.join(cd, "ledger", "ledger.json"), "w", encoding="utf-8") as f:
            json.dump(led, f, indent=1)
        with open(os.path.join(cd, "card", "findings.md"), "w", encoding="utf-8") as f:
            f.write(findings)
        fields, rep = G.derive(cd)
        with open(os.path.join(cd, "card", "database.md"), "w", encoding="utf-8") as f:
            f.write(G.render(fields))
        return cd, fields, rep

    def lines(rep, prefix):
        return [x for x in rep.errors + rep.warnings if x.startswith(prefix)]

    F_YES = ("- **dropobs_eligible**: yes -- a reproduced point estimate with its printed standard "
             "error; the drop-one refits are owed\n")
    F_NO = "- **dropobs_eligible**: no -- no reproduced point estimate carries an independent unit\n"
    GAINS = ("largest_reimplementation_gain", "largest_reimplementation_baseline",
             "largest_reformulation_gain", "largest_reformulation_baseline")

    # 1. the flag yes with no rows: no (the ledger's: no row over a printed reproducing base), the
    #    change cell blank, the statement noted as filling nothing; the validator names the contradiction
    cd, f, r = case("flag_yes_no_rows", [], F_YES)
    check("eligibility: the flag yes with no rows is no from the ledger, the change cell blank, the statement noted",
          f["dropobs_eligible"] == "no" and r["basis"]["dropobs_eligible"].startswith("ledger: no dropobs rows")
          and f["largest_dropobs_change"] == ""
          and any(n.startswith("dropobs_eligible: findings.md states yes while the ledger holds no dropobs row over a "
                               "printed reproducing base: the statement fills no cell") for n in r["notes"]),
          "%r %r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"], r["notes"][:3]))
    rep = validate(cd)
    check("eligibility: the validator names the statement as contradicting the derivation (an error)",
          any(e.startswith("S21 dropobs_eligible booked 'no' (ledger-derived) but findings.md L1 states 'yes'")
              for e in rep.errors) and not lines(rep, "S20 dropobs"),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S20 dropobs")[:1]))
    # 2. the flag no with no rows: no, nothing owed
    cd, f, r = case("flag_no_no_rows", [], F_NO)
    check("eligibility: the flag no with no rows is no from the ledger (the statement agrees)",
          f["dropobs_eligible"] == "no" and r["basis"]["dropobs_eligible"].startswith("ledger: no dropobs rows")
          and not any(n.startswith("dropobs_eligible: findings.md states") for n in r["notes"]),
          "%r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"]))
    rep = validate(cd)
    check("eligibility: the flag no with no rows draws no line", not rep.errors
          and not lines(rep, "S20 dropobs_eligible") and not lines(rep, "S21 dropobs_eligible"),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S2")[:1]))
    # 3. rows over a reproduced base force yes over a findings no
    rows = [alt("dropobs_v1_rank1", "v1", "dropobs", "refit: drop obs 1 (influence rank 1)", 0.52),
            alt("dropobs_v1_rank2", "v1", "dropobs", "refit: drop obs 2 (influence rank 2)", 0.49)]
    cd, f, r = case("rows_over_base", rows, F_NO)
    check("eligibility: rows over a reproducing base force yes over a findings no (ledger taken, noted)",
          f["dropobs_eligible"] == "yes" and r["basis"]["dropobs_eligible"] == "ledger: 2 dropobs row(s) over a printed reproducing base"
          and f["largest_dropobs_change"] == G.fmt_num(abs(0.52 - 0.5) / 0.5)
          and any(n.startswith("dropobs_eligible: ledger derives 'yes'") and "ledger taken" in n for n in r["notes"]),
          "%r %r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"], r["notes"][:2]))
    rep = validate(cd)
    check("eligibility: the findings no contradicts the ledger's yes (an error)",
          any(e.startswith("S21 dropobs_eligible booked 'yes' (ledger-derived) but findings.md") for e in rep.errors),
          "; ".join(rep.errors[:2]))
    # 4. rows over a value with NO reproduced base beside a findings no: no, the statement agreeing
    rows2 = [alt("dropobs_v2_rank1", "v2", "dropobs", "refit: drop obs 1 (influence rank 1)", 0.71)]
    cd, f, r = case("unreproduced_base_flag_no", rows2, F_NO, null_base=True)
    check("eligibility: rows over no reproduced base beside a findings no: no from the ledger, the statement agreeing",
          f["dropobs_eligible"] == "no" and r["basis"]["dropobs_eligible"].startswith("ledger: 1 dropobs row(s), none over a "
                                                                                     "reproducing base (1 over no reproduced value)")
          and f["largest_dropobs_change"] == "",
          "%r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"]))
    rep = validate(cd)
    check("eligibility: the agreeing no draws no error and no warning on the cell",
          not rep.errors and not lines(rep, "S21 dropobs") and not lines(rep, "S20 dropobs"),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S21 dropobs")[:1]))
    # 5. the same rows with findings.md silent: not evidence; a booked yes has no basis
    cd, f, r = case("unreproduced_base_silent", rows2, "", null_base=True)
    check("eligibility: rows over no reproduced base with findings.md silent: no, not evidence (noted)",
          f["dropobs_eligible"] == "no" and r["basis"]["dropobs_eligible"].startswith("ledger")
          and "none over a reproducing base (1 over no reproduced value)" in r["basis"]["dropobs_eligible"]
          and any("not evidence of eligibility" in n for n in r["notes"]),
          "%r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"]))
    rep = validate(cd)
    check("eligibility: the derived no over base-less rows draws no error and no warning (an info line names the rows)",
          not rep.errors and not lines(rep, "S21 dropobs") and not lines(rep, "S20 dropobs")
          and any(i.startswith("S21 dropobs_eligible=no beside 1 dropobs row(s), none over a printed reproducing base")
                  for i in rep.info),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S21 dropobs")[:1]))
    db = os.path.join(cd, "card", "database.md")
    with open(db, encoding="utf-8") as fh:
        text = fh.read()
    with open(db, "w", encoding="utf-8") as fh:
        fh.write(text.replace("| dropobs_eligible | no |", "| dropobs_eligible | yes |"))
    rep = validate(cd)
    check("eligibility: a booked yes over base-less rows with no call differs from the derivation (the rows are not evidence)",
          any(e.startswith("S21 dropobs_eligible=yes but the ledger's 1 dropobs row(s) sit over no reproducing base")
              for e in rep.errors), "; ".join(rep.errors[:2]))
    # 6. the same rows beside a findings yes: no from the ledger, the statement noted; the validator names
    #    the contradiction
    cd, f, r = case("unreproduced_base_flag_yes", rows2, F_YES, null_base=True)
    check("eligibility: rows over no reproduced base beside a findings yes: no from the ledger, the statement noted",
          f["dropobs_eligible"] == "no" and r["basis"]["dropobs_eligible"].startswith("ledger")
          and f["largest_dropobs_change"] == ""
          and any(n.startswith("dropobs_eligible: findings.md states yes while the ledger holds no dropobs row over a "
                               "printed reproducing base") for n in r["notes"]),
          "%r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"]))
    rep = validate(cd)
    check("eligibility: the statement of yes over base-less rows contradicts the derivation (an error)",
          any(e.startswith("S21 dropobs_eligible booked 'no' (ledger-derived) but findings.md L1 states 'yes'") for e in rep.errors),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S20 dropobs")[:1]))
    # 6b. the judgement is the statement of record -- a deliberately marked line --
    #     never a mention inside prose: the parenthetical "(requires `dropobs_eligible =
    #     yes`)" states nothing, so with no rows the cell is no by absence; the four
    #     marked shapes (a table row, a bare name opening the line, a back-quoted name,
    #     a bold name) each state it, and the chain function's reader is the
    #     validator's (one reader, asserted line for line)
    MENTION = ("The multistart leg is out of scope (it requires `dropobs_eligible = yes`) and the "
               "eligibility rule (a) applies.\n")
    cd, f, r = case("mention_is_no_statement", [], MENTION)
    check("eligibility: a mention inside prose is not a statement of record (no by absence, no statement noted)",
          f["dropobs_eligible"] == "no" and r["basis"]["dropobs_eligible"].startswith("ledger: no dropobs rows")
          and not any(n.startswith("dropobs_eligible: findings.md states") for n in r["notes"]),
          "%r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"]))
    # a statement is anchored at the start of its clause -- the line's start (after a
    # bullet, a list number, a heading marker or a table cell), after a label's colon, a
    # semicolon or a dash -- never inside prose: the three mention shapes state nothing
    for tag, text in (("requires-quoted", "The multistart leg is out of scope because it requires "
                                          "`dropobs_eligible` = yes and we have none.\n"),
                      ("requires-bold", "The refits are owed only where the archive requires "
                                        "**dropobs_eligible**: yes, which does not hold here.\n"),
                      ("so-quoted", "The estimate has no independent unit, so `dropobs_eligible` = no "
                                    "is booked downstream.\n")):
        cd, f, r = case("mention_" + tag, [], text)
        check("eligibility: a prose mention (%s) is not a statement of record" % tag,
              f["dropobs_eligible"] == "no" and r["basis"]["dropobs_eligible"].startswith("ledger"),
              "%r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"]))
    # every marked name on a line is a statement once the first is anchored, each value
    # bounded at the next separator (a semicolon or the next marked name): the live shape
    # of a four-call line
    MULTI = ("Eligibility under rule (a): `improvement_eligible`=yes and `precision_eligible`=yes "
             "(reproduced reported values rest on a simulated-moment stack); `multistart_eligible`=no "
             "(re-estimation not reproduced); `dropobs_eligible`=no (moments from confidential data).\n")
    cd, f, r = case("multi_statement_line", [], MULTI)
    _rec4, _, _ = G.record_of_statements(G.statements_of_record(MULTI), G.clean_statement)
    check("eligibility: four calls on one line each read, the values bounded at the next separator (the record; the "
          "cells stay the ledger's no, the two yes calls noted)",
          {k: v[0] for k, v in _rec4.items()} == {"improvement_eligible": "yes", "precision_eligible": "yes",
                                                  "multistart_eligible": "no", "dropobs_eligible": "no"}
          and (f["improvement_eligible"], f["precision_eligible"], f["multistart_eligible"], f["dropobs_eligible"])
          == ("no", "no", "no", "no")
          and any(n.startswith("improvement_eligible: findings.md states yes") for n in r["notes"])
          and any(n.startswith("precision_eligible: findings.md states yes") for n in r["notes"]),
          "%r %r" % ({k: v[0] for k, v in _rec4.items()}, [(k, f[k]) for k in ("improvement_eligible", "precision_eligible",
                                                                              "multistart_eligible", "dropobs_eligible")]))
    # two live mention shapes a bare name makes: after a label's colon inside a paraphrase of
    # the WORKFLOW.md 7.2 rows, and after "scoped to"; and a marked name after "require" inside the
    # value of a preceding statement -- none states anything, while the calls before them do
    reader0 = getattr(G, "statements_of_record", None)
    for tag, text, want in (("paraphrase", "`dropobs_eligible`, `improvement_eligible` are left **blank**. Under WORKFLOW.md 7.2 "
                                           "(dropobs: runnable code), L90 (multistart: improvement_eligible=yes and a reproduced "
                                           "point estimate) and L92 (precision: improvement_eligible=yes and a reproduced value)\n", []),
                            ("scoped-to", "- **largest_reimplementation_gain**: blank \u2014 scoped to improvement_eligible=yes.\n"
                                          "- **multistart_eligible**: no \u2014 requires improvement_eligible=yes.\n",
                             [("largest_reimplementation_gain", "blank"), ("multistart_eligible", "no")]),
                            ("require-in-value", "- Eligibility under rule (a) (data in hand): `dropobs_eligible` = **yes** -- t3 "
                                                 "reproduces; `improvement_eligible` = **no** -- every value is an OLS fit; "
                                                 "`multistart_eligible` = **no** and `precision_eligible` = **no** (both require "
                                                 "`improvement_eligible` = yes).\n",
                             [("dropobs_eligible", "yes"), ("improvement_eligible", "no"), ("multistart_eligible", "no"),
                              ("precision_eligible", "no")])):
        got = [(k, G.clean_statement(k, raw) if k.endswith("_eligible") else raw.split()[0]) for _, k, raw, _ in reader0(text)] if reader0 is not None else None
        check("eligibility: the reader on the %s shape reads %s" % (tag, "nothing" if not want else "the calls and not the mention"),
              got == want, "got %r" % (got,))
    if reader0 is not None:
        got = [(k, raw.strip()[:12]) for _, k, raw, _ in reader0(MULTI)]
        check("eligibility: the reader returns the four statements of the line in order, each value cut",
              [k for k, _ in got] == ["improvement_eligible", "precision_eligible", "multistart_eligible",
                                      "dropobs_eligible"] and all(v.startswith(("yes", "no")) for _, v in got)
              and not any("`" in v for _, v in got), "%r" % got)
        # heading forms, a fenced code block and an indented block
        got = [(k, raw.strip()[:3]) for _, k, raw, _ in reader0("### **dropobs_eligible**: no\n## precision_eligible: yes\n"
                                                                   "```\nmultistart_eligible: yes\n```\n    improvement_eligible: yes\n")]
        check("eligibility: a heading statement is read (bold or bare); a fenced or indented block is not",
              got == [("dropobs_eligible", "no"), ("precision_eligible", "yes")], "%r" % got)
        # the commonest marked shapes of a findings card: the bold spanning name and value at a
        # bullet or a line's start, a marked name after a bold label's closing sentence, and a
        # run of names sharing one operator (one value for all, or one value each)
        for tag, text, want in (("bold-spanning", "- **dropobs_eligible: yes** (WORKFLOW.md 7.2). The scripts run to completion; "
                                                  "`v2_a` reproduces.\n", [("dropobs_eligible", "yes")]),
                                ("bold-spanning-at-start", "**dropobs_eligible: yes.** Both conditions hold. "
                                                           "(i) Runnable code: the two legs exit 0.\n", [("dropobs_eligible", "yes")]),
                                ("after-a-label-sentence", "**Booked (WORKFLOW.md 7.2; rule (a)).** "
                                                           "`dropobs_eligible` = yes: the reported means are point estimates.\n",
                                 [("dropobs_eligible", "yes")]),
                                ("slash-run", "- `dropobs_eligible` / `improvement_eligible` / `multistart_eligible` / "
                                              "`precision_eligible`: no -- no value is reproduced (rule (a)).\n",
                                 [("dropobs_eligible", "no"), ("improvement_eligible", "no"), ("multistart_eligible", "no"),
                                  ("precision_eligible", "no")]),
                                ("comma-run-in-bold", "**Eligibility booked: `dropobs_eligible`, `improvement_eligible`, "
                                                      "`multistart_eligible`, `precision_eligible` = `no`.** No value of the toy case "
                                                      "is reproduced.\n",
                                 [("dropobs_eligible", "no"), ("improvement_eligible", "no"), ("multistart_eligible", "no"),
                                  ("precision_eligible", "no")]),
                                ("run-one-value-each", "- **multistart_eligible** / **precision_eligible**: `no` / `yes` \u2014 WORKFLOW.md 7.2 "
                                                       "scopes both to `improvement_eligible=yes`.\n",
                                 [("multistart_eligible", "no"), ("precision_eligible", "yes")]),
                                ("after-an-opening-parenthesis", "By the WORKFLOW.md 7.2 definitions (`dropobs_eligible` = yes requires "
                                                                 "a reproduced value) no cell is booked yet.\n", [])):
            got = [(k, G.clean_statement(k, raw)) for _, k, raw, _ in reader0(text)]
            check("eligibility: the reader on the %s shape reads %s" % (tag, "nothing" if not want else
                  ("each name of the run" if "run" in tag else "the statement")), got == want, "got %r" % (got,))
        # the bold wrapping a back-quoted name and its value, at a bullet or a line's start;
        # and a run of names after a word ("the database row carries `a`, `b` and `c`: no")
        # is a mention like any other
        for tag, text, want in (("bold-wrapped-quoted", "- **`improvement_eligible` = no**, and hence `multistart_eligible` = "
                                                        "`precision_eligible` = `no`. Nothing in the toy case is optimized.\n",
                                 [("improvement_eligible", "no")]),
                                ("bold-wrapped-quoted-at-start", "**`dropobs_eligible`: yes.** Tables 1 and 2 are least-squares fits "
                                                                 "clustered by unit (40 clusters).\n", [("dropobs_eligible", "yes")]),
                                ("run-after-a-word", "- The row carries `dropobs_eligible`, `improvement_eligible`, "
                                                     "`multistart_eligible` and `precision_eligible`: no; every measurement column "
                                                     "is blank.\n", [])):
            got = [(k, G.clean_statement(k, raw)) for _, k, raw, _ in reader0(text)]
            check("eligibility: the reader on the %s shape reads %s" % (tag, "nothing" if not want else "the statement"),
                  got == want, "got %r" % (got,))
        # string-valued cells on a multi-statement line (the marked shapes): a value ends before
        # the joint that introduces the next statement, a `_published_inferential` value keeps
        # its semicolons and ends at the next statement or the line, the last value of a line
        # ends at the sentence end, a printed string keeps its stars and loses its quotes
        for tag, text, want in (("comma-joined-strings", "- Cells carried to `card/database.md`: `earliest_nonrunnable` = body, "
                                                         "`largest_dropobs_published_inferential` = SE=(.0123), `largest_dropobs_published_rounded` "
                                                         "= \u2212.0400. `declares_runnable` stays `no` (WORKFLOW.md 7.2) and the four "
                                                         "`*_eligible` cells stand.\n",
                                 [("earliest_nonrunnable", "body"), ("largest_dropobs_published_inferential", "SE=(.0123)"),
                                  ("largest_dropobs_published_rounded", "\u2212.0400")]),
                                ("inferential-semicolons", "- **largest_dropobs_published_inferential**: SE=(.210); Unit cluster SE=(.180) "
                                                           "\u2014 Table 2 prints two standard errors beneath the column (3) coefficient "
                                                           ".512 (row \"SE\", robust, (.210); row \"Unit cluster SE\", "
                                                           "(.180)); both are carried.\n",
                                 [("largest_dropobs_published_inferential", "SE=(.210); Unit cluster SE=(.180)")]),
                                ("inferential-four-intervals", "- **largest_dropobs_published_inferential**: CI (iid)=[\u22120.20, 0.90]; "
                                                               "CI (Robust)=[\u22120.25, 0.95]; CI (Cluster)=[\u22120.30, 1.00]; CI (Bootstrap)=[\u22120.35, 1.05] "
                                                               "\u2014 the four interval rows printed beneath the estimate in Table 3\n",
                                 [("largest_dropobs_published_inferential", "CI (iid)=[\u22120.20, 0.90]; CI (Robust)=[\u22120.25, 0.95]; "
                                                                            "CI (Cluster)=[\u22120.30, 1.00]; CI (Bootstrap)=[\u22120.35, 1.05]")]),
                                ("stars-kept", "no floor). `largest_dropobs_change` = 0.04210526315789474; `largest_dropobs_published_rounded` = "
                                               ".250***; `largest_dropobs_published_inferential` = SE=(.0810); `largest_dropobs_published_full` = "
                                               "0.2504719330140273\n",
                                 [("largest_dropobs_change", "0.04210526315789474"), ("largest_dropobs_published_rounded", ".250***"),
                                  ("largest_dropobs_published_inferential", "SE=(.0810)"), ("largest_dropobs_published_full", "0.2504719330140273")]),
                                ("quotes-dropped", "- `earliest_rundifference_published_rounded` = \"-0.31\" (Appendix Table B2, Panel A)\n",
                                 [("earliest_rundifference_published_rounded", "-0.31")]),
                                ("and-joined", "`largest_dropobs_published_rounded` = 412`, `largest_dropobs_published_inferential` = p=.318 and "
                                               "`largest_dropobs_change` = 6.25\n",
                                 [("largest_dropobs_published_rounded", "412"), ("largest_dropobs_published_inferential", "p=.318"),
                                  ("largest_dropobs_change", "6.25")]),
                                ("nested-list-item", "- Eligibility:\n    - **dropobs_eligible**: yes\n    1. **precision_eligible**: no\n"
                                                     "    improvement_eligible: yes\n",
                                 [("dropobs_eligible", "yes"), ("precision_eligible", "no")]),
                                ("lone-fence-line", "Some prose\n```\n- **dropobs_eligible**: yes\n", [("dropobs_eligible", "yes")]),
                                ("closed-fence", "```\n- **dropobs_eligible**: yes\n```\n- **precision_eligible**: no\n",
                                 [("precision_eligible", "no")]),
                                ("inferential-without-operator", "- `largest_multistart_published_inferential`: the champion prints no "
                                                                  "inferential statistic\n- `largest_dropobs_published_inferential` = t-statistic 1.08\n",
                                 [("largest_multistart_published_inferential", None), ("largest_dropobs_published_inferential", None)]),
                                ("semicolon-inside-brackets", "- `largest_precision_published_rounded` = bar near 0.3125 (pixel read; "
                                                              "no axis label shown); `largest_precision_alternative_full` = blank\n",
                                 [("largest_precision_published_rounded", "bar near 0.3125 (pixel read; no axis label shown)"),
                                  ("largest_precision_alternative_full", "blank")]),
                                ("sentence-period-dropped", "- `largest_reformulation_baseline` = 2210.\n- `largest_dropobs_published_inferential` = "
                                                            "t=(3.05)**.\n- `earliest_rundifference_published_rounded` = '2.5 percentage points'.\n",
                                 [("largest_reformulation_baseline", "2210"), ("largest_dropobs_published_inferential", "t=(3.05)**"),
                                  ("earliest_rundifference_published_rounded", "2.5 percentage points")]),
                                ("next-name-without-operator", "- `earliest_rundifference_published_rounded` = 48.20, "
                                                               "`earliest_rundifference_published_inferential` blank.\n",
                                 [("earliest_rundifference_published_rounded", "48.20")]),
                                ("clause-initial-mention", "- **multistart_eligible**: no -- requires `improvement_eligible` = yes and a "
                                                           "reproduced point estimate handed to an optimizer; nothing was run. Flip "
                                                           "condition: `improvement_eligible` = yes and such an estimate reproduced.\n",
                                 [("multistart_eligible", "no")]),
                                ("sentence-end-statement", "- **largest_reimplementation_gain**: 1 \u2014 checked, no qualifying speedup among "
                                                            "the candidates (walls in `improvement/timings.txt`: 412 / 380 / 395 s). "
                                                            "`largest_reimplementation_baseline` = 1 (the WORKFLOW.md 7.2 sentinel).\n",
                                 [("largest_reimplementation_gain", "1"), ("largest_reimplementation_baseline", "1 (the WORKFLOW.md 7.2 sentinel)")]),
                                ("and-joined-after-remark", "`largest_dropobs_change`: 0.60 -- the champion is the ledger row `dropobs_a` "
                                                            "(printed 0.150 with SE (0.240) on p. 9); `largest_dropobs_published_rounded` = 0.150 "
                                                            "and `largest_dropobs_published_inferential` = SE=(0.240)\n",
                                 [("largest_dropobs_change", "0.60"), ("largest_dropobs_published_rounded", "0.150"),
                                  ("largest_dropobs_published_inferential", "SE=(0.240)")]),
                                ("statement-led-semicolon", "- **largest_reformulation_gain**: 1.25 \u2014 max of "
                                                             "baseline_seconds / seconds over the reformulation rows: `reform_a` "
                                                             "carries seconds 2.0 against baseline_seconds 2.5 (2.5 / 2.0 = 1.25; "
                                                             "3 runs, median); `largest_reformulation_baseline` = 2.5.\n",
                                 [("largest_reformulation_gain", "1.25"), ("largest_reformulation_baseline", "2.5")]),
                                ("statement-led-list", "- **dropobs_eligible**: yes, **improvement_eligible**: no, **multistart_eligible**: no\n",
                                 [("dropobs_eligible", "yes"), ("improvement_eligible", "no"), ("multistart_eligible", "no")]),
                                ("arithmetic-gain", "`largest_reimplementation_gain` = 60.0/24.0 = 2.5, `largest_reimplementation_baseline` "
                                                    "= 60.0, `largest_reformulation_gain` = 24.0/9.6 = 2.5\n",
                                 [("largest_reimplementation_gain", "2.5"), ("largest_reimplementation_baseline", "60.0"),
                                  ("largest_reformulation_gain", "2.5")]),
                                ("non-last-semicolon", "`largest_precision_published_rounded` = 0.733; a pixel read, "
                                                       "`largest_precision_change` = 3.1\n",
                                 [("largest_precision_published_rounded", "0.733"), ("largest_precision_change", "3.1")]),
                                ("prose-derivation", "- `earliest_rundifference_published_rounded` = the printed string of that "
                                                     "appearance\n- `largest_dropobs_published_rounded` = Output rises with both inputs "
                                                     "over the whole sample.\n",
                                 [("earliest_rundifference_published_rounded", None),
                                  ("largest_dropobs_published_rounded", "Output rises with both inputs over the whole sample")])):
            got = [(k, G.clean_statement(k, raw)) for _, k, raw, _ in reader0(text)]
            check("eligibility: the reader on the %s shape reads the values exactly" % tag, got == want, "got %r" % (got,))
        # every oracle attribute the validator's checks read is in CHAIN_GEN_ATTRS (a copy lacking
        # one is refused by name on the S20 line, never an AttributeError mid-check)
        import inspect as _inspect
        src_v = _inspect.getsource(ledger_validate)
        src_checks = src_v[:src_v.index("def chain_selftest(")] if "def chain_selftest(" in src_v else src_v
        read = sorted(set(re.findall(r"\bgen\.([A-Za-z_]\w*)", src_checks)))
        missing = [a for a in read if a not in getattr(ledger_validate, "CHAIN_GEN_ATTRS", ())]
        check("oracle guard: CHAIN_GEN_ATTRS lists every gen.<name> the validator's checks read",
              not missing, "missing %r" % (missing,))
        # one distinctness of two statements: the chain function's statement_agrees (numbers at the
        # coarser precision, printed strings rendering-normalised, tokens exactly), the validator's
        # shipped-cell agreement on the same battery, and the record kept for 16 / 16.0
        agrees = getattr(G, "statement_agrees", None)
        battery = (("largest_reformulation_gain", "4.2", "4.20", True), ("largest_reformulation_gain", "4.2", "4.3", False),
                   ("largest_dropobs_change", "0.02066", "0.020656136", True), ("largest_dropobs_change", "0.0207", "0.023", False),
                   ("largest_dropobs_published_rounded", "SE=(0.456)", "SE=0.456", True),
                   ("largest_dropobs_published_inferential", "SE=(.210); Unit cluster SE=(.180)", "SE=.210;Unit cluster SE=.180", True),
                   ("largest_dropobs_published_rounded", ".250***", ".250", False), ("dropobs_eligible", "yes", "no", False),
                   ("largest_dropobs_published_inferential", "SE (0.456)", "SE=(0.456)", True),
                   ("largest_dropobs_published_inferential", "SE=(0.058) derive from `article_body_p5_2`; change 0.1568", "SE=(0.058)", True),
                   ("largest_dropobs_published_inferential", "SE=(1.01e+06)", "SE=(9.99e+99)", False),
                   ("largest_dropobs_published_inferential", "SE=(1.01e+06)", "SE=1.01e+06", True),
                   ("largest_dropobs_change", "1.", "1.5", False), ("largest_dropobs_change", "1.", "1.04", True),
                   ("largest_dropobs_published_inferential", "SE=(0.14)`; the cell booked as `SE (0.14)` is superseded", "SE=(0.14)", True),
                   ("largest_dropobs_published_inferential", "SE=(0.05)", "SE=(0.058)", False),
                   ("largest_dropobs_published_inferential", "significance=*", "significance=* (significant at the 5 percent level)", True),
                   ("largest_dropobs_published_inferential", "p=< 0.0000", "p=<0.0000", True),
                   ("largest_dropobs_published_inferential", "SE=(0.21)", "SE=(0.21); p=[0.104]", True),
                   ("earliest_rundifference_published_rounded", "The only data used are the inputs in the production function.",
                    "The only data used are the inputs in the production function", True),
                   ("largest_dropobs_published_inferential", "p (joint F-test, col. (4))=.000",
                    "p=.000 (col. (4) of the row, the F-test of the joint restriction for model M)", True),
                   ("largest_dropobs_published_inferential", "SE=(0.456)", "SE=(0.457)", False),
                   ("largest_dropobs_published_rounded", "-0.03 (appearance `article_body_p6_3`)", "\u22120.03", True),
                   ("largest_precision_published_rounded", "bar near 0.417138 (pixel read; no tick label printed)", "bar near 0.417138", True),
                   ("largest_dropobs_published_rounded", "3.08 percent", "-3.08", False),
                   ("dropobs_eligible", "Yes", "yes", True), ("earliest_rundifference_published_full", "0.276", "0.2760", True))
        check("eligibility: statement_agrees is the one distinctness (the battery) and the validator's agreement reads the same",
              agrees is not None and all(agrees(f, a, b) == w for f, a, b, w in battery)
              and all(ledger_validate._chain_stmt_agrees(f, a, b) == w for f, a, b, w in battery),
              "absent" if agrees is None else "%r" % [(f, a, b, agrees(f, a, b), ledger_validate._chain_stmt_agrees(f, a, b)) for f, a, b, w in battery
                                                     if agrees(f, a, b) != w or ledger_validate._chain_stmt_agrees(f, a, b) != w])
        if agrees is not None:
            rec2, live2, _ = G.record_of_statements([(1, "largest_reimplementation_gain", "16 \u2014 restated", ""),
                                                     (2, "largest_reimplementation_gain", "16.0 \u2014 restated", "")], G.clean_statement)
            check("eligibility: two statements at two precisions are one record (16 / 16.0)",
                  rec2.get("largest_reimplementation_gain", (None,))[0] == "16" and len(live2.get("largest_reimplementation_gain", [])) == 2,
                  "%r %r" % (rec2.get("largest_reimplementation_gain"), live2.get("largest_reimplementation_gain")))
        # a card with no ledger: the chain derives nothing (every chain cell blank, the findings calls
        # filling none and noted), and the validator accepts the blank card the chain renders
        cd_nl = os.path.join(root, "no_ledger_dependants"); os.makedirs(os.path.join(cd_nl, "card"))
        with open(os.path.join(cd_nl, "card", "findings.md"), "w", encoding="utf-8") as fh:
            fh.write("- **improvement_eligible**: no\n- **precision_eligible**: yes\n- **multistart_eligible**: yes\n")
        f_nl, r_nl = G.derive(cd_nl)
        with open(os.path.join(cd_nl, "card", "database.md"), "w", encoding="utf-8") as fh:
            fh.write(G.render(f_nl))
        rep_nl = ledger_validate.Report(); ledger_validate.chain_only(cd_nl, rep_nl)
        check("eligibility: with no ledger every eligibility cell is blank (the calls fill nothing, noted), the card accepted",
              (f_nl["improvement_eligible"], f_nl["multistart_eligible"], f_nl["precision_eligible"]) == ("", "", "")
              and not r_nl["basis"]["precision_eligible"]
              and any(n.startswith("precision_eligible: no basis, the cell blank (no ledger; findings.md states 'yes', which "
                                   "fills no cell)") for n in r_nl["notes"])
              and not rep_nl.errors,
              "%r %r; %s" % ((f_nl["improvement_eligible"], f_nl["multistart_eligible"], f_nl["precision_eligible"]), r_nl["notes"][:3], "; ".join(rep_nl.errors[:2])))
    # the record when several statements exist: a statement withdrawn at its value is never the
    # record; between differing statements the later supersedes the earlier when either carries
    # a supersession marker (a marker elsewhere on the line is not in the value clause); among
    # the live ones, one distinct value is the record and more than one is no record (the
    # validator's S21 (c) error), one rule shared with the validator
    def record_of(text):
        rec, _live, _unp = G.record_of_statements(G.statements_of_record(text), G.clean_statement)
        return {k: v[0] for k, v in rec.items()}
    T_RET = "- **dropobs_eligible**: no -- retired: the unit is not independent\n| dropobs_eligible | yes |\n"
    cd, f, r = case("record_retired_then_table", [], T_RET)
    check("eligibility: a retired statement is never the record; the live table row is (the cell stays the ledger's no, "
          "the record's yes noted)",
          record_of(T_RET) == {"dropobs_eligible": "yes"} and f["dropobs_eligible"] == "no"
          and any(n.startswith("dropobs_eligible: findings.md states yes") for n in r["notes"]),
          "%r %r %r" % (record_of(T_RET), f["dropobs_eligible"], r["notes"][:2]))
    # the marker withdraws a statement only inside its own value clause: a table row whose note
    # says the earlier call "is superseded" is the live record, and so is a statement whose
    # line goes on, after the semicolon, to prose that says "replaced by"
    T_OUT = ("| improvement_eligible | yes | flipped once the extraction leg ran; the earlier call of no is superseded. |\n"
             "- **precision_eligible**: yes; the data file ships with the share column replaced by missing values.\n")
    cd, f, r = case("record_marker_outside_the_clause", [], T_OUT)
    check("eligibility: a supersession marker outside the statement's value clause leaves it the record",
          record_of(T_OUT) == {"improvement_eligible": "yes", "precision_eligible": "yes"}
          and f["improvement_eligible"] == "no" and f["precision_eligible"] == "no"
          and any(n.startswith("improvement_eligible: findings.md states yes") for n in r["notes"])
          and any(n.startswith("precision_eligible: findings.md states yes") for n in r["notes"]),
          "%r %r %r" % (record_of(T_OUT), f["improvement_eligible"], r["notes"][:3]))
    T_SUP = "- **dropobs_eligible**: yes (superseded)\n- **dropobs_eligible**: no -- the retirement stands\n"
    cd, f, r = case("record_superseded_yes", [], T_SUP)
    check("eligibility: an explicitly superseded yes beside a live no: the no is the record (agreeing with the ledger)",
          record_of(T_SUP) == {"dropobs_eligible": "no"} and f["dropobs_eligible"] == "no"
          and not any(n.startswith("dropobs_eligible: findings.md states") for n in r["notes"]),
          "%r %r" % (record_of(T_SUP), f["dropobs_eligible"]))
    cd, f, r = case("record_two_live_values", [], "- **dropobs_eligible**: yes -- owed\n"
                    "| dropobs_eligible | no |\n")
    rep_v = validate(cd)
    check("eligibility: two live differing statements: no record (no by absence, noted), S21 (c) errs",
          f["dropobs_eligible"] == "no" and r["basis"]["dropobs_eligible"].startswith("ledger")
          and any("more than once" in n and "no statement of record" in n for n in r["notes"])
          and not any("first taken" in n for n in r["notes"])
          and any(e.startswith("S21 findings.md states dropobs_eligible more than once") for e in rep_v.errors),
          "%r %r %r; %s" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"], r["notes"][:1], "; ".join(rep_v.errors[:2])))
    T_LATER = ("- **dropobs_eligible**: no -- the earlier call\n"
               "- **dropobs_eligible**: yes \u2014 supersedes the earlier `no`: the unit is independent after all\n")
    cd, f, r = case("record_later_supersedes", [], T_LATER)
    rep_v = validate(cd)
    check("eligibility: a later statement that supersedes the earlier one is the record, no S21 (c); the record's yes "
          "contradicts the ledger's no (named at its line)",
          record_of(T_LATER) == {"dropobs_eligible": "yes"} and f["dropobs_eligible"] == "no"
          and not any(e.startswith("S21 findings.md states dropobs_eligible") for e in rep_v.errors)
          and any(e.startswith("S21 dropobs_eligible booked 'no' (ledger-derived) but findings.md L2 states 'yes'")
                  for e in rep_v.errors),
          "%r %r; %s" % (record_of(T_LATER), f["dropobs_eligible"], "; ".join(rep_v.errors[:2])))
    T_TRAIL = ("- **improvement_eligible**: no\n- **improvement_eligible**: yes "
               "\u2014 the printed .18 is a numerical root, reproduced 0.18215 (supersedes the earlier `no`).\n")
    cd, f, r = case("record_trailing_supersedes", [], T_TRAIL)
    check("eligibility: the supersession marker in a trailing parenthesis reads the same",
          record_of(T_TRAIL) == {"improvement_eligible": "yes"} and f["improvement_eligible"] == "no"
          and any(n.startswith("improvement_eligible: findings.md states yes") for n in r["notes"]),
          "%r %r" % (record_of(T_TRAIL), f["improvement_eligible"]))
    cd, f, r = case("record_lone_retired", [], "- **dropobs_eligible**: yes (superseded)\n")
    check("eligibility: a lone statement retired at its value is no record (no by absence)",
          f["dropobs_eligible"] == "no" and r["basis"]["dropobs_eligible"].startswith("ledger"),
          "%r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"]))
    T_WORD = ("- **improvement_eligible**: yes\n- **precision_eligible**: no "
              "\u2014 the port replaces every simulation-based quantity of the article with closed forms\n")
    cd, f, r = case("record_prose_word_single", [], T_WORD)
    check("eligibility: a supersession word inside a lone statement's prose does not retire it",
          record_of(T_WORD) == {"improvement_eligible": "yes", "precision_eligible": "no"} and f["precision_eligible"] == "no",
          "%r %r" % (record_of(T_WORD), f["precision_eligible"]))
    # the dependants: multistart_eligible and precision_eligible require improvement_eligible=yes
    # (the WORKFLOW.md 7.2 rows); a contrary call books no, named in the sidecar, and the validator errs
    cd, f, r = case("dependant_call_beside_improvement_no", [], "- **improvement_eligible**: no -- nothing "
                    "numerical\n- **precision_eligible**: yes -- a simulation\n")
    check("eligibility: precision yes beside improvement no books no (the WORKFLOW.md 7.2 row's dependency)",
          f["improvement_eligible"] == "no" and f["precision_eligible"] == "no" and f["multistart_eligible"] == "no"
          and "improvement_eligible" in r["basis"]["precision_eligible"]
          and any("precision_eligible" in n and "improvement_eligible" in n for n in r["notes"]),
          "%r %r %r" % (f["precision_eligible"], r["basis"]["precision_eligible"], r["notes"][:2]))
    db = os.path.join(cd, "card", "database.md")
    with open(db, encoding="utf-8") as fh:
        text = fh.read()
    with open(db, "w", encoding="utf-8") as fh:
        fh.write(text.replace("| precision_eligible | no |", "| precision_eligible | yes |"))
    rep_v = validate(cd)
    check("eligibility: a card booking precision yes beside improvement no is an error",
          any(e.startswith("S21 precision_eligible=yes beside improvement_eligible") for e in rep_v.errors),
          "; ".join(rep_v.errors[:2]))
    # the gains select over rows with a reproduced base only: a timed row over a value the
    # audit did not reproduce books the sentinel, never the reconstruction's ratio (improvement
    # yes forced by a precision row over the printed base v1)
    rows4 = [alt("reimpl_v2", "v2", "reimplementation", "vectorised", None),
             alt("precision_v1_x10", "v1", "precision", "10x draws", 0.5001)]
    rows4[0].update(seconds=2.5, baseline_seconds=10.0, machine="8-core node", runs=5, statistic="median")
    cd, f, r = case("gain_over_baseless_row", rows4, "- **improvement_eligible**: yes -- a reproduced "
                    "simulated moment elsewhere\n", null_base=True)
    check("eligibility: a timed row over a value with no port value selects no gain (the sentinel 1, the "
          "baseline blank: nothing measured over a reproducing base)",
          f["improvement_eligible"] == "yes" and f["largest_reimplementation_gain"] == "1"
          and f["largest_reimplementation_baseline"] == "" and "reproducing base" in r["basis"]["largest_reimplementation_gain"],
          "%r %r %r" % (f["improvement_eligible"], f["largest_reimplementation_gain"], r["basis"]["largest_reimplementation_gain"]))
    for tag, text in (("table", "| dropobs_eligible | yes |\n"),
                      ("bare", "dropobs_eligible: yes -- the refits are owed\n"),
                      ("quoted", "Eligibility: `dropobs_eligible` = yes (the refits are owed)\n"),
                      ("bold", "- **dropobs_eligible**: yes -- the refits are owed\n")):
        cd, f, r = case("marked_" + tag, [], MENTION + text)
        check("eligibility: a marked statement (%s) is the statement of record (read as the cross-check, noted against "
              "the ledger's no)" % tag,
              record_of(MENTION + text) == {"dropobs_eligible": "yes"} and f["dropobs_eligible"] == "no"
              and any(n.startswith("dropobs_eligible: findings.md states yes") for n in r["notes"]),
              "%r %r" % (record_of(MENTION + text), f["dropobs_eligible"]))
    reader = getattr(G, "statements_of_record", None)
    twin_text = (MENTION + "| precision_eligible | no |\n- **dropobs_eligible**: yes -- owed\n"
                 "`multistart_eligible` = no (no optimizer)\nimprovement_eligible: yes\n"
                 "the ledger has `improvement_eligible = no` in an older row\n")
    sup = getattr(G, "RECORD_SUPERSEDED_RE", None)
    check("eligibility: the supersession rule is one pattern in both files (RECORD_SUPERSEDED_RE)",
          sup is not None and sup.pattern == ledger_validate.CHAIN_SUPERSEDED_RE.pattern
          and sup.flags == ledger_validate.CHAIN_SUPERSEDED_RE.flags, "absent" if sup is None else "differ")
    if reader is None:
        check("eligibility: the chain function reads the statement of record (statements_of_record)", False,
              "absent")
    else:
        mine = [(ln, k, raw) for ln, k, raw, _ in reader(twin_text)]
        theirs = [(ln, k, raw) for ln, k, raw, _ in ledger_validate._chain_statements(G, twin_text)[0]]
        check("eligibility: the chain function's statements_of_record is the validator's reader",
              mine == theirs and [k for _, k, _ in mine] == ["precision_eligible", "dropobs_eligible",
                                                              "multistart_eligible", "improvement_eligible"],
              "%r vs %r" % (mine[:5], theirs[:5]))
    # 7. no rows and no call: no (the WORKFLOW.md 7.2 rows: no otherwise)
    cd, f, r = case("no_rows_no_call", [], "")
    check("eligibility: no rows and no call: no by absence",
          f["dropobs_eligible"] == "no"
          and r["basis"]["dropobs_eligible"] == "ledger: no dropobs rows (the WORKFLOW.md 7.2 rows: no otherwise)",
          "%r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"]))
    # 8. improvement and precision yes on the call with no rows at all: every cell no (the ledger's),
    #    the gains and the change cells blank, the two yes statements noted as filling nothing
    cd, f, r = case("improvement_flag_yes_no_rows", [],
                    "- **improvement_eligible**: yes -- a reproduced simulated moment\n"
                    "- **multistart_eligible**: no -- no optimizer estimate is reproduced\n"
                    "- **precision_eligible**: yes -- the simulation's precision run is owed\n")
    check("eligibility: improvement and precision yes on the call with no rows: every cell no from the ledger, the gains "
          "and the change cells blank, the statements noted",
          f["improvement_eligible"] == "no" and all(f[g] == "" for g in GAINS)
          and f["multistart_eligible"] == "no" and f["precision_eligible"] == "no"
          and f["largest_precision_change"] == "" and f["largest_multistart_change"] == ""
          and any(n.startswith("improvement_eligible: findings.md states yes") for n in r["notes"])
          and any(n.startswith("precision_eligible: findings.md states yes while improvement_eligible is no") for n in r["notes"]),
          "%r gains=%r ms=%r p=%r %r" % (f["improvement_eligible"], [f[g] for g in GAINS],
                                         f["multistart_eligible"], f["precision_eligible"], r["notes"][:3]))
    check("eligibility: one note per contradicted no, one reason (the dependency for precision, the absent rows "
          "for improvement); no second 'ledger taken' note repeats it",
          len([n for n in r["notes"] if n.startswith("precision_eligible:")]) == 1
          and len([n for n in r["notes"] if n.startswith("improvement_eligible:")]) == 1
          and not any("ledger taken" in n for n in r["notes"] if n.startswith(("precision_eligible:", "improvement_eligible:"))),
          "%r" % [n for n in r["notes"] if n.startswith(("precision_eligible:", "improvement_eligible:"))])
    cd, f, r = case("improvement_flag_no", [], "- **improvement_eligible**: no -- nothing numerical\n")
    check("eligibility: improvement no on the call: the gains blank",
          f["improvement_eligible"] == "no" and all(f[g] == "" for g in GAINS)
          and f["multistart_eligible"] == "no" and f["precision_eligible"] == "no",
          "%r gains=%r" % (f["improvement_eligible"], [f[g] for g in GAINS]))
    # 9. precision rows over a reproduced base force precision yes and improvement yes
    rows3 = [alt("precision_v1_x10", "v1", "precision", "10x draws", 0.5001)]
    cd, f, r = case("precision_rows_over_base", rows3, "")
    check("eligibility: precision rows over a reproducing base force yes, improvement follows, the gains 1 and "
          "the baselines blank",
          f["precision_eligible"] == "yes" and f["improvement_eligible"] == "yes"
          and f["largest_precision_change"] == G.fmt_num(abs(0.5001 - 0.5) / 0.5)
          and all(f[g] == ("1" if g.endswith("_gain") else "") for g in GAINS) and f["multistart_eligible"] == "no",
          "%r %r %r" % (f["precision_eligible"], f["improvement_eligible"], f["largest_precision_change"]))

    # 10. rows over a value whose status is DIFFERS
    #     (v3: reproduced 0.9 against the printed 0.50, a run-difference member) -- no
    #     reproducing base, so not evidence of eligibility, the three findings shapes as for
    #     a null base, and never the champion. reproducing_base's table first.
    rb = getattr(G, "reproducing_base", None)
    app = lambda pub: [dict(appearance_id="a", value_id="x", doc="article", section="body", page="1",  # noqa: E731
                            seq=1, element="Table 1", location="t1_r1_c1", detail="col 1", published=pub, inferential=[])]
    if rb is None:
        check("reproducing_base: the chain function carries it", False, "absent")
    else:
        table = [(dict(reproduced=0.5, status="REPRODUCED"), "0.50", True, "a REPRODUCED value"),
                 (dict(reproduced=0.9, status="DIFFERS"), "0.50", False, "a DIFFERS value"),
                 (dict(reproduced=None, status="IN-PROGRESS"), "0.50", False, "a null value"),
                 (dict(reproduced=None, status="NONRUNNABLE:PACKAGE-CODE-ABSENT"), "0.50", False, "a NONRUNNABLE value"),
                 (dict(reproduced=0.3, status="REPRODUCED", comparison_leg="recorded-status"), "0.30***", True,
                  "a REPRODUCED value on the recorded-status leg (nothing compared): a base"),
                 (dict(reproduced=0.3, status="REPRODUCED", comparison_leg="prose-approx"), "about a third", True,
                  "a claim in words REPRODUCED on the prose-approx leg: a base"),
                 (dict(reproduced=0.3, status="DIFFERS"), "about a third", False,
                  "a claim in words under DIFFERS: no base"),
                 (dict(reproduced={"min": 0.49, "max": 0.52}, status="REPRODUCED"), "0.50", True,
                  "a range containing the print, REPRODUCED: a base"),
                 (dict(reproduced={"min": 0.53, "max": 0.55}, status="DIFFERS"), "0.50", False,
                  "a range beside the print, DIFFERS: no base"),
                 (dict(reproduced=0.5, status="REPRODUCED"), None, True, "no appearance at all: a REPRODUCED value, a base"),
                 (dict(reproduced=1.2399, status="REPRODUCED", comparison_leg="printed-truncation"), "1.23", True,
                  "a value REPRODUCED on the printed-truncation leg (1.2399 against 1.23): a base"),
                 (dict(reproduced=1.2399, status="DIFFERS", vs_print_reason="PRINTCONV"), "1.23", False,
                  "the same booked DIFFERS with a PRINTCONV reason: no base"),
                 (dict(reproduced=0.5, status="UNKNOWN-STATE"), "0.50", False,
                  "a value whose status is not one of the README's: no base")]
        for v, pub, want, label in table:
            got = rb(v, app(pub) if pub is not None else [])
            check("reproducing_base: %s -> %r" % (label, want), got is want, repr(got))
    rows_d = [alt("dropobs_v3_rank1", "v3", "dropobs", "refit: drop obs 1 (influence rank 1)", 0.95)]
    cd, f, r = case("differs_base_silent", rows_d, "", differs_base=True)
    check("eligibility: rows over a value whose status is DIFFERS, findings.md silent: no, "
          "not evidence (noted), the change cell blank",
          f["dropobs_eligible"] == "no" and f["largest_dropobs_change"] == ""
          and r["basis"]["dropobs_eligible"] == "ledger: 1 dropobs row(s), none over a reproducing base (1 over a "
                                                 "value whose reproduction differs from its print) (the WORKFLOW.md "
                                                 "7.2 rows: no otherwise)"
          and any(n.startswith("dropobs_eligible: 1 dropobs row(s) sit over a value that is no reproducing base (1 over "
                               "a value whose reproduction differs from its print") and "not evidence" in n
                  for n in r["notes"]),
          "%r %r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"], r["notes"][:2]))
    rep = validate(cd)
    check("eligibility: the derived no over the differing base draws no error and no warning (an info line names the row)",
          not rep.errors and not lines(rep, "S21 dropobs") and not lines(rep, "S20 dropobs")
          and any(i.startswith("S21 dropobs_eligible=no beside 1 dropobs row(s)") for i in rep.info),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S21 dropobs")[:1]))
    db = os.path.join(cd, "card", "database.md")
    with open(db, encoding="utf-8") as fh:
        text = fh.read()
    with open(db, "w", encoding="utf-8") as fh:
        fh.write(text.replace("| dropobs_eligible | no |", "| dropobs_eligible | yes |"))
    rep = validate(cd)
    check("eligibility: a booked yes over rows on a differing base with no call differs from the derivation",
          any(e.startswith("S21 dropobs_eligible=yes but the ledger's 1 dropobs row(s) sit over no reproducing base")
              for e in rep.errors), "; ".join(rep.errors[:2]))
    cd, f, r = case("differs_base_flag_no", rows_d, F_NO, differs_base=True)
    check("eligibility: rows on a differing base beside a findings no: no from the ledger (the class named), the statement agreeing",
          f["dropobs_eligible"] == "no" and r["basis"]["dropobs_eligible"].startswith("ledger")
          and "1 over a value whose reproduction differs from its print" in r["basis"]["dropobs_eligible"]
          and not any(n.startswith("dropobs_eligible: findings.md states") for n in r["notes"]),
          "%r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"]))
    rep = validate(cd)
    check("eligibility: the agreeing no over the differing base draws no error and no warning",
          not rep.errors and not lines(rep, "S21 dropobs") and not lines(rep, "S20 dropobs"),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S21 dropobs")[:1]))
    cd, f, r = case("differs_base_flag_yes", rows_d, F_YES, differs_base=True)
    check("eligibility: rows on a differing base beside a findings yes: no from the ledger, the change blank, the statement noted",
          f["dropobs_eligible"] == "no" and r["basis"]["dropobs_eligible"].startswith("ledger")
          and f["largest_dropobs_change"] == ""
          and any(n.startswith("dropobs_eligible: findings.md states yes while the ledger holds no dropobs row over a "
                               "printed reproducing base") for n in r["notes"]),
          "%r %r %r" % (f["dropobs_eligible"], r["basis"]["dropobs_eligible"], f["largest_dropobs_change"]))
    rep = validate(cd)
    check("eligibility: the statement of yes over a differing base contradicts the derivation (an error)",
          any(e.startswith("S21 dropobs_eligible booked 'no' (ledger-derived) but findings.md L1 states 'yes'") for e in rep.errors),
          "; ".join(rep.errors[:2]) or "; ".join(lines(rep, "S20 dropobs")[:1]))
    # the champion: a refit over the differing base with the larger change (0.95 against 0.9:
    # 0.056) beside a refit over the reproducing v1 (0.52 against 0.5: 0.04) -- the v1 refit is
    # the champion, the other no candidate (noted); the validator's C3 and S21 agree on the card
    rows_m = rows_d + [alt("dropobs_v1_rank1", "v1", "dropobs", "refit: drop obs 2 (influence rank 1)", 0.52)]
    cd, f, r = case("differs_base_no_champion", rows_m, "", differs_base=True)
    check("eligibility: one refit over a reproducing base beside one over a differing base: yes, the reproducing "
          "refit the champion, the other no candidate (noted)",
          f["dropobs_eligible"] == "yes" and r["basis"]["dropobs_eligible"] == "ledger: 1 dropobs row(s) over a printed reproducing base"
          and f["largest_dropobs_change"] == G.fmt_num(abs(0.52 - 0.5) / 0.5)
          and f["largest_dropobs_published_full"] == "0.5" and f["largest_dropobs_alternative_full"] == "0.52"
          and any(n.startswith("largest_dropobs_change: 1 dropobs row(s) over a value that is no reproducing base (1 over "
                               "a value whose reproduction differs from its print) were not candidates") for n in r["notes"])
          and any(n.startswith("dropobs_eligible: 1 of 2 dropobs row(s) sit over a value that is no reproducing base")
                  for n in r["notes"]),
          "%r %r %r %r" % (f["dropobs_eligible"], f["largest_dropobs_change"], r["basis"]["dropobs_eligible"], r["notes"][:3]))
    rep = validate(cd)
    check("eligibility: C3 and S21 read the champion over the reproducing base alone (the card passes)",
          not rep.errors and not lines(rep, "S21 dropobs") and not lines(rep, "S20 dropobs")
          and not lines(rep, "C3") and not lines(rep, "S21 largest_dropobs"),
          "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:2]))
    with open(db.replace("differs_base_silent", "differs_base_no_champion"), encoding="utf-8") as fh:
        text = fh.read()
    with open(db.replace("differs_base_silent", "differs_base_no_champion"), "w", encoding="utf-8") as fh:
        fh.write(text.replace("| largest_dropobs_change | %s |" % G.fmt_num(abs(0.52 - 0.5) / 0.5),
                              "| largest_dropobs_change | %s |" % G.fmt_num(abs(0.95 - 0.9) / 0.9)))
    rep = validate(cd)
    check("eligibility: a card booking the refit over the differing base as the champion is refused by S21, and C3 "
          "reads the reproducing refit alone (the booked cell is not the ledger's derivation: an error, never CONSISTENT)",
          any(e.startswith("S21 largest_dropobs_change booked") for e in rep.errors)
          and not any(i.startswith("C3 largest_dropobs_change CONSISTENT") for i in rep.info)
          and any(e.startswith("C3 largest_dropobs_change booked") and "but the ledger derives 0.04" in e for e in rep.errors),
          "; ".join(rep.errors[:3]) + " | " + "; ".join(x for x in rep.info if x.startswith("C3"))[:200])
    # the runtime records: a timed reimplementation row over the differing base is no candidate --
    # improvement yes on the call books the sentinel 1 / 1 with the exclusion noted; a second timed
    # row over v1 (gain 2) is the gain
    timed_d = dict(alt("reimpl_v3", "v3", "reimplementation", "vectorised loop", 0.9),
                   seconds=2.5, baseline_seconds=40.0, machine="one node", runs=5, statistic="median")
    timed_v1 = dict(alt("reimpl_v1", "v1", "reimplementation", "vectorised loop", 0.5),
                    seconds=20.0, baseline_seconds=40.0, machine="one node", runs=5, statistic="median")
    forcing_p = alt("precision_v1_x10", "v1", "precision", "10x draws", 0.5001)
    cd, f, r = case("differs_base_gain_excluded", [timed_d, forcing_p],
                    "- **improvement_eligible**: yes -- a reproduced simulated moment; its timed run is owed\n",
                    differs_base=True)
    check("eligibility: a timed row over a differing base is no gain candidate: improvement yes by the precision row over "
          "the printed base, the gain 1 and the baseline blank (noted)",
          f["improvement_eligible"] == "yes" and f["largest_reimplementation_gain"] == "1"
          and f["largest_reimplementation_baseline"] == ""
          and "no timed reimplementation row over a reproducing base" in r["basis"]["largest_reimplementation_gain"]
          and any(n.startswith("largest_reimplementation_gain: 1 reimplementation row(s) over a value that is no "
                               "reproducing base") for n in r["notes"]),
          "%r %r %r" % (f["improvement_eligible"], f["largest_reimplementation_gain"], r["notes"][:2]))
    rep = validate(cd)
    check("eligibility: C4 reads the excluded timed row as the chain does (the sentinel card passes)",
          not rep.errors and not lines(rep, "C4") and not lines(rep, "S21 largest_reimplementation"),
          "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:2]))
    cd, f, r = case("differs_base_gain_other_row", [timed_d, timed_v1], "", differs_base=True)
    check("eligibility: beside a timed row over a reproducing base, the gain is that row's (2), never the excluded 16",
          f["improvement_eligible"] == "yes" and f["largest_reimplementation_gain"] == G.fmt_num(2.0)
          and f["largest_reimplementation_baseline"] == G.fmt_num(40.0),
          "%r %r %r" % (f["improvement_eligible"], f["largest_reimplementation_gain"], f["largest_reimplementation_baseline"]))
    rep = validate(cd)
    check("eligibility: C4 and S21 agree on the gain over the reproducing base", not rep.errors and not lines(rep, "C4"),
          "; ".join(rep.errors[:2]))
    # controls: a starred (not-compared) base and a null base beside it -- the starred value is a
    # reproducing base (nothing contradicts it), the rows over it force yes
    rows_s = [alt("dropobs_v4_rank1", "v4", "dropobs", "refit: drop obs 1 (influence rank 1)", 0.31)]
    cd, f, r = case("starred_base_is_a_base", rows_s, "", starred_base=True)
    check("eligibility: control -- rows over a not-compared (starred) base force yes: nothing contradicts the base",
          f["dropobs_eligible"] == "yes" and f["largest_dropobs_change"] == G.fmt_num(abs(0.31 - 0.3) / 0.3),
          "%r %r" % (f["dropobs_eligible"], f["largest_dropobs_change"]))
    rep = validate(cd)
    check("eligibility: control -- the starred-base card passes S20 / S21 / C3",
          not rep.errors and not lines(rep, "S21 dropobs") and not lines(rep, "C3"), "; ".join(rep.errors[:2]))


# The values-table field names as the README's `## Ledger layout` section lists them, in its
# order, with `engine_value_source` (named by its reason table) placed after `engine_se` --
# the pin the three modules' VOCABULARY must carry
README_VALUE_FIELDS = [
    "value_id", "label", "printed", "status", "status_reason", "declares_runnable",
    "original_runnability", "reproduced", "reproduced_se", "reproduced_se_method",
    "reproduced_se_n", "tolerance", "tolerance_source", "comparison_leg", "comparison_class",
    "printed_parsed", "printed_decimals", "log_checkable", "logged",
    "original_script", "engine", "engine_release", "engine_value",
    "engine_se", "engine_value_source", "port_vs_engine_reason", "vs_print_reason"]
README_STATUS = ["REPRODUCED", "DIFFERS", "NOT-REPRODUCIBLE", "NONRUNNABLE:<label>", "IN-PROGRESS"]
README_LABELS = ["PACKAGE-DATA-ABSENT", "PACKAGE-CODE-ABSENT", "SOFTWARE-UNAVAILABLE:<name>", "COMPUTE-TOO-HIGH"]
README_REASONS = ["DEPOSIT-DOES-NOT-REPRODUCE-PRINT", "MC-ERROR", "ALGORITHM", "PRINTCONV", "ROUNDING",
                  "DATA-CHANGED-AFTER-PAPER", "TYPO", "BUG"]
README_LEGS = ["half-unit", "port-mc-3se", "relative-0.1pct", "printed-truncation", "prose-approx",
               "bound", "qualitative", "recorded-status"]
README_STATUS_REASON = ["NOT-A-CALCULATION", "NO-PRODUCING-CODE", "OUT-OF-SCOPE", "NEEDS-ORIGINAL-SOFTWARE"]


def vocabulary_selftest(check):
    """The VOCABULARY block: one text in the three ledger modules, naming the README's
    lists; the status readers one text in the validator and the chain function; the field
    lists of the writer and the validator the block's."""
    import inspect
    G, V, W = gen_database_md, ledger_validate, ledger_writer
    check("VOCABULARY: the three modules carry one block (equal dicts)",
          G.VOCABULARY == V.VOCABULARY == W.VOCABULARY
          and tuple(G.VOCABULARY_FIELDS) == tuple(V.VOCABULARY_FIELDS) == tuple(W.VOCABULARY_FIELDS)
          and G.LAYOUT_TOKEN_RE.pattern == V.LAYOUT_TOKEN_RE.pattern == W.LAYOUT_TOKEN_RE.pattern
          and G.MARKER_HEAD_RE.pattern == V.MARKER_HEAD_RE.pattern == W.MARKER_HEAD_RE.pattern)
    src = {}
    for m in (G, V, W):
        text = inspect.getsource(m)
        i = text.index("# ------------------------------------------------------------------ VOCABULARY")
        j = text.index("end of VOCABULARY\n", i) + len("end of VOCABULARY\n")
        src[m.__name__] = text[i:j]
    check("VOCABULARY: the block is byte-identical in the three files",
          len(set(src.values())) == 1, "differs: %s" % ", ".join(sorted(src)))
    check("VOCABULARY names its source by the README's section title only (no commit id, no process word)",
          V.VOCABULARY["source"] == "Database README, section Ledger layout"
          and not re.search(r"\b(push|pinn|commit|rows added)", V.VOCABULARY["source"]), repr(V.VOCABULARY.get("source")))
    check("VOCABULARY value_fields == the README's values table (27 fields, its order)",
          V.VOCABULARY["value_fields"] == README_VALUE_FIELDS and V.VALUE_FIELDS == README_VALUE_FIELDS == W.VALUE_FIELDS,
          repr(V.VOCABULARY["value_fields"]))
    check("VOCABULARY appearance / alternative fields == the README's tables with this workflow's own alternatives keys",
          V.VOCABULARY["appearance_fields"] == ["appearance_id", "value_id", "doc", "section", "page", "seq", "element", "location", "detail", "published", "inferential"]
          and V.VOCABULARY["alternative_fields"] == ["alternative_id", "value_id", "exercise", "variant", "value", "seconds", "baseline_seconds", "machine", "runs", "statistic", "published", "change", "direction", "note"]
          and V.APPEARANCE_FIELDS == W.APPEARANCE_FIELDS == V.VOCABULARY["appearance_fields"]
          and V.ALTERNATIVE_FIELDS == W.ALTERNATIVE_FIELDS == V.VOCABULARY["alternative_fields"])
    for key, want in (("status", README_STATUS), ("runnability_labels", README_LABELS), ("reason_tokens", README_REASONS),
                      ("comparison_leg", README_LEGS), ("status_reason", README_STATUS_REASON),
                      ("vs_print_reason_extra", ["NO-AUTHOR-CODE"] + README_LABELS),
                      ("port_vs_engine_reason_extra", ["ENGINE-NOT-COMPUTABLE", "UNDETERMINED"]),
                      ("exercises", ["dropobs", "multistart", "precision", "reimplementation", "reformulation", "extension"]),
                      ("docs", ["article", "appendix"]), ("sections", ["abstract", "introduction", "body", "appendix"])):
        check("VOCABULARY[%s] == the README's list" % key, V.VOCABULARY.get(key) == want, repr(V.VOCABULARY.get(key)))
    check("VOCABULARY[engine_value_source] == the README's two tokens and this workflow's own other-party-run",
          V.VOCABULARY.get("engine_value_source") == ["engine-run", "shipped-output", "other-party-run"],
          repr(V.VOCABULARY.get("engine_value_source")))
    check("DEFAULT_NOTICE: the writer's default notice is the empty string, which states no licence, and the "
          "validator's fixture notice is the same text; neither file holds a licence text of record",
          W.DEFAULT_NOTICE == V.DEFAULT_NOTICE == "" and not hasattr(W, "NOTICE_TEXT") and not hasattr(V, "NOTICE_TEXT"))
    check("VOCABULARY comparison_class == the README's list (+ two-step-rounding on a DIFFERS cell)",
          V.VOCABULARY["comparison_class"] == ["plain", "token-reading", "bound", "en-dash", "en-dash-minus", "jpe-sign-glyph",
                                               "percent-as-fraction", "unit-word-stripped", "flag:non-numeric-print",
                                               "flag:convention-reading", "reason:printconv-narrative",
                                               "printconv:truncation", "prose-approx", "recorded-status", "two-step-rounding"],
          repr(V.VOCABULARY["comparison_class"]))
    check("VOCABULARY se_method: the README's examples (seed-sd, posterior-sd, mc-sd:batch-means among them) and the port-own families",
          V.VOCABULARY["se_method_examples"] == ["mc-se", "mc-sd-over-seeds", "bootstrap-se", "mc-sd:batch-means", "seed-sd",
                                                 "posterior-sd", "se", "cluster-se", "robust-se", "delta", "printed-se", "none"]
          and V.VOCABULARY["se_method_port_own_heads"] == ["mc", "mc-?*", "mcse-?*", "monte-carlo", "monte-carlo-?*", "bootstrap",
                                                           "bootstrap-?*", "seed", "seed-?*", "posterior", "posterior-?*"]
          and V.VOCABULARY["se_method_not_port_own_heads"] == ["printed", "regression", "cluster", "robust", "delta-on-printed",
                                                               "t-stat"]
          and V.VOCABULARY["se_method_port_own_excluded_suffix_words"] == ["printed", "regression", "cluster", "robust", "delta-on-printed",
                                                                           "t-stat"])
    # the port-own heads are the README's family tokens with their examples: a family's token, or the token, `-`
    # and a suffix whose first word is none of the excluded words (the suffix rule, this tool's reading of "and
    # the like"); the bare `seed` head and `seed:<detail>` are the seed family; a head running the token into
    # other letters (mcse, mcsefoo, bootstrapped, monte-carlox, posteriorx) is none of them, nor an empty suffix
    for m, ok in (("seed", True), ("seed:draws", True), ("seed-sd", True), ("seed-sd:20-seeds", True), ("mc", True),
                  ("mc-se", True), ("mc-sd", True), ("mc-sd-over-seeds", True), ("mc-sd:batch-means", True),
                  ("mcse-batch", True), ("monte-carlo", True), ("monte-carlo-sd", True), ("bootstrap", True),
                  ("bootstrap-se", True), ("posterior", True), ("posterior-sd", True),
                  ("seed-draws", True), ("seed-replication-sd", True), ("seed-variation", True), ("seed-spread-sd", True),
                  ("mcse", False), ("mcsefoo", False), ("bootstrapped", False), ("monte-carlox", False),
                  ("posteriorx", False), ("mc-", False), ("seed-", False), ("seeds", False), ("mcs", False),
                  ("printed-se", False), ("cluster-se", False), ("delta", False), ("none", False), ("", False), (None, False),
                  # the README's excluded heads are whole tokens (with or without a `:<detail>`): refused
                  ("printed", False), ("regression", False), ("cluster", False), ("robust", False),
                  ("delta-on-printed", False), ("t-stat", False), ("cluster:bootstrap", False), ("t-stat:mc", False),
                  # a family token, `-` and a suffix whose FIRST word is an excluded word is not port-own (a printed
                  # or analytic error re-labelled, or a resampling over the thing the word names); a `:<detail>`
                  # says anything (a cluster bootstrap is bootstrap:cluster)
                  ("mc-printed", False), ("mc-delta-on-printed", False), ("bootstrap-printed-se", False),
                  ("bootstrap-cluster", False), ("bootstrap-robust", False), ("mc-cluster", False), ("mc-regression", False),
                  ("mc-t-stat", False), ("mc-delta", True), ("mc-delta-over-seeds", True), ("mc-delta-on-printed", False), ("posterior-robust", False), ("mcse-printed", False),
                  ("bootstrap:cluster", True), ("seed-sd:t-stat", True), ("mc-sd:printed", True),
                  # a suffix whose first word is another is port-own, whatever follows it
                  ("mc-bootstrap-cluster", True), ("mc-sd-cluster", True), ("mc-sd-printed", True), ("seed-replication-sd", True)):
        check("se_method_port_own(%r) -> %r (the README's family tokens; the suffix rule)" % (m, ok),
              V.se_method_port_own(m) is ok and G.se_method_port_own(m) is ok)
    # the hedges of the prose-approx leg are the README's five words and no other
    for h, ok in (("about 60", True), ("roughly 60", True), ("around 60", True), ("approximately 60", True), ("nearly 60", True),
                  ("almost 60", False), ("some 60", False), ("circa 60", False), ("c. 60", False), ("~60", False), ("\u224860", False),
                  ("60", False)):
        check("_HEDGE_RE matches %r -> %r (the README's five hedges)" % (h, ok),
              bool(V._HEDGE_RE.match(h)) is ok and bool(G._HEDGE_RE.match(h)) is ok)
    check("_HEDGE_RE: one pattern in the validator and the chain function", V._HEDGE_RE.pattern == G._HEDGE_RE.pattern)
    # the README's reproduced_se_method token: a head and an optional `:<detail>`, one pattern in the
    # validator and the chain function
    check("SE_METHOD_RE: the validator's pattern is the chain function's", V.SE_METHOD_RE.pattern == G.SE_METHOD_RE.pattern)
    for m, ok in (("mc-se", True), ("mc-sd:batch-means", True), ("none", True), ("seed-sd:20-seeds", True), ("mc sd", False),
                  ("mc-sd:", False), ("MC-SD", False), ("mc-sd:Batch", False), (":batch", False), ("mc-sd:a:b", False)):
        check("SE_METHOD_RE admits %r -> %r (a head, then an optional `:<detail>`)" % (m, ok), bool(V.SE_METHOD_RE.match(m)) is ok)
    # a token of the layout is an entry of the VOCABULARY lists read whole, its placeholder standing for its
    # form; anything else in a vocabulary cell is S17's refusal, in the three modules alike
    for tok, ok in (("REPRODUCED", True), ("NONRUNNABLE:PACKAGE-DATA-ABSENT", True),
                    ("NONRUNNABLE:SOFTWARE-UNAVAILABLE:gauss", True), ("SOFTWARE-UNAVAILABLE:stata", True),
                    ("two-step-rounding", True), ("flag:non-numeric-print", True), ("other-party-run", True),
                    ("none", True), ("median", True), ("appendix", True),
                    ("NONRUNNABLE", False), ("NONRUNNABLE:", False), ("NONRUNNABLE:UNLISTED-LABEL", False),
                    ("SOFTWARE-UNAVAILABLE", False), ("reproduced", False), ("DIFFERS: rounding", False),
                    ("MC-ERROR ALGORITHM", False), (" REPRODUCED", False), (None, False)):
        check("layout_token(%r) -> %r (an entry of the lists, read whole)" % (tok, ok),
              V.layout_token(tok) is ok and W.layout_token(tok) is ok and G.layout_token(tok) is ok)
    for name in ("status_head", "runnability_label_ok", "status_label", "project_limit_label", "row_class", "null_row_class",
                 "se_method_port_own",
                 "port_se_for_leg", "read_bound", "_bound_number", "_bound_marker", "_bound_second", "_bound_words_marked",
                 "_bound_list_second", "_bound_cite_follows", "_bound_cite_label", "_bound_cite_mark", "_bound_cite_join_end",
                 "_bound_cite_member_end", "_bound_cite_sentence_mark", "_bound_cite_list_word", "_bound_cite_suffixed", "read_qualitative", "print_readings", "within_half_unit", "within_three_se", "two_step_rounds",
                 "sign_flip",
                 "leg_holds", "number_of_record", "legs_met", "differs_consistent", "vs_print_reason_ok", "truncates_to",
                 "range_contains",
                 "chain_print", "rounds_via_chain", "fmt_num", "print_glyph_normal"):
        g, v = getattr(G, name, None), getattr(V, name, None)
        check("status reader twin: %s is one function in both files" % name,
              g is not None and v is not None and inspect.getsource(g) == inspect.getsource(v),
              "absent" if g is None or v is None else "sources differ")
    check("the chain function's null_row_class reads the row alone (one argument, no flag)",
          list(inspect.signature(G.null_row_class).parameters) == ["v"])
    # the chain function's repstatus_class over the four status_reason tokens of a NOT-REPRODUCIBLE row:
    # NO-PRODUCING-CODE is a package-undocumented exclusion unless the row declares not runnable
    # (declares_runnable no: a package-documented exclusion; yes or empty is not no); OUT-OF-SCOPE is
    # open (the chain function names no exclusion class for it), except under declares_runnable no (the
    # declaration governs); NEEDS-ORIGINAL-SOFTWARE, a limit of this project, is open in the same way;
    # NOT-A-CALCULATION counts for nothing; null_row_class reads an OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE
    # row not declared not runnable untested (open, as reproduction_status holds it) and every other such
    # row blocked
    for reason, declared, want, ncls in (("NO-PRODUCING-CODE", "yes", "package-undocumented exclusion", "blocked"),
                                         ("NO-PRODUCING-CODE", "no", "package-documented exclusion", "blocked"),
                                         ("NOT-A-CALCULATION", "yes", "not a calculation", "blocked"),
                                         ("OUT-OF-SCOPE", "yes", "open: NOT-REPRODUCIBLE (OUT-OF-SCOPE)", "untested"),
                                         ("OUT-OF-SCOPE", "", "open: NOT-REPRODUCIBLE (OUT-OF-SCOPE)", "untested"),
                                         ("OUT-OF-SCOPE", "no", "package-documented exclusion", "blocked"),
                                         ("NEEDS-ORIGINAL-SOFTWARE", "yes", "open: NOT-REPRODUCIBLE (NEEDS-ORIGINAL-SOFTWARE)",
                                          "untested"),
                                         ("NEEDS-ORIGINAL-SOFTWARE", "", "open: NOT-REPRODUCIBLE (NEEDS-ORIGINAL-SOFTWARE)",
                                          "untested"),
                                         ("NEEDS-ORIGINAL-SOFTWARE", "no", "package-documented exclusion", "blocked")):
        row = {"value_id": "v1", "status": "NOT-REPRODUCIBLE", "status_reason": reason, "declares_runnable": declared,
               "reproduced": None}
        check("repstatus_class: NOT-REPRODUCIBLE / %s under declares_runnable %r -> %r; null_row_class %s"
              % (reason, declared, want, ncls),
              G.repstatus_class(row) == want and G.null_row_class(row) == (ncls, None) and V.null_row_class(row) == (ncls, None),
              "%r %r" % (G.repstatus_class(row), G.null_row_class(row)))


def status_leg_selftest(check):
    """The status readers and the comparison legs over a table: status_head / row_class /
    null_row_class on every status of the README and on words it does not list; leg_holds on each
    leg under each class; differs_consistent; the port-mc-3se gate; the two-step rounding."""
    G = gen_database_md
    for status, head in (("REPRODUCED", "REPRODUCED"), ("DIFFERS", "DIFFERS"), ("NOT-REPRODUCIBLE", "NOT-REPRODUCIBLE"),
                         ("IN-PROGRESS", "IN-PROGRESS"), ("NONRUNNABLE:PACKAGE-DATA-ABSENT", "NONRUNNABLE"),
                         ("NONRUNNABLE:SOFTWARE-UNAVAILABLE:gauss", "NONRUNNABLE"), ("NONRUNNABLE", None),
                         ("UNLISTED", None), ("DIFFERS: rounding", None), ("NONRUNNABLE:", None), ("reproduced", None), ("", None), (None, None)):
        check("status_head(%r) -> %r" % (status, head), G.status_head(status) == head, repr(G.status_head(status)))
    for label, ok in (("PACKAGE-DATA-ABSENT", True), ("PACKAGE-CODE-ABSENT", True), ("COMPUTE-TOO-HIGH", True),
                      ("SOFTWARE-UNAVAILABLE:stata", True), ("SOFTWARE-UNAVAILABLE:matlab-r2019b", True),
                      ("SOFTWARE-UNAVAILABLE:Stata", False), ("SOFTWARE-UNAVAILABLE:", False), ("unlisted-label", False),
                      ("compute-too-high", False), ("SOFTWARE-UNAVAILABLE", False), ("UNLISTED-LABEL", False), ("", False)):
        check("runnability_label_ok(%r) -> %r" % (label, ok), G.runnability_label_ok(label) is ok)
    for label, pl in (("PACKAGE-DATA-ABSENT", False), ("PACKAGE-CODE-ABSENT", False), ("COMPUTE-TOO-HIGH", True),
                      ("SOFTWARE-UNAVAILABLE:stata", True), ("SOFTWARE-UNAVAILABLE:Stata", False), ("unlisted-label", False),
                      ("", False), (None, False)):
        check("project_limit_label(%r) -> %r (a limit of this project, never a package fact or a non-label)" % (label, pl),
              G.project_limit_label(label) is pl)
    for v, cls, ncls in (({"status": "IN-PROGRESS", "reproduced": None}, "in_progress", ("untested", None)),
                         ({"status": "NONRUNNABLE:PACKAGE-DATA-ABSENT", "reproduced": None}, "nonrunnable", ("nonrunnable", None)),
                         ({"status": "NONRUNNABLE:PACKAGE-CODE-ABSENT", "reproduced": None, "declares_runnable": "yes"}, "nonrunnable", ("nonrunnable", None)),
                         # a limit of this project: never the anchor, counted untested (WORKFLOW.md 7.2)
                         ({"status": "NONRUNNABLE:COMPUTE-TOO-HIGH", "reproduced": None}, "nonrunnable", ("untested", None)),
                         ({"status": "NONRUNNABLE:SOFTWARE-UNAVAILABLE:gauss", "reproduced": None, "declares_runnable": "yes"}, "nonrunnable", ("untested", None)),
                         # a documented restriction: blocked by declaration, out of the class
                         ({"status": "NONRUNNABLE:PACKAGE-DATA-ABSENT", "reproduced": None, "declares_runnable": "no"}, "nonrunnable", ("blocked", None)),
                         # an IN-PROGRESS row under the declaration: the declaration governs, as for every other status
                         ({"status": "IN-PROGRESS", "reproduced": None, "declares_runnable": "no"}, "in_progress", ("blocked", None)),
                         ({"status": "IN-PROGRESS", "reproduced": None, "declares_runnable": "yes"}, "in_progress", ("untested", None)),
                         ({"status": "NOT-REPRODUCIBLE", "reproduced": None}, "not_reproducible", ("blocked", None)),
                         ({"status": "REPRODUCED", "reproduced": 1.0}, "reproduced", None),
                         ({"status": "DIFFERS", "reproduced": 1.0}, "differs", None)):
        check("row_class(%s) -> %r" % (v["status"], cls), G.row_class(v) == cls, repr(G.row_class(v)))
        if ncls is not None:
            check("null_row_class(%s, declares_runnable=%r) -> %r" % (v["status"], v.get("declares_runnable", ""), ncls),
                  G.null_row_class(v) == ncls, repr(G.null_row_class(v)))
    got = G.null_row_class({"status": "REPRODUCED", "reproduced": None})
    check("null_row_class on a REPRODUCED status with no port value: untested with the contradiction named",
          got[0] == "untested" and got[1] is not None and "null reproduced" in got[1], repr(got))
    got = G.null_row_class({"status": "UNLISTED", "reproduced": None})
    check("null_row_class on a status outside the README: untested with the contradiction named (not a status of the README)",
          got[0] == "untested" and got[1] is not None and "not a status" in got[1], repr(got))
    for m, ok in (("mc-se", True), ("bootstrap-se", True), ("mc-sd-over-seeds", True), ("posterior-sd", True), ("resample-se", False),
                  ("sim-se", False), ("replicates-sd", False), ("quantile-band", False), ("subsample-se", False), ("seed-sd", True), ("mc-sd:batch-means", True), ("mcse-batch", True), ("delta-on-printed", False), ("t-stat", False),
                  ("se", False), ("cluster-se", False), ("robust-se", False), ("delta", False), ("printed-se", False), ("none", False), ("", False)):
        check("se_method_port_own(%r) -> %r" % (m, ok), G.se_method_port_own(m) is ok)

    def row(rep, leg="half-unit", cls="plain", printed="", parsed="", dec=None, **kw):
        r = R("x", "x", rep, "REPRODUCED", printed=printed, comparison_leg=leg, comparison_class=cls,
              printed_parsed=parsed, printed_decimals=dec)
        r.update(kw)
        return r
    table = [
        # (description, row, published, want)
        ("half-unit: 0.504 against 0.50", row(0.504), "0.50", True),
        ("half-unit: 0.506 against 0.50 (beyond)", row(0.506), "0.50", False),
        ("half-unit: an exact tie 0.1175 against .118 is within", row(0.1175), ".118", True),
        ("half-unit: 0.435 against .44 (a tie) is within", row(0.435), ".44", True),
        ("half-unit: exactly half a unit (0.125 against 0.13, gap 0.005, not printing as 0.13) meets the leg: the bound is inclusive", row(0.125, parsed="0.13", dec=2), "0.13", True),
        ("half-unit: exactly half a unit above (0.375 against 0.37) meets the leg", row(0.375, parsed="0.37", dec=2), "0.37", True),
        ("half-unit: a hair beyond half a unit (0.1249 against 0.13, gap 0.0051) misses", row(0.1249, parsed="0.13", dec=2), "0.13", False),
        ("half-unit under plain: a hyphen minus is a true sign (print -0.25, port 0.25: a sign flip meets no numeric leg)", row(0.25), "-0.25", False),
        ("half-unit under plain: a U+2212 minus is a true sign (print \u22120.25, port 0.25 misses)", row(0.25), "\u22120.25", False),
        ("half-unit under plain: the signed print against the signed port holds (\u22120.25 against -0.2504)", row(-0.2504), "\u22120.25", True),
        ("half-unit: a starred print", row(0.0312), ".031***", True),
        ("half-unit: a range containing the print", row({"min": 0.58, "max": 0.66}), "0.62", True),
        ("half-unit: a range beside the print", row({"min": 0.58, "max": 0.66}), "0.70", False),
        ("half-unit: an exponent print at the place of its last mantissa digit", row(-2.2612e-05), "-2.26E-05", True),
        ("half-unit: the printed token's own decimals set the half-unit (a recorded 2 does not loosen a three-decimal print)", row(0.504, dec=2), "0.500", False),
        ("half-unit: the recorded reading stands where the reader yields nothing (`almost 60 percent`, printed_parsed 60)", row(59.6, parsed="60", dec=0), "almost 60 percent", True),
        ("half-unit: a plus-signed print read as recorded (+0.18, printed_parsed 0.18)", row(0.182, parsed="0.18", dec=2), "+0.18", True),
        # the README's comparison_class row: `en-dash` is the dash ending a printed range, the token read as the
        # unsigned end `+y` (never its negative); `en-dash-minus` is a leading en dash, U+2013, read as the minus sign
        ("half-unit under en-dash: the dash ends a range, the unsigned end is read (8.77 against –8.77)", row(8.77, cls="en-dash"), "–8.77", True),
        ("half-unit under en-dash: never the negative (-8.77 against –8.77 misses)", row(-8.77, cls="en-dash"), "–8.77", False),
        ("half-unit under en-dash: a spaced dash (0.9158 against – 0.92)", row(0.9158, cls="en-dash"), "– 0.92", True),
        ("half-unit under en-dash: a U+2212 glyph ending a range (0.6238 against − 0.62)", row(0.6238, cls="en-dash"), "− 0.62", True),
        ("half-unit under en-dash: a hyphen ending a range (21.44 against -21)", row(21.44, cls="en-dash"), "-21", True),
        ("half-unit under en-dash: a unit word after the range end (9.397 against –9 percent)", row(9.397, cls="en-dash"), "–9 percent", True),
        ("half-unit under en-dash-minus: a leading U+2013 read as the minus sign", row(-8.77, cls="en-dash-minus"), "–8.77", True),
        ("half-unit under en-dash-minus: the positive port misses (a sign flip)", row(8.77, cls="en-dash-minus"), "–8.77", False),
        ("half-unit under en-dash-minus: the en dash after an opening bracket ((–0.09%) against -0.0917)", row(-0.0917, cls="en-dash-minus"), "(–0.09%)", True),
        ("half-unit under en-dash-minus: an em dash is not the README's U+2013 (nothing read)", row(-8.77, cls="en-dash-minus"), "—8.77", False),
        ("half-unit under jpe-sign-glyph: a leading glyph run read as a minus", row(-8.77, cls="jpe-sign-glyph"), "¬8.77", True),
        ("half-unit under percent-as-fraction: 41.2% read as 0.412", row(0.4123, cls="percent-as-fraction"), "41.2%", True),
        ("half-unit under percent-as-fraction: 7359.47 percent read as 73.5947", row(73.5947, cls="percent-as-fraction"), "7359.47 percent", True),
        ("half-unit under percent-as-fraction: basis points read over ten thousand", row(0.7352481937, cls="percent-as-fraction"), "7352.48 basis points", True),
        ("half-unit under percent-as-fraction: log points carry no scale (nothing read)", row(73.5361805, cls="percent-as-fraction"), "7353.62 log points", False),
        ("half-unit under unit-word-stripped: the number before the word", row(7346.268, cls="unit-word-stripped"), "7346.27 percent", True),
        ("half-unit under unit-word-stripped: a scaled port value misses", row(73.46, cls="unit-word-stripped"), "7346.27 percent", False),
        ("half-unit under token-reading: the row's printed_parsed, never the print", row(0.42, cls="token-reading", parsed="0.42", dec=2), "Panel B: 0.42", True),
        ("half-unit under token-reading: an empty printed_parsed reads nothing", row(0.42, cls="token-reading"), "Panel B: 0.42", False),
        ("half-unit under plain: a print the reader refuses yields nothing", row(0.5), "0.123a", False),
        ("half-unit under flag:non-numeric-print: not compared (None)", row(0.5, cls="flag:non-numeric-print"), "0.123a", None),
        ("half-unit under reason:printconv-narrative: not compared (None)", row(0.5, cls="reason:printconv-narrative"), "words", None),
        ("printed-truncation: 1.2399 against 1.23", row(1.2399, leg="printed-truncation", cls="printconv:truncation"), "1.23", True),
        ("printed-truncation: 0.947377931 against 0.94737", row(0.947377931, leg="printed-truncation", cls="printconv:truncation"), "0.94737", True),
        ("printed-truncation: 1.2301 against 1.24 misses", row(1.2301, leg="printed-truncation", cls="printconv:truncation"), "1.24", False),
        ("printed-truncation under percent-as-fraction", row(73.46277912, leg="printed-truncation", cls="percent-as-fraction"), "7346.27 percent", True),
        ("printed-truncation on an exponent unit-word print (1e2 pp against 150)", row(150, leg="printed-truncation", cls="unit-word-stripped"), "1e2 pp", True),
        ("relative-0.1pct: 1000.9 against 1000 (0.09 percent)", row(1000.9, leg="relative-0.1pct"), "1000", True),
        ("relative-0.1pct: 1001.1 against 1000 (0.11 percent) misses", row(1001.1, leg="relative-0.1pct"), "1000", False),
        ("relative-0.1pct: a printed zero needs a zero", row(0.0, leg="relative-0.1pct"), "0", True),
        ("relative-0.1pct on a stochastic port (a port-own se method): admitted, 1000.9 against 1000", row(1000.9, leg="relative-0.1pct", reproduced_se=0.2, reproduced_se_method="mc-sd-over-seeds", reproduced_se_n=20), "1000", True),
        ("relative-0.1pct on a stochastic port beyond 0.1 percent misses", row(1001.1, leg="relative-0.1pct", reproduced_se=0.2, reproduced_se_method="mc-sd-over-seeds", reproduced_se_n=20), "1000", False),
        ("prose-approx: `about 7362 percent` against 7362.4 (within one unit)", row(7362.4, leg="prose-approx", cls="prose-approx"), "about 7362 percent", True),
        ("prose-approx: `roughly 65 percent` against 0.65 (the scaled reading)", row(0.65, leg="prose-approx", cls="prose-approx"), "roughly 65 percent", True),
        ("prose-approx: `approximately 0.5` against 0.62 misses", row(0.62, leg="prose-approx", cls="prose-approx"), "approximately 0.5", False),
        ("bound: `less than 20 percent` against 18.3 (printed_parsed <20.0)", row(18.3, leg="bound", cls="bound", parsed="<20.0"), "less than 20 percent", True),
        ("bound: strictness -- 20.0 is not less than 20", row(20.0, leg="bound", cls="bound", parsed="<20.0"), "less than 20 percent", False),
        ("bound: `at least 3` read from the print when printed_parsed is empty", row(3.0, leg="bound", cls="bound"), "at least 3", True),
        ("bound: `above 0.5` against 0.4 misses", row(0.4, leg="bound", cls="bound", parsed=">0.5"), "above 0.5", False),
        ("bound: no bound read -> None", row(0.4, leg="bound", cls="bound"), "sizeable", None),
        ("qualitative: `positive` against 0.41", row(0.41, leg="qualitative", parsed="positive"), "positive and significant", True),
        ("qualitative: `positive` against -0.41 misses", row(-0.41, leg="qualitative", parsed="positive"), "positive and significant", False),
        ("qualitative: `negative` against -0.41", row(-0.41, leg="qualitative", parsed="negative"), "negative", True),
        ("qualitative: `p<0.05` against 0.021", row(0.021, leg="qualitative", parsed="p<0.05"), "significant at the 5 percent level", True),
        ("qualitative: `p<0.05` against 0.07 misses", row(0.07, leg="qualitative", parsed="p<0.05"), "significant at the 5 percent level", False),
        ("qualitative: an empty token stands as recorded (None)", row(0.07, leg="qualitative"), "significant", None),
        ("recorded-status: None (the article's own verification status stands) on a print that yields no number", row(0.5, leg="recorded-status", cls="recorded-status"), "words", None),
        ("recorded-status: None where the half-unit leg holds all the same", row(0.7312, leg="recorded-status", cls="recorded-status"), "0.731", None),
        ("recorded-status: None where the value meets no leg", row(9.9, leg="recorded-status", cls="recorded-status"), "0.731", None),
        ("recorded-status: the recorded printed_parsed is the number of record (9.9 against printed_parsed 9.9)", row(9.9, leg="recorded-status", cls="recorded-status", parsed="9.9", dec=1), "0.731", None),
        ("half-unit reads the recorded printed_parsed, never a re-parse of the print (9.9 against printed_parsed 9.9 under a print 1.23)", row(9.9, parsed="9.9", dec=1), "1.23", True),
        ("half-unit reads the recorded printed_parsed: 1.23 against printed_parsed 9.9 misses although the print reads 1.23", row(1.23, parsed="9.9", dec=1), "1.23", False),
        ("prose-approx reads the recorded printed_parsed: `roughly 65 percent` with printed_parsed 65 against 0.65 misses (the fraction is the other reading)", row(0.65, leg="prose-approx", cls="prose-approx", parsed="65", dec=0), "roughly 65 percent", False),
        ("prose-approx reads the recorded printed_parsed: printed_parsed 0.65 against 0.65 holds", row(0.65, leg="prose-approx", cls="prose-approx", parsed="0.65", dec=2), "roughly 65 percent", True),
        ("half-unit under en-dash-minus with printed_parsed recorded: -0.25 against printed_parsed -0.25", row(-0.2504, cls="en-dash-minus", parsed="-0.25", dec=2), "–0.25", True),
        ("port-mc-3se with a detail-suffixed method (mc-sd:batch-means) is the port's own error", row(0.00243, leg="port-mc-3se", reproduced_se=0.004, reproduced_se_method="mc-sd:batch-means"), "0.01387", True),
        # the three-times-error bound is inclusive and read on the decimal digits: a gap of exactly three errors is within
        ("port-mc-3se: an exact tie (0.122 against 0.125, se 0.001: the gap is three errors) is within", row(0.122, leg="port-mc-3se", reproduced_se=0.001, reproduced_se_method="mc-se", reproduced_se_n=20), "0.125", True),
        ("port-mc-3se: an exact tie from above (0.128 against 0.125, se 0.001) is within", row(0.128, leg="port-mc-3se", reproduced_se=0.001, reproduced_se_method="mc-se", reproduced_se_n=20), "0.125", True),
        ("port-mc-3se: just outside (0.12199 against 0.125, se 0.001: the gap is 0.00301) misses", row(0.12199, leg="port-mc-3se", reproduced_se=0.001, reproduced_se_method="mc-se", reproduced_se_n=20), "0.125", False),
        ("port-mc-3se: a gap equal to three times a computed error to 12 significant digits (0.32 against 0.35, se 0.009999999999999995) is within", row(0.32, leg="port-mc-3se", reproduced_se=0.009999999999999995, reproduced_se_method="mc-se", reproduced_se_n=9), "0.35", True),
        ("port-mc-3se: a gap larger than three times the error by a relative 1e-9 (0.32 against 0.35, se 0.00999999999) misses", row(0.32, leg="port-mc-3se", reproduced_se=0.00999999999, reproduced_se_method="mc-se", reproduced_se_n=9), "0.35", False),
        ("port-mc-3se: within three times the port's own error", row(0.00243, leg="port-mc-3se", reproduced_se=0.004, reproduced_se_method="mc-se"), "0.01387", True),
        ("port-mc-3se: beyond three times the error misses", row(0.00243, leg="port-mc-3se", reproduced_se=0.003, reproduced_se_method="mc-se"), "0.01387", False),
        ("port-mc-3se: an analytic error is refused", row(0.00243, leg="port-mc-3se", reproduced_se=0.004, reproduced_se_method="cluster-se"), "0.01387", False),
        ("port-mc-3se: a zero error is refused", row(0.00243, leg="port-mc-3se", reproduced_se=0, reproduced_se_method="mc-se"), "0.01387", False),
        ("port-mc-3se: a pending error is refused", row(0.00243, leg="port-mc-3se", reproduced_se="pending", reproduced_se_method="mc-se"), "0.01387", False),
        ("port-mc-3se: an error at or above the print is refused", row(0.00243, leg="port-mc-3se", reproduced_se=0.02, reproduced_se_method="mc-se"), "0.01387", False),
        # the count `reproduced_se_n`: the README's form (an integer, a description, or empty) with no minimum;
        # the leg admits each and its line names the count (a description's leading whole number reads as the count)
        ("port-mc-3se: a count of 3 is admitted (the README sets no minimum)", row(0.00243, leg="port-mc-3se", reproduced_se=0.004, reproduced_se_method="mc-sd-over-seeds", reproduced_se_n=3), "0.01387", True),
        ("port-mc-3se: a count stated as `3 seeds` is admitted", row(0.00243, leg="port-mc-3se", reproduced_se=0.004, reproduced_se_method="mc-sd-over-seeds", reproduced_se_n="3 seeds"), "0.01387", True),
        ("port-mc-3se: an empty count is admitted", row(0.00243, leg="port-mc-3se", reproduced_se=0.004, reproduced_se_method="mc-sd-over-seeds", reproduced_se_n=None), "0.01387", True),
        ("port-mc-3se: a description without a leading count is admitted", row(0.00243, leg="port-mc-3se", reproduced_se=0.004, reproduced_se_method="bootstrap-se", reproduced_se_n="the bootstrap draws of the design"), "0.01387", True),
        # the article's own replication count (`paper-n-<m>` in the method's detail) is named on the leg line and
        # enters no arithmetic; the leg is the README's row, three times the port's own error
        ("port-mc-3se: beyond three of the port's own error misses (gap 0.01144, se 0.003)", row(0.00243, leg="port-mc-3se", reproduced_se=0.003, reproduced_se_method="mc-se", reproduced_se_n=400), "0.01387", False),
        ("port-mc-3se: the article's count stated enters no arithmetic (gap 0.01144, se 0.003 misses)", row(0.00243, leg="port-mc-3se", reproduced_se=0.003, reproduced_se_method="mc-se:paper-n-100", reproduced_se_n=400), "0.01387", False),
        ("port-mc-3se: the article's count without the port's count reads the port's own error", row(0.00243, leg="port-mc-3se", reproduced_se=0.003, reproduced_se_method="mc-se:paper-n-100", reproduced_se_n=None), "0.01387", False),
        # a sign flip against the port meets no numeric leg (the README's plain-class rule), whatever the leg's
        # arithmetic says: print 0.410, port -0.41, a port-own error of 0.3 (within three times by arithmetic)
        ("port-mc-3se: a sign flip within three times the port's own error is refused (print 0.410, port -0.41, se 0.3)", row(-0.41, leg="port-mc-3se", parsed="0.41", dec=3, reproduced_se=0.3, reproduced_se_method="mc-sd-over-seeds", reproduced_se_n=20), "0.410", False),
        ("port-mc-3se: the same sign within three times the error holds (print 0.410, port 0.2, se 0.3)", row(0.2, leg="port-mc-3se", parsed="0.41", dec=3, reproduced_se=0.3, reproduced_se_method="mc-sd-over-seeds", reproduced_se_n=20), "0.410", True),
        ("printed-truncation: a sign flip is refused (print 0.410, port -0.41)", row(-0.41, leg="printed-truncation", parsed="0.41", dec=3), "0.410", False),
        ("relative-0.1pct: a sign flip is refused (print 0.410, port -0.41)", row(-0.41, leg="relative-0.1pct", parsed="0.41", dec=3), "0.410", False),
        ("prose-approx: a sign flip within one unit by arithmetic is refused (`about 0.1` against -1e-11)", row(-1e-11, leg="prose-approx", cls="prose-approx", parsed="0.1", dec=1), "about 0.1", False),
        # the bound leg reads no sign of its own (the README's bound rule: met when the value satisfies the bound as
        # printed, in its direction and strictness): a value of the opposite sign to the limit that satisfies the bound holds
        ("bound: a port of the opposite sign to the limit that satisfies the bound holds (`less than 0.05` against -0.03)", row(-0.03, leg="bound", cls="bound", parsed="<0.05"), "less than 0.05", True),
        ("bound: `at most 3` against -2 holds", row(-2.0, leg="bound", cls="bound", parsed="<=3"), "at most 3", True),
        ("bound: `above -1` against 0.5 holds", row(0.5, leg="bound", cls="bound", parsed=">-1"), "above -1", True),
        ("bound: an unsatisfied bound of the opposite sign is refused (`above 1` against -0.5)", row(-0.5, leg="bound", cls="bound", parsed=">1"), "above 1", False),
        ("bound: the same sign under the limit holds (`less than 20 percent` against 3)", row(3.0, leg="bound", cls="bound", parsed="<20"), "less than 20 percent", True),
        ("half-unit: a flipped range (both ends negative against 0.410) is refused", row({"min": -0.5, "max": -0.3}, parsed="0.41", dec=3), "0.410", False),
        ("a leg outside the README -> None", row(0.5, leg="printed-rounding"), "0.5", None),
    ]
    for a, b, want in ((-0.41, 0.41, True), (0.41, 0.41, False), (0.41, -0.41, True), (0.0, 0.41, False), (-0.41, 0.0, False),
                       ({"min": -0.5, "max": -0.3}, 0.41, True), ({"min": -0.5, "max": 0.3}, 0.41, False), ("x", 0.41, False),
                       (None, 0.41, False), (-0.41, None, False)):
        sf_g, sf_v = getattr(G, "sign_flip", None), getattr(ledger_validate, "sign_flip", None)
        check("sign_flip(%r, %r) -> %r (both nonzero, opposite signs; a range by both ends)" % (a, b, want),
              sf_g is not None and sf_v is not None and sf_g(a, b) is want and sf_v(a, b) is want,
              "absent" if sf_g is None or sf_v is None else "%r / %r" % (sf_g(a, b), sf_v(a, b)))
    for desc, r, pub, want in table:
        got, detail = G.leg_holds(r, pub)
        check("leg_holds: %s -> %r" % (desc, want), got is want, "%r (%s)" % (got, detail[:90]))
    # the port-mc-3se leg line names the count as the field states it
    for n, named in ((3, "3"), (12, "12"), ("3 seeds", "3"), (None, "count not stated"), ("the draws of the design", "count not stated")):
        got, detail = G.leg_holds(row(0.00243, leg="port-mc-3se", reproduced_se=0.004, reproduced_se_method="mc-sd-over-seeds", reproduced_se_n=n), "0.01387")
        want = "port-mc-3se: |0.00243 - 0.01387| <= 3 x 0.004 (reproduced_se_n %s)" % named
        check("port-mc-3se leg line names the count (%r)" % (n,), got is True and detail == want, detail)
    got, detail = G.leg_holds(row(0.00243, leg="port-mc-3se", reproduced_se=0.003, reproduced_se_method="mc-se:paper-n-100", reproduced_se_n=400), "0.01387")
    check("port-mc-3se leg line names the article's count as a fact", got is False and detail.endswith(
        "(reproduced_se_n 400, paper-n 100)"), detail)
    check("port_se_for_leg returns the port's own error whatever the article's count",
          G.port_se_for_leg({"reproduced_se": 0.003, "reproduced_se_method": "mc-se:paper-n-100", "reproduced_se_n": 400}, 1.0) == (0.003, None)
          and G.port_se_for_leg({"reproduced_se": 0.4, "reproduced_se_method": "mc-se:paper-n-100", "reproduced_se_n": 10000}, 1.0) == (0.4, None)
          and G.port_se_for_leg({"reproduced_se": 9.2, "reproduced_se_method": "seed-sd:paper-n-1", "reproduced_se_n": 100}, 1.0)
          == (None, "reproduced_se at or above the magnitude of the printed value"))
    check("se_paper_count reads the detail word", G.se_paper_count("mc-se:paper-n-100") == 100 and G.se_paper_count("mc-se") is None
          and G.se_paper_count("mc-se:paper-n-many") is None and G.se_paper_count("mc-sd:batch-means_paper-n-50") == 50
          and G.se_paper_count("mc-se:paper-n-100.batch-means") is None)
    V = ledger_validate
    # the count is the whole word: a number written with a point or an underscore after the digits is no count
    check("se_paper_count: paper-n-1.5, paper-n-1_000, paper-n-2.5e3 (anything after the digits) read None in both files",
          all(G.se_paper_count("mc-se:%s" % w) is None and V.se_paper_count("mc-se:%s" % w) is None
              for w in ("paper-n-1.5", "paper-n-1_000", "paper-n-2.5e3", "paper-n-2e3", "paper-n-1.", "paper-n-", "paper-n-100.batch-means",
                        "paper-n-100-x"))
          and G.se_paper_count("mc-sd:batch-means.paper-n-100") == 100 and V.se_paper_count("mc-sd:batch-means_paper-n-100") == 100,
          repr([G.se_paper_count("mc-se:%s" % w) for w in ("paper-n-1.5", "paper-n-1_000", "paper-n-2.5e3")]))
    # the word's digits are ASCII, nothing follows them (not a line break), and the detail holds exactly one paper-n
    # word, its last: Unicode digits, a trailing newline and two words read None in both files
    check("se_paper_count: Unicode digits, a trailing newline and two paper-n words read None in both files; one last word reads",
          all(G.se_paper_count("mc-se:%s" % w) is None and V.se_paper_count("mc-se:%s" % w) is None
              for w in ("paper-n-\u0661\u0660\u0660", "paper-n-\uff11\uff10\uff10", "paper-n-1\u0660\u0660", "paper-n-100\n", "paper-n-100\r\n",
                        "paper-n-50.paper-n-100", "paper-n-50_paper-n-100", "paper-n-100.paper-n-100", "paper-n-100.paper-n-many"))
          and G.se_paper_count("mc-se:paper-n-100") == 100 and V.se_paper_count("mc-se:paper-n-0") == 0
          and __import__("inspect").getsource(G.se_paper_count) == __import__("inspect").getsource(V.se_paper_count),
          repr([G.se_paper_count("mc-se:%s" % w) for w in ("paper-n-\u0661\u0660\u0660", "paper-n-100\n", "paper-n-50.paper-n-100")]))
    # the DIFFERS refusal names the error the leg used, the port's own: print 100, port 99.0, se 0.4 under
    # mc-se:paper-n-100 over 10000 runs is within 3 x 0.4 and the port-mc-3se leg holds
    _d = row(99.0, status="DIFFERS", leg="", reproduced_se=0.4, reproduced_se_method="mc-se:paper-n-100", reproduced_se_n=10000, vs_print_reason="MC-ERROR")
    _ok, _detail = G.differs_consistent(_d, "100")
    check("differs_consistent: the port-mc-3se message names the port's own error 0.4 (mc-se:paper-n-100, n 10000) in both files",
          _ok is False and "port's own error 0.4 (mc-se:paper-n-100, n 10000)" in _detail
          and V.differs_consistent(_d, "100") == (_ok, _detail),
          repr(_detail))
    # the count is named as the leg line names it: a description's leading whole number, `count not stated` when the
    # field is empty or names no count -- never the field's raw value
    for _n, _named in (("3 seeds", "n 3"), (None, "count not stated"), ("", "count not stated"), ("the draws of the design", "count not stated")):
        _d = row(99.0, status="DIFFERS", leg="", reproduced_se=0.4, reproduced_se_method="mc-se", reproduced_se_n=_n, vs_print_reason="MC-ERROR")
        _ok, _detail = G.differs_consistent(_d, "100")
        check("differs_consistent: the port-mc-3se message with reproduced_se_n %r names the count as %r in both files" % (_n, _named),
              _ok is False and "port's own error 0.4 (mc-se, %s)" % _named in _detail and "None" not in _detail
              and V.differs_consistent(_d, "100") == (_ok, _detail), repr(_detail))
    for desc, rep, pub, cls, reason, want in (
            ("a DIFFERS value beyond half a unit is consistent", 1.9, "2.31", "", "BUG", True),
            ("a DIFFERS value within half a unit contradicts its status", 2.312, "2.31", "", "BUG", False),
            ("a DIFFERS value on an exact tie contradicts its status", 0.1175, ".118", "", "BUG", False),
            ("ROUNDING / two-step-rounding: 15.847610745 -> 15.85 -> 15.9 (beyond 0.1 percent of the print)", 15.847610745, "15.9", "two-step-rounding", "ROUNDING", True),
            ("ROUNDING / two-step-rounding: 0.749 -> 0.75 -> 0.8", 0.749, "0.8", "two-step-rounding", "ROUNDING", True),
            ("ROUNDING / two-step-rounding: no intermediate precision carries 15.8401729 to 15.9", 15.8401729, "15.9", "two-step-rounding", "ROUNDING", False),
            ("a DIFFERS value printed as words decides nothing (None)", 0.42, "about a half", "", "BUG", None),
            ("a DIFFERS range beside the print is consistent", {"min": 0.53, "max": 0.55}, "0.50", "", "MC-ERROR", True),
            # the relative-0.1pct leg on a deterministic port: a DIFFERS value within 0.1 percent of the print (beyond
            # the half-unit) meets that leg and contradicts its status
            ("a DIFFERS value within 0.1 percent of a four-digit print (1000.9 against 1000) contradicts its status", 1000.9, "1000", "", "BUG", False),
            ("a DIFFERS value beyond 0.1 percent of the print (1001.1 against 1000) is consistent", 1001.1, "1000", "", "BUG", True),
            # the README's comparison_leg row: a two-step rounding meets no leg only BEYOND 0.1 percent of the print;
            # within 0.1 percent on the same sign the relative-0.1pct leg holds whatever the comparison's head said
            ("ROUNDING / two-step-rounding on a five-digit print within 0.1 percent (6615.847610745 -> 6615.9) is refused on the relative leg", 6615.847610745, "6615.9", "two-step-rounding", "ROUNDING", False),
            ("ROUNDING / two-step-rounding: a value within 0.1 percent that no two-step rounding carries to the print is refused too", 6615.8401729, "6615.9", "two-step-rounding", "ROUNDING", False),
            ("ROUNDING / two-step-rounding on a sign flip (-15.847610745 against 15.9) stands: no numeric leg, and no two-step rounding, reaches the print", -15.847610745, "15.9", "two-step-rounding", "ROUNDING", False),
            # a flipped DIFFERS cell stands on every numeric leg (the README's plain-class rule), the port-mc-3se leg included
            ("a DIFFERS value of the opposite sign (print 0.410, port -0.41) stands on every numeric leg", -0.41, "0.410", "", "MC-ERROR", True)):
        r = R("x", "x", rep, "DIFFERS", printed=pub, vs_print_reason=reason, comparison_class=cls)
        got, detail = G.differs_consistent(r, pub)
        check("differs_consistent: %s -> %r" % (desc, want), got is want, "%r (%s)" % (got, detail[:90]))
    # a DIFFERS cell meets NO leg: every leg readable from the row is held against it -- one refused and one
    # standing row per leg (bound in its direction and strictness; prose-approx within one unit of the number an
    # approximate statement states; printed-truncation; qualitative from printed_parsed or the print's word);
    # a print read on no leg decides nothing (None, never a crash); the two-step exception keeps its legs
    for desc, rep, pub, kw, want in (
            ("a bound print 'less than 0.05' against 0.03 is refused on the bound leg (and never raises)", 0.03, "less than 0.05", {}, False),
            ("a bound print 'less than 0.05' against 0.07 stands", 0.07, "less than 0.05", {}, True),
            ("a strict bound on its limit (0.05 against 'less than 0.05') stands", 0.05, "less than 0.05", {}, True),
            ("a non-strict bound on its limit (0.05 against 'at most 0.05') is refused", 0.05, "at most 0.05", {}, False),
            ("a bound in printed_parsed ('<0.05') against 0.03 is refused", 0.03, "see table", {"printed_parsed": "<0.05"}, False),
            ("a deterministic value within 0.1 percent (0.4103 against 0.4100) is refused on the relative-0.1pct leg", 0.4103, "0.4100", {}, False),
            ("0.4199 against 0.419 is refused on the printed-truncation leg", 0.4199, "0.419", {}, False),
            ("0.4209 against 0.419 stands", 0.4209, "0.419", {}, True),
            ("'about 0.41' against 0.418 is refused on the prose-approx leg (within one unit of the last digit)", 0.418, "about 0.41", {}, False),
            ("'roughly 0.41' against 0.42 (exactly one unit) is refused on the prose-approx leg", 0.42, "roughly 0.41", {}, False),
            ("'about 0.41' against 0.43 stands", 0.43, "about 0.41", {}, True),
            ("'about 0.41' against a range containing 0.41 is refused", {"min": 0.40, "max": 0.45}, "about 0.41", {}, False),
            ("a statement token in printed_parsed ('positive') against 0.3 is refused on the qualitative leg", 0.3, "positive", {"printed_parsed": "positive"}, False),
            ("the print's own word 'negative' against -0.3 is refused on the qualitative leg", -0.3, "negative", {}, False),
            ("the print's own word 'negative' against 0.3 stands", 0.3, "negative", {}, True),
            ("a p-value level token ('p<0.05') against 0.03 is refused on the qualitative leg", 0.03, "significant", {"printed_parsed": "p<0.05"}, False),
            ("a print read on no leg ('see the text') decides nothing", 0.3, "see the text", {}, None),
            ("a bound print under the two-step class decides nothing where the bound does not hold (no number to carry)", 0.07, "less than 0.05", {"comparison_class": "two-step-rounding", "vs_print_reason": "ROUNDING"}, None),
            ("two-step-rounding on a negative value (-0.646513035 -> -0.65 -> -0.7) stands: its truncation toward zero (-0.6) is not the print", -0.646513035, "-0.7", {"comparison_class": "two-step-rounding", "vs_print_reason": "ROUNDING"}, True),
            ("two-step-rounding on a hedged print ('about 15.9' against 15.847610745) stands: prose-approx is not held against it", 15.847610745, "about 15.9", {"comparison_class": "two-step-rounding", "vs_print_reason": "ROUNDING"}, True),
            ("a flipped DIFFERS value with a port-own error (print 0.410, port -0.41, se 0.3) stands: the port-mc-3se leg refuses the flip", -0.41, "0.410", {"reproduced_se": 0.3, "reproduced_se_method": "mc-sd-over-seeds", "reproduced_se_n": 20, "vs_print_reason": "MC-ERROR"}, True)):
        r = R("x", "x", rep, "DIFFERS", printed=pub, vs_print_reason=kw.pop("vs_print_reason", "ALGORITHM"), **kw)
        got, detail = G.differs_consistent(r, pub)
        check("differs_consistent: %s -> %r" % (desc, want), got is want, "%r (%s)" % (got, detail[:90]))
    got, detail = G.differs_consistent(R("x", "x", 0.418, "DIFFERS", printed="about 0.41", vs_print_reason="ALGORITHM"), "about 0.41")
    check("differs_consistent names the prose-approx leg first on an approximate statement", "the prose-approx leg holds" in detail, detail[:120])
    got, detail = G.differs_consistent(R("x", "x", 0.3, "DIFFERS", printed="see the text", vs_print_reason="ALGORITHM"), "see the text")
    check("differs_consistent says which readings failed where no leg could be read", "no leg could be read" in detail and "nothing decided" in detail, detail[:120])
    # a DIFFERS cell meets NO leg, the port-mc-3se leg included (the README's MC-ERROR token: a gap
    # within three times the port's own uncertainty is REPRODUCED on that leg)
    for desc, rep, se, method, want in (
            ("DIFFERS/MC-ERROR within three port-own errors of the print contradicts its status (0.44 against 0.41, se 0.012)", 0.44, 0.012, "mc-sd-over-seeds", False),
            ("DIFFERS/MC-ERROR beyond three port-own errors is consistent (0.45 against 0.41, se 0.012)", 0.45, 0.012, "mc-sd-over-seeds", True),
            ("DIFFERS within three analytic errors carries no port-mc-3se leg: consistent", 0.44, 0.012, "cluster-se", True),
            ("DIFFERS with a zero port-own error: no leg, consistent", 0.44, 0, "mc-sd-over-seeds", True),
            ("DIFFERS with a port-own error at or above the print: no leg, consistent", 0.44, 0.5, "mc-sd-over-seeds", True),
            # the relative-0.1pct leg on a stochastic port (the README admits it beside port-mc-3se): a DIFFERS/MC-ERROR cell
            # within 0.1 percent of the print meets that leg and contradicts its status; beyond it, consistent
            ):
        r = R("x", "x", rep, "DIFFERS", printed="0.41", vs_print_reason="MC-ERROR", reproduced_se=se, reproduced_se_method=method, reproduced_se_n=20)
        got, detail = G.differs_consistent(r, "0.41")
        check("differs_consistent: %s -> %r" % (desc, want), got is want, "%r (%s)" % (got, detail[:90]))
    # the relative-0.1pct leg on a stochastic port (the README admits it beside port-mc-3se): a DIFFERS/MC-ERROR cell
    # beyond the half-unit and beyond three port-own errors but within 0.1 percent of the print meets that leg and
    # contradicts its status; beyond 0.1 percent, consistent
    for desc, rep, se, method, want in (
            ("DIFFERS/MC-ERROR within 0.1 percent of the print on a stochastic port (1000.9 against 1000.0, se 0.0001) contradicts its status", 1000.9, 0.0001, "mc-sd-over-seeds", False),
            ("DIFFERS/MC-ERROR beyond 0.1 percent and beyond three port-own errors (1001.1 against 1000.0, se 0.0001) is consistent", 1001.1, 0.0001, "mc-sd-over-seeds", True)):
        r = R("x", "x", rep, "DIFFERS", printed="1000.0", vs_print_reason="MC-ERROR", reproduced_se=se, reproduced_se_method=method, reproduced_se_n=20)
        got, detail = G.differs_consistent(r, "1000.0")
        check("differs_consistent: %s -> %r" % (desc, want), got is want, "%r (%s)" % (got, detail[:90]))
    # the three-times-error bound on a DIFFERS cell: an exact tie meets the port-mc-3se leg and contradicts the status;
    # just outside, the cell is consistent
    for desc, rep, want in (
            ("DIFFERS/MC-ERROR on an exact tie of three port-own errors (0.122 against 0.125, se 0.001) contradicts its status", 0.122, False),
            ("DIFFERS/MC-ERROR just outside three port-own errors (0.12199 against 0.125, se 0.001) is consistent", 0.12199, True)):
        r = R("x", "x", rep, "DIFFERS", printed="0.125", vs_print_reason="MC-ERROR", reproduced_se=0.001, reproduced_se_method="mc-se", reproduced_se_n=20)
        got, detail = G.differs_consistent(r, "0.125")
        check("differs_consistent: %s -> %r" % (desc, want), got is want, "%r (%s)" % (got, detail[:90]))
    for a, b, se, want in ((0.122, 0.125, 0.001, True), (0.128, 0.125, 0.001, True), (0.12199, 0.125, 0.001, False),
                           (2.31, 2.28, 0.01, True), (2.31, 2.9, 0.2, True), (2.31, 2.9, 0.19, False), (0.5, 0.5, 0, True),
                           (0.5, 0.6, -0.1, False), (float("nan"), 0.5, 0.1, False), (0.5, 0.6, None, False),
                           # a gap equal to three times the error to 12 significant digits is a tie; beyond that it is outside
                           (0.32, 0.35, 0.009999999999999995, True), (0.32, 0.35, 0.00999999999, False),
                           (0.32, 0.35, 0.00999999999998, False), (0.5, 0.6, 0, False)):
        w3_g, w3_v = getattr(G, "within_three_se", None), getattr(ledger_validate, "within_three_se", None)
        check("within_three_se(%r, %r, %r) -> %r (the bound inclusive, read on the decimal digits)" % (a, b, se, want),
              w3_g is not None and w3_v is not None and w3_g(a, b, se) is want and w3_v(a, b, se) is want,
              "absent" if w3_g is None or w3_v is None else "%r / %r" % (w3_g(a, b, se), w3_v(a, b, se)))
    # legs_met: the mechanical legs over one row, the number of record the recorded printed_parsed
    for desc, r, pub, want in (
            ("half-unit and printed-truncation on 0.7312 against 0.731", R("x", "x", 0.7312, "REPRODUCED", printed="0.731"), "0.731", ["half-unit", "printed-truncation", "relative-0.1pct"]),
            ("no leg on 9.9 against 0.731", R("x", "x", 9.9, "REPRODUCED", printed="0.731"), "0.731", []),
            ("port-mc-3se on 0.44 against 0.41 with se 0.012 (mc-sd-over-seeds); relative-0.1pct tried on a resampling row too and missed (7 percent off)",
             R("x", "x", 0.44, "REPRODUCED", printed="0.41", reproduced_se=0.012, reproduced_se_method="mc-sd-over-seeds", reproduced_se_n=20), "0.41", ["port-mc-3se"]),
            ("port-mc-3se and relative-0.1pct both met on a resampling row (1000.9 against 1000.0, se 0.5): the README admits the relative leg beside port-mc-3se",
             R("x", "x", 1000.9, "REPRODUCED", printed="1000.0", reproduced_se=0.5, reproduced_se_method="mc-sd-over-seeds", reproduced_se_n=20), "1000.0", ["port-mc-3se", "relative-0.1pct"]),
            ("relative-0.1pct alone on a resampling row beyond three port-own errors (1000.9 against 1000.0, se 0.2)",
             R("x", "x", 1000.9, "REPRODUCED", printed="1000.0", reproduced_se=0.2, reproduced_se_method="mc-sd-over-seeds", reproduced_se_n=20), "1000.0", ["relative-0.1pct"]),
            ("the recorded printed_parsed is the number of record (9.9 against printed_parsed 9.9)", R("x", "x", 9.9, "REPRODUCED", printed="0.731", printed_parsed="9.9", printed_decimals=1), "0.731", ["half-unit", "printed-truncation", "relative-0.1pct"]),
            ("port-mc-3se on an exact tie (0.122 against 0.125, se 0.001): the bound is inclusive on the decimal digits",
             R("x", "x", 0.122, "REPRODUCED", printed="0.125", reproduced_se=0.001, reproduced_se_method="mc-se", reproduced_se_n=20), "0.125", ["port-mc-3se"]),
            ("no leg just outside three errors (0.12199 against 0.125, se 0.001)",
             R("x", "x", 0.12199, "REPRODUCED", printed="0.125", reproduced_se=0.001, reproduced_se_method="mc-se", reproduced_se_n=20), "0.125", [])):
        got, detail = G.legs_met(r, pub)
        check("legs_met: %s -> %r" % (desc, want), got == want, "%r (%s)" % (got, detail[:90]))
    check("legs_met: no port value -> (None, why)", G.legs_met(R("x", "x", None, "IN-PROGRESS", printed="0.731"), "0.731")[0] is None)
    # legs_met over the non-numeric legs: a bound or a statement token with no number reads that leg alone (a list,
    # never None); nothing readable is None; the legs read are named in the detail
    for desc, r, pub, want, read in (
            ("a bound print alone, held: ['bound']", R("x", "x", 0.03, "DIFFERS", printed="less than 0.05"), "less than 0.05", ["bound"], "legs read: bound"),
            ("a bound print alone, not held: [] (not None)", R("x", "x", 0.07, "DIFFERS", printed="less than 0.05"), "less than 0.05", [], "legs read: bound"),
            ("an approximate statement: the numeric legs and prose-approx against the number stated", R("x", "x", 0.418, "DIFFERS", printed="about 0.41"), "about 0.41", ["printed-truncation", "prose-approx"], "legs read: half-unit, printed-truncation, port-mc-3se, relative-0.1pct, prose-approx"),
            ("a plain print never reads the prose-approx leg", R("x", "x", 0.418, "DIFFERS", printed="0.41"), "0.41", ["printed-truncation"], "legs read: half-unit, printed-truncation, port-mc-3se, relative-0.1pct"),
            ("a statement word in the print alone: ['qualitative']", R("x", "x", -0.3, "DIFFERS", printed="negative"), "negative", ["qualitative"], "legs read: qualitative")):
        got, detail = G.legs_met(r, pub)
        check("legs_met: %s" % desc, got == want and read in detail, "%r (%s)" % (got, detail[:120]))
    # truncates_to: the README's truncation drops the digits beyond the printed decimals, toward zero (a negative
    # value is never floored to the next digit away from zero), on the decimal digits the ledger books
    for r, p, d, want in ((-1.4500650472034597, -1.45, 2, True), (-1.4500650472034597, -1.46, 2, False), (-0.0037, -0.01, 2, False),
                          (-0.0037, 0.0, 2, True), (1.2399, 1.23, 2, True), (1.2399, 1.24, 2, False), (0.4199, 0.419, 3, True),
                          (123456.7, 1e5, -5, True), (2.675, 2.67, 2, True), (-2.675, -2.67, 2, True), (0.3, 0.29, 2, False),
                          # the booked digits decide, never the product reproduced * 10**dec (0.29 * 100 is 28.999... in binary)
                          (0.29, 0.28, 2, False), (0.58, 0.57, 2, False), (0.0003, 0.0002, 4, False), (0.29, 0.29, 2, True)):
        check("truncates_to(%r, %r, %d) is %r (truncation toward zero on the booked digits)" % (r, p, d, want),
              G.truncates_to(r, p, d) is want)
    check("truncates_to: not a number -> None", G.truncates_to("x", 1.0, 1) is None)
    check("legs_met: nothing readable -> (None, why)", G.legs_met(R("x", "x", 0.3, "DIFFERS", printed="see the text"), "see the text")[0] is None)
    check("number_of_record: the number after the hedge, flagged as hedged",
          G.number_of_record(R("x", "x", 0.418, "DIFFERS", printed="about 0.41"), "about 0.41")[:2] == (0.41, 2)
          and G.number_of_record(R("x", "x", 0.418, "DIFFERS", printed="about 0.41"), "about 0.41")[3] is True)
    check("number_of_record: the recorded printed_parsed first, at printed_decimals",
          G.number_of_record(R("x", "x", 9.9, "REPRODUCED", printed="0.731", printed_parsed="9.9", printed_decimals=1), "0.731")[:2] == (9.9, 1))
    check("number_of_record: no number -> None", G.number_of_record(R("x", "x", 0.3, "DIFFERS", printed="less than 0.05"), "less than 0.05") is None)
    check("legs_met: a print yielding no number and no printed_parsed -> (None, why)", G.legs_met(R("x", "x", 0.5, "REPRODUCED", printed="words"), "words")[0] is None)
    # the glyph normalisation under which `printed` may differ from the first appearance's `published`
    for s, want in (("\u20130.25", "-0.25"), ("\u22120.25", "-0.25"), ("-.25", "-0.25"), (".118", "0.118"), ("(.17)", "(0.17)"),
                    ("0.25", "0.25"), ("", ""), (None, ""),
                    # only the sign and the decimal point (the README's `printed` row): a dash joining a range is no sign
                    ("1980\u201390", "1980\u201390"), ("0.2 \u2013 0.4", "0.2 \u2013 0.4"), ("5%\u20136%", "5%\u20136%"),
                    ("(0.1)\u2013(0.2)", "(0.1)\u2013(0.2)"), ("\u2013 0.92", "- 0.92"), ("1E\u20135", "1E-5"),
                    ("less than \u20130.05", "less than -0.05"), ("\u2013x", "\u2013x"),
                    # a decimal point rendered as a middle dot, read where the one dot is the decimal point
                    ("0\u00b725", "0.25"), ("\u22120\u00b725", "-0.25"), ("\u00b725", "0.25"), ("1\u00b7234", "1\u00b7234"),
                    ("1\u00b7234\u00b7567", "1\u00b7234\u00b7567"),
                    # U+02D7, U+FE63 and U+FF0D, which the README's row admits for the minus sign
                    ("\u02d70.25", "-0.25"), ("\ufe630.25", "-0.25"), ("\uff0d0.25", "-0.25"), ("\u02d7.25", "-0.25")):
        check("print_glyph_normal(%r) -> %r" % (s, want), G.print_glyph_normal(s) == want, repr(G.print_glyph_normal(s)))
    check("two_step_rounds searches one intermediate precision only (a three-step chain is not a two-step rounding)",
          G.two_step_rounds(3762.444650761, 3762.5, 1) is False and G.rounds_via_chain(3762.444650761, 3762.5, (3, 2, 1)) is True)
    for text, want in (("<20.0", ("<", 20.0)), (">=0.5", (">=", 0.5)), ("≤ 3", ("<=", 3.0)), ("less than 20 percent", ("<", 20.0)),
                       ("above 0.5", (">", 0.5)), ("at most 3", ("<=", 3.0)), ("at least 1,200", (">=", 1200.0)), ("over 900,000", (">", 900000.0)),
                       ("sizeable", None), ("", None), (None, None),
                       # the limit's sign under each minus glyph the README's `printed` row admits (_DASH_GLYPHS)
                       ("less than -0.05", ("<", -0.05)), ("less than \u22120.05", ("<", -0.05)),
                       ("less than \u20130.05", ("<", -0.05)), ("less than \u20140.05", ("<", -0.05)),
                       ("less than \u20120.05", ("<", -0.05)), ("less than \u02d70.05", ("<", -0.05)),
                       ("less than \ufe630.05", ("<", -0.05)), ("less than \uff0d0.05", ("<", -0.05)),
                       ("<\u20130.05", ("<", -0.05)), (">=\u22121,200", (">=", -1200.0)),
                       # a sign glyph, spaces, then the digits: the sign is the limit's
                       ("less than \u2013 0.05", ("<", -0.05)), ("less than - 0.05", ("<", -0.05)), ("< \u2212 0.05", ("<", -0.05)),
                       # a dropped leading zero, with and without the sign
                       ("<\u2013.05", ("<", -0.05)), ("less than .05", ("<", 0.05)), ("below \u2013.05", ("<", -0.05)),
                       # a comma inside the digits is not a decimal point: not read (never -5 or -0.05)
                       ("\u20130,05", None), ("<-0,05", None), ("less than 0,05", None), ("less than 1,2345", None),
                       # the thousands-grouped form stays read; an exact zero; a sentence's final point
                       ("<1,200.5", ("<", 1200.5)), ("at least 1,200,000", (">=", 1200000.0)), ("below 0", ("<", 0.0)),
                       ("at most 3.", ("<=", 3.0)), ("<-", None), ("< .", None), ("less than 1.2.3", None),
                       # a sentence's comma after the limit is not part of it, as the final point is not
                       ("less than 0.05, and", ("<", 0.05)), ("below 0.10, the", ("<", 0.1)), ("p less than 0.05, so", ("<", 0.05)),
                       ("less than \u20130.05, respectively", ("<", -0.05)), ("at least 3,", (">=", 3.0)), ("<0.05,", ("<", 0.05)),
                       ("more than 1,200,", (">", 1200.0)),
                       # the longer phrases first: `no less than` / `not less than` are >=, `no more than` / `not more than` <=
                       ("no less than 0.05", (">=", 0.05)), ("not less than 3", (">=", 3.0)), ("NO LESS THAN 2", (">=", 2.0)),
                       ("no more than 0.5", ("<=", 0.5)), ("not more than 3", ("<=", 3.0)),
                       # an exponent is part of the limit; a significand alone is never the limit
                       ("less than 1e-13", ("<", 1e-13)), ("below 1e-5", ("<", 1e-5)), ("less than 1.5e-3", ("<", 0.0015)),
                       ("below 2E-4", ("<", 0.0002)), ("less than 1e-13, and", ("<", 1e-13)), ("<1e-13", ("<", 1e-13)),
                       ("< 1e-5", ("<", 1e-5)), (">=\u22122E+2", (">=", -200.0)),
                       ("less than 1e", None), ("less than 1^2", None), ("less than 1.2.3", None),
                       ("less than 2 even", ("<", 2.0)),
                       # a power of ten after the digits, or a significand before one, is read whole (never the
                       # significand): `^`, an HTML superscript, Unicode superscript digits with U+207B, `x 10`
                       ("less than 10\u207b\u2075", ("<", 1e-5)), ("below 10\u207b\u00b9\u00b3", ("<", 1e-13)),
                       ("less than 10<sup>-5</sup>", ("<", 1e-5)), ("less than 10 ^ -5", ("<", 1e-5)), ("less than 10^-5", ("<", 1e-5)),
                       ("less than 1 \u00d7 10^-5", ("<", 1e-5)), ("below 3 x 10^-4", ("<", 3e-4)), ("less than 1 \u00d7 10\u207b\u2075", ("<", 1e-5)),
                       ("<10\u207b\u2075", ("<", 1e-5)), ("less than 10\u00b2", ("<", 100.0)),
                       # a run after the digits that is not a power of ten, or a power mark with no exponent: not read
                       ("less than 10\u22125", None), ("less than 10-5", None), ("below 3 x 10", None), ("less than 10 ^", None),
                       ("less than 10<sup>", None), ("more than 2-fold", None), ("less than 1/3", None),
                       # a limit the double does not hold: an overflow to infinity or an underflow of non-zero digits to zero
                       ("less than 1e400", None), ("less than 1e-400", None), ("less than 10^400", None), ("below 10^-400", None),
                       ("<1e400", None), ("<1e-400", None),
                       # the symbol form with a sentence's comma or point after the limit
                       ("<1e-13,", ("<", 1e-13)), ("<0.05.", ("<", 0.05)), (">= 3,", (">=", 3.0)),
                       # negation before the operator phrase reads the complement, whatever the phrase
                       ("no greater than 0.05", ("<=", 0.05)), ("not greater than 0.05", ("<=", 0.05)), ("no larger than 0.05", ("<=", 0.05)),
                       ("not larger than 0.05", ("<=", 0.05)), ("does not exceed 0.05", ("<=", 0.05)), ("not above 0.05", ("<=", 0.05)),
                       ("not over 0.05", ("<=", 0.05)), ("cannot exceed 1", ("<=", 1.0)), ("never exceeds 1", ("<=", 1.0)),
                       ("not below 10", (">=", 10.0)), ("no fewer than 10", (">=", 10.0)), ("not fewer than 10", (">=", 10.0)),
                       ("no smaller than 10", (">=", 10.0)), ("not smaller than 10", (">=", 10.0)), ("not under 10", (">=", 10.0)),
                       ("never below 6", (">=", 6.0)), ("not at least 3", ("<", 3.0)), ("not at most 3", (">", 3.0)),
                       ("not less than or equal to 3", (">", 3.0)),
                       # an inclusion mark makes a strict phrase inclusive
                       ("less than or equal to 0.05", ("<=", 0.05)), ("at or below 0.05", ("<=", 0.05)),
                       ("greater than or equal to 10", (">=", 10.0)), ("at or above 10", (">=", 10.0)),
                       ("smaller than or equal to 2", ("<=", 2.0)), ("larger than or equal to 2", (">=", 2.0)),
                       # the plain phrases, strict
                       ("below 10", ("<", 10.0)), ("under 10", ("<", 10.0)), ("fewer than 10", ("<", 10.0)), ("smaller than 10", ("<", 10.0)),
                       ("greater than 10", (">", 10.0)), ("larger than 10", (">", 10.0)), ("exceeds 10", (">", 10.0)), ("over 10", (">", 10.0)),
                       # two bound phrases each with a limit are a range, not a bound; a phrase with no limit beside one
                       # with a limit reads the one with the limit
                       ("at least 3 and at most 5", None), ("above 0.01 but below 0.10", None), ("less than 0.05 and greater than 0.01", None),
                       ("above the mean but below 0.10", ("<", 0.1)), ("below the median and above 0.5", (">", 0.5)),
                       # a character other than the admitted glyphs, `-`, `+` and a space before the digits: not read
                       ("less than the 0.10 level", None), ("less than $900", None), ("over \u00a35 billion", None), ("less than +0.05", ("<", 0.05)),
                       ("less than --0.05", None), ("less than -+0.05", None), ("less than\u00a00.05", None),
                       # a sign-like character the README does not admit for the minus sign: not read, never a positive limit
                       ("less than \u20100.05", None), ("less than \u20110.05", None), ("less than \u207b0.05", None),
                       ("less than \ufe580.05", None), ("<\u20100.05", None), ("below \u2011 2.5", None),
                       # thousands groups of exactly three joined by a space, a thin space (U+2009), a narrow no-break
                       # space (U+202F) or a no-break space (U+00A0) read as one number; a group that is not three
                       # digits is a second number, and the print reads None
                       ("fewer than 1 200", ("<", 1200.0)), ("less than 1 000", ("<", 1000.0)), ("less than 12 345.6", ("<", 12345.6)),
                       ("fewer than 1\u2009200", ("<", 1200.0)), ("fewer than 1\u202f200", ("<", 1200.0)),
                       ("fewer than 1\u00a0200", ("<", 1200.0)), ("<1 200", ("<", 1200.0)), ("less than 1 20", None),
                       ("less than 1 2000", None),
                       # a trailing point before the exponent letter is part of the number
                       ("less than 5.e-3", ("<", 0.005)), ("less than 1.e-3", ("<", 0.001)), ("less than 5.E3", ("<", 5000.0)),
                       ("<=1.e-3", ("<=", 0.001)),
                       # a trailer after the limit never unreads it: `***`, `\u2020`, a closing quote, `?`, `/`, `pp`,
                       # `pp.`, a bracket, `;`, `:`, an em dash used as punctuation, an en dash after a space; an en dash
                       # joined to the digits is a compound mark and refused as the hyphen is (`2\u2013fold`, `2-fold`)
                       ("less than 0.05***", ("<", 0.05)), ("at most 3\u2020", ("<=", 3.0)), ("less than 0.05\u201d", ("<", 0.05)),
                       ("less than 0.05'", ("<", 0.05)), ("less than 0.05?", ("<", 0.05)), ("less than 0.05/", ("<", 0.05)),
                       ("less than 0.05 pp", ("<", 0.05)), ("less than 0.05pp", ("<", 0.05)), ("less than 0.05 pp.", ("<", 0.05)),
                       ("less than 0.05)", ("<", 0.05)), ("less than 0.05]", ("<", 0.05)), ("less than 0.05;", ("<", 0.05)),
                       ("less than 0.05:", ("<", 0.05)), ("less than 0.05\u2014the", ("<", 0.05)), ("less than 0.05 \u2013 the", ("<", 0.05)),
                       ("less than 0.05\u2013the", None), ("more than 2\u2013fold", None), ("more than 2-fold", None),
                       ("<0.05***", ("<", 0.05)), ("<0.05\u2014the", ("<", 0.05)),
                       # the power forms read; an exponent followed by a caret, a minus with no caret, `**`, a base
                       # other than 10, and a space before the minus are refused (never the base)
                       ("less than 1e-13", ("<", 1e-13)), ("less than 10^-3", ("<", 0.001)), ("less than 10 ^ -5", ("<", 1e-5)),
                       ("less than 1 x 10^-3", ("<", 0.001)), ("less than 1 \u00d7 10\u207b\u2074", ("<", 1e-4)),
                       ("less than 10\u207b\u2075", ("<", 1e-5)), ("less than 10<sup>-5</sup>", ("<", 1e-5)),
                       ("less than 10^\u22125", ("<", 1e-5)),
                       ("below 10e2^-5", None), ("below 10e-400^2", None), ("less than 10\u22125", None), ("less than 10**-5", None),
                       ("less than 5\u207b\u00b2", None), ("less than 10 \u22125", None), ("less than 10 ** -5", None),
                       ("less than 10 to the -5", None),
                       # negations in every form the grammar admits, with `be`, `to be` and the adverbs
                       ("doesn't exceed 5", ("<=", 5.0)), ("didn't exceed 5", ("<=", 5.0)), ("can't exceed 5", ("<=", 5.0)),
                       ("won't exceed 5", ("<=", 5.0)), ("don't exceed 5", ("<=", 5.0)), ("isn't above 5", ("<=", 5.0)),
                       ("wasn\u2019t above 5", ("<=", 5.0)), ("aren't below 5", (">=", 5.0)), ("could not be above 5", ("<=", 5.0)),
                       ("is not strictly less than 5", (">=", 5.0)), ("not significantly greater than 5", ("<=", 5.0)),
                       ("not quite less than 5", (">=", 5.0)), ("is not to be above 5", ("<=", 5.0)), ("never even exceeds 5", ("<=", 5.0)),
                       ("is not always statistically below 5", (">=", 5.0)), ("was not under 5", (">=", 5.0)), ("are not over 5", ("<=", 5.0)),
                       ("did not exceed 5", ("<=", 5.0)), ("do not exceed 5", ("<=", 5.0)), ("will not exceed 5", ("<=", 5.0)),
                       # inclusion before the operator phrase
                       ("equal to or less than 5", ("<=", 5.0)), ("equal or less than 5", ("<=", 5.0)), ("equal to or below 5", ("<=", 5.0)),
                       ("equal to or greater than 5", (">=", 5.0)), ("equal or above 5", (">=", 5.0)),
                       ("not equal to or less than 5", (">", 5.0)),
                       # a comma group with a leading zero or of another length reads nothing; thousands by comma stay
                       ("less than 0,001", None), ("less than 0,050", None), ("less than 01,200", None), ("less than 1,200", ("<", 1200.0)),
                       # two limits, in every mixture of word and symbol forms, read no bound
                       ("at least 3 and <5", None), ("at least 3 and at most 5", None),
                       ("less than 0.05 and 0.01, respectively", None), ("<0.05 and 0.01", None), ("<0.05 and >0.01", None),
                       ("less than 0.05, below 0.01", None), ("<0.05; >0.01", None), ("less than 0.05 and 1 percent", None),
                       ("above 2 and below nine", None), ("less than 0.05 or 0.01", None), ("less than 0.05, and not 0.01", None),
                       # a second number anywhere after a whole limit, in any form and after any connective, refuses the print:
                       # a rate, `times`, a power in any wording, a connective outside and / or / but, a comma list, a range,
                       # a later conjunction, the symbol form beside a word phrase, a worded number
                       ("less than 1 in 20", None), ("fewer than 1 in 1,000", None), ("below 1 per 1,000", None),
                       ("less than 1 out of 20", None), ("under 5 per 100,000", None), ("less than 2 times 10^-5", None),
                       ("under 10 raised to -5", None), ("under 10 raised to the power -5", None), ("under 10 to minus 5", None),
                       ("under 10 to power -5", None), ("less than 1 times 10 to the -5", None),
                       ("less than 0.05 & 0.01", None), ("less than 0.05 and/or 0.01", None), ("less than 0.05 nor 0.01", None),
                       ("less than 0.05 plus 0.01", None), ("less than 0.05 versus 0.10", None), ("less than 0.05 vs. 0.10", None),
                       ("less than 0.05 to 0.10", None), ("less than 0.05 through 0.10", None), ("at least 3 & <5", None),
                       ("at least 3 while <5", None), ("at least 3 (and <5)", None), ("at most 3 to 4", None),
                       ("less than 0.05, 0.01 and 0.001", None), ("less than 0.05, 0.01", None), ("less than 5 to 10 percent", None),
                       ("below 5 through 10", None), ("less than 5 \u00b1 1", None), ("less than 0.05 for men and 0.10 for women", None),
                       ("less than 0.05 (Table 2) and <0.01", None), ("<0.05 while above 0.01", None), ("<0.05 yet below 0.10", None),
                       ("less than 0.05 whereas <0.01", None), ("less than 5 and minus three", None), ("less than 5 and a half", None),
                       ("below 5 percent and <3", None), ("less than 0.05 for one specification", None), ("less than 5 twofold", None),
                       ("less than 0.05, and not 0.01", None), ("less than 0.05 in 2 cases", None), ("less than 0.05 from 2010 to 2019", None),
                       # a multiplier word after the digits is part of the limit, read whole, never the significand; `squared` and
                       # `cubed` refuse, as does a multiplier word after an exponent or a power
                       ("more than 1.2 million", (">", 1200000.0)), ("fewer than 3 thousand", ("<", 3000.0)),
                       ("under 2.5 billion", ("<", 2500000000.0)), ("less than 5 hundred", ("<", 500.0)), ("at most 2 dozen", ("<=", 24.0)),
                       ("below 2 million", ("<", 2000000.0)), ("at least 1,200 thousand", (">=", 1200000.0)), ("<2 million", ("<", 2000000.0)),
                       ("less than 10 squared", None), ("less than 10 cubed", None), ("less than 1e3 million", None),
                       ("less than 5 hundred thousand", None), ("less than 5 millions", None), ("more than 1.2 million and 3 million", None),
                       ("more than 1.2 million (Table 2)", (">", 1200000.0)), ("more than 1.2 million dollars", (">", 1200000.0)), ("more than 1.2 million Kelvin", None),
                       # an exponent letter joined to the digits is refused whatever follows it
                       ("less than 1es", None), ("less than 1e", None), ("less than 5 e", None),
                       # the trailer forms of the closed list stand beside a multiplier word, a thousands group and the symbol form
                       ("<0.05 in 3 of 4 columns", ("<", 0.05)), ("less than 0.05 in the 1990s", ("<", 0.05)), ("less than 0.05 since 1990", ("<", 0.05)),
                       ("less than 0.05 (Smith, 2019)", ("<", 0.05)), ("less than 0.05 (see Table 2, column 3)", ("<", 0.05)),
                       ("less than 0.05 in columns 2 and 3", ("<", 0.05)), ("less than 0.05 in Table A2", ("<", 0.05)),
                       ("less than 0.05 in the third column", ("<", 0.05)), ("less than 0.05 [3, 7]", ("<", 0.05)),
                       ("less than 0.05 at the 1 percent level", ("<", 0.05)), ("less than 0.05 in Panel B", ("<", 0.05)),
                       ("less than 0.05 in section 3.2", ("<", 0.05)), ("less than 0.05 pp. 12-14", ("<", 0.05)),
                       ("less than 0.05 per cent", ("<", 0.05)), ("less than 0.05 (Table 2, 0.01)", None),
                       # a number word joined by a hyphen to a word is a compound word, not a number, unless the hyphen's
                       # tail is itself a number word
                       ("below 0.10 (two-sided)", ("<", 0.1)), ("less than 0.05 (one-tailed)", ("<", 0.05)),
                       ("less than 0.05 (half-life)", ("<", 0.05)), ("less than 0.05 in half-life units", ("<", 0.05)),
                       ("less than 0.05 half-life", None), ("less than 5 two-thirds", None), ("less than 5 twenty-five", None),
                       ("less than 5 two-fold", None),
                       # `same as or` is an inclusion mark before the phrase
                       ("same as or less than 5", ("<=", 5.0)), ("the same as or greater than 5", (">=", 5.0)),
                       # after a whole limit a trailer is anything that is not a second limit: a citation, a count, a
                       # level, a year, a column, a footnote mark, a bracketed number, `e.g.`, a unit word with a hyphen
                       ("less than 0.05 (Table 2)", ("<", 0.05)), ("less than 0.05 in 3 of 4 columns", ("<", 0.05)),
                       ("less than 0.05 at the 5% level", ("<", 0.05)), ("less than 0.05 in 2019", ("<", 0.05)),
                       ("less than 0.05 in column 2", ("<", 0.05)), ("less than 0.05\u00b9", ("<", 0.05)), ("at most 3\u00b9\u00b2", ("<=", 3.0)),
                       ("below 0.10 [12]", ("<", 0.1)), ("at most 3 of the 12", ("<=", 3.0)), ("less than 0.05 e.g. in", ("<", 0.05)),
                       ("at most 3 x-axis units", ("<=", 3.0)), ("less than 0.05 and significant", ("<", 0.05)),
                       ("<0.05 (Table 2)", ("<", 0.05)), ("<0.05 in 2019", ("<", 0.05)), ("less than 5 e", None),
                       # a superscript run with a sign is a power (a base other than 10 refused); `10` with a superscript is
                       # a power; a mis-spaced exponent and a worded power are refused
                       ("less than 5\u207b\u00b2", None), ("less than 10\u00b9", ("<", 10.0)), ("less than 5 e-3", None), ("less than 5 E3", None),
                       ("under 10 to the minus seventh", None), ("less than 10 to the -5", None), ("less than 1/3", None),
                       # a minus glyph, an en dash or a hyphen inside an e-exponent or after a caret is the exponent's sign
                       ("less than 1e\u22125", ("<", 1e-5)), ("less than 1E\u20135", ("<", 1e-5)), ("<1e\u22125", ("<", 1e-5)),
                       ("less than 1.5e\u22123", ("<", 0.0015)), ("less than 10^\u22125", ("<", 1e-5)), ("less than 10 ^ \u22125", ("<", 1e-5)),
                       # the space forms: spaces around a caret and before a superscript read; a space between the base and
                       # a bare sign is refused
                       ("less than 10 ^ -5", ("<", 1e-5)), ("less than 10^ -5", ("<", 1e-5)), ("less than 1 \u00d7 10 \u207b\u2075", ("<", 1e-5)),
                       ("less than 10 \u22125", None), ("less than 10 -5", None), ("less than 3 \u2013 5", None), ("less than 3\u20145", None),
                       # the comma texts: a comma between digit groups of three is a thousands separator; a comma group with
                       # a leading zero, or of another length, reads nothing
                       ("below 3,141", ("<", 3141.0)), ("less than 1,050", ("<", 1050.0)), ("less than 0,001", None), ("less than 01,200", None),
                       ("less than 1,2345", None),
                       # the negations the grammar consumes beyond the plain and the eight contractions: the auxiliaries
                       # `were`, `has`, `have`, `had`, `shall` with `not`, their contractions, `to`, `being`, `been`, the
                       # adverbs `reliably`, `any`, `longer`, and `not, however,`; every apostrophe glyph
                       ("couldn't exceed 5", ("<=", 5.0)), ("shouldn't exceed 5", ("<=", 5.0)), ("wouldn't exceed 5", ("<=", 5.0)),
                       ("mustn't exceed 5", ("<=", 5.0)), ("weren't above 5", ("<=", 5.0)), ("hasn't been above 5", ("<=", 5.0)),
                       ("haven't been above 5", ("<=", 5.0)), ("hadn't been above 5", ("<=", 5.0)), ("has not been above 5", ("<=", 5.0)),
                       ("had not been above 5", ("<=", 5.0)), ("have not been below 5", (">=", 5.0)), ("were not above 5", ("<=", 5.0)),
                       ("shall not exceed 5", ("<=", 5.0)), ("not to exceed 5", ("<=", 5.0)), ("never to exceed 5", ("<=", 5.0)),
                       ("not being above 5", ("<=", 5.0)), ("not reliably greater than 5", ("<=", 5.0)), ("not any greater than 5", ("<=", 5.0)),
                       ("cannot be any greater than 5", ("<=", 5.0)), ("no longer above 5", ("<=", 5.0)), ("no longer below 5", (">=", 5.0)),
                       ("nor greater than 5", ("<=", 5.0)), ("neither greater than 5", ("<=", 5.0)), ("not, however, above 5", ("<=", 5.0)),
                       ("isn\u02bct above 5", ("<=", 5.0)), ("isn\u2032t above 5", ("<=", 5.0)), ("isn\u2019t above 5", ("<=", 5.0)),
                       ("couldn\u02bct exceed 5", ("<=", 5.0)), ("weren\u2019t below 5", (">=", 5.0)),
                       # a contraction under U+2018, U+00B4, U+0060
                       ("isn\u2018t above 5", ("<=", 5.0)), ("isn\u00b4t above 5", ("<=", 5.0)), ("isn\u0060t above 5", ("<=", 5.0)),
                       ("doesn\u2018t exceed 5", ("<=", 5.0)), ("weren\u00b4t below 5", (">=", 5.0)),
                       # a contraction written apart from its stem (the stem, whitespace, `n`, up to three glyphs, `t`) is
                       # consumed with the stem and reads the complement; after a word that is not one of the stems it is a
                       # marker the grammar does not consume and the print reads none, never the plain operator
                       ("is n't above 11", ("<=", 11.0)), ("do n't exceed 11", ("<=", 11.0)), ("does n\u2019t exceed 11", ("<=", 11.0)),
                       ("ca n't exceed 11", ("<=", 11.0)), ("wo n't exceed 11", ("<=", 11.0)), ("were n't below 11", (">=", 11.0)),
                       ("is nt above 11", ("<=", 11.0)), ("is n t above 11", ("<=", 11.0)), ("is  n't above 11", ("<=", 11.0)),
                       ("isn' t above 11", ("<=", 11.0)), ("isn’ t above 11", ("<=", 11.0)), ("does n'  t exceed 11", ("<=", 11.0)),
                       # a doubled or split apostrophe is a run of one to three glyphs: the contraction reads the complement,
                       # consumed, and is a marker unconsumed; under U+0130 or U+212A, which fold to ASCII letters under
                       # case folding, alike (the glyph class is exact)
                       ("isn''t above 5", ("<=", 5.0)), ("isn 't above 5", ("<=", 5.0)), ("isn' t above 5", ("<=", 5.0)),
                       ("isn\u2019\u2019t above 5", ("<=", 5.0)), ("doesn''t exceed 5", ("<=", 5.0)), ("weren 't below 5", (">=", 5.0)),
                       ("needn''t exceed 5", None), ("needn 't exceed 5", None), ("exceeds 5, doesn''t it", None),
                       ("isn\u0130t above 5", ("<=", 5.0)), ("isn\u212at above 5", ("<=", 5.0)), ("weren\u0130t below 5", (">=", 5.0)),
                       ("needn\u0130t exceed 5", None), ("needn\u212at exceed 5", None), ("exceeds 5, isn\u0130t it", None),
                       ("ISN'T ABOVE 5", ("<=", 5.0)), ("NEEDN'T EXCEED 5", None), ("Nothing above 5", None), ("exceeds 5 In No Case", None),
                       # a space as the apostrophe: the joined form is a contraction only after a listed stem in lowercase or in
                       # capitals (`isn t`, `ISN T`; `needn t`, `ain t` markers); a capitalised word is never a contraction stem,
                       # so `Don t`, `Isn t` where no word stands before them are markers (refuse) and after another word ending
                       # in `n` -- a name, `the Shan t`, `the Haven t`, `the Hansen t` -- whitespace and `t` is no contraction,
                       # so a t-statistic print reads its operator
                       ("isn t above 5", ("<=", 5.0)), ("ISN T above 5", ("<=", 5.0)), ("Don t above 5", None), ("Isn t above 5", None),
                       ("needn t exceed 5", None), ("ain t above 5", None),
                       ("exceeds 5, isn t it", None), ("exceeds 5, Isn t it", None), ("Needn t exceed 5", None),
                       ("the Shan t above 2", (">", 2.0)), ("the Haven t above 2", (">", 2.0)), ("exceeds 2 for the Shan t", (">", 2.0)),
                       ("the shan t above 2", ("<=", 2.0)), ("isn    t above 5", None),
                       # a capitalised stem under an apostrophe glyph is never consumed either: the `n't` is a marker; a stem in
                       # capitals is a contraction; a run of four or more glyphs, joined or apart from the stem, is a marker
                       ("Isn't above 5", None), ("Shan't above 5", None), ("Is n't above 5", None), ("ISN'T above 5", ("<=", 5.0)),
                       ("isn''''t above 5", None), ("is n''''t above 5", None), ("needn''''t exceed 5", None), ("exceeds 5, isn''''t it", None),
                       # the Format characters are stripped before reading: an abbreviation behind one refuses as it does joined,
                       # a contraction or a listed word behind one reads as without it
                       ("less than 1.2\u200bbn", None), ("less than 1.2\u2060bn", None), ("less than 1.2\ufeffbn", None),
                       ("less than 1.2\u00adbn", None), ("less than 1.2\u200cbn", None), ("less than 1.2\u200dbn", None),
                       ("isn\u200b't above 5", ("<=", 5.0)), ("less than 5\u200b percent", ("<", 5.0)), ("<5\ufeff e.g. in", ("<", 5.0)),
                       ("the mean t above 2", (">", 2.0)), ("a median t below -1.96", ("<", -1.96)), ("the Hansen t above 2", (">", 2.0)),
                       ("the median t exceeds 2", (">", 2.0)), ("the Mean T above 2", (">", 2.0)), ("exceeds 2 for the mean t", (">", 2.0)),
                       ("the mean t-statistic above 2", (">", 2.0)), ("mean-t above 2", None),
                       ("need n't exceed 11", None), ("ai n't above 11", None), ("might n't exceed 11", None), ("need nt exceed 11", None),
                       ("can n't exceed 11", None), ("exceeds 11 but n't significant", None), ("above 11 n't", None),
                       # the first word after the limit is read after any run of whitespace: two spaces, a tab, a no-break
                       # space, a thin space, a line break before a multiplier abbreviation refuse the print as one space does,
                       # never the significand; before a word of the closed list or a citation form the limit stands
                       ("less than 1.7  bn", None), ("less than 1.7\tbn", None), ("less than 1.7\u00a0bn", None),
                       ("less than 1.7\u2009bn", None), ("less than 1.7\u202fbn", None), ("less than 1.7\u2007bn", None),
                       ("less than 1.7\nbn", None), ("less than 1.7\r\nbn", None), ("<1.7  bn", None), ("<1.7\u00a0bn", None),
                       ("less than 5  percent", ("<", 5.0)), ("less than 5\tpp", ("<", 5.0)), ("less than 5\n\nTable 2", ("<", 5.0)),
                       ("less than 0.05\t(Table 2)", ("<", 0.05)), ("less than 5\u00a0and significant", ("<", 5.0)),
                       # a negation marker the grammar did not consume refuses the print, never the plain operator: `needn't`,
                       # `much`, `appreciably`, `substantially`, `materially`, `all`, `necessarily`, `hardly`, `without`,
                       # `not however` without the commas, a marker earlier in the clause, `whether or not`
                       ("needn't exceed 5", None), ("not much greater than 5", None), ("not appreciably greater than 5", None),
                       ("not substantially greater than 5", None), ("not materially greater than 5", None), ("not all above 5", None),
                       ("not necessarily below 5", None), ("hardly above 5", None), ("without exceeding 5", None), ("not however above 5", None),
                       ("mightn't exceed 5", None), ("may not exceed 5", None), ("might not exceed 5", None), ("no evidence that the effect is above 5", None),
                       ("not significant, and below 5", None), ("never once, in any year, above 5", None), ("whether or not above 0.05", None),
                       ("neither significant nor above 5", None), ("whether above 5", (">", 5.0)),
                       # the negation markers of the closed list beyond those: `none`, `rarely`, `scarcely`, `seldom`, `unlikely`,
                       # `fails`, `failed`, `unable`, the contractions written with no apostrophe, a marker outside a bracketed
                       # group the phrase stands in, and a marker anywhere after the limit
                       ("none exceed 5", None), ("none of the estimates exceeds 5", None), ("fails to exceed 5", None),
                       ("failed to exceed 5", None), ("unable to exceed 5", None), ("doesnt exceed 5", None), ("isnt above 5", None),
                       ("dont exceed 5", None), ("cant exceed 5", None), ("rarely above 5", None), ("scarcely above 5", None),
                       ("seldom above 5", None), ("unlikely to exceed 5", None), ("not (above 7)", None), ("not [strictly] above 7", None),
                       ("exceeds 5 in no case", None), ("above 0.05 in none of the specifications", None), ("<5 in no case", None),
                       ("less than 0.05 but not significant", None), ("less than 0.05, which may reflect", None),
                       ("less than 0.05 and never significant", None), ("not, e.g., below 5", None), ("not significant. below 5", None),
                       ("Not significant (below 5)", None), ("neednt exceed 5", None), ("mightn\u2018t exceed 5", None),
                       # a marker in an earlier clause (before a point, semicolon, colon or bracket) does not reach the phrase
                       ("not significant. Below 5", ("<", 5.0)), ("not significant; below 5", ("<", 5.0)), ("(not shown) below 5", ("<", 5.0)),
                       # a range: `between`, a number and a conjunction before the phrase
                       ("between 3 and less than 5", None), ("3 or less than 5", None), ("20% or less than 5", None), ("between 3 and 5", None),
                       ("below 0.10 but above the mean", ("<", 0.1)),
                       # a worded number after the phrase is a limit the reader does not read
                       ("less than nine", None), ("below one half", None), ("above the mean but below nine", None),
                       # a second limit inside a citation's designator list (reference word, designator, a comma or a
                       # conjunction, number, any reference phrase) refuses the print; a designator with a dotted sub-number,
                       # a page after a year citation, a dashed range before a reference word stand; a list before `of` a
                       # reference phrase is refused by the same rule, never read as the first limit
                       ("less than 5 in Table 2, 7 in Table 3", None), ("less than 5 in Table 2 and 7 from Table 3", None),
                       ("less than 5 in Table 2 and 7 of Table 3", None), ("less than 5 in Table 2 and 7 (Table 3)", None),
                       ("less than 5 in Table 2 or 7 for Table 3", None), ("less than 5 in column 1, 20 in column 2", None),
                       ("less than 5 in columns 2, 4 and 6", ("<", 5.0)), ("less than 5 in columns 2, 4 and 6 (Table 1)", None),
                       ("less than 5 in Table 2 and 7 in Table 3", None), ("below 10 in column 1 and 20 in column 2", None),
                       ("less than 5 in model 1 and 3.5 in model 2", None), ("at most 3 in Panel A and 4 in Panel B", None),
                       ("less than 5 in columns 1-3 and 8 in column 4", None), ("less than 5 in Table 2 and 7 Table 3", None),
                       ("less than 5 in columns 1 to 3 in Table 2", None),
                       ("less than 0.05 (Appendix B.2)", ("<", 0.05)), ("less than 0.05 (Smith 2019, p. 4)", ("<", 0.05)),
                       ("less than 0.05 (Smith, 2019, pp. 12-14)", ("<", 0.05)), ("less than 0.05 in Appendix B.2", ("<", 0.05)),
                       ("less than 5 in columns 2 and 3 of Table 1", None), ("less than 5 in columns 1-3 in Table 2", ("<", 5.0)),
                       ("less than 5 in Tables 2 and 3", ("<", 5.0)), ("less than 5 in Table II and III", ("<", 5.0)),
                       ("less than 0.05 in Tables 2 and 3 in the Appendix", None), ("less than 5 in Tables 2 and 3 in Appendix B", None),
                       # a second limit carrying a mark no designator carries inside a designator list, before a reference phrase
                       # opened by a bracket or quote of the Unicode categories Ps or Pi, `"`, `'` or `<`, a colon or a dotted
                       # abbreviation; a dotted abbreviation in a citation after the limit stands
                       ("less than 5 in Table 2 and 7% in Table 3", None), ("less than 5 in Table 2 and 7 % in Table 3", None),
                       ("less than 5 in Table 2 and 7.5% in Table 3", None), ("less than 5 in Table 2 and 7*** in Table 3", None),
                       ("less than 5 in Table 2 and 7\u00b9 in Table 3", None), ("less than 5 in Table 2 and 7e-3 in Table 3", None),
                       ("less than 5 in Table 2 and 7 percent in Table 3", None), ("less than 5 in Table 2 and 7 pp", None),
                       ("less than 5 in Table 2 and 7 \u27e8Table 3\u27e9", None), ("less than 5 in Table 2 and 7 \uff08Table 3\uff09", None),
                       ("less than 5 in Table 2 and 7 \uff3bTable 3\uff3d", None), ("less than 5 in Table 2 and 7 \uff5bTable 3\uff5d", None),
                       ("less than 5 in Table 2 and 7 <Table 3>", None), ("less than 5 in Table 2 and 7 \u00abTable 3\u00bb", None),
                       ("less than 5 in Table 2 and 7: Table 3", None), ("less than 5 in Table 2 and 7 (cf. Table 9)", None),
                       ("less than 5 in Table 2 and 7, e.g. in Table 3", None), ("less than 5 in Table 2 and 7 cf. Fig. 9", None),
                       ("less than 5 in Table 2 and 7, viz. Table 3", None), ("less than 5 in Table 2 and 7, i.e. Table 3", None),
                       ("less than 5 (cf. Table 9)", ("<", 5.0)), ("less than 5 cf. Fig. 9", ("<", 5.0)), ("less than 5, viz. Table 2", ("<", 5.0)),
                       ("less than 5 viz. Table 2", ("<", 5.0)), ("less than 5 (see, e.g., Table 2)", ("<", 5.0)), ("less than 5 in sections 3.2 and 3.4", ("<", 5.0)),
                       # the negation markers `nothing`, `nowhere`, `nobody` and its possessive, `zero` and a bare `0`,
                       # `impossible`, `refuse(s/d)`, `declined`, `lacks`, `denies`, `few`, `nevermore`, `false`, `nary`,
                       # before the phrase or after the limit, refuse the print, never the plain operator
                       ("nothing above 5", None), ("nowhere above 5", None), ("nobody above 5", None), ("nobody's estimate exceeds 5", None),
                       ("nobody\u2019s estimate exceeds 5", None), ("zero estimates exceed 5", None), ("0 estimates above 5", None),
                       ("impossible to exceed 5", None), ("refuse to exceed 5", None), ("refuses to exceed 5", None),
                       ("refused to exceed 5", None), ("declined to exceed 5", None), ("lacks estimates above 5", None),
                       ("denies being above 5", None), ("exceeds 5 in few cases", None), ("exceeds 5 nowhere", None),
                       ("exceeds 5 nevermore", None), ("above 5 is false", None), ("above 0.05 nowhere in the sample", None),
                       ("above 0.05 for nobody", None), ("above 0.05 in nary a case", None), ("no fewer than 5 in few cases", None),
                       ("10 estimates above 5", (">", 5.0)), ("only above 5", (">", 5.0)),
                       # a contraction under U+FF07, U+02B9, U+201B, U+02BB
                       ("isn\uff07t above 5", ("<=", 5.0)), ("isn\u02b9t above 5", ("<=", 5.0)), ("isn\u201bt above 5", ("<=", 5.0)),
                       ("isn\u02bbt above 5", ("<=", 5.0)), ("needn\uff07t exceed 5", None), ("mightn\u02bbt exceed 5", None),
                       # the apostrophe is any one to three characters other than an ASCII letter or digit: U+02BD, U+02C8,
                       # U+055A, U+A78C, U+2035, U+1FBD, U+02CA, a hyphen, an underscore and a space read the complement,
                       # never the opposite of the print; unconsumed, such a contraction is a marker; a letter or a digit
                       # between `n` and `t` is no contraction and the plain operator stands
                       ("isn\u02bdt above 5", ("<=", 5.0)), ("isn\u02c8t above 5", ("<=", 5.0)), ("isn\u055at above 5", ("<=", 5.0)),
                       ("isn\ua78ct above 5", ("<=", 5.0)), ("isn\u2035t above 5", ("<=", 5.0)), ("isn\u1fbdt above 5", ("<=", 5.0)),
                       ("isn\u02cat above 5", ("<=", 5.0)), ("isn-t above 5", ("<=", 5.0)), ("isn_t above 5", ("<=", 5.0)),
                       ("isn t above 5", ("<=", 5.0)), ("weren\u02bdt below 5", (">=", 5.0)), ("couldn\u02c8t exceed 5", ("<=", 5.0)),
                       ("needn\u02bdt exceed 5", None), ("mightn\u02c8t exceed 5", None), ("needn\u055at exceed 5", None),
                       ("exceeds 5, doesn\u02bdt it", None), ("isnat above 5", (">", 5.0)), ("isn1t above 5", (">", 5.0)),
                       # second numbers outside the number vocabulary: `twice`, `double`, `thrice`, `a couple`, `a hundredth`,
                       # `a millionth`, `a googol`, a fraction glyph, a Roman numeral glyph, an ASCII Roman numeral after a
                       # conjunction, `one-millionth`; a signed worded limit beside a second phrase reads None, never the second
                       ("less than 5 and twice that", None), ("less than 5 and double that", None), ("less than 5 and thrice that", None),
                       ("less than 5 and a couple", None), ("less than 5 and a hundredth", None), ("less than 5 and a millionth", None),
                       ("less than 5 and a googol", None), ("less than 5 and \u00bd", None), ("less than 5\u00bd", None),
                       ("less than 5 and \u215e", None), ("less than 5 and \u216b", None), ("less than 5 and XII", None),
                       ("less than 5 and one-millionth", None), ("less than \u2212nine while above 0.01", None),
                       # the number words `nil`, `naught`, `nought`, `none`, `a dozen`, `score`, `gross`, `myriad`, and the plurals
                       # `couples`, `doubles`, `googols`, `nils`, `naughts`, `noughts`, `scores`, `grosses`, `myriads`
                       ("under 8 and nil", None), ("under 8 and naught", None), ("under 8 and nought", None), ("under 8 and none", None),
                       ("under 8 and a dozen", None), ("under 8 and a score", None), ("under 8 and a gross", None),
                       ("under 8 and a myriad", None), ("below nil", None), ("below a myriad", None), ("under 8 and nothing", None),
                       ("under 8 and scores", None), ("under 8 and myriads", None), ("under 8 and nils", None), ("under 8 and couples", None),
                       ("under 8 and googols", None), ("under 8 and grosses", None), ("under 8 and naughts", None), ("under 8 and noughts", None),
                       ("under 8 and doubles", None), ("under 8 and dozens", None), ("under 8 and hundreds", None),
                       # a second number as a fullwidth, circled, parenthesised or dotted digit glyph (U+FF10-U+FF19,
                       # U+2460-U+249B, U+24EA-U+24FF, U+2776-U+2793), after a connective or joined to the limit
                       ("less than 5 and \uff17", None), ("less than 5 and \u2466", None), ("less than 5 and \u2476", None),
                       ("less than 5 and \u248a", None), ("less than 5 and \u24ea", None), ("less than 5 and \u2776", None),
                       ("less than 5\u2466", None), ("less than 5 \u2466", None), ("<5 and \u2466", None),
                       # an ASCII Roman numeral after a conjunction, capitals or lowercase, is a second number; a word of
                       # Roman letters that is no numeral (`civil`, `CIVIL`) is a word, and a mixed-case run is a word
                       ("less than 5 and xii", None), ("less than 5 and iv", None), ("less than 5 or ix", None), ("less than 5 and mix", None),
                       ("less than 5 and MIX", None), ("less than 5 and civil", ("<", 5.0)), ("less than 5 and CIVIL", ("<", 5.0)),
                       ("less than 5 and Xii", ("<", 5.0)), ("less than 5 and did", ("<", 5.0)),
                       # the citation rule: a list member that a citation follows -- any text, of any length and any content,
                       # that reaches a reference label -- is a second limit; the same citation after the limit alone stands
                       ("less than 5 in Table 2 and 7 \u3008Table 3\u3009", None), ("less than 5 in Table 2 and 7 \u300aTable 3\u300b", None),
                       ("less than 5 in Table 2 and 7 \u3014Table 3\u3015", None), ("less than 5 in Table 2 and 7 \u2039Table 3\u203a", None),
                       ("less than 5 in Table 2 and 7 \"(Table 3)\"", None), ("less than 5 in Table 2 and 7 (see: Table 3)", None),
                       ("less than 5 in Table 2 and 7; Table 3", None), ("less than 5 in Table 2 and 7 / Table 3", None),
                       ("less than 5 in Table 2 and 7 = Table 3", None), ("less than 5 in Table 2 and 7 (see; Table 3)", None),
                       ("less than 5 in Table 2 and 7; see Table 3", None), ("less than 5 in Table 2 and 7 / the Online Appendix", None),
                       # a list member carrying a mark no designator carries: a symbol character of the Unicode categories Sm,
                       # Sc or So, a percent or per-mille sign of any width, a star, a dagger, a section or pilcrow sign, a
                       # prime, a superscript digit or sign, each after any whitespace; a degree-unit form at its degree sign
                       ("less than 5 in Table 2 and 7 \uff05 in Table 3", None), ("less than 5 in Table 2 and 7\uff05 in Table 3", None),
                       ("less than 5 in Table 2 and 7\u2217 in Table 3", None), ("less than 5 in Table 2 and 7 \u2217 in Table 3", None),
                       ("less than 5 in Table 2 and 7\u00b0 in Table 3", None), ("less than 5 in Table 2 and 7\u00b0C in Table 3", None),
                       ("less than 5 in Table 2 and 7 \u00b0F in Table 3", None), ("less than 5 in Table 2 and 7\u2103 in Table 3", None),
                       ("less than 5 in Table 2 and 7\u2032 in Table 3", None), ("less than 5 in Table 2 and 7\u2033 in Table 3", None),
                       ("less than 5 in Table 2 and 7\u20ac in Table 3", None), ("less than 5 in Table 2 and 7 $ in Table 3", None),
                       ("less than 5 in Table 2 and 7\u00a3 in Table 3", None), ("less than 5 in Table 2 and 7\u00b1 in Table 3", None),
                       ("less than 5 in Table 2 and 7\u2030 in Table 3", None), ("less than 5 in Table 2 and 7 \u2020 in Table 3", None),
                       ("less than 5 in Table 2 and 7\u00a7 in Table 3", None), ("less than 5 in Table 2 and 7\u00b6 in Table 3", None),
                       ("less than 5 in Table 2 and 7\u00b2 in Table 3", None), ("less than 5 in Table 2 and 7\u207a in Table 3", None),
                       ("less than 5 in Table 2 and 7\u00a9 in Table 3", None), ("less than 5 in Table 2 and 7\u2605 in Table 3", None),
                       # the same marks after the limit alone (no list member) leave the limit read
                       ("less than 5 \uff05", ("<", 5.0)), ("less than 5\u00b0C", ("<", 5.0)), ("less than 5\u20ac", ("<", 5.0)),
                       ("less than 5 in Table 2 and 7 \u3010Table 3\u3011", None), ("less than 5 in Table 2 and 7 (\"Table 3\")", None),
                       ("less than 11 in Table 2 and 17 in the last column of Table 9", None),
                       ("less than 11 in Table 2 and 17 as seen in the second column of Table 2", None),
                       ("less than 11 in Table 2 and 17 as reported in the Online Appendix", None),
                       ("less than 11 in Table 2 and 17 as documented in Appendix B", None),
                       ("less than 11 in Table 2 and 17 in each column of Table 2", None),
                       ("less than 5 \u3010Table 3\u3011", ("<", 5.0)), ("less than 5 (\"Table 3\")", ("<", 5.0)),
                       ("less than 11 in the last column of Table 9", ("<", 11.0)),
                       ("less than 11 as seen in the second column of Table 2", ("<", 11.0)),
                       ("less than 11 as reported in the Online Appendix", ("<", 11.0)),
                       ("less than 11 as documented in Appendix B", ("<", 11.0)),
                       ("less than 11 in each column of Table 2", ("<", 11.0)),
                       ("less than 5 in Table 2 and 7 [Table 3]", None), ("less than 5 in Table 2 and 7 {Table 3}", None),
                       ("less than 5 in Table 2 and 7 \u2014 Table 3", None), ("less than 5 in Table 2 and 7 \u2013 Table 3", None),
                       ("less than 5 in Table 2 and 7 - Table 3", None), ("less than 11 in Table 2 and 17 (in Table 9)", None),
                       ("less than 11 in Table 2 and 17 in (Table 9)", None), ("less than 11 in Table 2 and 17 as reported in Table 9", None),
                       ("less than 11 in Table 2 and 17 [in Table 9]", None), ("less than 11 in Table 2, 17 as shown in Table 9", None),
                       # a label token tolerant of points: a designator with a dotted sub-number (`A.1`, `B.2`, `3.2.1`) or a
                       # trailing point (`IV.`, `B.`) is a label after a list member, and a list member after such a label
                       # carrying a mark is a second limit; the same labels after the limit alone stand
                       ("less than 5 in Table 2 and 7 in Table A.1", None), ("less than 5 in Table 2 and 7 (Appendix B.2)", None),
                       ("less than 5 in Table 2 and 7 in Table IV.", None), ("less than 5 in Table 2 and 7 in Section 3.2.1", None),
                       ("less than 5 in Table 2 and 7 in Appendix B.", None), ("fewer than 40 in Table A.1, 8\u2030", None),
                       ("fewer than 40 in Table A.1 and 8 in Table A.2", None),
                       ("less than 5 in Table A.1", ("<", 5.0)), ("less than 5 in Table IV.", ("<", 5.0)), ("less than 5 in Section 3.2.1", ("<", 5.0)),
                       ("less than 5 in Appendix B.", ("<", 5.0)), ("fewer than 40 in Tables A.1 and A.2", ("<", 40.0)),
                       # any introduction before a label: dotted abbreviations and words off every list between the list member
                       # and the label are the introduction
                       ("less than 5 in Table 2 and 7 (c.f. Table 9)", None), ("less than 5 in Table 2 or 7 according to Table 3", None),
                       ("less than 5 in Table 2 and 7 see our Table 3", None), ("less than 5 in Table 2 and 7 cf. our Table 3", None),
                       ("less than 5 in Table 2 and 7 (op. cit. Table 3)", None), ("less than 5 in Table 2 and 7 (N.B. Table 3)", None),
                       ("less than 5 in Table 2 and 7, vid. Table 3", None), ("less than 5 in Table 2 and 7 (q.v. Table 3)", None),
                       ("less than 5 in Table 2 and 7, resp. Table 3", None), ("less than 5 in Table 2 and 7 ref. Table 3", None),
                       ("less than 5 in Table 2 and 7 cp. Table 3", None), ("less than 5 in Table 2 and 7, sc. Table 3", None),
                       ("less than 5 in Table 2 and 7, esp. Table 3", None), ("less than 5 in Table 2 and 7 ibid. Table 3", None),
                       ("less than 5 in Table 2 and 7 whatever the words before Table 3", None),
                       ("less than 5 (c.f. Table 9)", ("<", 5.0)), ("less than 5 see our Table 3", ("<", 5.0)), ("less than 5 (op. cit. Table 3)", ("<", 5.0)),
                       # any punctuation or opener before a label: a final quote, a bullet, a middle dot, an ellipsis, `@`, a
                       # hyphen glyph, `_`, a degree look-alike (`\u02da`, `\u00ba`, `\u02dc`, `` ` ``, `\u00a8`, `^`), a horizontal bar
                       ("less than 5 in Table 2 and 7 \u201d Table 3", None), ("less than 5 in Table 2 and 7 \u2019 Table 3", None),
                       ("less than 5 in Table 2 and 7 \u00bb Table 3", None), ("less than 5 in Table 2 and 7 \u2022 Table 3", None),
                       ("less than 5 in Table 2 and 7 \u00b7 Table 3", None), ("less than 5 in Table 2 and 7 \u2026 Table 3", None),
                       ("less than 5 in Table 2 and 7 @ Table 3", None), ("less than 5 in Table 2 and 7 \u2010 Table 3", None),
                       ("less than 5 in Table 2 and 7 \u2011 Table 3", None), ("less than 5 in Table 2 and 7 \u2015 Table 3", None),
                       ("less than 5 in Table 2 and 7 _ Table 3", None), ("less than 5 in Table 2 and 7 \u02da Table 3", None),
                       ("less than 5 in Table 2 and 7 \u00ba Table 3", None), ("less than 5 in Table 2 and 7 \u02dc Table 3", None),
                       ("less than 5 in Table 2 and 7 ` Table 3", None), ("less than 5 in Table 2 and 7 \u00a8 Table 3", None),
                       ("less than 5 in Table 2 and 7 ^ Table 3", None),
                       # a mark of the Sk category or an ordinal indicator on a list member is a mark no designator carries
                       ("less than 5 in Table 2 and 7\u02da in Table 3", None), ("less than 5 in Table 2 and 7\u00ba in Table 3", None),
                       ("less than 5 in Table 2 and 7^ in Table 3", None), ("less than 5 in Tables 2 and 3\u02da", None),
                       # a second number after the limit outside a label and outside the trailer forms, whatever stands before it
                       ("less than 5 in Tables 2 and 3 \u201d 8", None), ("less than 5 in Tables 2 and 3 \u02da 8", None),
                       ("less than 5 in Tables 2 and 3 and seven", None), ("less than 5 in Tables 2 and 3, \u2466", None),
                       ("less than 5 (Table 2) \u2015 7", None), ("less than 5 \u2022 7", None),
                       # a list member that anything other than its own list membership follows is a second limit: a unit,
                       # currency or count word after it, before its citation or with none (`USD`, `years`, `MPG`, `trades`,
                       # `bn` joined, `dollars`, `firms`, `CHF`), a connective, an opening bracket; the end of the text, a
                       # join with another label or a sentence mark of the closed list (a point, a comma, a semicolon, a colon,
                       # an exclamation or question mark, a closing bracket, a final quote) leaves the list read; a horizontal
                       # bar before a label in any spacing is an introduction
                       ("less than 5 in Table 2 and 7 USD in Table 3", None), ("less than 5 in Table 2 and 7 years in Table 3", None),
                       ("less than 5 in Table 2 and 7 MPG in Table 3", None), ("less than 5 in Table 2 and 7 trades in Table 3", None),
                       ("less than 5 in Table 2 and 7bn in Table 3", None), ("less than 5 and 7 USD in Table 3", None),
                       ("less than 5 in Table 2 and 7 USD", None), ("less than 5 in Table 2 and 7 years", None),
                       ("less than 5 in Table 2 and 7 CHF", None), ("less than 5 in Table 2 and 7bn", None),
                       ("less than 5 in Table 2 and 7 dollars", None), ("less than 5 in Table 2 and 7 firms", None),
                       ("less than 5 in Table 2 and 7 in the sample", None), ("less than 5 in Tables 2 and 3 respectively", None),
                       ("less than 5 in Tables 2 and 3 and significant", None), ("less than 5 in Tables 2 and 3 (2019)", None),
                       ("less than 5 in Tables 2 and 3.", ("<", 5.0)), ("less than 5 in Tables 2 and 3, respectively", ("<", 5.0)),
                       ("less than 5 (Tables 2 and 3)", ("<", 5.0)), ("less than 5 in Tables 2 and 3; the", ("<", 5.0)),
                       ("less than 5 in Tables 2 and 3\u201d", ("<", 5.0)), ("less than 5 in Tables 2, 3 and 4-6", ("<", 5.0)),
                       ("less than 0.05 (see Table 2, column 3)", ("<", 0.05)),
                       # the sentence marks that end a membership are a closed list (the ASCII `. , ; : ! ?`, a closing
                       # bracket, a final quote, and the fullwidth, small, ideographic, halfwidth, inverted, Arabic and Greek
                       # forms of those six); any other punctuation character after the member -- `#`, `##`, `@`, `%`, `*`,
                       # `&` with no label after it, `/`, `\\`, a straight quote, `§`, `†`, an ellipsis -- makes it a second limit
                       ("below 10 in Tables 2 and 3 \u00a7", None), ("below 10 in Tables 2 and 3 \u2020", None),
                       ("below 10 in Tables 2 and 3 #", None), ("below 10 in Tables 2 and 3 ##", None),
                       ("below 10 in Tables 2 and 3 @", None), ("below 10 in Tables 2 and 3 %", None),
                       ("below 10 in Tables 2 and 3 *", None), ("below 10 in Tables 2 and 3 &", None),
                       ("below 10 in Tables 2 and 3 /", None), ("below 10 in Tables 2 and 3 \\", None),
                       ("below 10 in Tables 2 and 3 '", None), ("below 10 in Tables 2 and 3 \"", None),
                       ("below 10 in Tables 2 and 3 \u2026", None),
                       ("below 10 in Tables 2 and 3!", ("<", 10.0)), ("below 10 in Tables 2 and 3?", ("<", 10.0)),
                       ("below 10 in Tables 2 and 3\u3002", ("<", 10.0)), ("below 10 in Tables 2 and 3\uff0c", ("<", 10.0)),
                       ("below 10 in Tables 2 and 3\uff1a", ("<", 10.0)), ("below 10 in Tables 2 and 3\ufe54", ("<", 10.0)),
                       ("below 10 in Tables 2 and 3\u00bf", ("<", 10.0)), ("below 10 in Tables 2 and 3\u061f", ("<", 10.0)),
                       ("below 10 in Tables 2 and 3\u3011", ("<", 10.0)), ("below 10 in Tables 2 and 3\u00bb", ("<", 10.0)),
                       ("less than 5 in Table 2 and 7 \u2015Table 3", None), ("less than 5 in Table 2 and 7\u2015Table 3", None),
                       ("less than -nine while above 0.01", None), ("below twice", None), ("less than 5 CI", None),
                       ("less than 5 in double-digit years", ("<", 5.0)), ("less than 5, I think", ("<", 5.0)),
                       # the first word after the limit outside the closed list refuses the print, never the significand: every
                       # multiplier abbreviation (`bn`, ..., `mio`, and `bln`, `bil`, `trn`, `lacs`, `cr`, `mrd` by the rule, not by
                       # a list), a unit the list does not carry (`kg`, `mm`, `Kelvin`, `\u03bcm`), an abbreviation (`CI`)
                       ("below 1.7 bln", None), ("below 1.7bln", None), ("below 2 bil", None), ("below 3 trn", None), ("below 4 lacs", None),
                       ("below 5 cr", None), ("below 6 mrd", None), ("below 5 \u03bcm", None), ("<1.7 bln", None),
                       ("less than 1.2bn", None), ("less than 1.2 bn", None), ("less than 2.5B", None), ("less than 5k", None),
                       ("less than 5 K", None), ("less than 2.5 mn", None), ("less than 2.5 mln", None), ("less than 1.2 MM", None),
                       ("less than 2 tn", None), ("less than 3 thou", None), ("less than 3 lakh", None), ("less than 4 crore", None),
                       ("less than 2 score", None), ("less than 3 gross", None), ("less than 1.2 mio", None), ("<1.2bn", None),
                       ("less than 5 mm", None), ("less than 5 ohms", None), ("less than 5 Kelvin", None),
                       # the first word after the limit from the closed list leaves the limit read: a unit word, `pp` joined,
                       # `e.g.`, `x-axis`, a connective, a citation form opening there
                       ("less than 5 percent of the sample", ("<", 5.0)), ("less than 5pp", ("<", 5.0)), ("less than 5 p.p.", ("<", 5.0)),
                       ("less than 5 percentage points", ("<", 5.0)), ("less than 5 points", ("<", 5.0)), ("less than 5 units", ("<", 5.0)),
                       ("less than 5 standard deviations", ("<", 5.0)), ("less than 5 Table 2", ("<", 5.0)), ("less than 5 p. 4", ("<", 5.0)),
                       # the closed list holds words and two-word phrases, the longest listed phrase the match: a listed phrase
                       # leaves the limit read, its head alone does not (`percentage of`, `standard candles`)
                       ("less than 5 standard errors", ("<", 5.0)), ("less than 5 standard error", ("<", 5.0)), ("less than 5 basis points", ("<", 5.0)),
                       ("less than 5 log points", ("<", 5.0)), ("less than 5 per cent", ("<", 5.0)), ("less than 5 percentage  points", ("<", 5.0)),
                       ("less than 5 percentage of", None), ("less than 5 standard candles", None), ("less than 5 basis of", None),
                       ("less than 5 log of", None),
                       # the unit abbreviations, the count and currency nouns, `among` and `level` of the list
                       ("less than 2 SD", ("<", 2.0)), ("less than 1.5 SD", ("<", 1.5)), ("less than 2 s.d.", ("<", 2.0)), ("less than 2 SE", ("<", 2.0)),
                       ("less than 5 s.e.", ("<", 5.0)), ("less than 0.05 two-sided", ("<", 0.05)), ("less than 0.05 one-tailed", ("<", 0.05)),
                       ("fewer than 5 observations", ("<", 5.0)), ("less than 5 obs.", ("<", 5.0)), ("fewer than 5 cases", ("<", 5.0)),
                       ("fewer than 5 firms", ("<", 5.0)), ("fewer than 5 countries", ("<", 5.0)), ("fewer than 5 individuals", ("<", 5.0)),
                       ("fewer than 5 households", ("<", 5.0)), ("less than 5 years", ("<", 5.0)), ("less than 5 months", ("<", 5.0)),
                       ("less than 5 weeks", ("<", 5.0)), ("less than 5 days", ("<", 5.0)), ("less than 5 dollars", ("<", 5.0)),
                       ("less than 5 euros", ("<", 5.0)), ("less than 5 USD", ("<", 5.0)), ("less than 5 EUR", ("<", 5.0)),
                       ("less than 5 cents", ("<", 5.0)), ("less than 5 among women", ("<", 5.0)), ("less than 0.05 level", ("<", 0.05)),
                       ("less than 5 Kelvin", None), ("less than 5 ohms", None), ("fewer than 5 respondents", ("<", 5.0)),
                       # a count noun off the closed list (`workforce`) is off the list, and the print reads no bound
                       ("over 5 workforce", None), ("over 5 workers", (">", 5.0)),
                       # the measure units, the ordinal suffix, and the count and currency nouns of the list
                       ("over 47 MPG", (">", 47.0)), ("more than 1 km", (">", 1.0)), ("less than 5 kg", ("<", 5.0)), ("over 50g", (">", 50.0)),
                       ("<15th", ("<", 15.0)), ("\u226525th", (">=", 25.0)), ("over 200 trades", (">", 200.0)), ("over 3,000 pounds", (">", 3000.0)),
                       ("under 1,500 yuan", ("<", 1500.0)), ("more than 5 million RMB", (">", 5000000.0)), ("over 37,000 drivers", (">", 37000.0)),
                       ("more than 1,000 subjects", (">", 1000.0)), ("more than 3,000 municipalities", (">", 3000.0)),
                       ("less than 50,000 inhabitants", ("<", 50000.0)), ("fewer than 500 trials", ("<", 500.0)), (">12 months", (">", 12.0)),
                       (">20 competitors", (">", 20.0)), ("<1m", None), ("less than 2 million euros", ("<", 2000000.0)),
                       ("over 40 years old", (">", 40.0)), ("just under 3 days", ("<", 3.0)), ("more than 5 hours", (">", 5.0)),
                       ("less than 5 which is small", ("<", 5.0)), ("less than 5 respectively", ("<", 5.0)), ("less than 5 even", ("<", 5.0)),
                       # the multiplier product in decimal arithmetic, rounded once to the nearest double
                       ("less than 2.3 hundred", ("<", 230.0)), ("at most 0.1 dozen", ("<=", 1.2)), ("below 643.7633 hundred", ("<", 64376.33)),
                       ("under 219.3753 thousand", ("<", 219375.3)), ("less than 539.5071 trillion", ("<", 539507100000000.0)),
                       # a 70-digit significand times `hundred`: the exact product lies below the midpoint of two doubles by
                       # 1e-51 and rounds once to the lower (a product rounded at 28 digits first lands on the midpoint and
                       # reads the upper, one ulp off)
                       ("less than 11529215046068473.59999999999999999999999999999999999999999999999999999 hundred", ("<", 1152921504606847232.0)),
                       # a year after `and by` and `instead of the N` are second limits
                       ("more than 1500 and by 2000", None), ("below 5 or by 2000", None), ("less than 5 instead of the 7", None),
                       ("less than 1 out of the 20", None), ("more than 1500 by 2000", (">", 1500.0)), ("below 0.05 in 2010 and in 2019", ("<", 0.05)),
                       # a Po character standing before a connective or a unit word after a list member (a bullet, `&`, the
                       # Arabic percent sign) is no sentence mark: the member is a second limit, as it is before the word alone
                       ("less than 5 in Table 2 and 7 \u2022 years", None), ("less than 5 in Table 2 and 7 & years", None),
                       ("less than 5 in Table 2 and 7\u066a in the sample", None), ("less than 5 in Table 2 and 7 years", None),
                       ("less than 5 in Table 2 and 7 _ years", None),
                       # a second number that is a trailer form of the closed list leaves the limit read: a year after a
                       # preposition, a count of items, a level, a bracketed year citation after a label
                       ("less than 0.05 in 2019", ("<", 0.05)), ("less than 5 in 3 of 4 columns", ("<", 5.0)),
                       ("less than 0.05 at the 5% level", ("<", 0.05)), ("less than 5 in Table 2 (2019)", ("<", 5.0)),
                       # the point a label's own token carries is its sentence point: a joined lowercase letter with the
                       # point (`3b.`), a Roman numeral or a capital with the point before a new sentence; a member with the
                       # letter that a connective or a citation follows is a second limit
                       ("less than 5 in Tables 2 and 3b.", ("<", 5.0)), ("less than 5 in Tables 2 and 3b", ("<", 5.0)),
                       ("less than 5 in Table 3b.", ("<", 5.0)), ("less than 5 in Tables 2 and 3b, respectively", ("<", 5.0)),
                       ("less than 5 in Tables 2 and 3b. The rest", ("<", 5.0)), ("less than 5 in Tables II and IV. The rest", ("<", 5.0)),
                       ("less than 5 in Tables A and B. The rest", ("<", 5.0)), ("less than 5 in Tables 2 and 3. The rest", ("<", 5.0)),
                       ("less than 5 in Table 2 and 7b. in Table 3", None), ("less than 5 in Table 2 and 7b. Table 3 shows", None),
                       ("less than 5 in Tables 2 and 3b. 8", None),
                       # the joined letter is of either case, before and/or after the digits (`3B`, `A3b`, `A2`), with the point
                       # its token carries taken as the sentence point; the same labels after the limit alone leave it read; a
                       # member with such a label that a citation follows, and a list opened by one, is a second limit
                       ("less than 5 in Tables 2 and 3B", ("<", 5.0)), ("less than 5 in Tables 2 and 3B.", ("<", 5.0)),
                       ("less than 5 in Tables 2 and A3b", ("<", 5.0)), ("less than 5 in Tables 2 and A3b.", ("<", 5.0)),
                       ("less than 5 in Tables A2 and A3b.", ("<", 5.0)), ("less than 5 in Tables 2 and 3B. The rest", ("<", 5.0)),
                       ("less than 5 in Tables 2 and 3B, respectively", ("<", 5.0)), ("less than 5 in Tables 2 and b3", ("<", 5.0)),
                       ("less than 5 in Table 3B", ("<", 5.0)), ("less than 5 in Table 3B.", ("<", 5.0)), ("less than 5 in Table A3b", ("<", 5.0)),
                       ("less than 5 in Table A3b.", ("<", 5.0)), ("less than 5 in Table A2", ("<", 5.0)), ("less than 5 in Table IV.", ("<", 5.0)),
                       ("less than 5 in Table 2 and 7B in Table 3", None), ("less than 5 in Table 2 and A7 in Table 3", None),
                       ("less than 5 in Tables 3B and 7 in Table 3", None), ("less than 5 in Tables A3b and 7 in Table 3", None),
                       ("less than 5 in Table 2 and 7B. in Table 3", None), ("less than 5 in Tables 2 and 3B. 8", None),
                       ("less than 5 in Tables 2 and 3 B", None), ("less than 5 in Tables 2 and 3B (2019)", None),
                       # a letter joined after a member's digits is a label's suffix only under a plural reference word
                       # (`Tables`, `columns`, `pp.`), which opens a list of labels; under a singular one (`Table 2 and 7k.`)
                       # the member is a count with a multiplier letter, a second limit, whatever the letter's case
                       ("less than 5 in Table 2 and 7k.", None), ("less than 5 in Table 2 and 7m.", None), ("less than 5 in Table 2 and 7k", None),
                       ("less than 5 in Table 2 and 7m", None), ("less than 5 in Table 2 and 7bn.", None), ("less than 5 in Table 2 and 7K.", None),
                       ("less than 5 in Table 2 and 7M.", None), ("less than 5 in Table 2 and 7b.", None), ("less than 5 in Table 2 and 7B.", None),
                       ("less than 5 in Table 2 and 7K", None), ("less than 5 in Table 2 and 7M", None), ("less than 5 in Table 2 and 7b", None),
                       ("less than 5 in Table 2 and 7B", None), ("less than 5 in Table 2 and 7bn", None), ("less than 5 in Table 2 and 7 k.", None),
                       ("less than 5 in Table 2 and 7 K", None), ("less than 5 in Table 2 and 7 m.", None), ("less than 5 in Table 2 and 7 bn", None),
                       ("<5 in Table 2 and 7k.", None), ("<5 in Table 2 and 7K", None), ("less than 5 in Tables 2 and 7K.", ("<", 5.0)),
                       # the label's letter is an ASCII letter: a caseless or non-Latin letter after a member's digits (a CJK
                       # ideograph, a Greek capital, a titlecase digraph) is no label suffix, and the member is a second limit
                       # under a plural reference word too
                       ("less than 5 in Tables 2 and 7\u4e07", None), ("less than 5 in Tables 2 and 7\u5104", None),
                       ("less than 5 in Tables 2 and 7\u0392", None), ("less than 5 in Tables 2 and 7\u01c5", None),
                       ("less than 5 in Table 2 and 7\u4e07", None), ("less than 5 in Table 2 and 7\u0392.", None),
                       ("less than 5 in Tables 2 and 7\u4e07.", None), ("less than 5 in Tables 2 and \u03927", None),
                       ("less than 5 in Table 2 and 3b.", None), ("less than 5 in Table 2, 7k.", None), ("less than 5 in Table 2, 3, and 7k.", None),
                       ("less than 5 in Panel A and 7k.", None), ("less than 5 in column 2 and 7k.", None), ("less than 5 in Fig. 2 and 7k.", None),
                       ("less than 5 in Tables 2 and 7k.", ("<", 5.0)), ("less than 5 in columns 2a and 2b", ("<", 5.0)),
                       ("less than 5 in columns 2a and 2b.", ("<", 5.0)), ("less than 5 in pp. 2 and 3b.", ("<", 5.0)),
                       ("less than 5 in Figs. 2 and 3b.", ("<", 5.0)), ("less than 5 in appendices A1 and A2b.", ("<", 5.0)),
                       ("less than 5 in Table 2 and b3", ("<", 5.0)), ("less than 5 in Table 7k.", ("<", 5.0)),
                       # the Oxford comma is a join of the list (a comma followed by `and`, `&` or `or`); a member after it is
                       # tested as any other: a citation, a unit word or a mark after it refuses
                       ("less than 5 in Tables 2, 3, and 4", ("<", 5.0)), ("less than 5 in Tables 2, 3, and 4.", ("<", 5.0)),
                       ("less than 5 in columns 2, 4, and 6", ("<", 5.0)), ("less than 5 in Tables 2, 3, or 4", ("<", 5.0)),
                       ("less than 5 in Tables 2, 3, & 4", ("<", 5.0)), ("less than 5 in Tables 2, 3, and 4, respectively", ("<", 5.0)),
                       ("less than 5 in Tables 2, 3, and 7 in Table 9", None), ("less than 5 in Tables 2, 3, and 7 years", None),
                       ("less than 5 in Tables 2, 3, and 7%", None), ("less than 5 in Tables 2, 3, and 4 (2019)", None),
                       # a superscript or subscript digit standing apart from the limit and from a designator's digits (after
                       # whitespace, a comma or `&`) is a number, a second limit; joined, it is a footnote mark
                       ("less than 5 in Table 2 and \u2087 in Table 3", None), ("less than 5 in Table 2, \u2087 in Table 3", None),
                       ("less than 5 in Table 2 and \u00b3", None), ("less than 5 in Tables 2 and \u2083", None),
                       ("less than 5 in Tables 2 and \u2087.", None), ("less than 5 and \u2087", None), ("less than 0.05 and \u00b9", None),
                       ("less than 5 in Table 2 \u00b9", None), ("less than 5 \u2087", None), ("less than 5,\u00b9", None),
                       ("less than 5 in Table 2\u00b9", ("<", 5.0)), ("less than 1.2 million\u00b9", ("<", 1200000.0)),
                       ("less than 0.05\u00b9\u00b2", ("<", 0.05)), ("less than 0.05 \u00b9", ("<", 0.05)),
                       # a mixed number joined to the limit by a fraction slash (U+2044, U+2215) or by `/` with sub/superscript
                       # digits, or by a vulgar fraction glyph, is a second number: no bound; the footnote marks above stand
                       ("less than 5\u2077\u2044\u2088", None), ("less than 5 \u2077\u2044\u2088", None), ("less than 5\u2077\u2215\u2088", None),
                       ("less than 5\u2077/\u2088", None), ("less than 5\u00bd", None), ("less than 5 \u00bd", None), ("less than 5 7\u20448", None),
                       ("less than 5\u2044\u2088", None), ("<5\u2077\u2044\u2088", None), ("<5\u00bd", None), ("at most 5\u00b9\u2044\u2082", None),
                       # the rule's stated cost: a bracketed citation after the last member (an opening bracket) and a reference
                       # phrase after it (`of`, and a member a citation follows) read no bound; the same after the limit alone stand
                       ("less than 0.05 in Tables 2 and 3 (Smith 2019)", None), ("less than 5 in Tables 2 and 3 of Appendix B.2", None),
                       ("less than 0.05 in Table 3 (Smith 2019)", ("<", 0.05)), ("less than 5 in Table 3 of Appendix B.2", ("<", 5.0))):
        check("read_bound(%r) -> %r" % (text, want), G.read_bound(text) == want, repr(G.read_bound(text)))
    # the Po look-alikes of the listed marks (the Arabic percent, per-mille and per-ten-thousand signs, the low asterisk,
    # the two asterisks, the asterism, the Arabic star, the small and fullwidth asterisks, the turned and guarded daggers,
    # the reversed primes) are no sentence mark: after a final list member, joined, after a space or before a connective,
    # each makes the member a second limit, in both files
    _po = "\u066a\u0609\u060a\u204e\u2051\u2042\u066d\ufe61\uff0a\u2e38\u2e36\u2e37\u2035\u2036\u2037"
    _po_forms = [f % ch for ch in _po for f in ("less than 5 in Tables 2 and 3%s", "less than 5 in Tables 2 and 3 %s", "less than 5 in Tables 2 and 3%s in")]
    _po_read = [t for t in _po_forms if G.read_bound(t) is not None or ledger_validate.read_bound(t) is not None]
    check("read_bound: %d Po look-alikes of the listed marks are no sentence mark (%d forms after a final list member read no bound in both files)"
          % (len(_po), len(_po_forms)),
          all(__import__("unicodedata").category(ch) == "Po" and not G._bound_cite_sentence_mark(ch) for ch in _po) and not _po_read,
          repr(_po_read[:5]))
    # the citation rule over a constructed set: a second limit `7` joined by `and` to the designator list of `less
    # than 5 in Table 2`, followed by a citation in each of 41 bracket or quote pairs (the pair around `Table 3`,
    # around `see Table 3`, around `"Table 3"`, and inside `"..."`), carrying each of 59 marks (joined and after a
    # space), or followed by each of 40 punctuation forms before the citation; every form holds a second number and
    # none reads the first limit, in both files. A second set composes the same list member with each of 24
    # introductions (words off every list, dotted abbreviations, final quotes, bullets, degree look-alikes, a
    # horizontal bar) before each of 7 labels (dotted, point-ended, Roman, a naming word and an appendix word); every
    # form reads no bound in both files, and each label after the limit alone leaves the limit read
    _pairs = ["()", "[]", "{}", "<>", '""', "''", "\u201c\u201d", "\u2018\u2019", "\u00ab\u00bb", "\u2039\u203a",
              "\u201e\u201c", "\u201a\u2018", "\u301d\u301e", "\u27e8\u27e9", "\u2329\u232a", "\u3008\u3009", "\u300a\u300b",
              "\u300c\u300d", "\u300e\u300f", "\u3010\u3011", "\u3014\u3015", "\u3016\u3017", "\u3018\u3019", "\u301a\u301b",
              "\uff08\uff09", "\uff3b\uff3d", "\uff5b\uff5d", "\uff5f\uff60", "\uff62\uff63", "\u2045\u2046", "\u2308\u2309",
              "\u230a\u230b", "\u2768\u2769", "\u276c\u276d", "\u276e\u276f", "\u27e6\u27e7", "\u27ea\u27eb", "\u2983\u2984",
              "\u2985\u2986", "\u2e22\u2e23", "\u2e28\u2e29"]
    _marks = ["%", "\uff05", "\u2030", "\u2031", "\ufe6a", "*", "**", "***", "\u2217", "\u2020", "\u2021", "\u00a7", "\u00b6",
              "\u00b0", "\u00b0C", "\u00b0F", "\u2103", "\u2109", "\u2032", "\u2033", "\u2034", "\u2057",
              "\u00b9", "\u00b2", "\u00b3", "\u2070", "\u2074", "\u2079", "\u207a", "\u207b",
              "\u20ac", "$", "\u00a3", "\u00a5", "\u00a2", "\u20b9", "\u20a9", "\u20bd", "\u20ba", "\uffe5", "\uff04",
              "\u00b1", "\u00d7", "\u00f7", "\u2248", "\u2260", "\u2264", "\u2265", "\u221e", "\u221a", "\u221d", "\u2211",
              "\u00a9", "\u00ae", "\u2122", "\u2605", "\u2606", "\u2122x", "\u2642"]
    _punct = ["; Table 3", ";Table 3", " ; Table 3", " / Table 3", "/Table 3", "/ Table 3", " = Table 3", "=Table 3", "= Table 3",
              ": Table 3", " : Table 3", ", Table 3", " - Table 3", " \u2013 Table 3", " \u2014 Table 3",
              " (see: Table 3)", " [see: Table 3]", " (see; Table 3)", " (see / Table 3)", " (see = Table 3)", " (cf.: Table 3)",
              " (\"see: Table 3\")", ", see: Table 3", "; see Table 3", " / see Table 3", " = see Table 3", ": see Table 3",
              ";; Table 3", ":: Table 3", "; (Table 3)", " / (Table 3)", " = (Table 3)", "; Table 3, column 2", " / Fig. 3",
              " = Panel B", "; Appendix B", " / the Online Appendix", " = the last column of Table 9", "; e.g. Table 3", " /: Table 3"]
    check("read_bound: the constructed citation set is 41 bracket pairs, 59 marks, 40 punctuation forms",
          len(set(_pairs)) == 41 and len(set(_marks)) == 59 and len(set(_punct)) == 40)
    _forms = []
    for _p in _pairs:
        _forms += ["less than 5 in Table 2 and 7 %sTable 3%s" % (_p[0], _p[1]), "less than 5 in Table 2 and 7 %ssee Table 3%s" % (_p[0], _p[1]),
                   "less than 5 in Table 2 and 7 %s\"Table 3\"%s" % (_p[0], _p[1]), "less than 5 in Table 2 and 7 \"%sTable 3%s\"" % (_p[0], _p[1])]
    for _m in _marks:
        _forms += ["less than 5 in Table 2 and 7%s in Table 3" % _m, "less than 5 in Table 2 and 7 %s in Table 3" % _m]
    _forms += ["less than 5 in Table 2 and 7%s" % _q for _q in _punct]
    _read = [f for f in _forms if G.read_bound(f) is not None or ledger_validate.read_bound(f) is not None]
    check("read_bound: %d constructed forms with a second limit joined to the designator list read no bound in both files, 0 read the first limit"
          % len(_forms), len(_forms) == 322 and not _read, "; ".join(repr(f) for f in _read[:5]))
    _intros = [" according to ", " see our ", " cf. our ", " (c.f. ", " (op. cit. ", " (N.B. ", ", vid. ", " (q.v. ", ", resp. ", " ref. ",
               " cp. ", ", sc. ", ", esp. ", " ibid. ", " \u201d ", " \u2019 ", " \u00bb ", " \u2022 ", " \u00b7 ", " \u2026 ", " @ ", " _ ",
               " \u02da ", " \u2015 "]
    _labels = ["Table A.1", "Appendix B.2", "Table IV.", "Section 3.2.1", "Appendix B.", "Fig. 3b", "the Online Appendix"]
    check("read_bound: the second constructed citation set is 24 introductions and 7 labels",
          len(set(_intros)) == 24 and len(set(_labels)) == 7)
    _forms2 = ["less than 5 in Table 2 and 7%s%s" % (_i, _l) for _i in _intros for _l in _labels]
    _read2 = [f for f in _forms2 if G.read_bound(f) is not None or ledger_validate.read_bound(f) is not None]
    _alone = [f for f in ["less than 5 in %s" % _l for _l in _labels]
              if G.read_bound(f) != ("<", 5.0) or ledger_validate.read_bound(f) != ("<", 5.0)]
    check("read_bound: %d constructed forms with any introduction before a point-tolerant label read no bound in both files, and the %d labels after the limit alone leave it read"
          % (len(_forms2), len(_labels)), len(_forms2) == 168 and not _read2 and not _alone,
          "; ".join(repr(f) for f in (_read2 + _alone)[:5]))
    # the multiplier product is the decimal product rounded once: a sample of decimal x multiplier prints reads the
    # value Decimal arithmetic gives, 0 ulp off (the double product `v * mult` is an ulp off on a share of them)
    import decimal as _decimal
    import random as _random
    _rng = _random.Random(2024)
    _off = 0
    for _ in range(3000):
        _d = "%d.%0*d" % (_rng.randint(0, 999), _rng.randint(1, 4), _rng.randint(0, 9999))
        _w = _rng.choice(sorted(G._BOUND_MULTIPLIER))
        _want = float(_decimal.Decimal(_d) * _decimal.Decimal(G._BOUND_MULTIPLIER[_w]))
        if G.read_bound("less than %s %s" % (_d, _w)) != ("<", _want) or ledger_validate.read_bound("<%s %s" % (_d, _w)) != ("<", _want):
            _off += 1
    check("read_bound: 3000 decimal x multiplier prints read the decimal product to the nearest double, 0 off", _off == 0, "%d off" % _off)
    # the product is exact before the one rounding at any length of the digits: a 70-digit significand times
    # `hundred` reads the double nearest the exact product in both files, not the product rounded at the default
    # 28-digit precision first (one ulp above it here)
    _s70 = "11529215046068473.59999999999999999999999999999999999999999999999999999"
    with _decimal.localcontext() as _ctx:
        _ctx.prec = 200
        _exact = float(_decimal.Decimal(_s70) * 100)
    _twice = float(_decimal.Decimal(_s70) * 100)
    check("read_bound: a 70-digit significand times `hundred` reads the double nearest the exact product in both files (%r, not %r)"
          % (_exact, _twice),
          _exact != _twice and G.read_bound("less than %s hundred" % _s70) == ("<", _exact)
          and ledger_validate.read_bound("<%s hundred" % _s70) == ("<", _exact),
          repr((G.read_bound("less than %s hundred" % _s70), ledger_validate.read_bound("<%s hundred" % _s70))))
    # the characters admitted before the digits are a whitelist (the README's seven minus glyphs, `-`, `+`, the
    # space): every other character there leaves the bound unread, sampled over the sign-like characters outside
    # the set and over letters, currency signs, a non-breaking space and a point not joined to the digits
    check("read_bound: the characters admitted before the digits are the README's minus glyphs, `-`, `+` and a space (one set in both files)",
          set(G._BOUND_PREFIX_OK) == set(G._DASH_GLYPHS) | set("-+ ") and G._BOUND_PREFIX_OK == ledger_validate._BOUND_PREFIX_OK)
    # one grammar and one number reader: every definition the reader is built from is the same text in both files
    for name in ("_BOUND_WORD_RE", "_BOUND_SYM_RE", "_BOUND_LIMIT_RE", "_BOUND_RUN_REFUSED_RE", "_BOUND_TRAILER_RE",
                 "_BOUND_SECOND_NUMBER_RE", "_BOUND_MULTIPLIER_RE", "_BOUND_FIRST_WORD_RE", "_BOUND_BRACKET_GROUP_RE",
                 "_BOUND_WORDED_RE", "_BOUND_CLAUSE_RE", "_BOUND_TOKEN_RE", "_BOUND_NT_RE", "_BOUND_NT_SPACE_RE", "_BOUND_FORMAT_RE",
                 "_BOUND_NUMBER_THEN_CONJ_RE", "_BOUND_ZERO_RE", "_BOUND_MULTIPLIER_RE",
                 "_BOUND_CITE_TOKEN_RE", "_BOUND_CITE_REF_WORD_RE", "_BOUND_CITE_LABEL_NUM_RE", "_BOUND_CITE_ROMAN_RE",
                 "_BOUND_CITE_MARK_RE", "_BOUND_CITE_MARK_NUM_RE", "_BOUND_SUBSUP_NUMBER_RE"):
        check("read_bound: %s is one pattern in both files" % name,
              getattr(G, name).pattern == getattr(ledger_validate, name).pattern
              and getattr(G, name).flags == getattr(ledger_validate, name).flags)
    for name in ("_BOUND_NEGATION", "_BOUND_ADVERB", "_BOUND_PHRASE_OPS", "_BOUND_INCLUSIVE", "_BOUND_COMPLEMENT", "_BOUND_DIGITS",
                 "_BOUND_POWER", "_BOUND_GROUP_SEP", "_SUPERSCRIPT_DIGITS", "_SUBSCRIPT_DIGITS", "_BOUND_NT_GLYPH", "_BOUND_NT_STEMS", "_BOUND_NT_SEPARATED",
                 "_BOUND_NT_MARKER_STEMS", "_BOUND_NT_STEM_WORDS", "_BOUND_NT_MARKER_STEM_WORDS", "_BOUND_NT_MARKER_STEMS_UPPER",
                 "_BOUND_NT_MARKER_STEMS_CAPITALISED", "_BOUND_ASCII_LOWER", "_CIRCLED_DIGITS", "_BOUND_WORD",
                 "_BOUND_OP_PHRASE", "_BOUND_MARKER_WORDS",
                 "_BOUND_WORDED_WORDS", "_BOUND_MULTIPLIER", "_BOUND_REF_WORD", "_BOUND_DESIG", "_BOUND_REF",
                 "_BOUND_CITE_NAMING", "_BOUND_CITE_APPENDIX", "_BOUND_CITE_SEPS", "_BOUND_CITE_MARK_GLYPHS",
                 "_BOUND_CITE_MARK_CATEGORIES", "_BOUND_CITE_LIST_WORDS_EXTRA",
                 "_BOUND_AFTER_WORDS", "_BOUND_LETTER"):
        check("read_bound: %s is one definition in both files" % name, getattr(G, name) == getattr(ledger_validate, name))
    check("read_bound: the negation markers are the stated words and no other",
          G._BOUND_MARKER_WORDS == frozenset(("not", "no", "none", "never", "nor", "neither", "hardly", "rarely", "scarcely", "seldom",
                                              "unlikely", "fail", "fails", "failed", "failing", "unable", "without", "cannot", "may",
                                              "might", "between", "nothing", "nowhere", "nobody", "zero", "impossible", "refuse",
                                              "refuses", "refused", "declined", "lacks", "denies", "few", "nevermore", "false", "nary",
                                              "doesnt", "dont", "didnt", "cant", "wont", "isnt", "wasnt", "arent",
                                              "werent", "hasnt", "havent", "hadnt", "couldnt", "shouldnt", "wouldnt", "mustnt", "shant",
                                              "neednt", "mightnt", "aint")))
    # the apostrophe of a contraction is any one to three characters other than an ASCII letter or digit, read with no
    # case folding: the eighteen glyphs the README names, a hyphen, a space, the other ASCII punctuation, a doubled or
    # split apostrophe, and U+0130 and U+212A (which str.lower folds to ASCII letters) each read the complement in both
    # files and are a marker unconsumed; every ASCII letter and digit there is no contraction
    _glyphs = ("'", "\u2019", "\u02bc", "\u2032", "\u2018", "\u00b4", "\u0060", "\uff07", "\u02b9", "\u201b", "\u02bb",
               "\u02bd", "\u02c8", "\u055a", "\ua78c", "\u2035", "\u1fbd", "\u02ca", "-", " ", "_", "*", "#", "~", ".", ",", "\u00a0",
               "''", "' ", " '", "\u2019\u2019", "'''", "\u0130", "\u212a", "\u0130\u0130")
    check("read_bound: a contraction under every apostrophe glyph sampled (the eighteen glyphs, ASCII punctuation, a space, a "
          "doubled or split apostrophe, U+0130, U+212A) reads the complement in both files, and unconsumed is a marker",
          all(G.read_bound("isn%st above 5" % g) == ("<=", 5.0) and ledger_validate.read_bound("isn%st above 5" % g) == ("<=", 5.0)
              and G.read_bound("needn%st exceed 5" % g) is None and ledger_validate.read_bound("exceeds 5, isn%st it" % g) is None
              for g in _glyphs)
          and G._BOUND_NT_GLYPH == "(?-i:[^A-Za-z0-9]{1,3})",
          repr([(g, G.read_bound("isn%st above 5" % g), G.read_bound("needn%st exceed 5" % g)) for g in _glyphs
                if G.read_bound("isn%st above 5" % g) != ("<=", 5.0) or G.read_bound("needn%st exceed 5" % g) is not None]))
    # a space as the apostrophe: after every listed stem the joined form is a contraction (consumed, the complement; after
    # `need`, `might`, `ai`, a marker), and after a word ending in `n` that is no listed stem a space and `t` is no
    # contraction in either file, so a t-statistic print reads its operator
    check("read_bound: a stem, `n`, a space and `t` is a contraction in both files; a word that is no stem, a space and `t` is none",
          all(G.read_bound("%sn t above 5" % stem) == ("<=", 5.0) and ledger_validate.read_bound("%sn t above 5" % stem) == ("<=", 5.0)
              for stem in ("is", "do", "does", "did", "ca", "wo", "was", "are", "were", "has", "have", "had", "could", "should", "would",
                           "must", "sha"))
          and all(G.read_bound("%sn t exceed 5" % stem) is None and ledger_validate.read_bound("exceeds 5, %sn t it" % stem) is None
                  for stem in ("need", "might", "ai"))
          and all(G.read_bound("the %s t above 2" % w) == (">", 2.0) and ledger_validate.read_bound("exceeds 2 for the %s t" % w) == (">", 2.0)
                  for w in ("mean", "median", "Hansen", "Jensen", "women", "men", "run", "con", "Johansen", "un")),
          repr([(w, G.read_bound("the %s t above 2" % w)) for w in ("mean", "median", "Hansen", "women") if G.read_bound("the %s t above 2" % w) != (">", 2.0)]))
    check("read_bound: a letter or a digit between `n` and `t` is no contraction (the plain operator stands)",
          all(G.read_bound("isn%st above 5" % c) == (">", 5.0) for c in "aZ9"))
    # the Format characters (Unicode general category Cf) are stripped before reading in both files: the six named
    # ones are members of the class, the class is one pattern in both files, and a print reads with one anywhere in it
    # as it does without it (an abbreviation behind one refuses, never the significand; a listed word behind one stands)
    import unicodedata as _ud
    _cf = ("\u200b", "\u2060", "\ufeff", "\u00ad", "\u200c", "\u200d")
    check("read_bound: the Format characters U+200B, U+2060, U+FEFF, U+00AD, U+200C, U+200D are stripped before reading (one class in both files)",
          all(_ud.category(c) == "Cf" and G._BOUND_FORMAT_RE.fullmatch(c) for c in _cf)
          and G._BOUND_FORMAT_RE.pattern == ledger_validate._BOUND_FORMAT_RE.pattern
          and all(G.read_bound("less than 1.2%sbn" % c) is None and ledger_validate.read_bound("<1.2%sbn" % c) is None
                  and G.read_bound("less than 5%s percent" % c) == ("<", 5.0) and ledger_validate.read_bound("isn%s't above 5" % c) == ("<=", 5.0)
                  and G.read_bound("%sless than 5 in Table 2 and 7%% in Table 3" % c) is None for c in _cf),
          repr([(c, G.read_bound("less than 1.2%sbn" % c), G.read_bound("less than 5%s percent" % c)) for c in _cf]))
    # a capitalised word is never a contraction stem in either file; a stem in capitals is; a four-glyph run is a marker
    check("read_bound: a capitalised word is never a contraction stem (Isn't, Isn t, Shan't refuse; the Shan t, the Haven t read their operator; ISN'T, ISN T are contractions) in both files",
          all(G.read_bound(s) is None and ledger_validate.read_bound(s) is None
              for s in ("Isn't above 5", "Isn t above 5", "Shan't above 5", "Don t above 5", "Is n't above 5", "exceeds 5, Isn t it",
                        "isn''''t above 5", "is n''''t above 5", "isn    t above 5", "needn''''t exceed 5"))
          and all(G.read_bound(s) == (">", 2.0) and ledger_validate.read_bound(s) == (">", 2.0)
                  for s in ("the Shan t above 2", "the Haven t above 2", "the Hansen t above 2"))
          and all(G.read_bound(s) == ("<=", 5.0) and ledger_validate.read_bound(s) == ("<=", 5.0)
                  for s in ("ISN'T above 5", "ISN T above 5", "isn't above 5", "isn t above 5", "isn'''t above 5")),
          repr([(s, G.read_bound(s)) for s in ("Isn't above 5", "the Shan t above 2", "ISN T above 5", "isn''''t above 5")]))
    # a contraction written apart from its stem: four stems x ten apostrophe glyphs (the ASCII apostrophe among them)
    # read the complement in both files, as do the forms with no glyph and with a space; the same `n't` after a word
    # that is not one of the stems is a marker and reads none in both files, never the plain operator
    _sep_glyphs = ("'", "\u2019", "\u02bc", "\u2032", "\u2018", "\u00b4", "\u0060", "\uff07", "\u02b9", "\u201b")
    _sep_forms = [("%s n%st %s 11" % (stem, g, phrase), want)
                  for stem, phrase, want in (("is", "above", ("<=", 11.0)), ("do", "exceed", ("<=", 11.0)),
                                             ("does", "exceed", ("<=", 11.0)), ("ca", "exceed", ("<=", 11.0)))
                  for g in _sep_glyphs]
    check("read_bound: forty separated contractions (four stems x ten glyphs, the ASCII apostrophe among them) read the "
          "complement in both files",
          len(_sep_forms) == 40 and all(G.read_bound(t) == want and ledger_validate.read_bound(t) == want for t, want in _sep_forms),
          repr([(t, G.read_bound(t)) for t, want in _sep_forms if G.read_bound(t) != want][:5]))
    check("read_bound: the separated contraction with no glyph or a space between `n` and `t` reads the complement in both files",
          all(G.read_bound(t) == ("<=", 11.0) and ledger_validate.read_bound(t) == ("<=", 11.0)
              for t in ("is nt above 11", "is n t above 11", "do nt exceed 11", "ca n t exceed 11")))
    check("read_bound: a separated `n't` after a word that is not one of the stems reads none in both files, never the plain "
          "operator (under every glyph, with no glyph, before and after the phrase)",
          all(G.read_bound(t) is None and ledger_validate.read_bound(t) is None
              for g in _sep_glyphs + ("", " ")
              for t in ("need n%st exceed 11" % g, "ai n%st above 11" % g, "might n%st exceed 11" % g, "can n%st exceed 11" % g,
                        "exceeds 11 but n%st significant" % g)))
    # the first word after the limit is read after any run of whitespace: ten multiplier abbreviations under two
    # spaces, a tab, a no-break space and a thin space refuse the print in both files and in both forms, as under one
    # space; a word of the closed list after the same runs leaves the limit read
    _ws_runs = ("  ", "\t", "\u00a0", "\u2009", "\u202f", "\u2007", "\n", " \t ")
    _ws_abbrevs = ("bn", "B", "k", "mn", "mln", "MM", "tn", "lakh", "bln", "mrd")
    check("read_bound: ten multiplier abbreviations after two spaces, a tab, a no-break space, a thin space, a narrow no-break "
          "space, a figure space, a line break and a mixed run refuse the print in both files and both forms (never the significand)",
          all(G.read_bound("less than 1.7%s%s" % (ws, ab)) is None and ledger_validate.read_bound("<1.7%s%s" % (ws, ab)) is None
              and ledger_validate.read_bound("less than 1.7%s%s" % (ws, ab)) is None and G.read_bound("<1.7%s%s" % (ws, ab)) is None
              for ws in _ws_runs for ab in _ws_abbrevs),
          repr([(ws, ab, G.read_bound("less than 1.7%s%s" % (ws, ab))) for ws in _ws_runs for ab in _ws_abbrevs
                if G.read_bound("less than 1.7%s%s" % (ws, ab)) is not None][:5]))
    check("read_bound: a word of the closed list after any run of whitespace leaves the limit read in both files",
          all(G.read_bound("less than 5%s%s" % (ws, w)) == ("<", 5.0) and ledger_validate.read_bound("<5%s%s" % (ws, w)) == ("<", 5.0)
              for ws in _ws_runs for w in ("percent", "pp", "and significant", "in column 2", "Table 2")))
    check("read_bound: the multiplier words are hundred, thousand, million, billion, trillion and dozen, and no other",
          G._BOUND_MULTIPLIER == {"hundred": 1e2, "thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12, "dozen": 12.0})
    check("read_bound: every multiplier abbreviation after the digits refuses the print in both files, the listed ones and "
          "the off-list spellings alike (the closed after-word list is the rule)",
          all(G.read_bound("less than 5%s%s" % (sp, ab)) is None and ledger_validate.read_bound("<5%s%s" % (sp, ab)) is None
              for sp in ("", " ") for ab in ("bn", "B", "k", "K", "mn", "mln", "MM", "tn", "thou", "lakh", "crore", "score", "gross", "mio",
                                             "bln", "bil", "trn", "lacs", "cr", "mrd", "m", "mm", "Kelvin", "ohms", "CI", "e")))
    check("read_bound: the words and two-word phrases admitted after a limit are the stated closed list and no other",
          G._BOUND_AFTER_WORDS == frozenset((
              "percent", "per cent", "pct", "pp", "p.p", "percentage point", "percentage points", "basis point", "basis points",
              "bp", "bps", "log point", "log points", "standard deviation", "standard deviations", "standard error", "standard errors",
              "sd", "sds", "s.d", "se", "ses", "s.e", "point", "points", "unit", "units", "level", "levels", "x-axis", "y-axis",
              "two-sided", "one-sided", "two-tailed", "one-tailed",
              "mpg", "km", "kg", "g", "mg", "cm", "kwh", "kw", "mw", "ton", "tons", "tonne", "tonnes", "acre", "acres", "hectare",
              "hectares", "mile", "miles", "metre", "metres", "meter", "meters", "litre", "litres", "liter", "liters", "gallon", "gallons",
              "hour", "hours", "minute", "minutes", "seconds", "degree", "degrees", "calories", "kcal",
              "th", "st", "nd", "rd",
              "observation", "observations", "obs", "case", "cases", "firm", "firms", "country", "countries", "individual",
              "individuals", "household", "households", "year", "years", "month", "months", "week", "weeks", "day", "days",
              "driver", "drivers", "trade", "trades", "subject", "subjects", "municipality", "municipalities", "inhabitant",
              "inhabitants", "trial", "trials", "student", "students", "worker", "workers", "competitor", "competitors", "respondent",
              "respondents", "participant", "participants", "patient", "patients", "employee", "employees", "person", "persons",
              "people", "adult", "adults", "child", "children", "women", "men", "city", "cities", "county", "counties", "state",
              "states", "region", "regions", "village", "villages", "school", "schools", "bank", "banks", "loan", "loans", "plant",
              "plants", "product", "products", "transaction", "transactions", "vote", "votes", "voter", "voters", "job", "jobs",
              "dollar", "dollars", "euro", "euros", "usd", "eur", "cent", "cents", "pound", "pounds", "rmb", "yuan", "yen", "peso",
              "pesos", "rupee", "rupees", "franc", "francs", "gbp", "cny", "jpy", "inr",
              "in", "of", "for", "at", "on", "by", "from", "to", "through", "since", "during", "until", "till", "before", "after",
              "across", "within", "with", "as", "per", "among", "and", "or", "but", "nor", "while", "yet", "whereas", "versus", "vs",
              "instead", "out", "the", "a", "an", "is", "are", "was", "were", "even", "e.g", "i.e", "cf", "viz", "see", "also", "which",
              "that", "respectively")))
    check("read_bound: every listed phrase is one or two words, and the heads percentage, basis, log, standard stand in no entry alone",
          all(1 <= len(p.split()) <= 2 for p in G._BOUND_AFTER_WORDS)
          and not {"percentage", "basis", "log", "standard"} & G._BOUND_AFTER_WORDS)
    check("read_bound: the number words are the stated list (nil, naught, nought, none, score, gross, myriad among them)",
          all(re.search(r"\b%s\b" % w, G._BOUND_WORDED_WORDS) for w in
              ("zero", "nine", "half", "dozen", "googol", "couple", "twice", "nil", "naught", "nought", "none", "score", "gross", "myriad")))
    check("read_bound: the plurals couples, doubles, googols, nils, naughts, noughts, scores, grosses, myriads are second numbers in both files",
          all(G.read_bound("under 8 and %s" % w) is None and ledger_validate.read_bound("<8 and %s" % w) is None
              for w in ("couples", "doubles", "googols", "nils", "naughts", "noughts", "scores", "grosses", "myriads",
                        "dozens", "hundreds", "thousands", "millions", "billions", "trillions")))
    # every circled, parenthesised, dotted and fullwidth digit glyph is a second number in both files, after a connective
    # or joined to the limit; a superscript digit after the limit stays a footnote mark
    _digit_glyphs = [chr(c) for c in range(0x2460, 0x249c)] + [chr(c) for c in range(0x24ea, 0x2500)] + [chr(c) for c in range(0x2776, 0x2794)] \
                    + [chr(c) for c in range(0xff10, 0xff1a)]
    check("read_bound: every circled, parenthesised, dotted and fullwidth digit glyph (%d glyphs) is a second number in both files"
          % len(_digit_glyphs),
          all(G.read_bound("less than 5 and %s" % g) is None and ledger_validate.read_bound("<5 and %s" % g) is None
              and (g.isdecimal() or G.read_bound("less than 5%s" % g) is None) and ledger_validate.read_bound("less than 5 %s" % g) is None
              for g in _digit_glyphs)
          and G.read_bound("less than 0.05\u00b9") == ("<", 0.05),
          repr([g for g in _digit_glyphs if G.read_bound("less than 5 and %s" % g) is not None][:5]))
    check("read_bound: the thousands separators are the comma, the space, U+2009, U+202F and U+00A0, and no other",
          set(G._BOUND_GROUP_SEP) == {",", " ", "\u2009", "\u202f", "\u00a0"})
    for ch in ("\u2010", "\u2011", "\u207b", "\ufe58", "\u2015", "\u208b", "\u2796", "\u2043", "\ufe31", "\ufe32",
               "\u2e3a", "\u2e3b", "\u00a0", "\u2009", "\t", "$", "\u00a3", "~", "x", "a", "\u00b1", "*", "(", "'"):
        check("read_bound refuses U+%04X before the digits in the word and the symbol form (not in the whitelist)" % ord(ch),
              ch not in G._BOUND_PREFIX_OK
              and all(G.read_bound(f % ch) is None and ledger_validate.read_bound(f % ch) is None
                      for f in ("less than %s0.05", "less than %s 0.05", "<%s0.05", "< %s0.5", "at least %s3")),
              repr([G.read_bound(f % ch) for f in ("less than %s0.05", "less than %s 0.05", "<%s0.05", "< %s0.5", "at least %s3")]))
    for a, b, want in ((1e-13, -1e-13, False), (-1e-13, -1e-13, True), (0.0, 0.0, True), (0.0, 1e-300, False),
                       (-0.05, -0.05 * (1 + 1e-13), True), (-0.05, -0.05 * (1 + 1e-11), False), (3.0, -3.0, False)):
        check("same_bound_limit(%r, %r) -> %r (the sign exactly, the magnitude within 1e-12 relative, zero exactly)"
              % (a, b, want), ledger_validate.same_bound_limit(a, b) is want, repr(ledger_validate.same_bound_limit(a, b)))
    # the oracle grid (bound_grid.py): every cell of operator phrase x negation x inclusion x number form x trailer
    # (and the symbol form x number form x trailer), the owed reading computed from the rule tables and never by
    # the reader; the whole grid is `python3 tools/ledger/bound_grid.py`, this run reads every 1009th cell of it in
    # the grid's own order, through both readers
    import bound_grid
    _g_seen = []  # the sampled cells' texts, as the grid composes them (the distinct-cell check below splits each)
    grid_n, grid_bad = bound_grid.run([("chain function", G.read_bound),
                                       ("validator", lambda t: (_g_seen.append(t), ledger_validate.read_bound(t))[1])], stride=1009)
    check("bound grid sample: %d of the grid's %d cells (every 1009th), 0 mismatches against the rule tables" % (grid_n, bound_grid.size()),
          grid_n == -(-bound_grid.size() // 1009) and not grid_bad,
          "; ".join("%s: %r -> %r (owed %r)" % (name, text, got, want) for text, want, got, name in grid_bad[:5]))
    check("bound grid: the grid's operator table is the reader's, phrase by phrase",
          all(G._BOUND_PHRASE_OPS.get(k) == v for k, v in bound_grid.PHRASES.items())
          and bound_grid.INCLUSIVE == G._BOUND_INCLUSIVE and bound_grid.COMPLEMENT == G._BOUND_COMPLEMENT)
    # the grid's cells are distinct texts, so size() is a count of distinct cells: every axis table lists each
    # text once (bound_grid refuses a repeated text at load), and no two cells compose the same text -- a
    # product cell is a prefix (negation + inclusion + phrase + inclusion + the joining space, composed here
    # exactly as bound_grid.cells() composes it) and a suffix (the number form, the trailer; bound_grid.pairs()
    # lists each composed suffix once), two product cells with different prefixes compose equal only where one
    # prefix extends the other by a text X and some suffix is X followed by another suffix, which the check
    # refuses pair by pair; the symbol cells are a symbol (no joining space) and a suffix, with the same test
    _g_prefixes = sorted({neg + pre + phrase + post + " " for phrase in bound_grid.PHRASES for neg, _ in bound_grid.NEGATIONS
                          for pre in bound_grid.INCL_PRE for post in bound_grid.INCL_POST} | set(bound_grid.SYMBOLS))
    _g_suffixes = {num + trailer for num, _, trailer, _ in bound_grid.pairs()}
    # the prefixes and suffixes are the grid's own composition: every sampled cell splits as one prefix + one suffix
    _g_plens = sorted({len(p) for p in _g_prefixes})
    _g_prefix_set = set(_g_prefixes)
    _g_unsplit = [t for t in _g_seen if not any(t[:L] in _g_prefix_set and t[L:] in _g_suffixes for L in _g_plens)]
    _g_collide = [(p1, p2) for p1 in _g_prefixes for p2 in _g_prefixes
                  if p1 != p2 and p2.startswith(p1) and any(x.startswith(p2[len(p1):]) for x in _g_suffixes)]
    check("bound grid: the cells are distinct texts (each axis table lists a text once; %d prefixes, %d suffixes, 0 colliding pairs; "
          "the %d sampled cells each split as prefix + suffix)" % (len(_g_prefixes), len(_g_suffixes), len(_g_seen)),
          len({t for t, _ in bound_grid.TRAILERS}) == len(bound_grid.TRAILERS)
          and len({t for t, _ in bound_grid.NUMBERS}) == len(bound_grid.NUMBERS)
          and len({t for t, _ in bound_grid.NEGATIONS}) == len(bound_grid.NEGATIONS)
          and len(set(bound_grid.INCL_PRE)) == len(bound_grid.INCL_PRE) and len(set(bound_grid.INCL_POST)) == len(bound_grid.INCL_POST)
          and len(_g_prefixes) == len(bound_grid.PHRASES) * len(bound_grid.NEGATIONS) * len(bound_grid.INCL_PRE) * len(bound_grid.INCL_POST) + len(bound_grid.SYMBOLS)
          and len(_g_suffixes) == len(bound_grid.pairs()) and not _g_collide and _g_seen and not _g_unsplit,
          "colliding %r; unsplit %r" % (_g_collide[:5], _g_unsplit[:5]))
    check("read_bound reads the sign through print_glyph_normal's glyph set (one set, _DASH_GLYPHS)",
          all(G.read_bound("below %s2.5" % g) == ("<", -2.5) for g in G._DASH_GLYPHS)
          and all(ledger_validate.read_bound("below %s2.5" % g) == ("<", -2.5) for g in ledger_validate._DASH_GLYPHS)
          and G._DASH_GLYPHS == ledger_validate._DASH_GLYPHS)
    # the status is the record for the chain function: compare_appearances reads it, never the digits
    apps = [{"published": "0.50"}, {"published": "words"}]
    check("compare_appearances: a REPRODUCED row is True on every appearance, whatever its digits",
          [ok for _, ok in G.compare_appearances(R("x", "x", 0.9, "REPRODUCED"), apps)] == [True, True])
    check("compare_appearances: a DIFFERS row is False on every appearance",
          [ok for _, ok in G.compare_appearances(R("x", "x", 0.5, "DIFFERS"), apps)] == [False, False])
    check("compare_appearances: the recorded-status leg decides nothing (None)",
          [ok for _, ok in G.compare_appearances(R("x", "x", 0.5, "REPRODUCED", comparison_leg="recorded-status", comparison_class="recorded-status"), apps)] == [None, None])
    check("compare_appearances: a row with no port value compares nothing ([])",
          G.compare_appearances(R("x", "x", None, "NONRUNNABLE:COMPUTE-TOO-HIGH"), apps) == []
          and G.compare_appearances(R("x", "x", None, "IN-PROGRESS"), apps) == [])
    check("reproducing_base reads the status: REPRODUCED yes (the recorded-status leg included), DIFFERS / null no",
          G.reproducing_base(R("x", "x", 0.9, "REPRODUCED"), apps) and G.reproducing_base(R("x", "x", 0.9, "REPRODUCED", comparison_leg="recorded-status"), apps)
          and not G.reproducing_base(R("x", "x", 0.5, "DIFFERS"), apps) and not G.reproducing_base(R("x", "x", None, "IN-PROGRESS"), apps))


def summary_selftest(root, check):
    """The 7.1 Summary emitter (gen_database_md.derive_summary / render_summary): synthetic
    one-value ledgers naming one status each, the subcategories of the verified count (the
    port-mc-3se leg or a range; the recorded-status leg), the tally's earliest locations, the
    values outside the count, the empty forms, the detail cut and the nodetail rendering; the
    ledger fixtures under summary_fixtures/ (byte-exact against the Summary block stored
    beside each, the four counts summing to the total, the Summary's earliest print
    discrepancy the appearance derive() selects: one oracle); and the --summary command line."""
    G = gen_database_md
    S, Rn = G.derive_summary, G.render_summary

    def one(rep, status, published="0.50", **kw):
        v = R("v1", "Table 1 col 1", rep, status, **kw)
        led = settle({"values": [v], "appearances": [{"appearance_id": "article_body_p3_1", "value_id": "v1", "doc": "article",
                                                       "section": "body", "page": "3", "seq": 1, "element": "Table 1",
                                                       "location": "t1_r1_c1", "detail": "col 1", "published": published, "inferential": []}],
                      "alternatives": []})
        return S(led), led

    def counts(d):
        return (d["anchors_total"], d["verified"], d["failed"], d["blocked"], d["untested"])
    d, _ = one(0.504, "REPRODUCED")
    check("summary: a REPRODUCED value is verified (1/1/0/0/0)", counts(d) == (1, 1, 0, 0, 0) and d["resampling"] == 0 and d["recorded_status"] == 0, repr(counts(d)))
    d, _ = one(0.9, "REPRODUCED")
    check("summary: a REPRODUCED value is verified whatever its digits (the status is the record)", counts(d) == (1, 1, 0, 0, 0))
    d, _ = one(0.00243, "REPRODUCED", "0.01387", comparison_leg="port-mc-3se", reproduced_se=0.004, reproduced_se_method="mc-se")
    check("summary: the port-mc-3se leg is the resampling subcategory", counts(d) == (1, 1, 0, 0, 0) and d["resampling"] == 1
          and "of which 1 within three times the port's own resampling error or as a range" in Rn(d), Rn(d)[:200])
    d, _ = one({"min": 0.49, "max": 0.52}, "REPRODUCED")
    check("summary: a range-valued REPRODUCED value is in the resampling subcategory", d["resampling"] == 1)
    d, _ = one(0.5, "REPRODUCED", "sizeable", comparison_leg="recorded-status", comparison_class="recorded-status")
    check("summary: the recorded-status leg is disclosed `under the article's own verification status`",
          counts(d) == (1, 1, 0, 0, 0) and d["recorded_status"] == 1 and "(of which 1 under the article's own verification status, not at printed precision by the database-wide comparison)" in Rn(d), Rn(d)[:220])
    d, _ = one(0.00243, "REPRODUCED", "0.01387", comparison_leg="port-mc-3se", reproduced_se=0.004, reproduced_se_method="mc-se")
    d2, _ = one(0.5, "REPRODUCED", "sizeable", comparison_leg="recorded-status", comparison_class="recorded-status")
    both = dict(d); both["recorded_status"] = 1
    check("summary: both subcategories in one bracket, semicolon-separated",
          "(of which 1 within three times the port's own resampling error or as a range; of which 1 under the article's own verification status, not at printed precision by the database-wide comparison)" in Rn(both))
    d, led = one(0.9, "DIFFERS")
    check("summary: a DIFFERS value is failed, the tally names its earliest location, print and port value",
          counts(d) == (1, 0, 1, 0, 0) and d["print_discrepancies"] == 1
          and d["earliest"]["print"]["published"] == "0.50" and d["earliest"]["print"]["reproduced"] == "0.9"
          and "print discrepancies 1 (earliest: article, body, p. 3, Table 1 (col 1) -- printed 0.50, reproduced 0.9)" in Rn(d), Rn(d))
    d, _ = one(None, "NONRUNNABLE:PACKAGE-DATA-ABSENT")
    check("summary: a NONRUNNABLE value under a package-fact label is blocked and tallied non-runnable, bare, with its location",
          counts(d) == (1, 0, 0, 1, 0) and d["nonrunnable"] == 1
          and "1 blocked (NOT-REPRODUCIBLE, or NONRUNNABLE under a fact of the package; a NONRUNNABLE row under a limit of this project, an OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE row or an IN-PROGRESS row only under declares_runnable no: not computed for a reason on record; of these 1 non-runnable)" in Rn(d)
          and "non-runnable 1 (earliest: article, body, p. 3, Table 1 (col 1) -- printed 0.50)" in Rn(d), Rn(d))
    d, _ = one(None, "NONRUNNABLE:PACKAGE-CODE-ABSENT")
    check("summary: NONRUNNABLE:PACKAGE-CODE-ABSENT is blocked and non-runnable", counts(d) == (1, 0, 0, 1, 0) and d["nonrunnable"] == 1)
    for label in ("SOFTWARE-UNAVAILABLE:gauss", "COMPUTE-TOO-HIGH"):
        d, _ = one(None, "NONRUNNABLE:" + label)
        check("summary: NONRUNNABLE:%s (a limit of this project) is untested, not blocked, not non-runnable, the gloss saying so" % label,
              counts(d) == (1, 0, 0, 0, 1) and d["nonrunnable"] == 0 and "nonrunnable" not in d["earliest"]
              and "1 untested (IN-PROGRESS, or NONRUNNABLE under a limit of this project, SOFTWARE-UNAVAILABLE:<name> or COMPUTE-TOO-HIGH, "
                  "or NOT-REPRODUCIBLE under OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE, each on a row the package does not declare not runnable: open, as reproduction_status holds it)" in Rn(d)
              and "non-runnable 0." in Rn(d), "%r %s" % (counts(d), Rn(d)))
    d, _ = one(None, "NONRUNNABLE:PACKAGE-DATA-ABSENT", declares_runnable="no")
    check("summary: a documented restriction (PACKAGE-DATA-ABSENT, declares_runnable = no) is blocked, not non-runnable",
          counts(d) == (1, 0, 0, 1, 0) and d["nonrunnable"] == 0 and "non-runnable 0." in Rn(d), "%r %s" % (counts(d), Rn(d)))
    # a project-limit label under declares_runnable no is blocked too (the declaration governs), the blocked gloss naming
    # the case and the untested gloss qualifying its project-limit clause by the declaration; in both files
    for label in ("SOFTWARE-UNAVAILABLE:gauss", "COMPUTE-TOO-HIGH"):
        d, _ = one(None, "NONRUNNABLE:" + label, declares_runnable="no")
        check("summary: NONRUNNABLE:%s under declares_runnable no is blocked, not untested, the glosses saying so" % label,
              counts(d) == (1, 0, 0, 1, 0) and d["nonrunnable"] == 0
              and "a NONRUNNABLE row under a limit of this project, an OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE row or an IN-PROGRESS row only under declares_runnable no" in Rn(d)
              and "or NOT-REPRODUCIBLE under OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE, each on a row the package does not declare not runnable" in Rn(d)
              and ledger_validate.null_row_class(dict(value_id="v1", status="NONRUNNABLE:" + label, reproduced=None, declares_runnable="no")) == ("blocked", None)
              and G.null_row_class(dict(value_id="v1", status="NONRUNNABLE:" + label, reproduced=None, declares_runnable="no")) == ("blocked", None),
              "%r %s" % (counts(d), Rn(d)))
    for reason in ("NOT-A-CALCULATION", "NO-PRODUCING-CODE"):
        d, _ = one(None, "NOT-REPRODUCIBLE", status_reason=reason)
        check("summary: NOT-REPRODUCIBLE (%s) is blocked, not non-runnable" % reason, counts(d) == (1, 0, 0, 1, 0) and d["nonrunnable"] == 0)
    # an OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE row the package does not declare not runnable is open: counted
    # untested, as reproduction_status holds it (the chain function names no exclusion class for it), the gloss
    # saying so; in both files
    for reason in ("OUT-OF-SCOPE", "NEEDS-ORIGINAL-SOFTWARE"):
        for declared in ({}, dict(declares_runnable="yes")):
            d, _ = one(None, "NOT-REPRODUCIBLE", status_reason=reason, **declared)
            check("summary: NOT-REPRODUCIBLE (%s) with declares_runnable %r is untested (open), not blocked, not non-runnable, the gloss saying so"
                  % (reason, declared.get("declares_runnable", "")),
                  counts(d) == (1, 0, 0, 0, 1) and d["nonrunnable"] == 0 and "1 untested (IN-PROGRESS, or NONRUNNABLE under a limit of this project, "
                  "SOFTWARE-UNAVAILABLE:<name> or COMPUTE-TOO-HIGH, or NOT-REPRODUCIBLE under OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE, each on a row the "
                  "package does not declare not runnable: open, as reproduction_status holds it)" in Rn(d)
                  and ledger_validate.null_row_class(dict(value_id="v1", status="NOT-REPRODUCIBLE", status_reason=reason, reproduced=None, **declared)) == ("untested", None),
                  "%r %s" % (counts(d), Rn(d)))
        d, _ = one(None, "NOT-REPRODUCIBLE", status_reason=reason, declares_runnable="no")
        check("summary: NOT-REPRODUCIBLE (%s) under declares_runnable no is blocked, not non-runnable, the blocked gloss naming the declared case" % reason,
              counts(d) == (1, 0, 0, 1, 0) and d["nonrunnable"] == 0
              and "1 blocked (NOT-REPRODUCIBLE, or NONRUNNABLE under a fact of the package; a NONRUNNABLE row under a limit of this project, "
                  "an OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE row or an IN-PROGRESS row only under declares_runnable no: not computed for a reason on record)" in Rn(d)
              and ledger_validate.null_row_class(dict(value_id="v1", status="NOT-REPRODUCIBLE", status_reason=reason, reproduced=None, declares_runnable="no")) == ("blocked", None))
    d, _ = one(None, "IN-PROGRESS")
    check("summary: an IN-PROGRESS value is untested", counts(d) == (1, 0, 0, 0, 1) and "1 untested (IN-PROGRESS, or NONRUNNABLE under a limit" in Rn(d))
    # an IN-PROGRESS row under declares_runnable no is blocked (the declaration governs), the blocked gloss naming
    # the case; in both files
    d, _ = one(None, "IN-PROGRESS", declares_runnable="no")
    check("summary: an IN-PROGRESS value under declares_runnable no is blocked, not untested, the blocked gloss naming the case",
          counts(d) == (1, 0, 0, 1, 0) and d["nonrunnable"] == 0
          and "1 blocked (NOT-REPRODUCIBLE, or NONRUNNABLE under a fact of the package; a NONRUNNABLE row under a limit of this project, "
              "an OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE row or an IN-PROGRESS row only under declares_runnable no: not computed for a reason on record)" in Rn(d)
          and "0 untested (IN-PROGRESS, or NONRUNNABLE under a limit of this project, SOFTWARE-UNAVAILABLE:<name> or COMPUTE-TOO-HIGH, "
              "or NOT-REPRODUCIBLE under OUT-OF-SCOPE or NEEDS-ORIGINAL-SOFTWARE, each on a row the package does not declare not runnable" in Rn(d)
          and ledger_validate.null_row_class(dict(value_id="v1", status="IN-PROGRESS", reproduced=None, declares_runnable="no")) == ("blocked", None)
          and G.null_row_class(dict(value_id="v1", status="IN-PROGRESS", reproduced=None, declares_runnable="no")) == ("blocked", None),
          "%r %s" % (counts(d), Rn(d)))
    d, _ = one(None, "REPRODUCED")
    check("summary: a REPRODUCED status with no port value is counted untested and the contradiction noted",
          counts(d) == (1, 0, 0, 0, 1) and any("contradicts the row" in n for n in d["notes"]), repr(d["notes"]))
    d, _ = one(0.5, "NONRUNNABLE:COMPUTE-TOO-HIGH")
    check("summary: a port value beside a NONRUNNABLE status is counted untested and the contradiction noted",
          counts(d) == (1, 0, 0, 0, 1) and any("beside a port value" in n for n in d["notes"]), repr(d["notes"]))
    d, _ = one(0.5, "UNLISTED")
    check("summary: a status outside the README is counted untested and named in the notes",
          counts(d) == (1, 0, 0, 0, 1) and any("contradicts the row" in n for n in d["notes"]), repr(d["notes"]))
    led = settle({"values": [R("v1", "x", 0.5, "REPRODUCED", comparison_leg="recorded-status", comparison_class="recorded-status"),
                             R("v2", "y", None, "IN-PROGRESS")], "appearances": [], "alternatives": []})
    d = S(led)
    check("summary: values with no printed appearance are outside the count and reported beside it",
          d["anchors_total"] == 0 and d["values_no_appearance"] == 2 and d["values_no_appearance_reproduced"] == 1
          and "the ledger books 2 values, none with a printed appearance (1 reproduced by the port, 1 null)" in Rn(d), Rn(d))
    d = S({"values": [], "appearances": [], "alternatives": []})
    check("summary: the empty ledger form", "0 in total" in Rn(d) and "nothing was tested" in Rn(d))
    d, led = one(0.9, "DIFFERS")
    led["appearances"][0]["detail"] = "x" * 120
    d = S(led)
    check("summary: the detail string is cut at 90 characters; nodetail drops it",
          d["earliest"]["print"]["location"].endswith("...)") and len(d["earliest"]["print"]["location"]) <= len("article, body, p. 3, Table 1 (") + 91
          and d["earliest"]["print"]["location_nodetail"] == "article, body, p. 3, Table 1"
          and "Table 1 -- printed" in Rn(d, nodetail=True), repr(d["earliest"]["print"])[:200])
    check("summary: the gloss names the classes by the README's words",
          "verified (REPRODUCED under a leg of the comparison rule)" in Rn(d)
          and "failed (DIFFERS: computed, meets no leg, reason recorded)" in Rn(d))
    # the fixtures under summary_fixtures/
    n_fix = 0
    for name in sorted(os.listdir(SUMMARY_FIXTURES)):
        fdir = os.path.join(SUMMARY_FIXTURES, name)
        if not os.path.isfile(os.path.join(fdir, "ledger", "ledger.json")):
            continue
        n_fix += 1
        led, why = G.load_ledger(fdir)
        d = S(led)
        with open(os.path.join(fdir, "summary.md"), encoding="utf-8") as f:
            want = f.read()
        check("summary fixture %s: the rendered block is byte-exact against summary.md" % name, Rn(d) == want,
              "rendered %r" % Rn(d)[:160])
        check("summary fixture %s: the four counts sum to the total" % name,
              d["verified"] + d["failed"] + d["blocked"] + d["untested"] == d["anchors_total"], repr(counts(d)))
        fields, rep = G.derive(fdir)
        e = d["earliest"].get("print")
        if e is None:
            check("summary fixture %s: no print discrepancy, and derive() derives none" % name,
                  fields["earliest_rundifference"] == "none", repr(fields["earliest_rundifference"]))
        else:
            check("summary fixture %s: the Summary's earliest print discrepancy is the appearance derive() selects (one oracle)" % name,
                  ("appearance %s" % e["appearance_id"]) in rep["basis"]["earliest_rundifference"]
                  or fields["earliest_rundifference"] == "none",
                  "%r / %r" % (e["appearance_id"], rep["basis"]["earliest_rundifference"]))
    check("summary fixtures present (six)", n_fix == 6, "%d" % n_fix)
    # the command line
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            G.main([os.path.join(SUMMARY_FIXTURES, "nonrunnable"), "--summary"])
        except SystemExit:
            pass
    with open(os.path.join(SUMMARY_FIXTURES, "nonrunnable", "summary.md"), encoding="utf-8") as f:
        want = f.read()
    check("--summary on a fixture directory prints the stored block", want.strip() in out.getvalue(), out.getvalue()[:160])


SUMMARY_FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "summary_fixtures")
# the control rows of the two class fixtures: the validator's only errors are their S12 / S16 refusals
FIXTURE_REFUSED_CONTROLS = {
    "two_step_rounding": {"ctl_not_through", "ctl_reproduced_claim", "ctl_differs_within"},
    "unit_word": {"ctl_unrounded_reproduced", "ctl_log_points_scaled", "ctl_differs_agrees", "ctl_bare_noun_plain",
                  "ctl_comma_not_grouping", "ctl_trunc_half_unit"},
}


def fixture_validity_selftest(root, check):
    """The example ledgers under summary_fixtures/ are ledgers in the README's shape: every
    values row carries the README's fields in its order, every appearances row the eleven of
    its table, each ledger is byte for byte what ledger_writer.py assembles from its own
    rows under its own notice, and the validator's verdict is VALID -- or, for the two class fixtures, INVALID
    only through the S12 / S16 refusals of the control rows FIXTURE_REFUSED_CONTROLS
    names, no other error."""
    V = ledger_validate
    for name in sorted(os.listdir(SUMMARY_FIXTURES)):
        fdir = os.path.join(SUMMARY_FIXTURES, name)
        path = os.path.join(fdir, "ledger", "ledger.json")
        if not os.path.isfile(path):
            continue
        with open(path, "rb") as f:
            raw = f.read()
        led = json.loads(raw.decode("utf-8"))
        bad = [t for t, fields in (("values", V.VALUE_FIELDS), ("appearances", V.APPEARANCE_FIELDS))
               if any(list(r.keys()) != fields for r in led[t])]
        check("example ledger %s: every row carries the README's fields in order" % name, not bad,
              "off-contract rows in " + ", ".join(bad))
        hits = sorted({"%s=%r" % (k, val) for t in ("values", "appearances", "alternatives") for r in led[t]
                       for k, val in r.items() if isinstance(val, str) and val
                       and ((k in V.VOCABULARY_FIELDS and k not in V.OPEN_LIST_FIELDS and not V.layout_token(val))
                            or (k not in V.VOCABULARY_FIELDS and V.MARKER_HEAD_RE.match(val)))})
        check("example ledger %s: every vocabulary cell a token of the layout, no free-text cell in the marker form" % name,
              not hits, repr(hits[:3]))
        cd = os.path.join(root, name)
        write_json(os.path.join(cd, "work", "ledger_sources", "rows.json"), led)
        # assembled under the fixture's own notice: the publisher's text, given as build_case's `notice`
        ok = ledger_writer.build_case(cd, None, dry=False, quiet=True,
                                      notice=led.get("notice", ledger_writer.DEFAULT_NOTICE))
        with open(os.path.join(cd, "ledger", "ledger.json"), "rb") as f:
            again = f.read()
        check("example ledger %s: byte-identical to ledger_writer.py's assembly of its rows under its own notice" % name,
              ok and again == raw, "assembled=%r identical=%r" % (ok, again == raw))
        rep = validate(fdir)
        refused = FIXTURE_REFUSED_CONTROLS.get(name)
        if refused is None:
            check("example ledger %s: the validator reports VALID" % name, not rep.errors,
                  "; ".join(rep.errors[:3]))
        else:
            named = set()
            other = []
            for e in rep.errors:
                m = re.match(r"S1[26] value '([^']+)'", e)
                (named.add(m.group(1)) if m else other.append(e))
            check("example ledger %s: the validator's only errors are the S12 / S16 refusals of its %d control rows"
                  % (name, len(refused)), not other and named == refused,
                  "other %r / named %r" % (other[:3], sorted(named ^ refused)))


def count_cells_selftest(check, n_fixtures):
    """The count cells name this run's totals: the stated rows of tools/ledger/README.md (the
    line opening `Selftest:` with the check count and the line opening `Chain fixtures:` with
    the fixture count), its tool-index row (the `--selftest` clause naming the synthetic chain
    fixtures) and its usage block (the counts after `#` on the `--selftest` and `selftest.py`
    lines), N being the fixture count ledger_validate.py --selftest printed in this run, and
    this run's tally of checks INCLUDING this one (the last check); and the grid cells it names
    (the `bound_grid.py` usage line and every `N cells` in the text) are bound_grid.size(). The package README is the
    one document read. Skipped, without a check, where that README is not beside this copy (a
    vendored tools/ledger without it)."""
    here = os.path.dirname(os.path.abspath(__file__))
    readme = os.path.join(here, "README.md")
    if not os.path.exists(readme):
        return
    n_checks = len(RESULTS) + 1
    text = open(readme, encoding="utf-8").read()
    found = {"tools/ledger/README.md checks (stated row)": re.findall(r"(?m)^Selftest: (\d+) checks\b", text),
             "tools/ledger/README.md fixtures (stated row)": re.findall(r"(?m)^Chain fixtures: (\d+)\b", text),
             "tools/ledger/README.md fixtures (tool-index row)":
                 re.findall(r"`--selftest` runs (\d+) synthetic chain fixtures", text),
             "tools/ledger/README.md fixtures (usage block)":
                 re.findall(r"--selftest\s+# (\d+) chain fixtures", text),
             "tools/ledger/README.md checks (usage block)":
                 re.findall(r"selftest\.py\s+# (\d+) checks", text),
             "tools/ledger/README.md grid cells (usage block)":
                 re.findall(r"bound_grid\.py\s+# the bound reader's oracle grid, (\d+) cells", text),
             "tools/ledger/README.md grid cells (text)":
                 [x.replace(",", "") for x in re.findall(r"(\d{1,3}(?:,\d{3})+) cells", text)]}
    import bound_grid
    want = {k: (n_checks if "checks" in k else bound_grid.size() if "grid" in k else n_fixtures) for k in found}
    bad = [(k, "/".join(v) or "nothing", want[k]) for k, v in found.items()
           if not v or want[k] is None or any(int(x) != want[k] for x in v)]
    check("count cells: every count cell names this run's totals (%d checks, %s fixtures)" % (n_checks, n_fixtures),
          not bad,
          "; ".join(["%s reads %s, the run says %s" % b for b in bad]))


def _unit_scaled(published, k):
    """The test's own oracle for a scaled reading, as (value, decimals): the
    leading number of `published` as its own digit string (grouping commas and
    the minus glyph normalised) over ten to the k by decimal arithmetic -- never
    a float scaled -- read back by the plain-number parser."""
    from decimal import Decimal
    m = re.match(r"\s*([-\u2212]?[\d,]*\.?\d+(?:[eE][-+]?\d+)?)", published)
    return gen_database_md.parse_published(format(Decimal(m.group(1).replace("\u2212", "-").replace(",", "")).scaleb(-k)))


def main():
    tmp = tempfile.mkdtemp(prefix="ledger_selftest_")
    try:
        case = os.path.join(tmp, "10.0000_toy.1")
        write_json(os.path.join(case, "work", "ledger_sources", "01_port.json"),
                   FRAG_PORT)
        write_json(os.path.join(case, "work", "ledger_sources", "02_authored.json"),
                   FRAG_AUTHORED)
        os.makedirs(os.path.join(case, "card"))
        with open(os.path.join(case, "card", "database.md"), "w") as f:
            f.write(DATABASE_MD)

        # ---- writer: assemble, then re-load
        ok = ledger_writer.build_case(case, None, dry=False, quiet=True)
        check("writer assembles", ok)
        led_path = os.path.join(case, "ledger", "ledger.json")
        with open(led_path) as f:
            led = json.load(f)
        check("rename applied (no tmp_ ids)",
              all(v["value_id"] != "tmp_t2_theta" for v in led["values"])
              and all(a["value_id"] != "tmp_t2_theta" for a in led["alternatives"]))
        check("upsert dedup (2 values)", len(led["values"]) == 2,
              "got %d" % len(led["values"]))
        check("canonical order (abstract first)",
              led["appearances"][0]["appearance_id"] == "article_abstract_p1_1")
        check("writer: every values row carries the README's fields in its order",
              all(list(v.keys()) == ledger_writer.VALUE_FIELDS for v in led["values"]),
              repr([list(v.keys()) for v in led["values"]][:1]))
        check("writer: an omitted field takes its fill (the yes/no flags the README's `otherwise`, strings empty, numbers null)",
              led["values"][1]["declares_runnable"] == "yes" and led["values"][1]["log_checkable"] == "no"
              and led["values"][1]["logged"] == "" and led["values"][1]["engine_value"] is None
              and led["values"][1]["comparison_leg"] == "" and led["values"][1]["printed_decimals"] is None,
              repr(led["values"][1]))
        check("writer: `printed` is filled from the first appearance's published string",
              led["values"][0]["printed"] == "2.31" and led["values"][1]["printed"] == "0.61",
              repr([v["printed"] for v in led["values"]]))

        # ---- validator: positive
        rep = validate(case)
        check("validator VALID", not rep.errors, "; ".join(rep.errors[:3]))

        # ---- S1 / S26: the optional top-level `enumeration` array -- the frozen enumeration of
        # the article's printed values folded into ledger.json (the README's layout). S1
        # admits that one key beside the three tables and still refuses any other; S26 checks every
        # enumeration row is an object with exactly the string fields {location, printed, value_id,
        # kind}. Each control validates a copy of the assembled toy case whose ledger top level is
        # changed in one way, and must add exactly the named line to the toy's (empty) error list.
        def with_top_level(tag, mutate):
            alt = case + "_" + tag
            shutil.copytree(case, alt)
            with open(os.path.join(alt, "ledger", "ledger.json")) as f:
                obj = json.load(f)
            mutate(obj)
            write_json(os.path.join(alt, "ledger", "ledger.json"), obj)
            return validate(alt).errors
        errs = with_top_level("enum_ok", lambda o: o.__setitem__("enumeration", [
            {"location": "results display, first entry", "printed": "0.50", "value_id": "t1_beta", "kind": "mapped"},
            {"location": "p. 7", "printed": "12", "value_id": "", "kind": "gap"}]))
        check("S1/S26: a ledger carrying a well-formed enumeration array (two rows, one unmapped) is VALID",
              not errs, "; ".join(errs[:2]))
        errs = with_top_level("enum_extra_key", lambda o: o.__setitem__("provenance", []))
        check("S1: a top-level key other than enumeration / notice is still refused (one S1 error)",
              errs == ["S1 top level must be exactly {values, appearances, alternatives} "
                       "(plus the notice string every ledger carries and the optional enumeration array)"], "; ".join(errs[:2]))
        errs = with_top_level("notice_key", lambda o: o.__setitem__("notice", "This record is licensed under the MIT License."))
        check("S1/S2: a `notice` string worded by the ledger's publisher is admitted", not errs, "; ".join(errs[:2]))
        check("writer: the assembled ledger carries the notice first, the empty default when no text is given, and "
              "validates with no warning on it",
              list(led.keys())[0] == "notice" and led["notice"] == ledger_writer.DEFAULT_NOTICE == ""
              and not any("notice" in w for w in rep.warnings), repr(list(led.keys())))
        errs = with_top_level("notice_missing", lambda o: o.pop("notice"))
        check("S2: a ledger without the top-level `notice` is refused (one S2 error; the README writes it on every ledger)",
              errs == ["S2 top-level `notice` missing: the README's Ledger layout writes the fixed licence text on every "
                       "ledger (one top-level key before the three tables)"], "; ".join(errs[:2]))
        errs = with_top_level("notice_not_string", lambda o: o.__setitem__("notice", 7))
        check("S2: a `notice` that is not a string is refused (one S2 error)",
              errs == ["S2 top-level `notice` is not a string: the fixed licence text the README's Ledger layout writes on "
                       "every ledger"], "; ".join(errs[:2]))
        alt_w = case + "_notice_other"
        shutil.copytree(case, alt_w)
        with open(os.path.join(alt_w, "ledger", "ledger.json")) as f:
            obj_w = json.load(f)
        obj_w["notice"] = "some other text"
        write_json(os.path.join(alt_w, "ledger", "ledger.json"), obj_w)
        rep_w = validate(alt_w)
        check("S1/S2: any `notice` text is admitted, with no error and no warning on it (the validator holds no text of record)",
              not rep_w.errors and not any("notice" in w for w in rep_w.warnings),
              "; ".join(rep_w.errors[:2] + rep_w.warnings[:2]))
        errs = with_top_level("enum_not_array", lambda o: o.__setitem__("enumeration", {"rows": []}))
        check("S1: an enumeration key that is not an array is refused (one S1 error)",
              errs == ["S1 enumeration is not an array"], "; ".join(errs[:2]))
        errs = with_top_level("enum_nonstring", lambda o: o.__setitem__("enumeration", [
            {"location": "results display, first entry", "printed": 0.5, "value_id": "t1_beta", "kind": "mapped"}]))
        check("S26: an enumeration row with a non-string field is named by index (one S26 error)",
              errs == ["S26 1 enumeration row is not an object with exactly the string fields "
                       "{location, printed, value_id, kind}: row index 0"], "; ".join(errs[:2]))
        errs = with_top_level("enum_keyset", lambda o: o.__setitem__("enumeration", [
            {"location": "results display, first entry", "printed": "0.50", "value_id": "t1_beta"},
            {"location": "p. 7", "printed": "12", "value_id": "", "kind": "gap", "extra": "x"},
            "Table 3"]))
        check("S26: rows missing a field, carrying an extra field, or not an object are named together (one S26 error)",
              errs == ["S26 3 enumeration rows are not an object with exactly the string fields "
                       "{location, printed, value_id, kind}: row index 0, 1, 2"], "; ".join(errs[:2]))
        info = " | ".join(rep.info)
        check("C2 earliest_rundifference CONSISTENT",
              "earliest_rundifference='body' CONSISTENT" in info, info)
        # reproduction_status on the assembled toy (the README's domain): both values are recomputed
        # (t1_beta agrees with its two prints, t2_theta DIFFERS) and no row is a package exclusion, so
        # the cell is complete; the booked toy card leaves the field blank, which the chain reads as
        # under-booked (an S20 note, no error)
        _rs_fields, _rs_rep = gen_database_md.derive(case)
        check("reproduction_status on the toy fixture: both values recomputed -> complete",
              _rs_fields["reproduction_status"] == "complete"
              and _rs_rep["basis"]["reproduction_status"] == "ledger: recomputed 2 (the appearance-named values rows, as booked: "
                                                                "this workflow's reading of the README's scope)",
              "%r %r" % (_rs_fields["reproduction_status"], _rs_rep["basis"]["reproduction_status"]))
        # the appearance-named domain: a values row that no appearance names counts for nothing (an IN-PROGRESS
        # row outside the domain leaves the field complete), while one an appearance names makes it incomplete;
        # an empty domain (no appearance at all) leaves the field incomplete, never complete, with a note
        import json as _json, shutil as _shutil, tempfile as _tempfile
        _rs_tmp = _tempfile.mkdtemp(prefix="ledger_domain_")
        try:
            _rs_dir = os.path.join(_rs_tmp, os.path.basename(os.path.normpath(case)))
            _shutil.copytree(case, _rs_dir)
            _rs_lp = os.path.join(_rs_dir, "ledger", "ledger.json")
            with open(_rs_lp, encoding="utf-8") as fh:
                _rs_led = _json.load(fh)
            _rs_row = dict(_rs_led["values"][0]); _rs_row.update(value_id="v_unanchored", status="IN-PROGRESS", reproduced=None)
            _rs_led["values"].append(_rs_row)
            with open(_rs_lp, "w", encoding="utf-8") as fh:
                _json.dump(_rs_led, fh, indent=1)
            _rs_f2, _rs_r2 = gen_database_md.derive(_rs_dir)
            check("reproduction_status domain: an IN-PROGRESS values row no appearance names counts for nothing -> complete",
                  _rs_f2["reproduction_status"] == "complete", "%r" % _rs_f2["reproduction_status"])
            _rs_app = dict(_rs_led["appearances"][0]); _rs_app.update(value_id="v_unanchored", appearance_id="app_unanchored")
            _rs_led["appearances"].append(_rs_app)
            with open(_rs_lp, "w", encoding="utf-8") as fh:
                _json.dump(_rs_led, fh, indent=1)
            _rs_f3, _rs_r3 = gen_database_md.derive(_rs_dir)
            check("reproduction_status domain: the same row once an appearance names it -> incomplete",
                  _rs_f3["reproduction_status"] == "incomplete", "%r" % _rs_f3["reproduction_status"])
            _rs_led["appearances"] = []
            with open(_rs_lp, "w", encoding="utf-8") as fh:
                _json.dump(_rs_led, fh, indent=1)
            _rs_f4, _rs_r4 = gen_database_md.derive(_rs_dir)
            check("reproduction_status domain: no appearance names any value -> incomplete, never complete, "
                  "the basis and a note naming the empty domain",
                  _rs_f4["reproduction_status"] == "incomplete"
                  and _rs_r4["basis"]["reproduction_status"].startswith("ledger: no value named by an appearance")
                  and any(x.startswith("reproduction_status: no appearance in abstract, introduction, body or appendix "
                                       "names a value") for x in _rs_r4["notes"]),
                  "%r %r %r" % (_rs_f4["reproduction_status"], _rs_r4["basis"]["reproduction_status"],
                                [x for x in _rs_r4["notes"] if x.startswith("reproduction_status")]))
        finally:
            _shutil.rmtree(_rs_tmp, ignore_errors=True)
        check("reproduction_status blank in the toy card is under-booked, not an error (S20 note)",
              any("reproduction_status blank in database.md while the ledger derives 'complete'" in x for x in rep.info + rep.warnings),
              " | ".join(x for x in rep.info + rep.warnings if "reproduction_status" in x)[:200])
        # C6 earliest_logdifference (WORKFLOW.md 7.2 row `earliest_logdifference`): t1_beta's log string
        # 2.3100 renders the print 2.31 at printed precision (and equals the
        # row's own reproduced value with no artefact named: a suspect either
        # way) and t2_theta is not log-checkable, so the ledger derives none and
        # the booked none is consistent
        check("C6 earliest_logdifference=none consistent",
              "earliest_logdifference=none consistent" in info, info)
        check("C3 largest_dropobs_change CONSISTENT",
              "largest_dropobs_change CONSISTENT" in info, info)
        check("C4 reimplementation gain CONSISTENT",
              "largest_reimplementation_gain CONSISTENT" in info, info)

        # ---- the chain function's log-string reader: one
        # number in the engine's own float format parses; a parenthesised or
        # bracketed number, prose, True, NaN decide nothing (None)
        forms = [(".235", 0.235), ("-.235", -0.235), ("+2.35", 2.35), ("2.35e+00", 2.35),
                 ("2.3500e-01", 0.235), ("1e5", 100000.0), ("−8.77", -8.77),
                 ("2,350.5", 2350.5), ("12.5%", 12.5)]
        for raw, want in forms:
            got = gen_database_md.parse_logged(raw)
            check("parse_logged %r -> %r" % (raw, want), got == want, repr(got))
        for raw in ["(2.35)", "[2.35]", "{2.35}", "True", "NaN", "see log", "2.35 (0.14)",
                    "1/3", "", "-", "inf"]:
            got = gen_database_md.parse_logged(raw)
            check("control parse_logged %r decides nothing" % raw, got is None, repr(got))

        # ---- the print reader (the README's `published` row: "the value exactly as
        # printed"; WORKFLOW.md 4.3: digit-for-digit at print precision): a
        # leading-dot print is the plain printed number at its printed decimals,
        # and rounds_to judges it there; the digit-led forms are read as well
        pp = gen_database_md.parse_published
        for raw, want in [(".228", (0.228, 3)), ("-.030", (-0.03, 3)), ("(.17)", (0.17, 2)),
                          ("\u2212.5", (-0.5, 1)), ("[.17]", (0.17, 2)), ("{.17}", (0.17, 2)),
                          (".5%", (0.5, 1)), ("$.50", (0.5, 2)), ("( .228 )", (0.228, 3)),
                          ("-.000", (-0.0, 3))]:
            check("parse_published %r -> %r" % (raw, want), pp(raw) == want, repr(pp(raw)))
        for raw, want in [("0.228", (0.228, 3)), ("(0.17)", (0.17, 2)), ("-8.77", (-8.77, 2)),
                          ("1,954", (1954.0, 0)), ("12.5%", (12.5, 1)), ("$1,000", (1000.0, 0))]:
            check("parse_published %r -> %r (a digit-led print)" % (raw, want), pp(raw) == want,
                  repr(pp(raw)))
        # a significance mark after the number -- stars (ASCII and U+2217), the dagger,
        # the double dagger, the section mark, inside or outside the closing wrapper -- is
        # part of the printed string, never of the number (WORKFLOW.md 7.2, the
        # `_published_rounded` row: "transcribe verbatim, significance stars included"):
        # the cell is the plain number at its printed decimals and compares
        for raw, want in [("0.123***", (0.123, 3)), (".0010*", (0.001, 4)), ("\u22120.030\u2020", (-0.03, 3)),
                          ("(0.0041)**", (0.0041, 4)), ("(0.0041**)", (0.0041, 4)), ("1.96\u2021", (1.96, 2)),
                          ("0.24\u2217\u2217", (0.24, 2)), (".24***", (0.24, 2)), ("0.24***", (0.24, 2)),
                          (".228*", (0.228, 3)), (".17\u2020", (0.17, 2)), ("12.5%*", (12.5, 1)),
                          ("0.31\u00a7", (0.31, 2)), ("-1.96 **", (-1.96, 2)),
                          ("0.12\u204e\u204e", (0.12, 2)), ("0.12\u066d", (0.12, 2)), ("(0.12\u204e)", (0.12, 2))]:
            check("parse_published %r -> %r (a significance mark)" % (raw, want), pp(raw) == want,
                  repr(pp(raw)))
        # plain scientific notation is a number: the value is the
        # float, the printed precision the place of the last mantissa digit -- the mantissa's
        # decimals minus the exponent -- and a negative precision rounds to that power of ten
        for raw, want in [("-2.26E-05", (-2.26e-05, 7)), ("6.0E-16", (6e-16, 17)), ("7.56e-04", (0.000756, 6)),
                          ("2.35e+00", (2.35, 2)), ("1e5", (100000.0, -5)), ("(1.5e-3)", (0.0015, 4)),
                          ("\u22121.2E-3***", (-0.0012, 4)), ("3E2", (300.0, -2)), ("1.25e2", (125.0, 0)),
                          (".5e-3", (0.0005, 4)),      # a leading-dot mantissa with an exponent reads the same way
                          ("1.45e\u221204", (0.000145, 6)), ("\u22125.72e\u221205", (-5.72e-05, 7)), ("1e\u22125", (1e-05, 5)),
                          ("1.8E\u221210", (1.8e-10, 11)), ("1e99", (1e99, -99)), ("2.5E+12", (2.5e12, -11))]:
            check("parse_published %r -> %r (an exponent)" % (raw, want), pp(raw) == want, repr(pp(raw)))
        # ONE unit word of the print-anchor vocabulary after a plain number (UNIT_WORD_RE: percent, per
        # cent, pct, percentage point(s), pp, p.p., basis point(s), bp(s), log point(s), standard
        # deviation(s); exactly one space or one hyphen before it, one final period, nothing after it;
        # no percent sign in the word slot, no doubled or missing
        # separator, no comma but the thousands grouping):
        # parse_published refuses it for every caller; parse_published_unit_tail returns its
        # admitted readings -- the number before the unit word, then the number under the word's scale at
        # the printed decimals plus the digits of the scale (percent / per cent / pct / percentage
        # point(s) / pp / p.p. two, basis point(s) / bp(s) four, log point(s) / standard deviation(s)
        # none: UNIT_WORD_SCALE_DIGITS), each reading with the digit string it states
        ut_ = getattr(gen_database_md, "parse_published_unit_tail", None)
        for raw, want, k in [("7346.27 percent", (7346.27, 2), 2), ("7347.81 per cent", (7347.81, 2), 2), ("7348.06 pct", (7348.06, 2), 2),
                             ("7348.06 pct.", (7348.06, 2), 2), ("7349.52 percentage points", (7349.52, 2), 2),
                             ("7349.52 percentage point", (7349.52, 2), 2), ("7350.14-percentage-point", (7350.14, 2), 2),
                             ("7350.73 pp", (7350.73, 2), 2), ("7351.39 p.p.", (7351.39, 2), 2),
                             ("7352.48 basis points", (7352.48, 2), 4), ("7352.48 bp", (7352.48, 2), 4), ("7352.48 bps", (7352.48, 2), 4),
                             ("7353.62 log points", (7353.62, 2), 0), ("7354.05 standard deviations", (7354.05, 2), 0),
                             ("7354.05 standard deviation.", (7354.05, 2), 0), ("−7355.91 percent", (-7355.91, 2), 2),
                             ("7356.33*** percent", (7356.33, 2), 2), ("7,357.642 Percent", (7357.642, 3), 2),
                             (".5 percent", (0.5, 1), 2), ("7 percent", (7.0, 0), 2),
                             ("0.12345678901234567 percent", (0.12345678901234567, 17), 2), ("1e4 percent", (1e4, -4), 2),
                             ("1e2 pp", (1e2, -2), 2), ("1e6 bp", (1e6, -6), 4)]:
            want_rd = [want] + ([_unit_scaled(raw, k)] if k else [])
            got_rd = ut_(raw) if ut_ is not None else None
            check("parse_published %r stays None; the admitted readings are %r (a unit word), each with its digit string" % (raw, want_rd),
                  pp(raw) is None and isinstance(got_rd, list) and [tuple(x[:2]) for x in got_rd] == want_rd
                  and all(len(x) == 3 and pp(x[2]) == (x[0], x[1]) for x in got_rd),
                  "%r / %s" % (pp(raw), "absent" if ut_ is None else repr(got_rd)))
        sd_ = getattr(gen_database_md, "UNIT_WORD_SCALE_DIGITS", None)
        check("UNIT_WORD_SCALE_DIGITS states the two scales and nothing else (percent-class and percentage-point words 2, basis-point words 4; "
              "the unscaled words absent)",
              isinstance(sd_, dict) and sorted(set(sd_.values())) == [2, 4]
              and all(sd_.get(w) == 2 for w in ("percent", "pct", "pp", "percentagepoint", "percentagepoints"))
              and all(sd_.get(w) == 4 for w in ("basispoint", "basispoints", "bp", "bps"))
              and not any(w in sd_ for w in ("logpoint", "logpoints", "standarddeviation", "standarddeviations")),
              "absent" if sd_ is None else repr(sd_))
        for raw in ["7358.26 %", "7358.26%", "3 years", "7361.72 dollars", "7361.72 points", "about 7362.09 percent",
                    "7362.09 to 7363.55 percent", "7362.09 percent of the total", "(7362.09 percent)", "7362.09 percent,",
                    "7362.09 percent (7363.55)", "+7362.09 percent", "t = 7365.93", "7364.86 m", "percent",
                    "1\u00b7234 percent", "12 million", None, 45,
                    "45 %pp", "45 %.", "45--percent", "45,0 percent", "7350.73pp", "45  percent",
                    "45\tpercent", "45\u00a0percent", "45 -percent", "45 % pp", "12,34,567 percent"]:
            check("control parse_published_unit_tail %r -> None (read whole by parse_published, or refused)" % (raw,),
                  ut_ is not None and ut_(raw) is None, "absent" if ut_ is None else repr(ut_(raw)))
        fx_ = gen_database_md.fixed
        for dec, x, want in [(-5, 103000, "100000"), (-5, 160000, "200000"), (-2, 349, "300"), (0, 2.5, "2"),
                             (7, -2.2612e-05, "-0.0000226"), (-5, -20000, "0"), (2, -0.001, "0.00")]:
            check("fixed(%d, %r) -> %r" % (dec, x, want), fx_(dec, x) == want, repr(fx_(dec, x)))
        # the middle dot (U+00B7, U+22C5) is read by the printed shape alone: two or more in
        # one number are thousands separators; one is the decimal point unless a non-zero
        # integer part is followed by exactly three digits, which is ambiguous and refused (a
        # sign does not decide it: -2 middle-dot 448 is refused like 1 middle-dot 234)
        for raw, want in [("3\u00b700", (3.0, 2)), ("0\u00b70065", (0.0065, 4)), ("\u22122\u00b745", (-2.45, 2)),
                          ("12\u00b75", (12.5, 1)), ("0\u00b7123", (0.123, 3)), ("1\u00b7234\u00b7567", (1234567.0, 0)),
                          ("(0\u00b7034)", (0.034, 3)), ("3\u22c500", (3.0, 2)), ("\u22122\u00b745*", (-2.45, 2)),
                          ("2\u00b71024", (2.1024, 4)),      # a decimal whose fraction begins with 10: never the multiplication-dot class
                          ("12\u00b7345\u00b7678", (12345678.0, 0)), ("\u22121\u00b7234\u00b7567", (-1234567.0, 0))]:
            check("parse_published %r -> %r (a middle dot)" % (raw, want), pp(raw) == want, repr(pp(raw)))
        # the bullet operator glyph is the same printed dot as the middle dot and the dot
        # operator (a third encoding of one typeset decimal point): every middle-dot print
        # reads identically with the glyph swapped -- decimal, thousands, the signed and the
        # wrapped forms -- and the ambiguous and malformed shapes are refused the same
        for raw in ["3\u00b700", "0\u00b70065", "\u22122\u00b745", "12\u00b75", "0\u00b7123", "1\u00b7234\u00b7567",
                    "(0\u00b7034)", "\u22122\u00b745*", "2\u00b71024", "12\u00b7345\u00b7678", "\u22121\u00b7234\u00b7567"]:
            swapped = raw.replace("\u00b7", "\u2219")
            check("parse_published %r reads as %r (the bullet operator glyph)" % (swapped, raw),
                  pp(swapped) is not None and pp(swapped) == pp(raw), repr(pp(swapped)))
        for raw in ["1\u00b7234", "12\u00b7345", "\u22122\u00b7448", "0\u00b75\u00b75", "12\u00b734\u00b756", "1\u00b7234\u00b7",
                    "1\u00b7234\u00b7567\u00b75", "1 \u00b7 234 \u00b7 567", "1\u00b7 234"]:
            swapped = raw.replace("\u00b7", "\u2219")
            check("control parse_published %r stays unparsed (the bullet operator glyph, refused as %r is)" % (swapped, raw),
                  pp(swapped) is None and pp(raw) is None, repr(pp(swapped)))
        rt = gen_database_md.rounds_to
        for rep_, raw, want in [(0.2281, ".228", True), (0.276, ".228", False),
                                (-0.0304, "-.030", True), (-0.0306, "-.030", False),
                                (0.1749, "(.17)", True), (0.176, "(.17)", False),
                                ({"min": 0.2276, "max": 0.2284}, ".228", True),
                                ({"min": 0.226, "max": 0.229}, ".228", None),
                                (0.1234, "0.123***", True), (0.1236, "0.123***", False),
                                (0.000306, ".031***", False), (0.0312, ".031***", True),
                                (-2.4481, "\u22122\u00b745", True), (-2.5, "\u22122\u00b745", False),
                                (103000, "1e5", True), (160000, "1e5", False),
                                (-2.2612e-05, "-2.26E-05", True), (-2.27e-05, "-2.26E-05", False),
                                (6.04e-16, "6.0E-16", True), (5.9e-16, "6.0E-16", False)]:
            got = pp(raw)
            if got is None:      # a parser refusing the print judges nothing: red, not a crash
                check("rounds_to %r vs %r -> %r" % (rep_, raw, want), False, "print unparsed")
                continue
            check("rounds_to %r vs %r -> %r" % (rep_, raw, want), rt(rep_, *got) is want,
                  repr(rt(rep_, *got)))
            if "\u00b7" in raw:      # the same print under the bullet operator glyph: the same judgement
                swapped = raw.replace("\u00b7", "\u2219")
                got2 = pp(swapped)
                check("rounds_to %r vs %r (the bullet operator glyph) -> %r" % (rep_, swapped, want),
                      got2 is not None and rt(rep_, *got2) is want, "print unparsed" if got2 is None else repr(rt(rep_, *got2)))
        # controls: a claim in words stays unparsed (compares nothing; a member only
        # under a DIFFERS status), and so do the malformed dot forms, a footnote letter
        # glued to the number and an ambiguous middle dot
        for raw in ["one third", "n.s.", "positive and significant", ".", "-.", "..5", ".5.", "1.",
                    ". 5", "-", "", "0.123a", "12.5b", "1\u00b7234", "12\u00b7345", "\u22122\u00b7448", "***",
                    "\u2020", "0.12*3", "*0.12", "0.12***a", "0\u00b75\u00b75", "12\u00b734\u00b756",
                    "0\u00b7123\u00b7456", "1\u00b7234\u00b7", "1\u00b7234\u00b7567\u00b75",
                    "1e", "e5", "1.5e", "1e5.5", "1e+", "E-05", "3E1234", "1e400", "1e-400", "-2e999",
                    "1 \u00b7 234 \u00b7 567", "1\u00b7 234", "0.01N", "12 m", "5km", "12 mm", "3 a", "0.5 N",
                    "1.2 \u00b7 10^\u22124", "1.2 \u00d7 10^-4", "50 percent", "3 years", "7361.72 dollars", "7361.72 points",
                    "about 7362.09 percent", "7362.09 to 7363.55 percent", "7362.09 percent of the total",
                    "(7362.09 percent)", "7362.09 percent,", "7362.09 percent (7363.55)", "t = 7365.93", "7350.73pp",
                    "[4.44 \u00b7 10^\u22125,8.43 \u00b7 10^\u22125]", "\u2208 [5 \u00b7 10\u2075 , 10\u2076 ]", "10\u2076"]:
            check("control parse_published %r stays unparsed" % raw, pp(raw) is None,
                  repr(pp(raw)))
        # a three-digit exponent is read as any exponent (NUM_RE admits up to three digits); an exponent
        # beyond the double's range is refused
        for raw, want in (("26E205", (2.6e206, -205)), ("1e100", (1e100, -100)), ("1e-100", (1e-100, 100)),
                          ("1.5e-300", (1.5e-300, 301)), ("-2.26E-105", (-2.26e-105, 107)), ("1.45e\u2212104", (1.45e-104, 106)),
                          ("(3.1E+120)***", (3.1e120, -119))):
            check("parse_published %r reads a three-digit exponent -> %r" % (raw, want), pp(raw) == want, repr(pp(raw)))
        # the class of a printed string (published_class): the parsing classes, and the
        # refusals with their class stated -- so a card's reader sees why nothing compared
        pc = getattr(gen_database_md, "published_class", None)
        for raw, want in [("0.228", "number"), ("(.17)", "number"), ("0.123***", "starred number"),
                          ("(0.0041)**", "starred number"), ("\u22120.030\u2020", "starred number"),
                          ("3\u00b700", "middle-dot decimal"), ("0\u00b7123", "middle-dot decimal"),
                          ("1\u00b7234\u00b7567", "middle-dot thousands"), ("1\u00b7234", "middle-dot ambiguous"),
                          ("12\u00b7345", "middle-dot ambiguous"), ("\u22122\u00b7448", "middle-dot ambiguous"), ("0.123a", "footnote letter"),
                          ("(12.5b)", "footnote letter"), ("0.12***a", "footnote letter"), ("0.12\u2217a", "footnote letter"),
                          ("0\u00b75\u00b75", "middle-dot malformed"), ("12\u00b734\u00b756", "middle-dot malformed"),
                          ("0\u00b7123\u00b7456", "middle-dot malformed"), ("1\u00b7234\u00b7", "middle-dot malformed"),
                          ("12\u00b7345\u00b7678", "middle-dot thousands"), ("0.12\u204e\u204e", "starred number"),
                          ("-2.26E-05", "number"), ("1e5", "number"), ("6.0E-16*", "starred number"), ("1e", "footnote letter"),
                          ("1.5e", "footnote letter"), ("e5", "words"), ("1e5.5", "words"), ("26E205", "number"), ("1e100", "number"),
                          ("1e-100", "number"), ("1e400", "words"), ("1e-400", "words"), ("3E1234", "words"),
                          ("1.45e\u221204", "number"), ("\u22125.72e\u221205", "number"),
                          ("0.01N", "unit"), ("12 m", "unit"), ("5km", "unit"), ("12 mm", "unit"), ("3 a", "unit"), ("0.5 N", "unit"),
                          ("(12 m)", "unit"), ("10 Hz", "unit"), ("50 bp", "unit"), ("2 pp", "unit"), ("3 kg", "unit"), ("12 USD", "unit"),
                          ("50 percent", "words"), ("14 percentage points", "words"), ("3 years", "words"), ("12 days", "words"),
                          ("roughly 65 percent", "words"), ("0.123a", "footnote letter"), ("1 \u00b7 234 \u00b7 567", "middle-dot malformed"),
                          ("1\u00b7 234", "middle-dot malformed"),
                          ("1.2 \u00b7 10^\u22124", "multiplication-dot notation"), ("1.2 \u00b7 10^-4", "multiplication-dot notation"),
                          ("1.2 \u00d7 10^-4", "multiplication-dot notation"), ("2.5\u00b710^{\u22124}", "multiplication-dot notation"),
                          ("1.2 \u00b7 10\u22124", "multiplication-dot notation"), ("\u22123.1 \u00b7 10^6", "multiplication-dot notation"),
                          ("(1.2 \u00b7 10^-4)", "multiplication-dot notation"),
                          ("[4.44 \u00b7 10^\u22125,8.43 \u00b7 10^\u22125]", "multiplication-dot notation"),
                          ("[\u22121.38 \u00b7 10^\u22124, \u22122.57 \u00b7 10^\u22126]", "multiplication-dot notation"),
                          ("\u2208 [5 \u00b7 10\u2075 , 10\u2076 ]", "multiplication-dot notation"),
                          ("1.2 \u00b7 10\u207b\u2074", "multiplication-dot notation"), ("10^-4", "multiplication-dot notation"),
                          ("10\u2076", "multiplication-dot notation"), ("$1.2 \u00b7 10^-4", "multiplication-dot notation"),
                          ("1.2 \u00b7 10^-4***", "multiplication-dot notation"), ("1.2 \u00b7 10^-4a", "multiplication-dot notation"),
                          ("[1.2, 3.4]", "words"), ("10-4", "words"), ("[4.44 \u00b7 10^\u22125,]", "middle-dot malformed"),
                          ("2\u00b71024", "middle-dot decimal"), ("3\u00b7105", "middle-dot ambiguous"),
                          ("one third", "words"), ("n.s.", "words"),
                          ("", "words"), (None, "")]:
            got = pc(raw) if pc is not None else None
            check("published_class %r -> %r" % (raw, want), got == want,
                  "absent" if pc is None else repr(got))
        for raw, want in [("3\u00b700", "middle-dot decimal"), ("0\u00b7123", "middle-dot decimal"),
                          ("1\u00b7234\u00b7567", "middle-dot thousands"), ("12\u00b7345\u00b7678", "middle-dot thousands"),
                          ("1\u00b7234", "middle-dot ambiguous"), ("\u22122\u00b7448", "middle-dot ambiguous"),
                          ("0\u00b75\u00b75", "middle-dot malformed"), ("1\u00b7234\u00b7", "middle-dot malformed"),
                          ("1\u00b7 234", "middle-dot malformed"), ("2\u00b71024", "middle-dot decimal")]:
            swapped = raw.replace("\u00b7", "\u2219")
            got = pc(swapped) if pc is not None else None
            check("published_class %r -> %r (the bullet operator glyph, the class of %r)" % (swapped, want, raw),
                  got == want and pc(raw) == want, "absent" if pc is None else repr(got))
        # the wrapper marks are read independently on either side (`(0.5`
        # parses), and a leading-dot print reads exactly so,
        # nothing looser
        check("parse_published: an unbalanced wrapper reads on .5 as it does on 0.5",
              pp("(.5") == pp("(0.5") == (0.5, 1) and pp(".5)") == pp("0.5)") == (0.5, 1),
              repr([pp("(.5"), pp("(0.5"), pp(".5)"), pp("0.5)")]))
        # the validator carries the same grammar, so S12 and C2 read one print: the
        # pattern, the marks, the dots and the reader are one text in both files
        check("NUM_RE: the validator's pattern and flags are the chain function's, byte for byte",
              ledger_validate.NUM_RE.pattern == gen_database_md.NUM_RE.pattern
              and ledger_validate.NUM_RE.flags == gen_database_md.NUM_RE.flags,
              ledger_validate.NUM_RE.pattern)
        check("validator parse_published reads .228 / -.030 / (.17) as the chain function",
              all(ledger_validate.parse_published(r) == pp(r) for r in (".228", "-.030", "(.17)")),
              repr([ledger_validate.parse_published(r) for r in (".228", "-.030", "(.17)")]))
        import inspect as _inspect
        for fn in ("parse_published", "published_class", "_middle_dot_form", "parse_published_unit_tail", "_point_shifted", "fixed", "rounds_to"):
            g, w = getattr(gen_database_md, fn, None), getattr(ledger_validate, fn, None)
            check("print reader twin: %s is one function in both files (inspect.getsource)" % fn,
                  g is not None and w is not None and _inspect.getsource(g) == _inspect.getsource(w),
                  "absent in %s" % ("both" if g is None and w is None else "the chain function"
                                    if g is None else "the validator") if g is None or w is None
                  else "sources differ")
        for rx in ("FOOTNOTE_LETTER_RE", "UNIT_RE", "UNIT_WORD_RE", "MULT_DOT_RE"):
            g, w = getattr(gen_database_md, rx, None), getattr(ledger_validate, rx, None)
            check("print reader twin: %s pattern and flags equal" % rx,
                  g is not None and w is not None and g.pattern == w.pattern and g.flags == w.flags,
                  "absent" if g is None or w is None else "patterns differ")
        for const in ("PRINT_MARKS", "MIDDLE_DOTS", "UNIT_WORD_SCALE_DIGITS"):
            g, w = getattr(gen_database_md, const, None), getattr(ledger_validate, const, None)
            check("print reader twin: %s equal" % const, g is not None and g == w, "%r vs %r" % (g, w))
        # printed_digits reads the printed string as parse_published
        # does -- the significance marks dropped, the middle dot mapped -- so the PRINTCONV
        # exemption reaches a starred or middle-dot print (the exact test compares digits)
        pd = gen_database_md.printed_digits
        for raw, want in [("0.301***", "0.301"), ("$44\u00b757", "44.57"), ("0.0543\u2217\u2217\u2217", "0.0543"),
                          ("1\u00b7234\u00b7567", "1234567"), ("(0.0041)**", "0.0041"), ("[0.832]***", "0.832"),
                          ("\u22120.030\u2020", "-0.030"), (".24\u204e", "0.24"), ("12.5%*", "12.5"), ("1.24", "1.24"),
                          ("1.2e-3", "0.0012"), ("-2.26E-05", "-0.0000226"), ("1e5", "100000"), ("6.0E-16", "0.00000000000000060"),
                          ("1.45e\u221204", "0.000145"), ("2.35e+00", "2.35"), ("(1.2e-3)***", "0.0012"),
                          ("1 \u00b7 234 \u00b7 567", "1\u00b7234\u00b7567"),
                          ("1e99", "1" + "0" * 99), ("2.5E+12", "2500000000000"), ("-3e2", "-300"), ("1.50e2", "150")]:
            check("printed_digits %r -> %r" % (raw, want), pd(raw) == want, repr(pd(raw)))
        for raw in ("$44\u00b757", "1\u00b7234\u00b7567"):      # the bullet operator glyph mapped as the middle dot is
            swapped = raw.replace("\u00b7", "\u2219")
            check("printed_digits %r -> the digits of %r (the bullet operator glyph)" % (swapped, raw),
                  pd(swapped) == pd(raw) and "\u2219" not in pd(swapped), repr(pd(swapped)))
        # the asterisk glyphs U+204E and U+066D are marks, and the
        # validator's string normaliser folds every asterisk glyph to `*` for the card's string cells
        ns = getattr(ledger_validate, "_chain_norm_string", None)
        check("_chain_norm_string folds every asterisk glyph to *",
              ns is not None and ns("0.12\u2217\u2217") == ns("0.12\u204e\u204e") == ns("0.12\u066d\u066d") == "0.12**",
              "absent" if ns is None else repr([ns("0.12\u2217\u2217"), ns("0.12\u204e\u204e"), ns("0.12\u066d\u066d")]))
        check("PRINT_MARKS carries the asterisk glyphs U+2217, U+204E and U+066D",
              all(c in getattr(gen_database_md, "PRINT_MARKS", "") for c in "\u2217\u204e\u066d"),
              repr(getattr(gen_database_md, "PRINT_MARKS", None)))
        check("validator parse_published reads a starred print and a middle dot as the chain function",
              all(ledger_validate.parse_published(r) == pp(r) for r in
                  ("0.123***", "(0.0041**)", "\u22120.030\u2020", "3\u00b700", "1\u00b7234", "0.123a")),
              repr([ledger_validate.parse_published(r) for r in ("0.123***", "(0.0041**)", "3\u00b700", "1\u00b7234")]))
        check("MIDDLE_DOTS carries the middle dot, the dot operator and the bullet operator glyphs, the validator's the same",
              all(c in getattr(gen_database_md, "MIDDLE_DOTS", "") for c in "\u00b7\u22c5\u2219")
              and getattr(ledger_validate, "MIDDLE_DOTS", None) == getattr(gen_database_md, "MIDDLE_DOTS", ""),
              "%r / %r" % (getattr(gen_database_md, "MIDDLE_DOTS", None), getattr(ledger_validate, "MIDDLE_DOTS", None)))
        check("validator parse_published reads the bullet operator glyph as the chain function and as the middle dot",
              all(ledger_validate.parse_published(r.replace("\u00b7", "\u2219")) == pp(r.replace("\u00b7", "\u2219")) == pp(r)
                  for r in ("3\u00b700", "\u22122\u00b745", "1\u00b7234\u00b7567", "1\u00b7234", "0\u00b75\u00b75")),
              repr([ledger_validate.parse_published(r.replace("\u00b7", "\u2219")) for r in ("3\u00b700", "1\u00b7234\u00b7567", "1\u00b7234")]))

        # ---- shipped-artefact evidence for a suspect row:
        # a file-like token names an artefact; initials and bare abbreviations do not
        ev = gen_database_md.LOG_EVIDENCE_RE
        for text in ["from main.log", "the deposit's estimates.m prints it", "see archive/code/run.do",
                     "table2.csv row 3", "README.md says so", "results_v2.1.mat"]:
            check("evidence token %r names an artefact" % text, bool(ev.search(text)),
                  repr(ev.search(text)))
        for text in ["per J.M. the convention holds", "e.g. the table", "i.e. a share",
                     "A.M. Smith and R. Jones", "the deposit", "x.m"]:
            check("control evidence %r names none" % text, not ev.search(text),
                  repr(ev.search(text) and ev.search(text).group(0)))

        # ---- the fixed rendering family (WORKFLOW.md 7.2): mechanical, no
        # status read; the sidecar names the matched rendering per exempted row
        lr = gen_database_md.log_renders_print
        check("log_renders_print: the family -- x1 / x100 / /100, either sign, rounding or truncation",
              lr(0.0523, 5.23, 2) == "x100 rounding" and lr(0.052367, 5.23, 2) == "x100 truncation"
              and lr(523.0, 5.23, 2) == "/100 rounding" and lr(8.77, -8.77, 2) == "x1 rounding sign"
              and lr(-0.052367, 5.23, 2) == "x100 truncation sign" and lr(2.3100, 2.31, 2) == "x1 rounding",
              "%r %r %r %r" % (lr(0.0523, 5.23, 2), lr(523.0, 5.23, 2), lr(8.77, -8.77, 2), lr(-0.052367, 5.23, 2)))
        check("control log_renders_print: no family rendering reproduces the print -> None; a scaled "
              "candidate never matches a zero print",
              lr(0.0523, 5.24, 2) is None and lr(0.4, 0.0, 2) is None and lr(1.26, 1.23, 2) is None)
        share = {"values": [R("v1", "share", 5.23, log_checkable="yes", logged="0.0523")],
                 "appearances": [{"appearance_id": "article_body_p3_1", "value_id": "v1",
                                  "doc": "article", "section": "body", "page": "3", "seq": 1,
                                  "element": "Table 1", "location": "t1_r1_c1", "detail": "col 1", "published": "5.23",
                                  "inferential": []}],
                 "alternatives": []}
        sc = os.path.join(tmp, "share_case")
        write_json(os.path.join(sc, "ledger", "ledger.json"), settle(share))
        write_text(os.path.join(sc, "card", "findings.md"), "- **declares_runnable**: yes\n")
        f_sc, r_sc = gen_database_md.derive(sc)
        check("sidecar: the percent-table / share-log row derives none and names its rendering",
              f_sc["earliest_logdifference"] == "none"
              and r_sc.get("log_renderings") == [{"value_id": "v1", "appearance_id": "article_body_p3_1",
                                                  "logged": "0.0523", "published": "5.23",
                                                  "rendering": "x100 rounding"}]
              and any("exempted by a fixed-family rendering (x100 rounding: 1)" in n for n in r_sc["notes"]),
              "%r %r" % (f_sc["earliest_logdifference"], r_sc.get("log_renderings")))

        # ---- S9 is one pass: the section-vs-page scan calls page_key O(n) times,
        # never O(n^2) (a pairwise scan takes minutes on a ledger of thousands of
        # appearances); same first-offender verdict
        secs = ledger_validate.SECTIONS[:4]
        def big_apps(n, disorder):
            out = []
            for i in range(n):
                page = i // 20 + 1
                sec = secs[min(3, page // 30)]
                if disorder and i == n // 2:
                    sec = secs[0]
                out.append({"appearance_id": "article_%s_p%d_%d" % (sec, page, i % 20 + 1), "value_id": "v%d" % i,
                            "doc": "article", "section": sec, "page": str(page), "seq": i % 20 + 1,
                            "element": "Table 1", "location": "t1_r%d_c1" % (i + 1), "detail": "c", "published": "1", "inferential": []})
            return out
        for n_big, disorder in ((2000, False), (2000, True)):
            big = os.path.join(tmp, "s9_%s" % disorder)
            write_json(os.path.join(big, "ledger", "ledger.json"),
                       {"values": [R("v%d" % i, "x", 1, log_checkable="no", logged="", printed="1", printed_parsed="1", printed_decimals=0)
                                   for i in range(n_big)],
                        "appearances": big_apps(n_big, disorder), "alternatives": []})
            write_text(os.path.join(big, "card", "database.md"), "| field | value |\n|---|---|\n")
            calls = [0]
            orig_page_key = ledger_validate.page_key
            def counting_page_key(p, _o=orig_page_key, _c=calls):
                _c[0] += 1
                return _o(p)
            ledger_validate.page_key = counting_page_key
            try:
                rep_big = ledger_validate.Report()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    ledger_validate.validate(big, rep_big)
            finally:
                ledger_validate.page_key = orig_page_key
            s9 = [w for w in rep_big.warnings if w.startswith("S9")]
            check("S9 one pass: %d appearances%s -> page_key called %d times (< 6n, linear), S9 %s" % (
                      n_big, " with one section out of order" if disorder else "", calls[0], "warns once" if disorder else "silent"),
                  calls[0] < 6 * n_big and (len(s9) == 1 if disorder else not s9), "%d calls, %r" % (calls[0], s9[:1]))

        # ---- the chain function's card: the table and nothing else
        # (WORKFLOW 7.2). The findings card carries an identity line (its
        # H1); nothing of it may reach the card.
        findings_path = os.path.join(case, "card", "findings.md")
        with open(findings_path, "w") as f:
            f.write("- **article**: 10.0000/toy.1 (Toy Journal 2026) — Toy Author\n")
        card_fields, card_rep = gen_database_md.derive(case)
        card = gen_database_md.render(card_fields)
        rows = card.split("\n")
        row_re = r"^\| [a-z_]+ \| .+ \|$"
        check("render: first line is `| field | value |`",
              rows[:2] == ["| field | value |", "|---|---|"], repr(rows[:2]))
        check("render: no line outside the table",
              rows[-1] == "" and len(rows) == 3 + len(gen_database_md.DB_COLUMNS)
              and all(re.match(row_re, r) for r in rows[2:-1]),
              repr([r for r in rows[2:-1] if not re.match(row_re, r)][:2]
                   or "%d lines" % len(rows)))
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            gen_database_md.main([case, "--stdout"])
        check("control render: identity stays out of the card; --stdout emits the table",
              "header" not in card_rep and "Toy Author" not in card
              and "Toy Journal" not in card
              and not any(r.startswith(("#", "<!--")) for r in rows)
              and out.getvalue() == card, repr(out.getvalue()[:60]))
        os.remove(findings_path)
        # the booked toy card follows the same rule (the fixture is what the
        # consistency and chain checks read; it must look like a shipped card)
        check("fixture DATABASE_MD is the table and nothing else",
              DATABASE_MD.startswith("| field | value |\n|---|---|\n")
              and all(re.match(row_re, r) for r in DATABASE_MD.rstrip("\n").split("\n")[2:]),
              repr(DATABASE_MD[:40]))

        # ---- negative controls: each corruption MUST be caught
        def corrupted(mutate):
            bad = json.loads(json.dumps(led))
            mutate(bad)
            with open(led_path, "w") as f:
                json.dump(bad, f, indent=1)
            rep = validate(case)
            # restore
            with open(led_path, "w") as f:
                json.dump(led, f, indent=1)
            return rep

        def codes(rep):
            return {e.split()[0] for e in rep.errors}

        def errs(rep, prefix):
            return [e for e in rep.errors if e.startswith(prefix)]

        def reorder(bad):
            v = bad["values"][0]
            bad["values"][0] = dict(reversed(list(v.items())))
        rep = corrupted(reorder)
        check("S2: key order is free (the released form) -- a reversed row passes", not errs(rep, "S2"), "; ".join(rep.errors[:2]))

        def released_form(bad):
            v = bad["values"][0]
            for k in ("engine_value_source", "engine", "original_runnability", "original_script"):
                v.pop(k, None)
            v["status_reason"] = None
            for al in bad["alternatives"]:
                al.pop("machine", None)
        rep = corrupted(released_form)
        check("S2: the released form passes -- omitted fields read as empty, a null string cell is empty, `machine` absent",
              not rep.errors, "; ".join(rep.errors[:3]))
        rep = corrupted(lambda bad: bad["values"][0].pop("status"))
        check("control S2 a row without `status` trips, the field named",
              any(e.startswith("S2 values[0] (t1_beta) lacks status") for e in rep.errors), "; ".join(rep.errors[:2]))
        rep = corrupted(lambda bad: bad["values"][0].__setitem__("seed", 7))
        check("control S2 an unknown field trips, the field named",
              any("carries the unknown field seed" in e for e in errs(rep, "S2")), "; ".join(rep.errors[:2]))
        rep = corrupted(lambda bad: [v.__setitem__("engine_run_id", "run_1") for v in bad["values"]])
        check("control S2 engine_run_id (outside the README's table) is refused by name, one line per ledger",
              sum(1 for e in errs(rep, "S2") if e.startswith("S2 2 values rows carry the unknown field engine_run_id")) == 1,
              "; ".join(rep.errors[:2]))
        rep = corrupted(lambda bad: bad["values"][0].update(reproduced="2.31", printed_decimals="2"))
        check("S2: numeric strings are read as numbers, warned once per ledger",
              not rep.errors and any(w.startswith("S2 2 numeric cells written as a numeric string") for w in rep.warnings),
              "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:2])[:160])
        for field in ("note", "status_note"):
            rep = corrupted(lambda bad, field=field: bad["values"][0].__setitem__(field, "x"))
            check("control S2 the field `%s` outside the values table trips, named; the row stays in the checks (no S5 cascade)" % field,
                  any(e.startswith("S2 1 values row carries the unknown field %s" % field) for e in rep.errors)
                  and not errs(rep, "S5"), "; ".join(rep.errors[:3]))
        # S17: a vocabulary cell (status, the reason and class fields, the declarations, the engine evidence)
        # holding anything but a token of the layout is refused by name; the marker form opening a
        # free-text cell is the warning of the next block, never an error
        layout_sites = [
            ("status", "UNLISTED"), ("status", "reproduced"), ("status", "Reproduced"), ("status", "REPRODUCED DIFFERS"),
            ("status", "DIFFERS: rounding"), ("status", "NONRUNNABLE:UNLISTED-LABEL"),
            ("status", "NONRUNNABLE:SOFTWARE-UNAVAILABLE:"), ("status", "NONRUNNABLE: COMPUTE-TOO-HIGH"),
            ("status", "IN PROGRESS"), ("status", "NOT REPRODUCIBLE"),
            ("original_runnability", "unlisted-label"), ("original_runnability", "compute-too-high"),
            ("original_runnability", "SOFTWARE-UNAVAILABLE"),
            ("vs_print_reason", "UNLISTED-REASON"), ("vs_print_reason", "MC-ERROR ALGORITHM"), ("vs_print_reason", "rounding"),
            ("status_reason", "UNLISTED-REASON"), ("status_reason", "OUT OF SCOPE"),
            ("port_vs_engine_reason", "UNLISTED-REASON"), ("port_vs_engine_reason", "UNDETERMINED: open"),
            ("comparison_leg", "unlisted-leg"), ("comparison_leg", "half-unit: within"),
            ("comparison_class", "unlisted-class"), ("comparison_class", "PLAIN"), ("comparison_class", "flag:unlisted"),
            ("declares_runnable", "maybe"), ("log_checkable", "unknown"), ("engine_value_source", "unlisted-source"),
        ]
        for field, token in layout_sites:
            rep = corrupted(lambda bad, f=field, t=token: bad["values"][0].__setitem__(f, t))
            check("control S17: values.%s holding %r (no token of the layout) is REJECTED by name" % (field, token),
                  any(e.startswith("S17 value 't1_beta' field %s carries %r: not a token of the ledger layout" % (field, token))
                      for e in rep.errors),
                  "; ".join(errs(rep, "S17")[:1]) or "; ".join(rep.errors[:2]))
        # free-text fields: the marker form opening the text is a status written as text -- ONE warning per
        # ledger naming the cells, never an error; the words inside the text are the article's own
        def marker_heads(bad):
            bad["alternatives"][0]["variant"] = "DIFFERS: unseeded; vectorized"
            bad["appearances"][0]["detail"] = "PRINTCONV: col 1"
            bad["values"][0]["label"] = "NONRUNNABLE: the coefficient"
            bad["values"][0]["logged"] = "REPRODUCED: 2.31"
        rep = corrupted(marker_heads)
        check("S17: the marker form opening a free-text cell (variant, detail, label, logged) warns once per ledger, no error",
              not errs(rep, "S17") and sum(1 for w in rep.warnings if w.startswith("S17 4 free-text cells open with the marker form")) == 1,
              "; ".join(errs(rep, "S17")[:1]) or "; ".join(w for w in rep.warnings if w.startswith("S17"))[:200])
        rep = corrupted(lambda bad: (bad["values"][0].__setitem__("label", "the BUG WINDOW coefficient on TYPO contracts (ROUNDING households, DIFFERS: the text's word)"),
                                     bad["alternatives"][0].__setitem__("variant", "refit: drop obs 206; see PRINTCONV: in the text")))
        check("S17: the layout's words inside free text pass (the article's own words; no marker at the start)",
              not errs(rep, "S17") and not any(w.startswith("S17") for w in rep.warnings), "; ".join(errs(rep, "S17")[:1]))

        # S16: the vocabulary of record, field by field
        def s16(mutate, want):
            rep = corrupted(mutate)
            hit = [e for e in rep.errors if e.startswith("S16") and want in e]
            return bool(hit), "; ".join(errs(rep, "S16")[:2]) or "; ".join(rep.errors[:2])
        v0 = lambda bad: bad["values"][0]   # noqa: E731
        v1 = lambda bad: bad["values"][1]   # noqa: E731
        for name, mut, want in (
                ("a status outside the README", lambda b: v0(b).__setitem__("status", "REPRODUCED-ISH"), "is not a status of the README"),
                ("a bare NONRUNNABLE", lambda b: v0(b).update(status="NONRUNNABLE", reproduced=None), "is not a status of the README"),
                ("a label outside the four", lambda b: v0(b).update(status="NONRUNNABLE:DATA-GONE", reproduced=None), "is not a runnability label"),
                ("a software name in upper case", lambda b: v0(b).update(status="NONRUNNABLE:SOFTWARE-UNAVAILABLE:MATLAB", reproduced=None), "the software name in lower case"),
                ("REPRODUCED with no port value", lambda b: v0(b).__setitem__("reproduced", None), "requires a port value"),
                ("NONRUNNABLE with a port value", lambda b: v0(b).__setitem__("status", "NONRUNNABLE:COMPUTE-TOO-HIGH"), "requires `reproduced` empty"),
                ("IN-PROGRESS with a port value", lambda b: v0(b).__setitem__("status", "IN-PROGRESS"), "requires `reproduced` empty"),
                ("NOT-REPRODUCIBLE without a status_reason", lambda b: v0(b).update(status="NOT-REPRODUCIBLE", reproduced=None, reproduced_se="", reproduced_se_method="", comparison_leg="", comparison_class="", printed_parsed="", printed_decimals=None), "a NOT-REPRODUCIBLE cell carries one of"),
                ("a status_reason off a NOT-REPRODUCIBLE cell", lambda b: v0(b).__setitem__("status_reason", "OUT-OF-SCOPE"), "empty on every status but NOT-REPRODUCIBLE"),
                ("NEEDS-ORIGINAL-SOFTWARE on a REPRODUCED cell", lambda b: v0(b).__setitem__("status_reason", "NEEDS-ORIGINAL-SOFTWARE"), "empty on every status but NOT-REPRODUCIBLE"),
                ("NEEDS-ORIGINAL-SOFTWARE on a DIFFERS cell", lambda b: v1(b).__setitem__("status_reason", "NEEDS-ORIGINAL-SOFTWARE"), "empty on every status but NOT-REPRODUCIBLE"),
                ("a status_reason outside the four", lambda b: v0(b).update(status="NOT-REPRODUCIBLE", status_reason="NOT-OURS", reproduced=None, reproduced_se="", reproduced_se_method="", comparison_leg="", comparison_class="", printed_parsed="", printed_decimals=None), "carries one of NOT-A-CALCULATION, NO-PRODUCING-CODE, OUT-OF-SCOPE, NEEDS-ORIGINAL-SOFTWARE"),
                ("original_runnability outside the labels", lambda b: v0(b).__setitem__("original_runnability", "DATA-GONE"), "is not a runnability label"),
                ("original_runnability differing from a NONRUNNABLE status's label", lambda b: v0(b).update(status="NONRUNNABLE:PACKAGE-DATA-ABSENT", reproduced=None, reproduced_se="", reproduced_se_method="", comparison_leg="", comparison_class="", printed_parsed="", printed_decimals=None, log_checkable="no", logged="", original_runnability="COMPUTE-TOO-HIGH"), "differs from the status's label"),
                ("declares_runnable outside yes/no", lambda b: v0(b).__setitem__("declares_runnable", "maybe"), "declares_runnable must be"),
                ("logged beside log_checkable=no", lambda b: v0(b).update(log_checkable="no"), "logged must be empty when log_checkable=no"),
                ("reproduced_se empty beside a port value with a computed method", lambda b: v0(b).update(reproduced_se="", reproduced_se_method="mc-se"), "reproduced_se is empty beside a port value"),
                ("reproduced_se_method empty beside a port value", lambda b: v0(b).__setitem__("reproduced_se_method", ""), "reproduced_se_method is empty beside a port value"),
                ("reproduced_se_method `none` beside a computed error", lambda b: v0(b).update(reproduced_se=0.01), "reproduced_se_method `none` beside a computed reproduced_se"),
                ("reproduced_se_method not one token", lambda b: v0(b).__setitem__("reproduced_se_method", "Monte Carlo SE"), "is not one token (a head of lower-case letters, digits and hyphens, then an optional `:<detail>`"),
                ("reproduced_se on a NONRUNNABLE cell", lambda b: v0(b).update(status="NONRUNNABLE:COMPUTE-TOO-HIGH", reproduced=None, comparison_leg="", comparison_class="", printed_parsed="", printed_decimals=None), "reproduced_se 'n/a:deterministic' on a NONRUNNABLE:COMPUTE-TOO-HIGH cell: empty"),
                ("a comparison_leg outside the list", lambda b: v0(b).__setitem__("comparison_leg", "printed-rounding"), "every REPRODUCED cell names its leg"),
                ("a REPRODUCED cell with no leg", lambda b: v0(b).__setitem__("comparison_leg", ""), "every REPRODUCED cell names its leg"),
                ("a comparison_class outside the list", lambda b: v0(b).__setitem__("comparison_class", "glyph-fix"), "a REPRODUCED cell carries one of"),
                ("two-step-rounding on a REPRODUCED cell", lambda b: v0(b).__setitem__("comparison_class", "two-step-rounding"), "a REPRODUCED cell carries one of"),
                ("a comparison_leg on a DIFFERS cell", lambda b: v1(b).__setitem__("comparison_leg", "half-unit"), "empty on every cell but REPRODUCED"),
                ("printed_parsed empty on the half-unit leg", lambda b: v0(b).__setitem__("printed_parsed", ""), "printed_parsed is empty on the half-unit leg"),
                ("printed_parsed not the tool's reading", lambda b: v0(b).__setitem__("printed_parsed", "2.3"), "is not the number this tool reads from the print"),
                ("printed_decimals empty on the half-unit leg", lambda b: v0(b).__setitem__("printed_decimals", None), "printed_decimals is empty on the half-unit leg"),
                ("printed_parsed under a flag class", lambda b: v0(b).update(comparison_class="flag:non-numeric-print"), "are empty for a flagged print"),
                ("recorded-status leg with another class", lambda b: v0(b).update(comparison_leg="recorded-status"), "the class is recorded-status"),
                ("prose-approx leg with another class", lambda b: v0(b).update(comparison_leg="prose-approx"), "the class is prose-approx"),
                ("bound leg with another class", lambda b: v0(b).update(comparison_leg="bound"), "the class is bound"),
                ("bound leg with no bound in printed_parsed", lambda b: v0(b).update(comparison_leg="bound", comparison_class="bound"), "on the bound leg: the operator and the limit"),
                ("port-mc-3se on an analytic error", lambda b: v0(b).update(comparison_leg="port-mc-3se", reproduced_se=0.01, reproduced_se_method="se"), "comparison_leg port-mc-3se refused"),
                ("a vs_print_reason outside the vocabulary", lambda b: v1(b).__setitem__("vs_print_reason", "MYSTERY"), "a DIFFERS cell carries exactly one token"),
                ("a DIFFERS cell with no reason", lambda b: v1(b).__setitem__("vs_print_reason", ""), "a DIFFERS cell carries exactly one token"),
                ("two reasons in one cell", lambda b: v1(b).__setitem__("vs_print_reason", "MC-ERROR ALGORITHM"), "a DIFFERS cell carries exactly one token"),
                ("a vs_print_reason on a REPRODUCED cell", lambda b: v0(b).__setitem__("vs_print_reason", "BUG"), "empty on every status but DIFFERS"),
                ("DEPOSIT-DOES-NOT-REPRODUCE-PRINT without its evidence", lambda b: v1(b).__setitem__("vs_print_reason", "DEPOSIT-DOES-NOT-REPRODUCE-PRINT"), "needs its evidence named in engine_value_source"),
                ("engine_value_source outside the three", lambda b: v1(b).update(engine="Toy 1.0", engine_value=0.502, engine_value_source="hearsay"), "engine-run, shipped-output or other-party-run"),
                ("engine_value with no engine named", lambda b: v1(b).update(engine_value=0.502), "with no `engine`"),
                ("an engine departure with no port_vs_engine_reason", lambda b: v0(b).update(engine="Toy 1.0", engine_value=2.9), "with no port_vs_engine_reason"),
                ("an engine departure just outside three times engine_se with no port_vs_engine_reason", lambda b: v0(b).update(engine="Toy 1.0", engine_value=2.9, engine_se=0.19), "with no port_vs_engine_reason"),
                ("an engine departure beside an engine_se that is not a number with no port_vs_engine_reason", lambda b: v0(b).update(engine="Toy 1.0", engine_value=2.9, engine_se="n/a:closed form"), "with no port_vs_engine_reason"),
                ("port_vs_engine_reason outside the vocabulary", lambda b: v0(b).update(engine="Toy 1.0", engine_value=2.9, port_vs_engine_reason="MYSTERY"), "port_vs_engine_reason 'MYSTERY'"),
                ("UNDETERMINED on a REPRODUCED cell", lambda b: v0(b).update(engine="Toy 1.0", engine_value=2.9, port_vs_engine_reason="UNDETERMINED"), "the value then reads IN-PROGRESS"),
                ("ENGINE-NOT-COMPUTABLE beside an engine value", lambda b: v0(b).update(engine="Toy 1.0", engine_value=2.31, port_vs_engine_reason="ENGINE-NOT-COMPUTABLE"), "the token says no engine run can exist"),
                ("an engine field on an IN-PROGRESS cell", lambda b: v0(b).update(status="IN-PROGRESS", reproduced=None, reproduced_se="pending", reproduced_se_method="", comparison_leg="", comparison_class="", printed_parsed="", printed_decimals=None, engine="Toy 1.0"), "on an IN-PROGRESS cell: the engine fields are withheld")):
            ok, detail = s16(mut, want)
            check("control S16: %s trips" % name, ok, detail)
        for name, mut in (
                ("the port-mc-3se leg on the port's own error", lambda b: v0(b).update(comparison_leg="port-mc-3se", reproduced_se=0.01, reproduced_se_method="mc-se", reproduced_se_n=400)),
                ("an engine value that meets the half-unit leg", lambda b: v0(b).update(engine="Toy 1.0", engine_value=2.312)),
                ("an engine departure with its reason", lambda b: v0(b).update(engine="Toy 1.0", engine_value=2.9, port_vs_engine_reason="ALGORITHM")),
                ("an engine value within three times engine_se with an empty port_vs_engine_reason", lambda b: v0(b).update(engine="Toy 1.0", engine_value=2.9, engine_se=0.2)),
                ("an engine value on an exact tie of three times engine_se with an empty port_vs_engine_reason", lambda b: v0(b).update(engine="Toy 1.0", engine_value=2.28, engine_se=0.01)),
                ("an engine value within three times engine_se with a port_vs_engine_reason present", lambda b: v0(b).update(engine="Toy 1.0", engine_value=2.9, engine_se=0.2, port_vs_engine_reason="MC-ERROR")),
                ("original_runnability beside a port value", lambda b: v0(b).__setitem__("original_runnability", "SOFTWARE-UNAVAILABLE:toyengine")),
                ("a NONRUNNABLE cell under each label", lambda b: v0(b).update(status="NONRUNNABLE:PACKAGE-CODE-ABSENT", reproduced=None, reproduced_se="", reproduced_se_method="", comparison_leg="", comparison_class="", printed_parsed="", printed_decimals=None, log_checkable="no", logged="")),
                ("a NOT-REPRODUCIBLE cell with its reason", lambda b: v0(b).update(status="NOT-REPRODUCIBLE", status_reason="NO-PRODUCING-CODE", reproduced=None, reproduced_se="", reproduced_se_method="", comparison_leg="", comparison_class="", printed_parsed="", printed_decimals=None, log_checkable="no", logged="")),
                ("a NOT-REPRODUCIBLE cell under NEEDS-ORIGINAL-SOFTWARE", lambda b: v0(b).update(status="NOT-REPRODUCIBLE", status_reason="NEEDS-ORIGINAL-SOFTWARE", reproduced=None, reproduced_se="", reproduced_se_method="", comparison_leg="", comparison_class="", printed_parsed="", printed_decimals=None, log_checkable="no", logged="")),
                ("an IN-PROGRESS cell with a pending error and UNDETERMINED", lambda b: v0(b).update(status="IN-PROGRESS", reproduced=None, reproduced_se="pending", reproduced_se_method="", comparison_leg="", comparison_class="", printed_parsed="", printed_decimals=None, log_checkable="no", logged="", port_vs_engine_reason="UNDETERMINED")),
                ("a DIFFERS cell with a runnability label as its reason", lambda b: v1(b).__setitem__("vs_print_reason", "SOFTWARE-UNAVAILABLE:toyengine")),
                ("a DIFFERS cell with NO-AUTHOR-CODE", lambda b: v1(b).__setitem__("vs_print_reason", "NO-AUTHOR-CODE")),
                ("DEPOSIT-DOES-NOT-REPRODUCE-PRINT with its evidence", lambda b: v1(b).update(vs_print_reason="DEPOSIT-DOES-NOT-REPRODUCE-PRINT", engine="Toy 1.0", engine_value=0.502, engine_value_source="engine-run")),
                ("reproduced_se as an interval", lambda b: v0(b).update(reproduced_se={"min": 0.01, "max": 0.02}, reproduced_se_method="posterior-band")),
                ("reproduced_se as n/a with its reason", lambda b: v0(b).update(reproduced_se="n/a:closed form")),
                ("printed_decimals negative on an exponent print", lambda b: (v0(b).update(printed="1e5", printed_decimals=-5, printed_parsed="100000", reproduced=100000.0), [a.update(published="1e5") for a in b["appearances"] if a["value_id"] == "t1_beta"], [al.update(value=100000.0) for al in b["alternatives"] if al["alternative_id"] == "reimpl_t1_beta"]))):
            rep = corrupted(mut)
            check("S16: %s passes (no S16 / S17 line)" % name, not errs(rep, "S16") and not errs(rep, "S17"),
                  "; ".join(errs(rep, "S16")[:2] + errs(rep, "S17")[:1]))
        # S12: the status against the print
        rep = corrupted(lambda b: v0(b).update(reproduced=2.4) or [al.update(value=2.4) for al in b["alternatives"] if al["alternative_id"] == "reimpl_t1_beta"])
        check("control S12: a REPRODUCED cell whose half-unit leg does not hold trips",
              any(e.startswith("S12 value 't1_beta' reads REPRODUCED on the half-unit leg, which does not hold") for e in rep.errors), "; ".join(rep.errors[:2]))
        rep = corrupted(lambda b: v1(b).__setitem__("reproduced", 0.612))
        check("control S12: a DIFFERS cell within half a unit of its print trips",
              any(e.startswith("S12 value 't2_theta' reads DIFFERS (TYPO) against the print '0.61' but the port value is within half a unit") for e in rep.errors), "; ".join(rep.errors[:2]))
        rep = corrupted(lambda b: v0(b).__setitem__("printed", "2.3"))
        check("control S12: `printed` not the first appearance's published string trips",
              any(e.startswith("S12 value 't1_beta' printed '2.3' is not the published string of its first appearance") for e in rep.errors), "; ".join(rep.errors[:2]))
        rep = corrupted(lambda b: v1(b).update(vs_print_reason="ROUNDING", comparison_class="two-step-rounding"))
        check("control S12: ROUNDING classed two-step-rounding with no intermediate precision reaching the print trips",
              any("no two-step rounding carries" in e for e in errs(rep, "S12")), "; ".join(rep.errors[:2]))
        rep = corrupted(lambda b: v0(b).update(reproduced={"min": 2.3, "max": 2.32}) or [al.update(value=2.31) for al in b["alternatives"] if al["alternative_id"] == "reimpl_t1_beta"])
        check("S11: a range-valued port value is admitted on an info line (no error)",
              not errs(rep, "S11") and any(i.startswith("S11 value 't1_beta' reproduced is a range") for i in rep.info)
              and not errs(rep, "S12"), "; ".join(rep.errors[:2]))


        # C6 must-trip: a log string that differs from the print (2.35 against
        # 2.31, abstract p1 and body p12) makes t1_beta a member; the booked none
        # contradicts (C6) and the chain function derives abstract (S21). With the
        # card booking abstract the same ledger is CONSISTENT; booking body, later
        # than the member, is a contradiction on both (as C2 reads a late booking).
        def log_differs(bad):
            for v in bad["values"]:
                if v["value_id"] == "t1_beta":
                    v["logged"] = "2.35"
        rep = corrupted(log_differs)
        check("control C6 booked none over a differing log string trips",
              "C6" in codes(rep) and "S21" in codes(rep)
              and any(e.startswith("C6 earliest_logdifference booked none but ledger holds "
                                   "class member at 'article_abstract_p1_1'") for e in rep.errors),
              "; ".join(rep.errors[:2]))

        card_path = os.path.join(case, "card", "database.md")

        def booked_logdiff(section):
            with open(card_path, "w") as f:
                f.write(DATABASE_MD.replace("| earliest_logdifference | none |",
                                            "| earliest_logdifference | %s |" % section))
            try:
                return corrupted(log_differs)
            finally:
                with open(card_path, "w") as f:
                    f.write(DATABASE_MD)
        rep = booked_logdiff("abstract")
        check("C6 earliest_logdifference=abstract CONSISTENT on the differing log string",
              not rep.errors and "earliest_logdifference='abstract' CONSISTENT" in " | ".join(rep.info),
              "; ".join(rep.errors[:2]) or " | ".join(rep.info)[-200:])
        # no tolerance fence: the same differing log string inside a
        # tolerance of 0.1 still trips
        def log_differs_in_tolerance(bad):
            log_differs(bad)
            for v in bad["values"]:
                if v["value_id"] == "t1_beta":
                    v["tolerance"] = 0.1
        rep = corrupted(log_differs_in_tolerance)
        check("control C6 no tolerance fence: a differing log inside tolerance 0.1 trips",
              any(e.startswith("C6 earliest_logdifference booked none") for e in rep.errors),
              "; ".join(rep.errors[:2]))
        # suspect rows: t2_theta's log string equal to its own
        # reproduced 0.502 against the print 0.61 decides nothing while no shipped
        # artefact is named -- the booked none stays consistent; the label naming
        # the deposit's table2.log makes it a member -> C6 trips
        def log_is_own_reproduced(bad, label_suffix=""):
            for v in bad["values"]:
                if v["value_id"] == "t2_theta":
                    v["log_checkable"] = "yes"; v["logged"] = "0.502"
                    v["label"] += label_suffix
        rep = corrupted(log_is_own_reproduced)
        check("C6 suspect row (log = own reproduced, no artefact named) decides nothing",
              "C6" not in codes(rep) and "earliest_logdifference=none consistent" in " | ".join(rep.info),
              "; ".join(rep.errors[:2]))
        rep = corrupted(lambda bad: log_is_own_reproduced(bad, " (deposit table2.log)"))
        check("control C6 the same log string with an artefact named trips",
              any(e.startswith("C6 earliest_logdifference booked none but ledger holds class "
                               "member at 'article_body_p14_1'") for e in rep.errors),
              "; ".join(rep.errors[:2]))
        # none when no checkable log at all: both rows not log-checkable
        def no_log_at_all(bad):
            for v in bad["values"]:
                v["log_checkable"] = "no"; v["logged"] = ""
        rep = corrupted(no_log_at_all)
        check("C6 earliest_logdifference=none consistent with no checkable log at all",
              not rep.errors and "earliest_logdifference=none consistent" in " | ".join(rep.info),
              "; ".join(rep.errors[:2]))
        rep = booked_logdiff("body")
        check("control C6 booked later than the differing log's member trips (with S21)",
              any(e.startswith("C6 earliest_logdifference booked 'body' but ledger shows earlier "
                               "'abstract'") for e in rep.errors)
              and any(e.startswith("S21 earliest_logdifference booked 'body'") for e in rep.errors),
              "; ".join(rep.errors[:2]) or " | ".join(rep.info)[-200:])

        def reimpl_row(bad):
            return next(al for al in bad["alternatives"] if al["alternative_id"] == "reimpl_t1_beta")

        def dangle(bad):
            reimpl_row(bad)["value_id"] = "no_such_value"
        rep = corrupted(dangle)
        check("control S5 dangling value_id trips", "S5" in codes(rep))
        def tol_ok(bad):
            reimpl_row(bad)["value"] = 2.31 + 5e-10
        rep = corrupted(tol_ok)
        check("S13 within prespecified tolerance passes",
              "S13" not in codes(rep), "; ".join(rep.errors[:2]))

        def tol_exceeded(bad):
            reimpl_row(bad)["value"] = 2.31 + 1e-6
        rep = corrupted(tol_exceeded)
        check("control S13 gap beyond prespecified tolerance trips",
              "S13" in codes(rep))

        def tol_zero(bad):
            for v in bad["values"]:
                if v["value_id"] == "t1_beta":
                    v["tolerance"] = 0
            reimpl_row(bad)["value"] = 2.31 + 5e-10
        rep = corrupted(tol_zero)
        check("control S13 zero-tolerance non-identical trips",
              "S13" in codes(rep))

        def tol_badtype(bad):
            for v in bad["values"]:
                if v["value_id"] == "t1_beta":
                    v["tolerance"] = "about 1e-9"
        rep = corrupted(tol_badtype)
        check("control S3 non-numeric tolerance trips", "S3" in codes(rep))

        def badslug(bad):
            bad["appearances"][0]["appearance_id"] = "article_body_p99_9"
        # ---- S23 every values row has at least one appearance (the reverse of
        # S5). The fixture's rows all appear; a row no
        # appearance points at trips S23 -- a warning while S23_ORPHAN_WARN_ONLY
        # stands (the case stays VALID), an error when the flag is False.
        def s23_lines(rep):
            return [x for x in rep.errors + rep.warnings if x.startswith("S23 ")]
        rep = validate(case)
        check("fixture: every values row has an appearance (no S23 line)",
              not s23_lines(rep), "; ".join(s23_lines(rep)[:2]))

        def orphan_rows(bad, n=1):
            for j in range(n):
                bad["values"].append(R("t9_orphan_%d" % j, "a diagnostic output of the port, printed nowhere", None, "IN-PROGRESS"))
        rep = corrupted(orphan_rows)
        lines = s23_lines(rep)
        check("control S23 values row with no appearance trips (a warning while the switch is True)",
              not rep.errors and len(lines) == 1 and lines[0] in rep.warnings
              and lines[0].startswith("S23 1 values row has no appearance: 't9_orphan_0';")
              and "orphan" in lines[0],
              "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:2]))
        # ONE line per case: the count, the first WARN_ONLY_IDS_SHOWN ids, the
        # remainder counted, the rationale once -- the count is the control
        n_show = ledger_validate.WARN_ONLY_IDS_SHOWN
        many = n_show + 2
        rep = corrupted(lambda bad: orphan_rows(bad, many))
        lines = s23_lines(rep)
        check("control S23 count: %d orphan rows -> one line, first %d ids, '+2 more'"
              % (many, n_show),
              not rep.errors and len(lines) == 1
              and lines[0].startswith("S23 %d values rows have no appearance: " % many)
              and all(("'t9_orphan_%d'" % j) in lines[0] for j in range(n_show))
              and not any(("'t9_orphan_%d'" % j) in lines[0] for j in range(n_show, many))
              and ", ... (+2 more);" in lines[0] and lines[0].count("orphan (") == 1,
              "; ".join(rep.errors[:2]) or "; ".join(lines[:2])[:300])
        # the same line, and only it, in --json (the CLI dumps the report lists)
        bad = json.loads(json.dumps(led))
        orphan_rows(bad, many)
        with open(led_path, "w") as f:
            json.dump(bad, f, indent=1)
        try:
            out = subprocess.run([sys.executable, ledger_validate.__file__, "--json", case],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            payload = json.loads(out.stdout.decode("utf-8", "replace") or "{}")
            rows = list(payload.values())
            jw = [x for x in (rows[0]["warnings"] if rows else []) if x.startswith("S23 ")]
            je = [x for x in (rows[0]["errors"] if rows else []) if x.startswith("S23 ")]
        finally:
            with open(led_path, "w") as f:
                json.dump(led, f, indent=1)
        check("control S23 --json carries the one collapsed line (%d rows)" % many,
              out.returncode == 0 and len(rows) == 1 and rows[0]["valid"] is True
              and len(jw) == 1 and not je
              and jw[0].startswith("S23 %d values rows have no appearance: " % many),
              (out.stderr.decode("utf-8", "replace")[-200:] or "; ".join(jw[:1])[:200]))
        ledger_validate.S23_ORPHAN_WARN_ONLY = False
        try:
            rep = corrupted(orphan_rows)
            lines = s23_lines(rep)
            check("control S23 values row with no appearance trips (error, flag off)",
                  "S23" in codes(rep) and len(lines) == 1 and lines[0] in rep.errors
                  and "'t9_orphan_0'" in lines[0],
                  "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:2]))
        finally:
            ledger_validate.S23_ORPHAN_WARN_ONLY = True

        def orphan_by_dangling_appearance(bad):
            # the two directions are independent: re-pointing t2_theta's only
            # appearance at a value that does not exist trips S5 (the appearance
            # side) AND S23 (t2_theta now appears nowhere)
            for a in bad["appearances"]:
                if a["value_id"] == "t2_theta":
                    a["value_id"] = "no_such_value"
        rep = corrupted(orphan_by_dangling_appearance)
        check("control S5 + S23: a re-pointed appearance trips both directions",
              "S5" in codes(rep) and any("'t2_theta'" in x for x in s23_lines(rep)),
              "; ".join(rep.errors[:2]) or "; ".join(rep.warnings[:2]))

        def null_tolerance(bad):
            for v in bad["values"]:
                if v["value_id"] == "t1_beta":
                    v["tolerance"] = None
        rep = corrupted(null_tolerance)
        check("null tolerance accepted as the README's default (floating-point ULP)", not rep.errors,
              "; ".join(rep.errors[:2]))

        def checkable_but_unlogged(bad):
            for v in bad["values"]:
                if v["value_id"] == "t1_beta":
                    v["log_checkable"] = "yes"; v["logged"] = ""
        rep = corrupted(checkable_but_unlogged)
        check("log_checkable=yes with empty logged accepted (one-directional)",
              not rep.errors, "; ".join(rep.errors[:2]))

        def unprefixed_dropobs(bad):
            for a in bad["alternatives"]:
                if a["exercise"] == "dropobs":
                    a["variant"] = a["variant"].replace("refit: ", "", 1)
        rep = corrupted(unprefixed_dropobs)
        check("unprefixed dropobs variant warns (read as refit), no error",
              not rep.errors and any(w.startswith("S13") for w in rep.warnings),
              "; ".join(rep.errors[:2]))

        def timing_hole(bad):
            for a in bad["alternatives"]:
                if a["alternative_id"] == "reimpl_t1_beta":
                    a["runs"] = None
        rep = corrupted(timing_hole)
        check("control S14 timing covariance trips", "S14" in codes(rep))

        def machine_absent(bad):
            for a in bad["alternatives"]:
                if a["alternative_id"] == "reimpl_t1_beta":
                    a["machine"] = None
        rep = corrupted(machine_absent)
        check("S14: `machine` (this workflow's own key, WORKFLOW.md 7.0) may be null beside a timed row", "S14" not in codes(rep), "; ".join(rep.errors[:2]))

        def leak(bad):
            # built, not literal, so this file never carries the token itself
            bad["values"][0]["label"] = "coefficient, read at " + "/" + "mnt" + "/x"
        rep = corrupted(leak)
        check("control S15 infra string trips", "S15" in codes(rep))

        def starred(bad):
            for a in bad["appearances"]:
                if a["appearance_id"] == "article_body_p14_1":
                    a["published"] = "0.61**"
            for v in bad["values"]:
                if v["value_id"] == "t2_theta":
                    v["printed"] = "0.61**"
        rep = corrupted(starred)
        check("starred published strings parsed",
              not rep.errors and
              "earliest_rundifference='body' CONSISTENT" in " | ".join(rep.info),
              "; ".join(rep.errors[:2]) or " | ".join(rep.info))

        # a leading-dot print is the plain printed number at its printed decimals (the README's
        # `published` row; WORKFLOW.md 4.3): 0.502 does not round to .61, so the DIFFERS value
        # stays a run-difference member (the status is the record) and the booked body reads
        # CONSISTENT; the same value booked REPRODUCED is S12's refusal
        def leading_dot(bad):
            for a in bad["appearances"]:
                if a["appearance_id"] == "article_body_p14_1":
                    a["published"] = ".61"
            for v in bad["values"]:
                if v["value_id"] == "t2_theta":
                    v["printed"] = ".61"
        rep = corrupted(leading_dot)
        check("leading-dot published string parsed (C2 CONSISTENT, the status the record)",
              not rep.errors and
              "earliest_rundifference='body' CONSISTENT" in " | ".join(rep.info),
              "; ".join(rep.errors[:2]) or " | ".join(rep.info))

        def leading_dot_reproduced(bad):
            leading_dot(bad)
            for v in bad["values"]:
                if v["value_id"] == "t2_theta":
                    v.update(status="REPRODUCED", vs_print_reason="", comparison_leg="half-unit", comparison_class="plain",
                             printed_parsed="0.61", printed_decimals=2)
        rep = corrupted(leading_dot_reproduced)
        check("control S12 leading-dot disagreement booked REPRODUCED trips",
              any(e.startswith("S12 value 't2_theta' reads REPRODUCED on the half-unit leg, which does not hold against the print '.61'")
                  for e in rep.errors),
              "; ".join(rep.errors[:2]))

        def noprefix(bad):
            for a in bad["alternatives"]:
                if a["exercise"] == "dropobs":
                    a["variant"] = "drop unit 17, influence rank 1"
        rep = corrupted(noprefix)
        check("S13 dropobs prefix missing warns, read as refit (no error)",
              not rep.errors and any(w.startswith("S13") for w in rep.warnings),
              "; ".join(rep.errors[:2]))

        def approx_row(bad):
            bad["alternatives"].append({
                "alternative_id": "dropobs_t1_beta_approx",
                "value_id": "t1_beta", "exercise": "dropobs",
                "variant": "approx: linear influence approximation, unit 206",
                "value": 5.0, "seconds": None, "baseline_seconds": None,
                "machine": None, "runs": None, "statistic": None})
        rep = corrupted(approx_row)
        check("C3 approx rows never enter selection",
              "C3" not in codes(rep) and "S13" not in codes(rep),
              "; ".join(rep.errors[:3]))
        # the chain function counts that approx: row (the ledger has no
        # prefix field), so S21 trips where C3 is clean; the S21 line must
        # name the approx: row and the WORKFLOW 5b rule -- a conflict of readings, not a
        # booking error dressed as one
        s21_dropobs = [e for e in rep.errors
                       if e.startswith("S21 largest_dropobs_change")]
        check("S21 names the approx: row C3 excludes and the conflicting rule",
              bool(s21_dropobs) and all("approx: row" in e and "5b" in e
                                        for e in s21_dropobs),
              "; ".join(s21_dropobs[:1]) or "; ".join(rep.errors[:2]))


        # the validator's own synthetic chain fixtures; the fixture tree it writes under the temporary directory is
        # removed when the run ends (a finally), so no `ledger_validate_selftest_*` entry is left that was not there before
        _tmp_root = tempfile.gettempdir()
        _tmp_before = set(n for n in os.listdir(_tmp_root) if n.startswith("ledger_validate_selftest_"))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = ledger_validate.chain_selftest()
        lines = [ln for ln in buf.getvalue().splitlines() if ln.startswith("selftest ")]
        check("S20-S22 synthetic chain fixtures (ledger_validate.py --selftest)",
              rc == 0, lines[-1] if lines else "no summary line")
        _tmp_left = sorted(set(n for n in os.listdir(_tmp_root) if n.startswith("ledger_validate_selftest_")) - _tmp_before)
        _m_root = re.search(r"under (\S+?),", lines[-1]) if lines else None
        check("the validator's selftest removes its fixture tree when the run ends (none left under the temporary directory)",
              not _tmp_left and _m_root is not None and not os.path.exists(_m_root.group(1)),
              "left: %s" % ", ".join(_tmp_left[:3]) if _tmp_left else "the summary line names no root" if _m_root is None
              else "%s still exists" % _m_root.group(1))
        # every fixture name is a directory: two names equal under str.casefold() are one directory on a
        # filesystem that folds case, so the names must be distinct after folding (the pair is printed)
        _names = [ln.split()[1] for ln in lines[:-1] if len(ln.split()) > 2 and ln.split()[2] in ("PASS", "FAIL")]
        _seen, _pairs = {}, [ln for ln in lines if ln.startswith("selftest fixture names ")]
        for _n in _names:
            if _n.casefold() in _seen:
                _pairs.append("%r / %r" % (_seen[_n.casefold()], _n))
            _seen[_n.casefold()] = _n
        check("chain fixture names are distinct under str.casefold() (%d names)" % len(_names),
              bool(_names) and not _pairs, "; ".join(_pairs[:3]) if _pairs else "" if _names else "no names read")
        _m = re.search(r"\((\d+) fixture", lines[-1]) if lines else None
        n_fixtures = int(_m.group(1)) if _m else None

        # writer refusal on an infrastructure-tainted fragment
        taint = {"values": [{"value_id": "z_bad", "label": "input read at " + "/" + "mnt" + "/y",
                             "status": "IN-PROGRESS", "reproduced": None}]}
        write_json(os.path.join(case, "work", "ledger_sources", "03_taint.json"),
                   taint)
        ok = ledger_writer.build_case(case, None, dry=True, quiet=True)
        check("control writer refuses tainted fragment", not ok)
        os.remove(os.path.join(case, "work", "ledger_sources", "03_taint.json"))

        # writer refusal on an empty assembly: with no source fragment (an empty or a
        # missing sources directory) the assembled tables are empty, and a ledger.json
        # already holding rows -- or one that cannot be read -- is never replaced by
        # them: build_case refuses and writes nothing, the command line exits non-zero
        # with the REFUSED line on stderr, the file stays byte-identical; over no ledger,
        # or one whose three tables are empty, the empty ledger is written
        writer_py = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ledger_writer.py")
        empty_src = os.path.join(tmp, "empty_sources")
        os.makedirs(empty_src)
        with open(led_path, "rb") as f:
            kept = f.read()
        for label, srcdir in (("an empty", empty_src), ("a missing", os.path.join(tmp, "no_sources"))):
            ok = ledger_writer.build_case(case, srcdir, dry=False, quiet=True)
            with open(led_path, "rb") as f:
                same = f.read() == kept
            check("control writer refuses an empty assembly (%s sources dir) over a populated ledger" % label,
                  not ok and same, "ok=%r byte-identical=%r" % (ok, same))
        p = subprocess.run([sys.executable, writer_py, case, "--sources-dir", empty_src, "-q"],
                           capture_output=True, text=True)
        with open(led_path, "rb") as f:
            same = f.read() == kept
        check("ledger_writer.py exits non-zero on the empty-assembly refusal, REFUSED on stderr, ledger byte-identical",
              p.returncode != 0 and p.stdout == "" and same
              and "REFUSED 10.0000_toy.1: refusing to replace a populated ledger/ledger.json "
                  "(2 values, 3 appearances, 3 alternatives) with an empty assembly from" in p.stderr
              and "no source fragments found; nothing written" in p.stderr,
              "rc=%d byte-identical=%r stderr=%r" % (p.returncode, same, p.stderr[:120]))
        case_u = os.path.join(tmp, "10.0000_toy.unreadable")
        write_text(os.path.join(case_u, "ledger", "ledger.json"), '{"values": [')
        ok = ledger_writer.build_case(case_u, None, dry=False, quiet=True)
        with open(os.path.join(case_u, "ledger", "ledger.json")) as f:
            same = f.read() == '{"values": ['
        check("control writer refuses an empty assembly over an unreadable ledger", not ok and same,
              "ok=%r byte-identical=%r" % (ok, same))
        case_e = os.path.join(tmp, "10.0000_toy.empty")
        os.makedirs(case_e)
        p = subprocess.run([sys.executable, writer_py, case_e, "-q"], capture_output=True, text=True)
        with open(os.path.join(case_e, "ledger", "ledger.json")) as f:
            led_e = json.load(f)
        check("an empty assembly over no ledger writes the empty ledger (exit 0)",
              p.returncode == 0 and p.stderr == "" and led_e == {"notice": "", "values": [], "appearances": [], "alternatives": []},
              "rc=%d stderr=%r" % (p.returncode, p.stderr[:80]))
        ok = ledger_writer.build_case(case_e, None, dry=False, quiet=True)
        check("an empty assembly over an already-empty ledger is written again", ok and os.path.exists(
              os.path.join(case_e, "ledger", "ledger.json")))
        # the notice is the publisher's text: --notice TEXT on the command line, notice= to build_case
        case_n = os.path.join(tmp, "10.0000_toy.notice")
        os.makedirs(case_n)
        p = subprocess.run([sys.executable, writer_py, case_n, "-q", "--notice", "Licensed under the MIT License by its publisher."],
                           capture_output=True, text=True)
        with open(os.path.join(case_n, "ledger", "ledger.json")) as f:
            led_n = json.load(f)
        ok = ledger_writer.build_case(case_n, None, dry=False, quiet=True, notice="A second text.")
        with open(os.path.join(case_n, "ledger", "ledger.json")) as f:
            led_n2 = json.load(f)
        check("writer: --notice TEXT (and build_case(notice=...)) writes that text as the ledger's notice, first",
              p.returncode == 0 and list(led_n.keys())[0] == "notice" and led_n["notice"] == "Licensed under the MIT License by its publisher."
              and ok and list(led_n2.keys())[0] == "notice" and led_n2["notice"] == "A second text.",
              "rc=%d notice=%r then %r" % (p.returncode, led_n.get("notice"), led_n2.get("notice")))

        # writer refusal on a fragment carrying what the layout does not hold: a field outside the values
        # table, the marker form opening a free-text cell, a token outside the layout in a vocabulary cell,
        # a row with no status -- each named, nothing written
        for tag, frag, want in (("a field outside the values table", {"values": [{"value_id": "z_r", "label": "x", "status": "IN-PROGRESS", "status_note": "no"}]}, "unknown field(s) status_note"),
                                ("the alternatives field `note` on a values row", {"values": [{"value_id": "z_r", "label": "x", "status": "IN-PROGRESS", "note": "x"}]}, "unknown field(s) note"),
                                ("the marker form opening a free-text cell", {"values": [{"value_id": "z_r", "label": "DIFFERS: envelope", "status": "IN-PROGRESS"}]}, "opens with the marker form 'DIFFERS:'"),
                                ("a status outside the layout", {"values": [{"value_id": "z_r", "label": "x", "status": "UNLISTED"}]}, "carries 'UNLISTED': not a token of the ledger layout"),
                                ("a row with no status", {"values": [{"value_id": "z_r", "label": "x", "reproduced": 1.0}]}, "carries no status")):
            write_json(os.path.join(case, "work", "ledger_sources", "03_layout.json"), frag)
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                ok = ledger_writer.build_case(case, None, dry=True, quiet=True)
            check("control writer refuses a fragment with %s (%s)" % (tag, want), not ok and want in err.getvalue(),
                  err.getvalue()[:160])
            os.remove(os.path.join(case, "work", "ledger_sources", "03_layout.json"))
        # the README's alternatives table carries `note`: `note` is refused as a
        # field outside the values table only, so an alternatives row with a note assembles and validates
        alt_note = {"alternatives": [{"alternative_id": "dropobs_t1_beta_note", "value_id": "t1_beta", "exercise": "dropobs",
                                      "variant": "refit: drop obs 3 (influence rank 3)", "value": 1.2,
                                      "seconds": None, "baseline_seconds": None, "machine": None, "runs": None,
                                      "statistic": None, "note": "the third-ranked refit, kept for the record"}]}
        write_json(os.path.join(case, "work", "ledger_sources", "03_alt_note.json"), alt_note)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            ok = ledger_writer.build_case(case, None, dry=True, quiet=True)
        check("writer admits the README's alternatives `note` field (the values table has none)",
              ok and "unknown field" not in err.getvalue(), err.getvalue()[:160])
        os.remove(os.path.join(case, "work", "ledger_sources", "03_alt_note.json"))

        # `machine` (WORKFLOW.md 7.0: the hardware and software configuration the runtimes were
        # measured on) is written as the fragment gives it
        check("writer: `machine` is written as the fragment gives it",
              [a["machine"] for a in led["alternatives"] if a["alternative_id"] == "reimpl_t1_beta"]
              == ["single node, python3+numpy, single-threaded BLAS"],
              repr([a["machine"] for a in led["alternatives"]]))

        # ---- the vocabulary of record, the status readers and the comparison legs
        vocabulary_selftest(check)
        status_leg_selftest(check)
        # ---- the print anchors (the stated-number rule)
        anchor_selftest(os.path.join(tmp, "anchors"), check)
        # ---- the eligibility cells
        eligibility_selftest(os.path.join(tmp, "eligibility"), check)
        # ---- the baseline columns
        baseline_runtime_selftest(os.path.join(tmp, "baseline"), check)
        # ---- the statement token guard
        statement_token_selftest(os.path.join(tmp, "token"), check)
        # ---- the printed champion
        printed_champion_selftest(os.path.join(tmp, "printed"), check)
        # ---- the eligibility cells under the printed-champion rule
        printed_base_eligibility_selftest(os.path.join(tmp, "printed_base"), check)
        # ---- a range-valued base
        range_base_eligibility_selftest(os.path.join(tmp, "srbase"), check)
        # ---- the 7.1 Summary emitter and its fixtures
        summary_selftest(os.path.join(tmp, "summary"), check)
        # ---- the example ledgers as ledgers: the README's fields in order, byte for byte the
        # writer's own bytes, the validator's verdict (VALID, or the pinned control refusals)
        fixture_validity_selftest(os.path.join(tmp, "fixture_validity"), check)

    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # ---- the count cells: the stated rows, the usage block and the tool-index row of
    # tools/ledger/README.md name this run's totals -- the last check, so the total it
    # names includes itself
    count_cells_selftest(check, n_fixtures)

    n_fail = RESULTS.count(False)
    print("LEDGER-SELFTEST TOTAL %d checks, %d FAIL" % (len(RESULTS), n_fail))
    sys.exit(0 if n_fail == 0 else 1)


if __name__ == "__main__":
    main()
