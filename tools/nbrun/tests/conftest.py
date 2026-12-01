# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Anthropic, PBC. Created by Matthew D. Schwartz; code written by Claude (Anthropic) under his supervision. See NOTICE and LICENSE at the repository root.
"""Shared helpers: the runner is imported from the tool directory above this
one; every notebook is synthetic, written by the test into its tmp_path (no
article content, no deposit file, no recorded output of any real notebook)."""
import importlib.util
import json
import os

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL_DIR = os.path.dirname(HERE)
NBRUN_PY = os.path.join(TOOL_DIR, "nbrun.py")


def load_nbrun():
    if not os.path.exists(NBRUN_PY):
        raise ImportError("tools/nbrun/nbrun.py is absent")
    spec = importlib.util.spec_from_file_location("nbrun", NBRUN_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def nbrun():
    return load_nbrun()


def code(src, **meta):
    return {"cell_type": "code", "execution_count": None, "metadata": meta,
            "source": src, "outputs": []}


def markdown(src):
    return {"cell_type": "markdown", "metadata": {}, "source": src}


def raw(src):
    return {"cell_type": "raw", "metadata": {}, "source": src}


def notebook(cells, nbformat=4, nbformat_minor=5, metadata=None):
    """metadata=None writes the python kernelspec / language_info pair a
    python notebook carries; a dict is written as given (a synthetic kernel
    of another language, or {}); the string "absent" writes no metadata key."""
    meta = {"kernelspec": {"name": "python3", "display_name": "Python 3",
                           "language": "python"},
            "language_info": {"name": "python"}}
    if metadata is not None:
        meta = metadata
    nb = {"cells": cells, "metadata": meta, "nbformat": nbformat,
          "nbformat_minor": nbformat_minor}
    if metadata == "absent":
        del nb["metadata"]
    return nb


def write_nb(path, cells, **kw):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(notebook(cells, **kw), fh, indent=1)
    return path


def read_log(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]
