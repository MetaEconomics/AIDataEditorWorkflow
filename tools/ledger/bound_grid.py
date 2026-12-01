#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""The oracle grid of the bound reader: every print of the product

    operator phrase x negation x inclusion (before and after the phrase) x number form x trailer

plus the symbol form x number form x trailer, with the reading each cell is owed computed from the
rule tables below -- the operator table, the inclusion and complement maps, the reading each
negation form, number form and trailer states on its own -- and never by calling the reader. The
reader of both files (ledger_validate.read_bound and gen_database_md.read_bound) is then run on
every cell and a cell whose reading is not the owed one is a mismatch.

    python3 tools/ledger/bound_grid.py            # prints the cell count and the mismatches, exit 1 on any
    python3 tools/ledger/bound_grid.py --stride N # every N-th cell of the same grid, in the same order
    python3 tools/ledger/bound_grid.py --both     # runs the chain function's reader too (one text in both files)

The rule the tables state (read_bound's docstring states it in full): the phrase gives `<`, `>`, `<=` or
`>=`; an inclusion mark makes a strict operator inclusive; a negation the grammar consumes reads the
complement; a negation marker the grammar did not consume (the closed list of _BOUND_MARKER_WORDS), a
modal, `whether or not`, `between` and a number followed by a conjunction before the phrase refuse the
print, as does a marker after the limit (a contraction written apart from its stem, `is n't`, is consumed
with the stem, and after any other word, `need n't`, is a marker; a contraction's apostrophe is a run of one to
three characters, a longer run is a marker; a capitalised word is never a contraction stem, so `the Shan t` is a
name before `t` and reads the operator while `Isn't`, `Isn t` are markers); the Format characters of Unicode are
stripped before reading, so a trailer behind one reads as it does without it; the number reader reads the limit whole
(a multiplier word part of it) or refuses it (a multiplier abbreviation after the digits, after any run of
whitespace, a signed worded number); after a whole
limit, the trailer forms of the closed list (a citation, whose designator list under the citation rule admits
no comma- or conjunction-joined member that a citation follows -- any text, of any length and any content,
that reaches a reference label: a reference word with a designator tolerant of points (`A.1`, `B.2`, `IV.`,
`3.2.1`), or an appendix word after a naming word -- none that carries a mark no designator carries -- a
symbol character of the Unicode categories Sm, Sc, So or Sk, a percent or per-mille sign, a star, a dagger, a
section or pilcrow sign, a prime, a superscript digit or sign, an ordinal indicator, a unit word of the percent
and point families, an exponent -- and none that anything other than its own list membership follows: the end
of the text, a join with another label, or a sentence mark of the closed list (a closing bracket, a final quote,
the ASCII point, comma, semicolon, colon, exclamation and question marks and the other forms of those six) keep a
member a designator (a comma followed by `and`, `&` or `or`, the Oxford comma, is a join; the point a label's own
token carries, `3b.`, `3B.`, `A3b.`, `IV.`, is its sentence point; a letter joined after a member's digits is a label's
suffix only under a plural reference word, `Tables 2 and 3B`, `columns 2a and 2b`, and under a singular one, `Table 2 and
7k.`, the member is a count with a multiplier letter, a second limit; the letter is an ASCII letter, and any other character
after a member's digits, `7\u4e07`, `7\u0392`, makes it a second limit under any reference word), and a word of any kind after it (`USD`, `years`, `MPG`,
`trades`, `bn`, `in the Appendix`, `respectively`), an opening bracket, a dash with no label, a symbol or any other
punctuation character (`#`, `@`, `&`, `/`, `\u00a7`, `\u2020`, the Po look-alikes `\u066a`, `\u204e`, `\u2e38`,
`\u2035`) make it a second limit -- a year, a column, a count of items, a level, a footnote mark, a unit word, a
sentence's punctuation, a word of the closed after-word list) leave the limit read, a first word outside that
list reads None, and any second number after the limit outside a label and outside those trailer forms -- a run
joined to it, a rate, a multiplier or power word, a range, a comma list, a number or operator phrase after any
connective, a worded number of the stated list, a fraction or Roman numeral glyph, a mixed number joined to the limit by a
fraction slash or a vulgar glyph (`5\u2077\u2044\u2088`, `5\u00bd`), a superscript or subscript digit
standing apart, a number after any punctuation or opener -- reads None. Each trailer below is `stands`, `second` (a second number),
`offlist` (a first word outside the closed list) or `negation` (a marker after the limit); the last three
are owed None.

    python3 tools/ledger/bound_grid.py --shard K/N  # the cells whose index is K modulo N (K from 0), for N
                                                    # processes side by side; the counts and mismatches of
                                                    # each shard sum to the whole grid's"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

# the operator each phrase states on its own
PHRASES = {"less than": "<", "fewer than": "<", "smaller than": "<", "below": "<", "under": "<",
           "more than": ">", "greater than": ">", "larger than": ">", "above": ">", "over": ">", "exceeds": ">",
           "at most": "<=", "up to": "<=", "at least": ">="}
SYMBOLS = {"<": "<", "<=": "<=", ">": ">", ">=": ">=", "≤": "<=", "≥": ">="}
INCLUSIVE = {"<": "<=", ">": ">=", "<=": "<=", ">=": ">="}
COMPLEMENT = {"<": ">=", ">=": "<", ">": "<=", "<=": ">"}
# the inclusion marks: before the phrase, after it
INCL_PRE = ["", "at or ", "equal to or ", "same as or "]
INCL_POST = ["", " or equal to"]
# the negation forms, each with the reading it states: `plain` (no negation), `complement` (the grammar
# consumes it) or `refuse` (a marker the grammar does not consume, a modal, `whether or not`, a range)
NEGATIONS = [
    ("", "plain"),
    ("not ", "complement"), ("no ", "complement"), ("never ", "complement"), ("cannot ", "complement"),
    ("doesn't ", "complement"), ("is not strictly ", "complement"), ("not quite ", "complement"),
    ("couldn't ", "complement"), ("weren't ", "complement"), ("has not been ", "complement"),
    ("not to ", "complement"), ("never to ", "complement"), ("not being ", "complement"),
    ("not reliably ", "complement"), ("cannot be any ", "complement"), ("no longer ", "complement"),
    ("nor ", "complement"), ("neither ", "complement"), ("not, however, ", "complement"), ("isn\u02bct ", "complement"),
    ("needn't ", "refuse"), ("not much ", "refuse"), ("not necessarily ", "refuse"), ("hardly ", "refuse"),
    ("without ", "refuse"), ("whether or not ", "refuse"), ("might not ", "refuse"), ("between 3 and ", "refuse"),
    ("3 or ", "refuse"), ("not significant, and ", "refuse"),
    # a contraction under U+2018, U+00B4, U+0060 is consumed; the markers of the closed list below, the
    # contractions written with no apostrophe, and a marker outside a bracketed group the phrase stands in refuse
    ("isn\u2018t ", "complement"), ("isn\u00b4t ", "complement"), ("isn`t ", "complement"),
    ("none ", "refuse"), ("none of the estimates ", "refuse"), ("rarely ", "refuse"), ("scarcely ", "refuse"),
    ("seldom ", "refuse"), ("unlikely to ", "refuse"), ("fails to ", "refuse"), ("unable to ", "refuse"),
    ("doesnt ", "refuse"), ("isnt ", "refuse"), ("not (", "refuse"), ("not [strictly] ", "refuse"),
    # the markers `nothing`, `nowhere`, `nobody` (and its possessive), `zero` and a bare `0`, `impossible`,
    # `refuses`, `declined`, `lacks`, `denies` refuse; a contraction under U+FF07, U+02B9, U+201B, U+02BB is
    # consumed
    ("nothing ", "refuse"), ("nowhere ", "refuse"), ("nobody ", "refuse"), ("nobody's estimate ", "refuse"),
    ("zero estimates ", "refuse"), ("0 estimates ", "refuse"), ("impossible to ", "refuse"), ("refuses to ", "refuse"),
    ("declined to ", "refuse"), ("lacks estimates ", "refuse"), ("denies being ", "refuse"),
    ("isn\uff07t ", "complement"), ("isn\u02b9t ", "complement"), ("isn\u201bt ", "complement"), ("isn\u02bbt ", "complement"),
    # the apostrophe is any one to three characters other than an ASCII letter or digit, read with no case folding:
    # U+02BD, U+02C8, U+055A, U+A78C, U+2035, U+1FBD, U+02CA, a doubled or split apostrophe, and U+0130 and U+212A
    # (glyphs that fold to ASCII letters under case folding) are consumed alike
    ("isn\u02bdt ", "complement"), ("isn\u02c8t ", "complement"), ("isn\u055at ", "complement"), ("isn\ua78ct ", "complement"),
    ("isn\u2035t ", "complement"), ("isn\u1fbdt ", "complement"), ("isn\u02cat ", "complement"),
    ("isn''t ", "complement"), ("isn 't ", "complement"), ("isn\u0130t ", "complement"), ("isn\u212at ", "complement"),
    # a space as the apostrophe: a listed stem, `n`, a space and `t` is the contraction (consumed after the grammar's
    # stems, a marker after `need`); after a word ending in `n` that is no listed stem, a space and `t` is no contraction
    # and the print reads as its operator says
    ("isn t ", "complement"), ("needn t ", "refuse"), ("needn''t ", "refuse"), ("the mean t ", "plain"), ("the Hansen t ", "plain"),
    # a contraction written apart from its stem (the stem, whitespace, `n`, up to three glyphs, `t`) is consumed with
    # the stem; the same `n't` after a word that is not one of the stems is a marker the grammar does not consume
    ("is n't ", "complement"), ("do n't ", "complement"), ("ca n\u2019t ", "complement"), ("is nt ", "complement"),
    ("need n't ", "refuse"), ("ai n't ", "refuse"),
    # the apostrophe run is one to three characters: a run of four (joined or apart from the stem) and whitespace alone
    # of four are markers, never the plain operator; a stem in capitals is a contraction; a capitalised word is never
    # a contraction stem -- `Isn't`, `Shan't`, `Isn t` are markers (refuse), `the Shan t`, `the Haven t` a name before `t`
    ("isn''''t ", "refuse"), ("is n''''t ", "refuse"), ("isn    t ", "refuse"), ("ISN'T ", "complement"), ("ISN T ", "complement"),
    ("Isn't ", "refuse"), ("Shan't ", "refuse"), ("Isn t ", "refuse"), ("the Shan t ", "plain"), ("the Haven t ", "plain"),
]
# the number forms, each with the limit it states, or None when the number reader refuses it (a form after
# which no limit stands at all, `the 0.10 level`, `$900`, is the selftest's, not the grid's)
NUMBERS = [
    ("5", 5.0), ("0.05", 0.05), (".05", 0.05), ("-0.05", -0.05), ("\u22120.05", -0.05), ("+0.05", 0.05),
    ("1,200", 1200.0), ("1 200", 1200.0), ("12 345.6", 12345.6), ("3,141", 3141.0),
    ("0,001", None), ("1,2345", None), ("1 20", None),
    ("1e-13", 1e-13), ("1e\u22125", 1e-5), ("5.e-3", 0.005), ("1e", None), ("5 e-3", None),
    ("10^-5", 1e-5), ("10^\u22125", 1e-5), ("10 ^ -5", 1e-5), ("10<sup>-5</sup>", 1e-5), ("10\u207b\u2075", 1e-5),
    ("1 \u00d7 10 \u207b\u2075", 1e-5), ("3 x 10^-4", 3e-4), ("10\u00b2", 100.0), ("10", 10.0),
    ("10e2^-5", None), ("10\u22125", None), ("10 \u22125", None), ("10 ** -5", None), ("10 to the minus seventh", None),
    ("5\u207b\u00b2", None), ("1e400", None), ("1/3", None), ("1.2.3", None), ("2-fold", None), ("2\u2013fold", None),
    ("nine", None),
    # a multiplier word is part of the limit, read whole; `squared` is refused, as is an exponent letter joined
    # to the digits whatever follows it
    ("1.2 million", 1.2e6), ("3 thousand", 3000.0), ("2 dozen", 24.0), ("10 squared", None), ("1es", None),
    # a 70-digit significand times `hundred`: the product exact, then rounded once (the exact product lies 1e-51 below
    # the midpoint of two doubles and reads the lower)
    ("11529215046068473.59999999999999999999999999999999999999999999999999999 hundred", 1152921504606847232.0),
    # a multiplier abbreviation after the digits refuses the print, never the significand; a signed worded
    # number is a limit the reader does not read
    ("1.2bn", None), ("1.2 bn", None), ("2.5B", None), ("5k", None), ("5 K", None), ("2.5 mln", None), ("1.2 MM", None),
    ("3 lakh", None), ("2 score", None), ("1.2 mio", None), ("\u2212nine", None),
    # the first word after the limit is read after any run of whitespace: two spaces, a tab, a no-break space, a
    # thin space before an abbreviation refuse alike
    ("1.7  bn", None), ("1.7\tbn", None), ("1.7\u00a0bn", None), ("1.7\u2009bn", None),
]
# the trailers, each `stands` (the limit stays read), `second` (a second number after the limit: the print
# reads None) or `negation` (a marker after the limit: the print reads None)
TRAILERS = [
    ("", "stands"), (" (Table 2)", "stands"), (" in 3 of 4 columns", "stands"), (" at the 5% level", "stands"),
    (" in 2019", "stands"), (" in column 2", "stands"), ("\u00b9", "stands"), (" [12]", "stands"), (" of the 12", "stands"),
    (" e.g. in", "stands"), (" x-axis units", "stands"), ("***", "stands"), (")", "stands"), (";", "stands"),
    (",", "stands"), (".", "stands"), ("\u201d", "stands"), ("\u2014the", "stands"), (" \u2013 the", "stands"),
    ("pp", "stands"), (" even", "stands"), ("%", "stands"), (" and significant", "stands"),
    (" but above the mean", "stands"), (" (see Table 2, column 3)", "stands"), (" in the 1990s", "stands"),
    (" per cent", "stands"), (" in Panel B", "stands"), (" (two-sided)", "stands"),
    (" and 0.01, respectively", "second"), (" and <5", "second"), (" and at most 5", "second"), (" and 0.01", "second"),
    (", below 0.01", "second"), ("; >0.01", "second"), (" and below nine", "second"), (" or 7", "second"),
    (" 20", "second"), (" \u22125", "second"), (" x 10", "second"), (" ^", "second"), (" e-3", "second"), ("-fold", "second"),
    # a rate
    (" in 20", "second"), (" per 1,000", "second"), (" out of 20", "second"), (" per 100,000", "second"),
    # a multiplier or power in words
    (" times 10^-5", "second"), (" times 10 to the -5", "second"), (" raised to -5", "second"),
    (" raised to the power -5", "second"), (" to minus 5", "second"), (" to power -5", "second"), (" squared", "second"),
    # a connective outside and / or / but, before a number, a symbol form or an operator phrase
    (" & 0.01", "second"), (" and/or 0.01", "second"), (" nor 0.01", "second"), (" plus 0.01", "second"),
    (" versus 0.10", "second"), (" vs. 0.10", "second"), (" to 0.10", "second"), (" through 0.10", "second"),
    (" while <5", "second"), (" (and <5)", "second"), (" yet above 0.01", "second"), (" whereas below 0.01", "second"),
    (" for men and 0.10 for women", "second"), (" (Table 2) and <0.01", "second"),
    # a comma list, a range, a worded number
    (", 0.01 and 0.001", "second"), (", 0.01", "second"), (" to 10 percent", "second"), (" through 10", "second"),
    (" \u00b1 1", "second"), (" and minus three", "second"), (" and a half", "second"), (" percent and <3", "second"),
    (" two-thirds", "second"),
    # a negation marker after the limit
    (" in no case", "negation"), (" in none of the specifications", "negation"), (" but not significant", "negation"),
    (" in few cases", "negation"), (" nowhere", "negation"), (" nevermore", "negation"), (" is false", "negation"),
    (" nowhere in the sample", "negation"), (" for nobody", "negation"), (" in nary a case", "negation"),
    # a second number outside the number vocabulary: `twice`, `double`, `thrice`, `a couple`, `a hundredth`, `a
    # millionth`, `a googol`, a fraction glyph, a Roman numeral glyph, an ASCII Roman numeral after `and`, a
    # hyphenated `one-millionth`; a year after `and by`; `instead of the 7`
    (" and twice that", "second"), (" and double that", "second"), (" and thrice that", "second"), (" and a couple", "second"),
    (" and a hundredth", "second"), (" and a millionth", "second"), (" and a googol", "second"), (" and \u00bd", "second"),
    (" and \u216b", "second"), (" and XII", "second"), (" and one-millionth", "second"), (" and by 2000", "second"),
    (" instead of the 7", "second"),
    # a second limit inside a citation's designator list (reference word, designator, conjunction, number,
    # reference word) refuses; a citation with a dotted letter designator, a page after a year, a list before `of`
    # or a dashed range before a reference word stands, as does a year after `by`
    (" in Table 2 and 7 in Table 3", "second"), (" in column 1 and 20 in column 2", "second"),
    (" in model 1 and 3.5 in model 2", "second"), (" in Panel A and 4 in Panel B", "second"),
    (" in columns 1-3 and 8 in column 4", "second"),
    (" (Appendix B.2)", "stands"), (" (Smith 2019, p. 4)", "stands"),
    (" in columns 1-3 in Table 2", "stands"), (" in Tables 2 and 3 in the Appendix", "second"), (" by 2000", "stands"),
    # a number after a comma in a designator list, or after a conjunction, which any reference phrase follows (a
    # preposition, `of`, an opening bracket) is a second limit: `in columns 2 and 3 of Table 1` refuses by the same
    # rule, never read as the first limit
    (" in Table 2, 7 in Table 3", "second"), (" in Table 2 and 7 from Table 3", "second"),
    (" in Table 2 and 7 of Table 3", "second"), (" in Table 2 and 7 (Table 3)", "second"),
    (" in columns 2 and 3 of Table 1", "second"),
    # a first word after the limit outside the closed after-word list refuses (multiplier spellings outside the
    # listed abbreviations refuse by this rule, not by a list)
    (" bln", "offlist"), (" bil", "offlist"), ("mrd", "offlist"), ("  bln", "offlist"), ("\tbln", "offlist"),
    ("\u00a0bln", "offlist"), ("\nbln", "offlist"),
    # a second number word of the list, singular or plural; a fullwidth or circled digit; a lowercase Roman numeral
    # after a conjunction; a word of Roman letters that is no numeral stands
    (" and nil", "second"), (" and a myriad", "second"), (" and scores", "second"), (" and \uff17", "second"),
    (" and \u2466", "second"), (" and xii", "second"), (" and civil", "stands"),
    # a word or two-word phrase of the closed after-word list stands: a listed phrase, a unit abbreviation, a count or
    # currency noun, `among`, `level`; a phrase head alone is off the list
    (" standard errors", "stands"), (" SD", "stands"), (" observations", "stands"), (" two-sided", "stands"),
    (" among women", "stands"), (" dollars", "stands"), (" level", "stands"), (" percentage of", "offlist"),
    (" MPG", "stands"), (" km", "stands"), (" trades", "stands"), ("th", "stands"), (" Kelvin", "offlist"), (" workforce", "offlist"),
    # a second limit under the citation rule: a list member before a reference phrase opened by a square or curly bracket,
    # a dash, a preposition and a bracket in either order, or an introduction of words
    (" in Table 2 and 7 [Table 3]", "second"), (" in Table 2 and 7 {Table 3}", "second"), (" in Table 2 and 7 \u2014 Table 3", "second"),
    (" in Table 2 and 17 (in Table 9)", "second"), (" in Table 2 and 17 in (Table 9)", "second"),
    (" in Table 2 and 17 as reported in Table 9", "second"),
    # a second limit carrying a mark no designator carries (a percent sign after any whitespace, a decimal and a percent
    # sign, stars, a footnote digit, an exponent, a unit word) inside a designator list is a second limit; one before a
    # reference phrase opened by an angle, fullwidth, less-than or guillemet bracket, a colon, or a dotted abbreviation
    # (`cf.`, `e.g.`, `viz.`) is a second limit; a dotted abbreviation in a citation after the limit stands
    (" in Table 2 and 7% in Table 3", "second"), (" in Table 2 and 7 % in Table 3", "second"),
    (" in Table 2 and 7.5% in Table 3", "second"), (" in Table 2 and 7*** in Table 3", "second"),
    (" in Table 2 and 7\u00b9 in Table 3", "second"), (" in Table 2 and 7e-3 in Table 3", "second"),
    (" in Table 2 and 7 percent in Table 3", "second"), (" in Table 2 and 7 pp", "second"),
    (" in Table 2 and 7 \u27e8Table 3\u27e9", "second"), (" in Table 2 and 7 \uff08Table 3\uff09", "second"),
    (" in Table 2 and 7 \uff3bTable 3\uff3d", "second"), (" in Table 2 and 7 \uff5bTable 3\uff5d", "second"),
    (" in Table 2 and 7 <Table 3>", "second"), (" in Table 2 and 7 \u00abTable 3\u00bb", "second"),
    (" in Table 2 and 7: Table 3", "second"), (" in Table 2 and 7 (cf. Table 9)", "second"),
    (" in Table 2 and 7, e.g. in Table 3", "second"), (" in Table 2 and 7 cf. Fig. 9", "second"),
    (" in Table 2 and 7, viz. Table 3", "second"),
    (" (cf. Table 9)", "stands"), (" cf. Fig. 9", "stands"), (", viz. Table 2", "stands"), (" (see, e.g., Table 2)", "stands"),
    # the citation rule: a list member that a citation follows -- a lenticular bracket (Ps), a quote and a bracket,
    # an introduction of any length, a phrase reaching the Online Appendix -- is a second limit; the same citation
    # after the limit alone stands
    (" in Table 2 and 7 \u3010Table 3\u3011", "second"), (" in Table 2 and 7 (\"Table 3\")", "second"),
    (" in Table 2 and 17 in the last column of Table 9", "second"),
    (" in Table 2 and 17 as seen in the second column of Table 2", "second"),
    (" in Table 2 and 17 as reported in the Online Appendix", "second"),
    (" in Table 2 and 17 as documented in Appendix B", "second"), (" in Table 2 and 17 in each column of Table 2", "second"),
    (" \u3010Table 3\u3011", "stands"), (" (\"Table 3\")", "stands"), (" in the last column of Table 9", "stands"),
    (" as seen in the second column of Table 2", "stands"), (" as reported in the Online Appendix", "stands"),
    (" as documented in Appendix B", "stands"), (" in each column of Table 2", "stands"),
    # the citation rule's classes by name: an opening bracket or quote of the Ps or Pi categories (an angle bracket, a
    # double angle bracket, a tortoise-shell bracket, a single guillemet, a bracket inside quotes), a punctuation mark of
    # the closed list before the reference phrase (a semicolon, a slash, an equals sign, `see:` inside a bracket), and a
    # mark of the symbol categories Sm, Sc or So or of the glyph list after the number (a fullwidth percent sign after a
    # space, an asterisk operator, a degree sign with its unit letter, a prime, a euro sign) -- each a second limit
    (" in Table 2 and 7 \u3008Table 3\u3009", "second"), (" in Table 2 and 7 \u300aTable 3\u300b", "second"),
    (" in Table 2 and 7 \u3014Table 3\u3015", "second"), (" in Table 2 and 7 \u2039Table 3\u203a", "second"),
    (" in Table 2 and 7 \"(Table 3)\"", "second"), (" in Table 2 and 7; Table 3", "second"), (" in Table 2 and 7 / Table 3", "second"),
    (" in Table 2 and 7 = Table 3", "second"), (" in Table 2 and 7 (see: Table 3)", "second"),
    (" in Table 2 and 7 \uff05 in Table 3", "second"), (" in Table 2 and 7\u2217 in Table 3", "second"),
    (" in Table 2 and 7\u00b0C in Table 3", "second"), (" in Table 2 and 7\u2032 in Table 3", "second"),
    (" in Table 2 and 7\u20ac in Table 3", "second"),
    # a Format character (U+200B, U+2060, U+FEFF, U+00AD, U+200C, U+200D) is stripped before reading: an abbreviation
    # behind one refuses as it does joined, a listed word behind one stands
    ("\u200bbn", "offlist"), ("\u2060bn", "offlist"), ("\ufeffbn", "offlist"), ("\u00adbn", "offlist"),
    ("\u200cbn", "offlist"), ("\u200dbn", "offlist"), ("\u200b percent", "stands"), (" \u200be.g. in", "stands"),
    # the label token is tolerant of points: a designator with a dotted sub-number (`A.1`, `B.2`, `3.2.1`) or a trailing
    # point (`IV.`, `B.`) is a label after a list member, and a list member after such a label carrying a mark is a second
    # limit; the same labels after the limit alone stand
    (" in Table 2 and 7 in Table A.1", "second"), (" in Table 2 and 7 (Appendix B.2)", "second"), (" in Table 2 and 7 in Table IV.", "second"),
    (" in Table 2 and 7 in Section 3.2.1", "second"), (" in Table 2 and 7 in Appendix B.", "second"), (" in Table A.1, 8\u2030", "second"),
    (" in Table A.1 and 8 in Table A.2", "second"),
    (" in Table A.1", "stands"), (" in Table IV.", "stands"), (" in Section 3.2.1", "stands"), (" in Appendix B.", "stands"),
    (" in Tables A.1 and A.2", "stands"),
    # any introduction before a label: words off every list and dotted abbreviations between a list member and the
    # label are the introduction; the same text after the limit alone stands when its first word is of the after-word
    # list (`see`, `cf.`, a bracket) and is off the list otherwise (`according`)
    (" in Table 2 and 7 (c.f. Table 9)", "second"), (" in Table 2 or 7 according to Table 3", "second"),
    (" in Table 2 and 7 see our Table 3", "second"), (" in Table 2 and 7 cf. our Table 3", "second"),
    (" in Table 2 and 7 (op. cit. Table 3)", "second"), (" in Table 2 and 7 (N.B. Table 3)", "second"),
    (" in Table 2 and 7, vid. Table 3", "second"), (" in Table 2 and 7 (q.v. Table 3)", "second"),
    (" in Table 2 and 7, resp. Table 3", "second"), (" in Table 2 and 7 ref. Table 3", "second"),
    (" in Table 2 and 7 cp. Table 3", "second"), (" in Table 2 and 7, sc. Table 3", "second"),
    (" in Table 2 and 7, esp. Table 3", "second"), (" in Table 2 and 7 ibid. Table 3", "second"),
    (" in Table 2 and 7 whatever the words before Table 3", "second"),
    (" (c.f. Table 9)", "stands"), (" see our Table 3", "stands"), (" (op. cit. Table 3)", "stands"), (" according to Table 3", "offlist"),
    # any punctuation or opener before a label: a final quote, a bullet, a middle dot, an ellipsis, `@`, a hyphen glyph,
    # a horizontal bar, `_`, a degree look-alike (a ring, an ordinal indicator, a tilde, a grave, a diaeresis, a caret)
    (" in Table 2 and 7 \u201d Table 3", "second"), (" in Table 2 and 7 \u2019 Table 3", "second"), (" in Table 2 and 7 \u00bb Table 3", "second"),
    (" in Table 2 and 7 \u2022 Table 3", "second"), (" in Table 2 and 7 \u00b7 Table 3", "second"), (" in Table 2 and 7 \u2026 Table 3", "second"),
    (" in Table 2 and 7 @ Table 3", "second"), (" in Table 2 and 7 \u2010 Table 3", "second"), (" in Table 2 and 7 \u2011 Table 3", "second"),
    (" in Table 2 and 7 \u2015 Table 3", "second"), (" in Table 2 and 7 _ Table 3", "second"), (" in Table 2 and 7 \u02da Table 3", "second"),
    (" in Table 2 and 7 \u00ba Table 3", "second"), (" in Table 2 and 7 \u02dc Table 3", "second"), (" in Table 2 and 7 ` Table 3", "second"),
    (" in Table 2 and 7 \u00a8 Table 3", "second"), (" in Table 2 and 7 ^ Table 3", "second"),
    # a mark of the Sk category or an ordinal indicator on a list member is a mark no designator carries
    (" in Table 2 and 7\u02da in Table 3", "second"), (" in Table 2 and 7\u00ba in Table 3", "second"), (" in Table 2 and 7^ in Table 3", "second"),
    (" in Tables 2 and 3\u02da", "second"),
    # a second number after the limit outside a label and outside the trailer forms, whatever punctuation or opener
    # stands before it
    (" in Tables 2 and 3 \u201d 8", "second"), (" in Tables 2 and 3 \u02da 8", "second"), (" in Tables 2 and 3 and seven", "second"),
    (" in Tables 2 and 3, \u2466", "second"), (" (Table 2) \u2015 7", "second"), (" \u2022 7", "second"), (" \u201d 7", "second"),
    # a unit, currency or count word after a list member, before its citation or with none (`USD`, `years`, `MPG`,
    # `trades`, `bn` joined, `dollars`, `firms`, `CHF`): anything after the member other than its own list membership
    # -- the end of the text, a join with another label, a sentence mark of the closed list -- makes it a second
    # limit; so does a connective (`in the sample`, `in the Appendix`, `respectively`, `and significant`) or an
    # opening bracket after the member, while a sentence mark, a closing bracket or the end leaves the list read
    (" in Table 2 and 7 USD in Table 3", "second"), (" in Table 2 and 7 years in Table 3", "second"),
    (" in Table 2 and 7 MPG in Table 3", "second"), (" in Table 2 and 7 trades in Table 3", "second"),
    (" in Table 2 and 7bn in Table 3", "second"), (" and 7 USD in Table 3", "second"),
    (" in Table 2 and 7 USD", "second"), (" in Table 2 and 7 years", "second"), (" in Table 2 and 7 CHF", "second"),
    (" in Table 2 and 7bn", "second"), (" in Table 2 and 7 dollars", "second"), (" in Table 2 and 7 firms", "second"),
    (" in Table 2 and 7 in the sample", "second"), (" in Tables 2 and 3 respectively", "second"),
    (" in Tables 2 and 3 and significant", "second"), (" in Tables 2 and 3 (2019)", "second"),
    (" in Tables 2 and 3.", "stands"), (" in Tables 2 and 3, respectively", "stands"), (" (Tables 2 and 3)", "stands"),
    (" in Tables 2 and 3; the", "stands"), (" in Tables 2 and 3\u201d", "stands"), (" in Tables 2, 3 and 4-6", "stands"),
    (" in Table 2 and 7 \u2015Table 3", "second"), (" in Table 2 and 7\u2015Table 3", "second"),
    # the sentence marks that end a membership are a closed list (the ASCII `. , ; : ! ?`, a closing bracket, a final
    # quote, and the fullwidth, small, ideographic, halfwidth, inverted, Arabic and Greek forms of those six); any other
    # punctuation character after the member (`#`, `##`, `@`, `%`, `*`, `&` with no label after it, `/`, `\\`, a
    # straight quote, `\u00a7`, `\u2020`, an ellipsis) makes it a second limit
    (" in Tables 2 and 3 \u00a7", "second"), (" in Tables 2 and 3 \u2020", "second"), (" in Tables 2 and 3 #", "second"),
    (" in Tables 2 and 3 ##", "second"), (" in Tables 2 and 3 @", "second"), (" in Tables 2 and 3 %", "second"),
    (" in Tables 2 and 3 *", "second"), (" in Tables 2 and 3 &", "second"), (" in Tables 2 and 3 /", "second"),
    (" in Tables 2 and 3 \\", "second"), (" in Tables 2 and 3 '", "second"), (" in Tables 2 and 3 \"", "second"),
    (" in Tables 2 and 3 \u2026", "second"),
    (" in Tables 2 and 3!", "stands"), (" in Tables 2 and 3?", "stands"), (" in Tables 2 and 3\u3002", "stands"),
    (" in Tables 2 and 3\uff0c", "stands"), (" in Tables 2 and 3\uff1a", "stands"), (" in Tables 2 and 3\ufe54", "stands"),
    (" in Tables 2 and 3\u00bf", "stands"), (" in Tables 2 and 3\u061f", "stands"), (" in Tables 2 and 3\u3011", "stands"),
    (" in Tables 2 and 3\u00bb", "stands"),
    # the Po look-alikes of the listed marks are no sentence mark (the Arabic percent sign, the low asterisk, the turned
    # dagger, the reversed prime, joined, after a space or before a connective), nor is a Po character standing before a
    # connective or a unit word (a bullet, `&`, the Arabic percent sign): each makes the member a second limit
    (" in Tables 2 and 3\u066a", "second"), (" in Tables 2 and 3 \u204e", "second"), (" in Tables 2 and 3\u2e38 in", "second"),
    (" in Tables 2 and 3\u2035", "second"), (" in Table 2 and 7 \u2022 years", "second"), (" in Table 2 and 7 & years", "second"),
    (" in Table 2 and 7\u066a in the sample", "second"),
    # a second number that is a trailer form of the closed list leaves the limit read: a bracketed year citation after a
    # label (beside the year, the count, the level and the bracketed list above)
    (" in Table 2 (2019)", "stands"),
    # the point a label's own token carries is its sentence point: a joined lowercase letter, a Roman numeral with the point
    (" in Tables 2 and 3b.", "stands"), (" in Tables II and IV. The", "stands"),
    # the joined letter is of either case, before and/or after the digits (`3B`, `A3b`, `A2`), its point the sentence point;
    # the same labels after the limit alone stand; a member with such a label that a citation follows is a second limit
    (" in Tables 2 and 3B", "stands"), (" in Tables 2 and 3B.", "stands"), (" in Tables 2 and A3b", "stands"),
    (" in Tables 2 and A3b.", "stands"), (" in Tables A2 and A3b.", "stands"), (" in Table 3B.", "stands"), (" in Table A3b.", "stands"),
    (" in Table 2 and 7B in Table 3", "second"), (" in Tables 3B and 7 in Table 3", "second"), (" in Tables 2 and 3 B", "second"),
    # a letter joined after a member's digits is a label's suffix only under a plural reference word, which opens a list
    # of labels; under a singular one the member is a count with a multiplier letter, a second limit, whatever the case
    (" in Table 2 and 7k.", "second"), (" in Table 2 and 7k", "second"), (" in Table 2 and 7K.", "second"), (" in Table 2 and 7K", "second"),
    (" in Table 2 and 7m.", "second"), (" in Table 2 and 7m", "second"), (" in Table 2 and 7M.", "second"), (" in Table 2 and 7M", "second"),
    (" in Table 2 and 7b.", "second"), (" in Table 2 and 7b", "second"), (" in Table 2 and 7B.", "second"), (" in Table 2 and 7B", "second"),
    (" in Table 2 and 7bn.", "second"), (" in Table 2 and 7 k.", "second"), (" in Table 2 and 7 K", "second"),
    (" in Table 2, 7k.", "second"), (" in Panel A and 7k.", "second"),
    # the rule's stated cost under a singular reference word: a label letter after the member's digits (`3b`, `2b`)
    # reads as a multiplier letter, and the member is a second limit
    (" in Table 2 and 3b", "second"), (" in column 2 and 2b", "second"),
    # under a plural reference word the lowercase letters of the multiplier abbreviations (`7m`, `7b`) are label
    # suffixes too: the rule's stated cost the other way, the list of two labels standing
    (" in Tables 2 and 7k.", "stands"), (" in Tables 2 and 7K.", "stands"), (" in Tables 2 and 7m", "stands"), (" in Tables 2 and 7b", "stands"),
    (" in columns 2a and 2b", "stands"), (" in Figs. 2 and 3b.", "stands"),
    # the label's letter is an ASCII letter: a CJK ideograph, a Greek capital or a titlecase digraph after a member's
    # digits is no label suffix, and the member is a second limit under a plural reference word too
    (" in Tables 2 and 7\u4e07", "second"), (" in Tables 2 and 7\u5104.", "second"), (" in Tables 2 and 7\u0392", "second"),
    (" in Tables 2 and 7\u01c5", "second"), (" in Table 2 and 7\u4e07", "second"),
    # the Oxford comma is a join of the list; a member after it is tested as any other (a citation after it refuses)
    (" in Tables 2, 3, and 4", "stands"), (" in Tables 2, 3, or 4", "stands"), (" in Tables 2, 3, and 7 in Table 9", "second"),
    # a superscript or subscript digit standing apart (after a connective or whitespace) is a second number
    (" in Table 2 and \u2087 in Table 3", "second"), (" and \u00b3", "second"), (" in Table 2 \u00b9", "second"),
    # a mixed number joined to the limit by a fraction slash (U+2044, U+2215), by `/` with sub/superscript digits, or by
    # a vulgar fraction glyph is a second number
    ("\u2077\u2044\u2088", "second"), (" \u2077\u2044\u2088", "second"), ("\u2077\u2215\u2088", "second"), ("\u2077/\u2088", "second"),
    ("\u00bd", "second"),
    # the rule's stated cost: a bracketed citation after the last member, a reference phrase after it
    (" in Tables 2 and 3 (Smith 2019)", "second"), (" in Tables 2 and 3 of Appendix B.2", "second"),
]


def _distinct(name, table):
    """The table with every text once: a text listed twice is refused at load, so every cell of the grid is a
    distinct print, counted once (size) and read once (run)."""
    seen = {}
    for text, kind in table:
        if text in seen:
            raise SystemExit("bound_grid.py: %s lists %r twice (%r and %r)" % (name, text, seen[text], kind))
        seen[text] = kind
    return table


NEGATIONS = _distinct("NEGATIONS", NEGATIONS)
NUMBERS = _distinct("NUMBERS", NUMBERS)
TRAILERS = _distinct("TRAILERS", TRAILERS)
SUPERSCRIPTS = "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079"
FORMAT_CHARACTERS = "\u200b\u2060\ufeff\u00ad\u200c\u200d"


def joins(num, trailer):
    """Whether the trailer would continue the number form's own token, so that the composed text is
    another number form, not the product cell: a superscript trailer after `10` or after a superscript
    (`10\u00b9` is a power), a joined word after a number form ending in a letter (`1epp`, `millionpp`,
    `squaredpp`, `ninepp`), the Format characters the reader strips looked through. Those cells are
    left out."""
    trailer = trailer.lstrip(FORMAT_CHARACTERS)
    if trailer[:1] in SUPERSCRIPTS and (num.endswith("10") or num[-1] in SUPERSCRIPTS):
        return True
    if trailer[:1].isalpha() and num[-1].isalpha():
        return True
    return False


def pairs():
    """The distinct (number form, trailer) pairs of the grid, in the tables' order: the joined pairs left out
    (joins), and a pair whose composed text repeats an earlier pair's (`5` + ` e-3` and `5 e-3` + ``: one print,
    one cell) listed once, under the first pair -- the two are owed the same reading, which is asserted, so the
    cell's owed reading does not depend on which pair names it. Each pair is (num, value, trailer, trailer_kind)."""
    out = []
    seen = {}
    for num, value in NUMBERS:
        for trailer, trailer_kind in TRAILERS:
            if joins(num, trailer):
                continue
            text = num + trailer
            key = None if (value is None or trailer_kind != "stands") else value
            if text in seen:
                if seen[text] != key:
                    raise SystemExit("bound_grid.py: %r is composed twice with different owed readings" % text)
                continue
            seen[text] = key
            out.append((num, value, trailer, trailer_kind))
    return out


PAIRS = None  # filled on first use (pairs())


def _pairs():
    global PAIRS
    if PAIRS is None:
        PAIRS = pairs()
    return PAIRS


def owed(op, neg_kind, inclusive, value, trailer_kind):
    """The reading a cell is owed, from the tables alone."""
    if neg_kind == "refuse" or value is None or trailer_kind != "stands":
        return None
    if inclusive:
        op = INCLUSIVE[op]
    if neg_kind == "complement":
        op = COMPLEMENT[op]
    return (op, value)


def cells():
    """Every cell of the grid in a fixed order, as (text, owed reading); the cells are distinct texts (pairs)."""
    ps = _pairs()
    for phrase, op in PHRASES.items():
        for neg, neg_kind in NEGATIONS:
            for pre in INCL_PRE:
                for post in INCL_POST:
                    for num, value, trailer, trailer_kind in ps:
                        yield (neg + pre + phrase + post + " " + num + trailer,
                               owed(op, neg_kind, bool(pre or post), value, trailer_kind))
    for sym, op in SYMBOLS.items():
        for num, value, trailer, trailer_kind in ps:
            yield (sym + num + trailer, owed(op, "plain", False, value, trailer_kind))


def size():
    """The number of distinct cells: the product over the distinct (number form, trailer) pairs (pairs: the
    joined pairs and the repeated composed texts left out)."""
    return (len(PHRASES) * len(NEGATIONS) * len(INCL_PRE) * len(INCL_POST) + len(SYMBOLS)) * len(_pairs())


def run(readers, stride=1, shard=(0, 1)):
    """(cells read, mismatches) over every stride-th cell of the shard -- the cells whose index is `shard[0]`
    modulo `shard[1]` -- in the grid's order; a mismatch is (text, owed, got, reader name)."""
    n = 0
    bad = []
    k, nshards = shard
    for i, (text, want) in enumerate(cells()):
        if i % nshards != k or (i // nshards) % stride:
            continue
        n += 1
        for name, reader in readers:
            got = reader(text)
            if got != want:
                bad.append((text, want, got, name))
    return n, bad


def main(argv):
    if "--help" in argv or "-h" in argv:
        print("usage: bound_grid.py [--stride N] [--both] [--shard K/N]   (the full grid without arguments)")
        return 0
    import ledger_validate
    import gen_database_md
    stride = 1
    if "--stride" in argv:
        stride = int(argv[argv.index("--stride") + 1])
    readers = [("ledger_validate", ledger_validate.read_bound)]
    if "--both" in argv:
        readers.append(("gen_database_md", gen_database_md.read_bound))
    shard = (0, 1)
    if "--shard" in argv:
        k, nshards = argv[argv.index("--shard") + 1].split("/")
        shard = (int(k), int(nshards))
        if not 0 <= shard[0] < shard[1]:
            raise SystemExit("--shard K/N takes 0 <= K < N")
    n, bad = run(readers, stride, shard)
    for text, want, got, name in bad[:200]:
        print("MISMATCH %s: %r -> %r (owed %r)" % (name, text, got, want))
    print("bound grid: %d cells (%d in the grid, stride %d, shard %d/%d), %d mismatches"
          % (n, size(), stride, shard[0], shard[1], len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
