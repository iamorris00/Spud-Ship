"""Missing-log model (lab 4.2): by-well calibration, bands, physical bounds, refusal outside the domain.

Synthetic wells built from a simple rock model so the test is fast and needs no download;
the real FORCE 2020 numbers come from site/scripts/missing_log_experiment.py.
"""
import numpy as np
import pytest

pytest.importorskip("sklearn")

from spudship_assistant.missing_log import BOUNDS, MissingLogModel, OutOfDomainError, score  # noqa: E402

UNITS = {"GR": "gAPI", "NPHI": "m3/m3", "RDEP": "ohm.m", "DTC": "us/ft", "RHOB": "g/cm3"}


def well(seed, n=1500):
    """Shaly sand: density and sonic from porosity and shale volume, with noise and a per-well shift."""
    rng = np.random.default_rng(seed)
    vsh, phi = rng.uniform(0, 1, n), rng.uniform(0.03, 0.33, n)
    shift = rng.normal(0, 0.01)
    return {
        "GR": 20 + 110 * vsh + rng.normal(0, 4, n),
        "NPHI": phi + 0.15 * vsh + rng.normal(0, 0.01, n),
        "RDEP": 10 ** (1.2 - 2 * vsh * phi + rng.normal(0, 0.1, n)),
        "DTC": 55.5 + 133.5 * phi + 25 * vsh + rng.normal(0, 2, n),
        "RHOB": 2.65 - 1.65 * phi + 0.03 * vsh + shift + rng.normal(0, 0.02, n),
    }


@pytest.fixture(scope="module")
def model():
    wells = [well(s) for s in range(10)]
    pooled = {k: np.concatenate([w[k] for w in wells]) for k in wells[0]}
    groups = np.repeat(np.arange(10), 1500)
    return MissingLogModel.fit("RHOB", pooled, groups, UNITS, "test-rhob", "synthetic shaly sand", seed=0)


def test_unseen_well_error_band_and_bounds(model):
    w = well(99)
    p = model.predict(w, UNITS)
    s = score(w["RHOB"], p.p10, p.p50, p.p90, tolerance=0.05)
    assert s["mae"] < 0.05
    assert 0.7 <= s["coverage_p10_p90"] <= 0.95
    assert np.all(p.p10 <= p.p50) and np.all(p.p50 <= p.p90)
    lo, hi = BOUNDS["RHOB"]
    assert np.nanmin(p.p10) >= lo and np.nanmax(p.p90) <= hi
    assert p.applicability.status == "ok"


def test_calibration_is_on_wells_not_rows(model):
    # conformal widening comes from held-out wells, so it reflects the per-well shift
    assert np.isfinite(model.conformal_q)  # may be slightly negative: CQR can also narrow an over-wide band
    assert model.domain.n_wells == 10


def test_out_of_bounds_predictions_are_clipped_and_counted(model):
    wide = MissingLogModel(model.target, model.domain, model.models, conformal_q=5.0)
    p = wide.predict(well(98), UNITS)
    lo, hi = BOUNDS["RHOB"]
    assert p.n_clipped > 0
    assert np.nanmin(p.p10) == lo and np.nanmax(p.p90) == hi


def test_null_input_gives_null_prediction_not_zero(model):
    w = well(97)
    w["DTC"][:10] = np.nan
    p = model.predict(w, UNITS)
    assert np.isnan(p.p50[:10]).all()
    assert not np.isnan(p.p50[10:]).any()


def test_out_of_domain_well_raises_and_predicts_nothing(model):
    w = well(96)
    w["GR"] = w["GR"] + 250
    with pytest.raises(OutOfDomainError) as e:
        model.predict(w, UNITS)
    assert e.value.applicability.status == "refuse"
    assert any(r.curve == "GR" for r in e.value.applicability.reasons)


def test_too_few_wells_to_calibrate():
    w = well(0)
    with pytest.raises(ValueError):
        MissingLogModel.fit("RHOB", w, np.zeros(1500), UNITS, "x", "one well")
