"""Physical bounds: the QC flags values no rock can produce, and only those.

Acceptance criterion: every test here fails on at least one planted defect.
Each docstring names the defect. Plant it, watch the test go red, then undo it.

Fixture facts (data/samples/kgs/1032645681.las): depth 3400-4720 ft, GR has
NO unit in the header and reads 21-302 (a real reading, not a defect), 40 GR nulls.
"""

import pytest

# TODO(human): point this at your Assistant's modules.
from spudship_assistant import read_las, run_qc

FT = 0.3048  # m per ft


def test_negative_gr_is_flagged(planted):
    """Red on: plant_defect.py negative-gr (GR = -25 from 3400 to 3404.5 ft)."""
    findings = run_qc(read_las(planted("negative-gr")))
    on_gr = [f for f in findings if f.curve == "GR"]
    # TODO(human): assert there is a physical-bounds finding on GR,
    # that its count is the 10 planted samples, and that top_m/base_m
    # cover 3400-3404.5 ft converted to metres (pytest.approx).
    pytest.fail("TODO(human): write the assertion")


def test_clean_fixture_has_no_negative_gr_finding(clean_las):
    """Red on: the GR bounds comparison flipped in your QC code (flags GR >= 0, not GR < 0).

    A test that only asks "was something flagged?" passes when the QC flags every sample.
    """
    findings = run_qc(read_las(clean_las))
    # TODO(human): assert no physical-bounds finding on GR in the clean file
    # says the values are below zero.
    pytest.fail("TODO(human): write the assertion")


def test_bounds_do_not_assume_a_unit(clean_las):
    """Red on: a QC that applies gAPI limits to a curve whose unit is None.

    GR here has no unit and peaks at 302. GR >= 0 holds in any unit; an upper
    limit in gAPI does not. Decide in your spec what the QC must do when the unit
    is None, then assert it.
    """
    log = read_las(clean_las)
    findings = run_qc(log)
    # TODO(human): assert log.curves["GR"].unit is None, and that no finding on GR
    # calls the 302 reading out of bounds in gAPI.
    pytest.fail("TODO(human): write the assertion")
