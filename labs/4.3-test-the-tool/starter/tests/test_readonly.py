"""Read only: the tool never modifies its input, on disk or in memory.

Acceptance criterion: every test here fails on at least one planted defect.
Each docstring names the defect. Plant it, watch the test go red, then undo it.
"""

import hashlib

import numpy as np
import pytest

# TODO(human): point this at your Assistant's modules.
from spudship_assistant import read_las, run_qc


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_file_on_disk_is_unchanged(clean_las):
    """Red on: a reader that writes the file back (e.g. "cleaned" nulls saved in place).

    Worked example: this one is written for you.
    """
    before = sha256(clean_las)
    run_qc(read_las(clean_las))
    assert sha256(clean_las) == before


def test_log_in_memory_is_unchanged(clean_las):
    """Red on: run_qc filling nulls in place, e.g. values[np.isnan(values)] = 0."""
    log = read_las(clean_las)
    before = {name: np.copy(curve.values) for name, curve in log.curves.items()}
    run_qc(log)
    # TODO(human): assert every curve's values equal `before`, NaN included
    # (np.array_equal(..., equal_nan=True)).
    pytest.fail("TODO(human): write the assertion")
