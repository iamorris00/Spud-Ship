"""Drift: hand-checked statistics, the status rules and the command line."""
import dataclasses
import json
import math

import numpy as np
import pytest

from conftest import FIXTURES, FORGE, KGS
from spudship_assistant import drift
from spudship_assistant.ingest import Curve, read_las

SYNTH_A = FIXTURES / "synth_a_spikes_gap.las"
SYNTH_B = FIXTURES / "synth_b_units.las"


def _log_with(log, **curves):
    """A copy of `log` with some curves replaced (values, unit)."""
    new = dict(log.curves)
    for name, (values, unit) in curves.items():
        new[name] = Curve(name, unit, "", np.asarray(values, dtype=float))
    return dataclasses.replace(log, curves=new)


@pytest.fixture(scope="module")
def domain():
    return drift.build_domain([read_las(SYNTH_A)], name="synth-a")


# --- the statistics, against numbers worked out by hand ---------------------------------------
def test_psi_one_decile_shift_by_hand():
    # Domain 0..999: decile edges 99.9, 199.8, ... 899.1, so each of the 10 bins holds 0.1.
    # New 100..1099: bin 0 is empty (-> 1e-4), bins 1-8 hold 100 values (0.1), the open top bin
    # holds 900..1099 = 200 values (0.2).
    ref = np.arange(1000.0)
    new = np.arange(100.0, 1100.0)
    edges = drift._bin_edges(ref)
    assert len(edges) == 9
    p_ref, p_new = drift._bin_fractions(ref, edges), drift._bin_fractions(new, edges)
    np.testing.assert_allclose(p_ref, 0.1)
    np.testing.assert_allclose(p_new, [0, .1, .1, .1, .1, .1, .1, .1, .1, .2])
    eps = 1e-4
    expected = (eps - 0.1) * math.log(eps / 0.1) + (0.2 - 0.1) * math.log(0.2 / 0.1)
    assert expected == pytest.approx(0.7594, abs=1e-3)       # the number worked out on paper
    assert drift.psi(p_ref, p_new) == pytest.approx(expected, abs=1e-9)


def test_psi_identical_is_zero():
    ref = np.random.default_rng(1).normal(size=2000)
    e = drift._bin_edges(ref)
    assert drift.psi(drift._bin_fractions(ref, e), drift._bin_fractions(ref, e)) == 0.0


def test_ks_one_decile_shift_by_hand():
    # CDFs of 0..999 and 100..1099 differ by at most 100/1000 = 0.1.
    ref = np.arange(1000.0)
    sketch = np.quantile(ref, np.linspace(0, 1, drift.SKETCH_POINTS))
    assert drift.ks_distance(sketch, np.arange(100.0, 1100.0)) == pytest.approx(0.1, abs=0.005)
    assert drift.ks_distance(sketch, ref) < 0.005            # same data: only sketch resolution
    assert drift.ks_distance(sketch, ref + 5000) == pytest.approx(1.0)  # no overlap at all


def test_bins_handle_ties_and_flat_curves():
    flat = np.full(500, 2.5)
    assert len(drift._bin_edges(flat)) == 1                  # all deciles equal: one edge
    p = drift._bin_fractions(flat, drift._bin_edges(flat))
    assert p.sum() == pytest.approx(1.0)


# --- the report ---------------------------------------------------------------------------------
def test_same_well_is_ok(domain):
    rep = drift.check_drift(read_las(SYNTH_A), domain)
    assert rep["status"] == "ok"
    assert {r["curve"] for r in rep["curves"]} == {"GR", "RHOB", "NPHI", "RT"}
    assert all(r["psi"] == 0 and r["ks"] < 0.01 for r in rep["curves"])
    assert rep["domain"]["id"] == domain["id"]


def test_shifted_curve_alerts_and_only_that_curve(domain):
    log = read_las(SYNTH_A)
    shifted = _log_with(log, GR=(log.curves["GR"].values * 1.5 + 40, "GAPI"))
    rep = drift.check_drift(shifted, domain)
    rows = {r["curve"]: r for r in rep["curves"]}
    assert rep["status"] == "alert"
    assert rows["GR"]["status"] == "alert" and rows["GR"]["psi"] > drift.PSI_ALERT
    assert rows["GR"]["median_new"] > rows["GR"]["median_domain"]
    assert all(rows[c]["status"] == "ok" for c in ("RHOB", "NPHI", "RT"))


