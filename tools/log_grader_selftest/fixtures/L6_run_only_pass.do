* SPDX-License-Identifier: MIT
* Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
* parent leg (the do-file beside the log): its one statement runs the child, whose lines `run` does not echo
run "child_leg.do"
capture log close
