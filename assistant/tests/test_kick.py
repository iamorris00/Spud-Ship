"""Tests for the layered kick detector. A small rig simulator is built here so the tests need only numpy;
one extra test runs on a real synthwell folder when SPUDSHIP_DATA_DIR has synthwell-42 (skipped otherwise)."""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pytest

from spudship_assistant import kick as K

S = 10.0
DATA = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data"))


def make_well(seed: int, hours: float = 8.0, kick_at_h: float | None = 5.1) -> K.Well:
    """Drilling at 1.9 m3/min; a connection every 20 min (pumps off 3 min, flowback then flow-out lag on restart);
    a 3 m3 mud addition at 2 h; optionally a kick that ramps flow out above flow in from kick_at_h."""
    rng = np.random.default_rng(seed)
    n = int(hours * 3600 / S)
    fin, fout = np.full(n, 1.9), np.full(n, 1.9)
    off = np.zeros(n, bool)
    for c in range(1200, n - 40, 120):
        off[c:c + 18] = True
        fin[c:c + 18] = 0.0
        fout[c:c + 18] = 0.3 * np.exp(-np.arange(18) / 5.0)                 # flowback
        fout[c + 18:c + 30] = 1.9 - 0.25 * np.exp(-np.arange(12) / 4.0)     # restart: flow out lags
    dq = fout - fin
    if kick_at_h is not None:
        i0 = int(kick_at_h * 3600 / S)
        ramp = 0.3 * (1 - np.exp(-np.arange(n - i0) / 15.0))
        ramp[52:] = 0.0  # shut in after 520 s
        dq[i0:] += ramp
        fout[i0:] += ramp
    pit = 60.0 + np.cumsum(dq) * S / 60.0
    pit[int(2 * 3600 / S):] += 3.0  # mud addition: pit step with no flow imbalance
    fin = fin + rng.normal(0, 0.008, n)
    fout = fout + rng.normal(0, 0.012, n)
    pit = pit + rng.normal(0, 0.02, n)
    truth = None
    if kick_at_h is not None:
        on = kick_at_h * 3600
        truth = {"onset": on, "detected": on + 420, "shut_in": on + 520, "back_to_drilling": on + 3000}
    spp = np.where(off, 0.0, 14000.0) + rng.normal(0, 40, n)
    rop = np.where(off, 0.0, 30.0) + rng.normal(0, 1, n)
    return K.Well(f"T{seed}", {K.FLOW_IN: fin, K.FLOW_OUT: fout, K.PIT: pit, K.SPP: spp, K.ROP: rop}, truth)


def test_connection_mask_covers_pumps_off_and_restart():
    w = make_well(1, kick_at_h=None)
    m = K.connection_mask(w.data[K.FLOW_IN])
    c = 1200
    assert m[c:c + 18].all()
    assert m[c + 18:c + 30].all()          # hold after pumps are back
    assert not m[c - 5] and not m[c + 60]  # drilling is not masked


def test_naive_flags_connections_masked_does_not():
    w = make_well(2, kick_at_h=None)
    assert len(K.alarm_starts(K.naive_alarm(w, 0.10))) >= 10          # every connection
    f = K.make_features(w)
    assert K.alarm_starts(K.threshold_alarm(f, 0.05)) == []
    assert K.alarm_starts(K.cusum_alarm(f, 2.0, 10)) == []


def test_mud_addition_is_not_a_kick():
    w = make_well(3, kick_at_h=None)
    f = K.make_features(w)
    i = int(2 * 3600 / S)
    assert not K.threshold_alarm(f, 0.05)[i - 30:i + 60].any()


def test_layers_catch_the_kick_before_the_crew():
    w = make_well(4)
    f = K.make_features(w)
    for flag in (K.threshold_alarm(f, 0.05), K.cusum_alarm(f, 2.0, 10)):
        r = K.evaluate(w, flag)
        assert r["detected"] == 1 and r["false_alarms"] == 0
        assert r["lead_min"] > 3.0
        assert r["gain_at_alarm_m3"] < 1.4


