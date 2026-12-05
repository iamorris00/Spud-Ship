"""Tests for spudship_assistant.forecast (lab 5.1). Synthetic series with a known truth, plus the real SQLite when present."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from spudship_assistant import forecast as fc

DB = Path(__file__).resolve().parents[2] / "site" / "public" / "data" / "anp-production" / "production.sqlite"


def synthetic(n=84, qi=100.0, di=0.05, b=0.8, noise=0.0, shut_in=(), seed=1, well="W") -> fc.Series:
    rng = np.random.default_rng(seed)
    t = np.arange(n, dtype=float)
    q = fc.arps_rate(qi, di, b, t) * np.exp(rng.normal(0, noise, n))
    producing = np.ones(n, bool)
    for i in shut_in:
        q[i], producing[i] = 0.0, False
    return fc.Series(well, 24000 + np.arange(n), q, producing)


def test_arps_fit_recovers_a_noise_free_hyperbolic():
    t = np.arange(36, dtype=float)
    q = fc.arps_rate(100.0, 0.05, 0.8, t)
    f = fc.fit_arps(t, q)
    ahead = np.arange(36, 48, dtype=float)
    err = np.abs(fc.arps_rate(f["qi"], f["di"], f["b"], ahead) / fc.arps_rate(100.0, 0.05, 0.8, ahead) - 1)
    assert err.max() < 0.03


def test_fitting_through_shut_in_months_biases_the_forecast_low():
    shut = (60, 61, 62, 70, 71, 75, 76)
    s = synthetic(n=84, shut_in=shut)
    T = int(s.month[-1])
    truth = fc.arps_rate(100.0, 0.05, 0.8, np.arange(84, 96, dtype=float))
    rng = np.random.default_rng(0)
    good = np.exp(fc.forecast_arps(s, T, rng, n_boot=10)[1])
    bad = np.exp(fc.forecast_arps(s, T, rng, exclude_shut_ins=False)[1])
    assert np.median(np.abs(good / truth - 1)) < 0.03
    assert np.median(bad / truth - 1) < -0.10  # the zeros drag the curve down


def test_producing_mask_unknown_hours_never_mean_shut_in():
    q = np.array([5.0, 0.0, 5.0, 5.0])
    hours = np.array([np.nan, np.nan, 100.0, 700.0])
    days = np.array([30.0, 30.0, 30.0, 30.0])
    assert fc.producing_mask(q, hours, days).tolist() == [True, False, False, True]


def test_split_is_by_well_and_complete():
    wells = [synthetic(well=f"W{i}") for i in range(20)]
    a, b, c = fc.split_wells(wells, n_train=10, n_cal=4)
    ids = [s.well_id for s in a + b + c]
    assert sorted(ids) == sorted(s.well_id for s in wells) and len(set(ids)) == 20
    assert (len(a), len(b), len(c)) == (10, 4, 6)


def test_stat_forecast_never_sees_the_future():
    s = synthetic(noise=0.1)
    T = int(s.month[60])
    before = fc.forecast_stat(s, T)
    s2 = synthetic(noise=0.1)
    s2.q[61:] *= 50.0  # change everything after the origin
    np.testing.assert_allclose(fc.forecast_stat(s2, T), before)
    rng = np.random.default_rng(3)
    a = fc.forecast_arps(s, T, np.random.default_rng(3), n_boot=10)
    b = fc.forecast_arps(s2, T, np.random.default_rng(3), n_boot=10)
    np.testing.assert_allclose(a, b)
    assert rng is not None


def test_conformal_widening_reaches_the_target_on_calibration_points():
    rng = np.random.default_rng(0)
    n = 4000
    h = rng.integers(1, fc.HORIZON + 1, n)
    y = rng.normal(0, 0.3, n)
    cal = {"h": h, "y": y, "lo": np.full(n, -0.1), "hi": np.full(n, 0.1)}  # a band far too narrow
    q = fc.conformal_widen(cal)
    wide = fc.widen(cal, q)
    cover = ((wide["y"] >= wide["lo"]) & (wide["y"] <= wide["hi"])).mean()
    assert 0.78 <= cover <= 0.83


def test_stat_bands_cover_about_as_often_as_they_claim_on_noisy_data():
    wells = [synthetic(n=96, noise=0.25, seed=i, well=f"W{i}", di=0.01) for i in range(12)]
    rec = fc.backtest(wells, ml=None, step=6, n_boot=10)["stat"]
    cov = fc.score(rec)["coverage"]
    assert 0.65 <= cov <= 0.95, cov


@pytest.mark.skipif(not DB.exists(), reason="lab 5.1 SQLite not built")
def test_real_database_loads_and_shut_ins_are_found():
    series = fc.load_series(DB)
    assert len(series) == 100
    assert sum(int((~s.producing).sum()) for s in series) > 1000
    assert all(np.all(np.diff(s.month) > 0) for s in series)


@pytest.mark.skipif(not DB.exists(), reason="lab 5.1 SQLite not built")
def test_real_backtest_scores_are_sane_without_ml():
    series = fc.load_series(DB)[:8]
    rec = fc.backtest(series, ml=None, step=12, n_boot=8)
    for name in ("arps", "stat"):
        sc = fc.score(rec[name])
        assert sc["n"] > 100 and 0.2 < sc["coverage"] <= 1.0
        assert np.all(rec[name]["lo"] <= rec[name]["p50"] + 1e-9) and np.all(rec[name]["p50"] <= rec[name]["hi"] + 1e-9)


def test_ml_quantiles_are_ordered():
    pytest.importorskip("sklearn")
    wells = [synthetic(n=96, noise=0.1, seed=i, well=f"W{i}", di=0.02) for i in range(6)]
    ml = fc.MLQuantiles().fit(wells)
    out = ml.predict(wells[0], int(wells[0].month[70]))
    assert out.shape == (3, fc.HORIZON)
    assert np.all(out[0] <= out[1]) and np.all(out[1] <= out[2])
