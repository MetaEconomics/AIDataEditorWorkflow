# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""tools.verify -- the verify library that verify scripts import (verify_lib.py is the module; the
functions are re-exported here so that `from tools.verify import verify_cell` reads as the spec). The
package imports without the ledger validator (the clock, the log writer, the pin and `verify_require`
need none); every leg call loads it from the checkout VERIFY_LIB names and stops by name
(VERIFY-LIBRARY-MISSING) where there is none."""
from . import verify_lib as _lib
from .verify_lib import (  # noqa: F401
    Cell, LedgerRefused, PinInvalid, verify_require, verify_read_cells, verify_printed, verify_bound, verify_mc,
    verify_compare, verify_cell, verify_na, verify_verdict, verify_pin, verify_emit, verify_outfile, verify_utc,
    verify_smoke, smoke_line, vfy_rel, parse_verify_line, cell_line, STATUSES, LINE_MARKS, COMPARE_LEGS, NUMERIC_LEGS, CLASS_ALIASES,
    LIBRARY_MISSING, PIN_INVALID, REQUIRE_EXIT, PIN_MARKS, PIN_STATUS, TOKEN_ESCAPED, TOKEN_WHITESPACE)

__all__ = ["Cell", "LedgerRefused", "PinInvalid", "verify_require", "verify_read_cells", "verify_printed",
           "verify_bound", "verify_mc", "verify_compare", "verify_cell", "verify_na", "verify_verdict", "verify_pin",
           "verify_emit", "verify_outfile", "verify_utc", "verify_smoke", "smoke_line", "vfy_rel", "parse_verify_line",
           "cell_line", "STATUSES",
           "LINE_MARKS", "NA_REASONS", "COMPARE_LEGS", "NUMERIC_LEGS", "CLASS_ALIASES", "LIBRARY_MISSING",
           "PIN_INVALID", "REQUIRE_EXIT", "PIN_MARKS", "PIN_STATUS", "TOKEN_ESCAPED", "TOKEN_WHITESPACE"]


def __getattr__(name):
    # NA_REASONS reads the validator's vocabulary, so it is built when first asked for
    if name == "NA_REASONS":
        return _lib.NA_REASONS
    raise AttributeError("module %r has no attribute %r" % (__name__, name))