def test_small_shift_warns_not_alerts(domain):
    log = read_las(SYNTH_A)
    gr = log.curves["GR"].values
    rep = drift.check_drift(_log_with(log, GR=(gr + 0.12 * np.nanstd(gr), "GAPI")), domain)
    row = next(r for r in rep["curves"] if r["curve"] == "GR")
    assert row["status"] == "warn", row
    assert rep["status"] == "warn"


def test_unit_mismatch_is_alert_and_not_compared():
    rep = drift.check_drift(read_las(SYNTH_B), drift.build_domain([read_las(SYNTH_A)]))
    nphi = next(r for r in rep["curves"] if r["curve"] == "NPHI")   # V/V in domain, % in synth_b
    assert nphi["status"] == "alert" and nphi["psi"] is None
    assert "unit mismatch" in nphi["reasons"][0]
    assert rep["status"] == "alert"


def test_missing_unit_on_one_side_warns():
    rep = drift.check_drift(read_las(KGS), drift.build_domain([read_las(SYNTH_A)]))
    gr = rep["curves"][0]
    assert gr["curve"] == "GR" and gr["unit_new"] is None and gr["unit_domain"] == "GAPI"
    assert any("unit missing" in r for r in gr["reasons"])
    assert gr["status"] != "ok"
    assert set(rep["summary"]["not_in_domain"]) == {"CN", "CD"}


def test_no_matching_curve_is_unassessed_not_ok(domain):
    rep = drift.check_drift(read_las(FORGE), domain)
    assert rep["status"] == "unassessed"
    assert rep["curves"] == [] and "TNPH" in rep["summary"]["not_in_domain"]
    assert "not a pass" in drift.to_markdown(rep)


def test_too_few_samples_is_insufficient_data(domain):
    log = read_las(SYNTH_A)
    few = _log_with(log, GR=(log.curves["GR"].values[:50], "GAPI"))
    row = next(r for r in drift.check_drift(few, domain)["curves"] if r["curve"] == "GR")
    assert row["status"] == "insufficient_data" and row["psi"] is None


def test_nulls_are_dropped_not_zeroed(domain):
    log = read_las(SYNTH_A)
    gr = log.curves["GR"].values.copy()
    gr[:300] = np.nan                      # half the well is null
    rep = drift.check_drift(_log_with(log, GR=(gr, "GAPI")), domain)
    row = next(r for r in rep["curves"] if r["curve"] == "GR")
    assert row["n_new"] == 300
    assert row["median_new"] == pytest.approx(float(np.median(gr[300:])), rel=1e-5)


def test_build_domain_refuses_unit_conflict():
    with pytest.raises(ValueError, match="NPHI"):
        drift.build_domain([read_las(SYNTH_A), read_las(SYNTH_B)])


def test_domain_roundtrip_and_tamper_detection(domain, tmp_path):
    path = tmp_path / "d.json"
    path.write_text(json.dumps(domain))
    assert drift.load_domain(path)["id"] == domain["id"]
    tampered = json.loads(path.read_text())
    tampered["curves"]["GR"]["median"] = 1.0
    path.write_text(json.dumps(tampered))
    with pytest.raises(ValueError, match="id does not match"):
        drift.load_domain(path)


def test_report_is_json_safe_and_markdown_has_the_essentials(domain):
    rep = drift.check_drift(read_las(SYNTH_B), domain)
    json.dumps(rep, allow_nan=False)                  # no NaN/inf anywhere
    md = drift.to_markdown(rep)
    assert md.startswith("# Drift report") and "**Status: ALERT**" in md
    assert domain["id"] in md and "unit mismatch" in md


def test_source_file_is_not_touched(domain):
    before = SYNTH_A.read_bytes()
    drift.check_drift(read_las(SYNTH_A), domain)
    assert SYNTH_A.read_bytes() == before


# --- command line -----------------------------------------------------------------------------
def test_cli_build_and_report(tmp_path, capsys):
    out = tmp_path / "dom.json"
    assert drift.main(["build-domain", str(SYNTH_A), "-o", str(out), "--name", "t"]) == 0
    capsys.readouterr()
    assert drift.main(["report", str(SYNTH_A), "--domain", str(out), "--json",
                       "--fail-on", "warn"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "ok"
    assert drift.main(["report", str(SYNTH_B), "--domain", str(out), "--fail-on", "alert"]) == 1
    assert "ALERT" in capsys.readouterr().out
    assert drift.main(["report", str(FORGE), "--domain", str(out),
                       "--fail-on", "unassessed"]) == 1
    # an unassessed well must also fail the warn and alert gates
    for gate in ("warn", "alert"):
        assert drift.main(["report", str(FORGE), "--domain", str(out), "--fail-on", gate]) == 1
