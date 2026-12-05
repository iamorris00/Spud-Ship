"""Tests for the lab 3.1 ROP module. Synthetic rig data, no downloads.

Run: cd assistant && uv run --with pandas --with scikit-learn pytest -q tests/test_rop.py
"""
import numpy as np
import pandas as pd
import pytest

from spudship_assistant import rop


def rig_rows(n_feet=40, rop_ft_h=60.0, off_bottom_every=10, off_bottom_samples=30, wob=20.0, rpm=60.0):
    """10 s samples drilling n_feet at a constant ROP, with an off-bottom connection every few feet."""
    step = rop_ft_h * 10 / 3600  # ft per 10 s sample
    depth, last_conn, rows = 1000.0, 1000, []
    while depth < 1000.0 + n_feet:
        depth += step
        rows.append((depth, True, wob, rpm, 500.0, 2000.0))
        if int(depth) % off_bottom_every == 0 and int(depth) != last_conn:
            last_conn = int(depth)
            rows += [(depth, False, 0.0, 0.0, 0.0, 50.0)] * off_bottom_samples
    return pd.DataFrame(rows, columns=["hole_depth_ft", "on_bottom", "wob_klbf", "rpm", "flow_gpm", "spp_psi"])


def test_per_foot_rop_and_units():
    t = rop.per_foot(rig_rows(rop_ft_h=60.0), "W1")
    # 60 ft/h = 18.288 m/h; on-bottom only, so connections do not dilute it.
    assert t["rop_m_h"].median() == pytest.approx(60 * 0.3048, rel=0.02)
    assert t["wob_kn"].median() == pytest.approx(20 * rop.KLBF_TO_KN)
    assert t["flow_lpm"].median() == pytest.approx(500 * rop.GPM_TO_LPM)
    assert t["spp_kpa"].median() == pytest.approx(2000 * rop.PSI_TO_KPA)
    assert (t["well"] == "W1").all()
    assert t["depth_m"].iloc[0] == pytest.approx(1000 * 0.3048)


def test_off_bottom_rows_change_the_answer():
    rows = rig_rows(rop_ft_h=60.0)
    leaky = rop.per_foot(rows.assign(on_bottom=True), "W1")
    honest = rop.per_foot(rows, "W1")
    # Keeping off-bottom samples adds connection time to some feet and drags WOB toward zero.
    assert leaky["rop_m_h"].min() < 0.5 * honest["rop_m_h"].min()
    assert leaky["wob_kn"].min() < honest["wob_kn"].min()


def test_spikes_and_bounds():
    rows = rig_rows()
    rows.loc[50, "hole_depth_ft"] = 735423.0  # a depth spike like the one in 16A(78)-32
    t = rop.per_foot(rows, "W1")
    assert t["depth_m"].max() < 1100 * 0.3048
    bad = t.copy()
    bad.loc[0, "rpm"] = 900.0
    bad.loc[1, "flow_lpm"] = np.nan  # not recorded: kept
    out = rop.in_bounds(bad)
    assert len(out) == len(t) - 1
    assert out["flow_lpm"].isna().sum() == 1


def make_table(seed=0):
    """Three wells, ROP driven by WOB x RPM with a per-well offset the features cannot see."""
    rng = np.random.default_rng(seed)
    parts = []
    for i, (well, offset) in enumerate([("A", 0.0), ("B", 5.0), ("C", -4.0)]):
        n = 400
        wob = rng.uniform(50, 200, n)
        rpm = rng.uniform(30, 120, n)
        y = 2 + wob * rpm / 1500 + offset + rng.normal(0, 0.5, n)
        parts.append(pd.DataFrame({"well": well, "depth_m": 500 + 1000 * i + np.arange(n) * 0.3048, "wob_kn": wob, "rpm": rpm,
                                   "flow_lpm": 2000.0, "spp_kpa": 10000.0, "n_samples": 10, "rop_m_h": y}))
    return pd.concat(parts, ignore_index=True)


def test_by_well_folds_never_mix_wells():
    t = make_table()
    pred, fold = rop.predict_by_well(t)
    assert not np.isnan(pred).any()
    for w in t["well"].unique():
        assert len(set(fold[(t["well"] == w).to_numpy()])) == 1  # a well is predicted from one fold only
    assert len(set(fold)) == 3


def test_depth_leaks_with_random_split_only():
    t = make_table()
    feats = rop.FEATURES + ["depth_m"]
    rand, _ = rop.predict_random(t, feats)
    byw, _ = rop.predict_by_well(t, feats)
    mae = lambda p: np.mean(np.abs(p - t["rop_m_h"]))  # noqa: E731
    # Depth tells the model which well a random test foot came from; by well it cannot.
    assert mae(rand) < 0.5 * mae(byw)


def test_per_well_scores_and_criterion():
    t = make_table()
    pred, _ = rop.predict_by_well(t)
    s = rop.per_well_scores(t, pred)
    assert set(s) == {"A", "B", "C"}
    assert all(v["n_stands"] > 0 for v in s.values())
    ok = rop.meets_criterion(s, max_pct=30.0)
    assert set(ok) == {"A", "B", "C"}
    assert ok == {w: v["stand_median_abs_pct_err"] <= 30.0 for w, v in s.items()}


def test_training_domain_flags_new_ground():
    t = make_table()
    dom = rop.training_domain(t[t["well"] != "C"])
    assert dom["wells"] == ["A", "B"]
    inside = rop.outside_domain(dom, t[t["well"] == "A"]).set_index("feature")
    assert inside.loc["wob_kn", "outside"] < 0.05
    new = t[t["well"] == "C"].assign(wob_kn=lambda d: d["wob_kn"] + 300)
    out = rop.outside_domain(dom, new).set_index("feature")
    assert out.loc["wob_kn", "outside"] == 1.0
    no_flow = new.assign(flow_lpm=np.nan)
    assert rop.outside_domain(dom, no_flow).set_index("feature").loc["flow_lpm", "recorded"] == 0.0
