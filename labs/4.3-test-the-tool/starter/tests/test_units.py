"""Units and depth: nothing converted silently, nothing invented.

Acceptance criterion: every test here fails on at least one planted defect.
Each docstring names the defect. Plant it, watch the test go red, then undo it.

Fixture facts (data/samples/kgs/1032645681.las): depth in FT from 3400 to 4720,
GR has no unit, CN and CD are in PU, permanent datum PDAT is UNK.
"""

import pytest

# TODO(human): point this at your Assistant's modules.
from spudship_assistant import read_las, run_qc

FT = 0.3048  # m per ft


def test_missing_unit_is_never_invented(clean_las):
    """Red on: a reader that fills a default unit (e.g. GR -> "gAPI") when the header has none.

    Worked example: this one is written for you.
    """
    log = read_las(clean_las)
    assert log.curves["GR"].unit is None
    assert log.curves["CN"].unit == "PU"


def test_removed_unit_is_flagged(planted):
    """Red on: plant_defect.py unit-removed (CN loses "PU")."""
    log = read_las(planted("unit-removed"))
    findings = run_qc(log)
    # TODO(human): assert CN's unit is None and that QC reports a missing-unit
    # finding on CN.
    pytest.fail("TODO(human): write the assertion")


def test_depth_is_stored_in_metres(clean_las):
    """Red on: the ft -> m conversion removed from your reader."""
    log = read_las(clean_las)
    # TODO(human): assert the first and last depths are 3400 and 4720 ft in metres
    # (pytest.approx), and that the source unit "FT" is kept.
    pytest.fail("TODO(human): write the assertion")


def test_flipped_depth_is_flagged(planted):
    """Red on: plant_defect.py flipped-depth (10 samples near 4060 ft in reverse order)."""
    findings = run_qc(read_las(planted("flipped-depth")))
    # TODO(human): assert QC reports a depth-monotonic finding whose top_m/base_m
    # include the flipped interval.
    pytest.fail("TODO(human): write the assertion")


def test_depth_reference_is_never_invented(clean_las):
    """Red on: a reader that defaults the depth reference to "KB" when PDAT is UNK."""
    log = read_las(clean_las)
    findings = run_qc(log)
    # TODO(human): assert the depth reference is "unknown" and that QC reports it.
    pytest.fail("TODO(human): write the assertion")