def test_alarm_after_shut_in_is_a_miss_not_a_hit():
    w = make_well(5)
    flag = np.zeros(len(w), bool)
    flag[int((w.truth["shut_in"] + 200) / S):int((w.truth["shut_in"] + 300) / S)] = True
    r = K.evaluate(w, flag)
    assert r["detected"] == 0 and r["lead_min"] is None
    assert r["false_alarms"] == 0   # between onset and back-to-drilling: handled as the kick, not a false alarm
    flag[:] = False
    flag[100:110] = True            # hours before the kick
    assert K.evaluate(w, flag)["false_alarms"] == 1


def test_alarm_starts_merges_close_flags():
    flag = np.zeros(300, bool)
    flag[[10, 20, 30, 200]] = True
    assert K.alarm_starts(flag, merge_s=300.0) == [10, 200]   # 10 samples apart -> one alarm
    assert K.alarm_starts(flag, merge_s=50.0) == [10, 20, 30, 200]


def test_summarize_rates_per_tour():
    res = [{"hours": 12.0, "false_alarms": 3, "alarms": 4, "kicks": 1, "detected": 1, "lead_min": 5.0,
            "gain_at_alarm_m3": 0.1}]
    s = K.summarize(res)
    assert s["fa_per_tour"] == 3.0 and s["lead_min_median"] == 5.0 and s["precision"] == 0.25


def test_poisson_upper_bound_rule_of_three():
    assert K.poisson_upper(0) == pytest.approx(2.996, abs=0.01)
    assert K.poisson_upper(5) == pytest.approx(10.51, abs=0.02)


def test_tune_threshold_asks_for_evidence_not_just_zero_alarms():
    wells = [make_well(6, hours=12, kick_at_h=None), make_well(7, hours=12, kick_at_h=None)]
    feats = {w.well_id: K.make_features(w) for w in wells}

    def flag(w, v):
        return K.threshold_alarm(feats[w.well_id], v)

    assert K.tune_threshold(wells, flag, [0.0005, 0.05], 0.5, upper_bound=False) == 0.05
    # 0 false alarms in 2 tours: the 95 % bound is 3.0 / 2 = 1.5 per tour, so a 0.5 limit cannot be shown
    assert K.tune_threshold(wells, flag, [0.05], 0.5) is None
    assert K.tune_threshold(wells, flag, [0.05], 2.0) == 0.05


def test_novelty_model_fits_on_normal_and_flags_the_kick():
    train = [make_well(s, hours=10, kick_at_h=None) for s in (10, 11)]
    model = K.NoveltyModel().fit(train, [K.make_features(w) for w in train])
    w = make_well(12)
    r = K.evaluate(w, K.novelty_alarm(model, K.make_features(w), 300.0))
    assert r["detected"] == 1 and r["false_alarms"] == 0 and r["lead_min"] > 3.0


def test_features_are_causal():
    """Changing the future must not change an earlier feature value."""
    w = make_well(13, hours=4, kick_at_h=None)
    a = K.make_features(w)
    w2 = make_well(13, hours=4, kick_at_h=None)
    w2.data[K.FLOW_OUT][-100:] += 1.0
    b = K.make_features(w2)
    cut = len(w) - 100
    np.testing.assert_allclose(a.dq60[:cut], b.dq60[:cut], equal_nan=True)
    np.testing.assert_allclose(a.z[:cut], b.z[:cut], equal_nan=True)


@pytest.mark.skipif(not (DATA / "synthwell-42").exists(), reason="synthwell-42 not generated")
def test_real_synthwell_seed_42():
    pytest.importorskip("pyarrow")
    pytest.importorskip("yaml")
    w = K.load_well(DATA / "synthwell-42")
    assert w.truth["detected"] - w.truth["onset"] == pytest.approx(420.0)
    f = K.make_features(w)
    assert len(K.alarm_starts(K.naive_alarm(w, 0.10))) > 30
    r = K.evaluate(w, K.threshold_alarm(f, 0.015))
    assert r["detected"] == 1 and r["false_alarms"] == 0 and r["lead_min"] > 3.0
