"""Tests for lithology.py on a small synthetic set of wells (fast: a few hundred rows, no FORCE download).

Run: cd assistant && uv run --with scikit-learn --with pandas --with shap --with lightgbm pytest -q tests/test_lithology.py
"""
import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")

from spudship_assistant import lithology as lt

SHALE, SAND, LIME = 65000, 30000, 70000


def make_wells(n_wells=6, n=120, seed=0, shale_share=None, informative=True):
    """Synthetic wells. Informative curves: shale = high GR, sand = low GR + low density, lime = high density."""
    rng = np.random.default_rng(seed)
    frames = []
    for w in range(n_wells):
        if shale_share is None:
            y = rng.choice([SHALE, SAND, LIME], size=n, p=[0.5, 0.3, 0.2])
        else:
            y = rng.choice([SHALE, SAND], size=n, p=[shale_share, 1 - shale_share])
        gr = np.where(y == SHALE, 110, 40) + rng.normal(0, 8, n)
        rhob = np.where(y == LIME, 2.7, np.where(y == SAND, 2.3, 2.5)) + rng.normal(0, 0.03, n)
        if not informative:
            gr = rng.normal(80, 30, n)
            rhob = rng.normal(2.5, 0.2, n)
        frames.append(
            pd.DataFrame(
                {
                    "GR": gr,
                    "RHOB": rhob,
                    "NPHI": rng.normal(0.25, 0.05, n),
                    "RDEP": 10 ** rng.normal(0.5, 0.2, n),
                    "DTC": rng.normal(90, 10, n),
                    "DEPTH": np.sort(rng.uniform(1000, 3000, n)),
                    lt.TARGET: y,
                    "WELL": f"W{w}",
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


def test_clean_frame_nulls_bounds_and_log():
    df = make_wells(1, 10)
    df.loc[0, "GR"] = lt.NULL_VALUE
    df.loc[1, "RHOB"] = 5.0  # above the 3.2 g/cm3 bound
    df.loc[2, "RDEP"] = 0.0  # log10 undefined
    out = lt.clean_frame(df)
    assert len(out) == 7
    assert out["RDEP"].between(-1, 3).all()  # log10 of ohm.m, not ohm.m


def test_by_well_folds_never_share_a_well():
    data = lt.clean_frame(make_wells())
    res = lt.evaluate_by_well(data, kind="tree", n_folds=3)
    held = [w for f in res["folds"] for w in f["wells"]]
    assert sorted(held) == sorted(data["WELL"].unique())  # every well held out exactly once
    assert len(held) == len(set(held))
    assert res["accuracy"] > 0.9  # informative curves, so a tree should do well
    assert set(res["per_class"]) == {"Shale", "Sandstone", "Limestone"}
    assert res["features"] == lt.CURVES  # no DEPTH unless asked


def test_needs_enough_wells():
    data = lt.clean_frame(make_wells(2))
    with pytest.raises(ValueError, match="at least 3 wells"):
        lt.evaluate_by_well(data, kind="tree", n_folds=3)


def test_accuracy_looks_good_but_minority_recall_is_zero():
    """95 % shale and curves that carry no information: accuracy ~ baseline, sandstone never found."""
    data = lt.clean_frame(make_wells(6, 400, shale_share=0.95, informative=False))
    res = lt.evaluate_by_well(data, kind="gb", n_folds=3)
    assert res["baseline"] > 0.9
    assert res["accuracy"] > 0.85  # "95 % accurate"
    assert res["per_class"]["Sandstone"]["recall"] < 0.2
    assert lt.accuracy_is_misleading(res)
    assert "Sandstone" in lt.classes_below(res)


def test_good_model_is_not_flagged_misleading():
    data = lt.clean_frame(make_wells())
    res = lt.evaluate_by_well(data, kind="tree", n_folds=3)
    assert not lt.accuracy_is_misleading(res)
    assert lt.classes_below(res) == []


def test_balanced_weights_equalise_classes():
    y = np.array([1] * 90 + [2] * 10)
    w = lt.balanced_weights(y)
    assert w[y == 1].sum() == pytest.approx(w[y == 2].sum())


def test_domain_and_applicability():
    data = lt.clean_frame(make_wells())
    model = lt.train(data, kind="tree")
    dom = model.domain
    assert dom.basin == lt.BASIN and dom.n_wells == 6 and dom.features == lt.CURVES
    assert dom.depth_range_m == []  # no DEPTH feature, no depth range claimed
    assert lt.train(data, kind="tree", use_depth=True).domain.depth_range_m[0] >= 1000
    # a well like the training wells: nothing to report
    same = {f: data[f].to_numpy() for f in lt.CURVES}
    same["RDEP"] = 10 ** same["RDEP"]
    assert lt.check_applicability(dom, same, basin=lt.BASIN) == []
    # granite-like well from another basin
    granite = {"GR": [60] * 50, "RHOB": [2.65] * 50, "NPHI": [0.03] * 50, "RDEP": [2000] * 50, "DTC": [55] * 50}
    msgs = lt.check_applicability(dom, granite, basin="Utah FORGE")
    assert any("basin" in m for m in msgs)
    assert any(m.startswith("RDEP") for m in msgs)
    assert any("not stated" in m for m in lt.check_applicability(dom, same))
    assert any("DTC is missing" in m for m in lt.check_applicability(dom, {"GR": [1.0]}, basin=lt.BASIN))


def test_shap_ranks_depth_first_when_depth_is_the_shortcut():
    pytest.importorskip("shap")
    # label depends only on depth; the curves are noise. With DEPTH the model finds the shortcut.
    rng = np.random.default_rng(1)
    data = make_wells(4, 150, informative=False)
    data[lt.TARGET] = np.where(data["DEPTH"] < 1700, SHALE, np.where(data["DEPTH"] < 2400, SAND, LIME))
    data = lt.clean_frame(data)
    leaky = lt.train(data, kind="tree", use_depth=True)
    sh = lt.explain_shap(leaky, data[leaky.features].to_numpy(), max_rows=200)
    assert sh["rank"]["DEPTH"] == 1
    assert sh["per_row"].shape == (200, len(lt.CURVES) + 1)
    honest = lt.train(data, kind="tree")
    assert "DEPTH" not in lt.explain_shap(honest, data[honest.features].to_numpy(), max_rows=50)["rank"]
