"""Tests for events.py on a tiny synthetic fixture (no 3W download needed). Needs pandas: uv run --with pandas."""
import numpy as np
import pandas as pd
import pytest

from spudship_assistant import events as ev

N = 300          # minutes
ONSET = 200      # a pressure drift starts here
LABEL = 240      # the operator labels it 40 minutes later


def make_minutes(seed=0, drift=True) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=N, freq="60s")
    df = pd.DataFrame({
        "P-TPT": 17.5e6 + rng.normal(0, 2e5, N),     # Pa
        "T-TPT": 80.0 + rng.normal(0, 0.3, N),       # degC
        "P-PDG": 33e6 + rng.normal(0, 1e5, N),       # Pa
    }, index=idx)
    if drift:
        df.loc[df.index[ONSET:], "P-TPT"] -= np.linspace(0, 8e6, N - ONSET)
    return df


def test_to_minutes_uses_samples_before_the_label():
    idx = pd.date_range("2020-01-01", periods=120, freq="1s")
    df = pd.DataFrame({"P-TPT": np.r_[np.full(60, 1.0), np.full(60, 3.0)]}, index=idx)
    m = ev.to_minutes(df)
    assert m["P-TPT"].iloc[0] == 1.0 and m.index[0] == idx[0] + pd.Timedelta("60s")
    assert m["P-TPT"].iloc[1] == 3.0


def test_causal_score_is_blank_in_calibration_and_flags_the_drift():
    s = ev.causal_scores(make_minutes())
    assert s.iloc[:ev.CALIBRATION_MIN].isna().all()
    assert s.iloc[ev.CALIBRATION_MIN:ONSET].max() < ev.THRESHOLD
    assert s.iloc[ONSET + 30] > ev.THRESHOLD


def test_no_future_data_is_used():
    """Scores up to minute t must not change when everything after t is replaced. Fails for a scaler fit on the series."""
    full = make_minutes()
    t = 150
    past = full.copy()
    past.iloc[t + 1:] = past.iloc[t + 1:] * 7 + 123456.0   # destroy the future
    a = ev.causal_scores(full).iloc[:t + 1]
    b = ev.causal_scores(past).iloc[:t + 1]
    pd.testing.assert_series_equal(a, b)
    la = ev.leaky_scores(full).iloc[:t + 1]
    lb = ev.leaky_scores(past).iloc[:t + 1]
    assert not np.allclose(la.dropna(), lb.dropna())   # the leaky scaler does change the past


def test_leaky_scaler_hides_the_event():
    full = make_minutes()
    causal = ev.causal_scores(full).iloc[ONSET:].max()
    leaky = ev.leaky_scores(full).iloc[ONSET:].max()
    assert leaky < causal   # the event inflates the whole-series spread, so it looks smaller


def test_floor_is_per_unit():
    """A flat pressure sensor must not make a 1 kPa wiggle look like thousands of sigmas (Pa floor, not degC floor)."""
    m = make_minutes(drift=False)
    m["P-PDG"] = 33e6                       # flat in calibration
    m.loc[m.index[100:], "P-PDG"] += 1e3    # 1 kPa
    s = ev.causal_scores(m)
    assert s.max() < ev.THRESHOLD


def test_sensor_dead_in_calibration_is_ignored():
    m = make_minutes()
    m.loc[m.index[:50], "T-TPT"] = np.nan   # only 10 of 60 calibration minutes
    assert "T-TPT" not in ev.usable_sensors(m)


def test_alarms_need_persistence_and_one_alarm_per_run():
    s = pd.Series([0.0] * 10 + [20.0] * 3 + [0.0] * 5 + [20.0] * 8 + [0.0] * 4)
    assert ev.alarms(s, threshold=10, persist=5) == [10 + 3 + 5 + 4]


def test_event_times_and_evaluation():
    cls = pd.Series([np.nan] * 60 + [0] * 140 + [102] * 40 + [2] * 60)
    assert ev.event_times(cls, 2) == (200, 240)
    s = ev.causal_scores(make_minutes())
    r = ev.evaluate_event(s, 200, 240)
    assert r.detected and r.lead_min > 0 and r.false_alarms == 0 and r.normal_minutes == 140


def test_alarm_before_onset_is_a_false_alarm_not_a_detection():
    s = pd.Series([np.nan] * 60 + [0.0] * 20 + [50.0] * 6 + [0.0] * 100 + [50.0] * 10 + [0.0] * 20)
    r = ev.evaluate_event(s, onset=190, label=205)
    assert r.false_alarms == 1 and r.detected and r.lead_min == 205 - 190


def test_input_frame_is_not_modified():
    m = make_minutes()
    before = m.copy()
    ev.causal_scores(m)
    ev.leaky_scores(m)
    pd.testing.assert_frame_equal(m, before)


def test_per_day():
    assert ev.per_day(3, 1440) == pytest.approx(3.0)
