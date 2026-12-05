"""ROP model (lab 3.1): per-foot features, by-well evaluation and the training-domain record.

Input to `per_foot` is rig time data for one well, in time order, one row per sample, with these columns
(source units, converted to SI here, explicitly):

    hole_depth_ft  hole depth, ft MD (state the reference of your source; FORGE wells are from rig floor)
    on_bottom      bool, True only while the bit is on bottom (build it from a rig flag or bit vs hole depth)
    wob_klbf, rpm, flow_gpm, spp_psi   drilling parameters (NaN where the well did not record them)

Output: one row per foot of new hole, SI units, on-bottom samples only:

    well, depth_m (MD of the top of the foot), rop_m_h, wob_kn, rpm, flow_lpm, spp_kpa, n_samples

Depth is kept as a column for plotting and for the stand grouping, but it is not in FEATURES: inside one well
depth is a lookup key, not physics (see lab 3.1, step 6).

Dependencies: numpy, pandas, scikit-learn.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold, KFold

FT_TO_M = 0.3048
KLBF_TO_KN = 4.4482216
GPM_TO_LPM = 3.785411784
PSI_TO_KPA = 6.894757293

FEATURES = ["wob_kn", "rpm", "flow_lpm", "spp_kpa"]
TARGET = "rop_m_h"
# Physical bounds in SI. A foot outside them is dropped, never clipped.
BOUNDS = {
    "rop_m_h": (0.15, 150.0),  # 0.5 to about 500 ft/h
    "wob_kn": (0.0, 450.0),  # about 100 klbf
    "rpm": (0.0, 300.0),
    "flow_lpm": (0.0, 5700.0),  # about 1,500 gal/min
    "spp_kpa": (0.0, 41400.0),  # about 6,000 psi
}
MODEL_PARAMS = dict(max_iter=300, learning_rate=0.05, max_leaf_nodes=31, min_samples_leaf=40, random_state=42)
STAND_M = 28.0  # about 92 ft, one stand of three joints of range 2 pipe
MAX_STEP_FT = 5.0  # a hole-depth jump larger than this in one sample is a sensor spike, not drilling


def per_foot(rows: pd.DataFrame, well: str, sample_s: float = 10.0) -> pd.DataFrame:
    """Aggregate one well's time samples to one row per foot of hole, on bottom only."""
    d = rows["hole_depth_ft"].to_numpy(float)
    on = rows["on_bottom"].fillna(False).to_numpy(bool)
    step = np.diff(d, prepend=np.nan)
    # Footage counts only between two consecutive on-bottom samples, and only forward, small steps.
    prev_on = np.concatenate([[False], on[:-1]])
    step = np.where(on & prev_on & (step >= 0) & (step <= MAX_STEP_FT), step, 0.0)
    keep = on & np.isfinite(d)
    df = pd.DataFrame({
        "foot": np.floor(d[keep]).astype(int),
        "step_ft": step[keep],
        "wob_kn": rows["wob_klbf"].to_numpy(float)[keep] * KLBF_TO_KN,
        "rpm": rows["rpm"].to_numpy(float)[keep],
        "flow_lpm": rows["flow_gpm"].to_numpy(float)[keep] * GPM_TO_LPM,
        "spp_kpa": rows["spp_psi"].to_numpy(float)[keep] * PSI_TO_KPA,
    })
    g = df.groupby("foot")
    out = g[FEATURES].median()
    out["n_samples"] = g.size()
    hours = out["n_samples"] * sample_s / 3600.0
    out[TARGET] = g["step_ft"].sum() * FT_TO_M / hours
    out = out.reset_index()
    out.insert(0, "depth_m", out.pop("foot") * FT_TO_M)
    out.insert(0, "well", well)
    return in_bounds(out[out["n_samples"] >= 2])


def in_bounds(table: pd.DataFrame) -> pd.DataFrame:
    """Drop rows with any value outside BOUNDS. NaN (not recorded) is kept: the model handles it."""
    ok = pd.Series(True, index=table.index)
    for col, (lo, hi) in BOUNDS.items():
        if col in table:
            inside = table[col].between(lo, hi)
            ok &= inside if col == TARGET else (inside | table[col].isna())
    return table[ok].reset_index(drop=True)


def stand_errors(table: pd.DataFrame, pred: np.ndarray) -> pd.DataFrame:
    """Mean actual vs mean predicted ROP over each stand (STAND_M of hole) of one well."""
    t = table.assign(pred=pred, stand=(table["depth_m"] // STAND_M).astype(int))
    s = t.groupby("stand").agg(actual=(TARGET, "mean"), pred=("pred", "mean"), n=(TARGET, "size"))
    s["abs_pct_err"] = (s["pred"] - s["actual"]).abs() / s["actual"] * 100.0
    return s[s["n"] >= 30]


def _scores(table: pd.DataFrame, pred: np.ndarray) -> dict:
    y = table[TARGET].to_numpy()
    st = stand_errors(table, pred)
    return {
        "n_feet": int(len(y)),
        "mae_m_h": float(np.mean(np.abs(pred - y))),
        "mean_rop_m_h": float(np.mean(y)),
        "n_stands": int(len(st)),
        "stand_median_abs_pct_err": float(st["abs_pct_err"].median()) if len(st) else float("nan"),
    }


def _model() -> HistGradientBoostingRegressor:
    return HistGradientBoostingRegressor(**MODEL_PARAMS)


def _out_of_fold(table: pd.DataFrame, splits, features: list[str]) -> tuple[np.ndarray, np.ndarray]:
    pred = np.full(len(table), np.nan)
    fold = np.full(len(table), -1)
    for k, (tr, te) in enumerate(splits):
        m = _model().fit(table.iloc[tr][features], table.iloc[tr][TARGET])
        pred[te] = m.predict(table.iloc[te][features])
        fold[te] = k
    return pred, fold


def predict_by_well(table: pd.DataFrame, features: list[str] = FEATURES) -> tuple[np.ndarray, np.ndarray]:
    """Out-of-fold predictions where every well is predicted by a model that never saw it.

    Returns (prediction, fold number) per row. With 5 wells or fewer this is leave-one-well-out.
    """
    wells = table["well"].to_numpy()
    splits = GroupKFold(n_splits=min(5, len(set(wells)))).split(table, groups=wells)
    return _out_of_fold(table, splits, features)


def predict_random(table: pd.DataFrame, features: list[str] = FEATURES, seed: int = 42) -> tuple[np.ndarray, np.ndarray]:
    """Out-of-fold predictions from a shuffled 5-fold split of feet pooled across wells (the leaky way)."""
    splits = KFold(n_splits=5, shuffle=True, random_state=seed).split(table)
    return _out_of_fold(table, splits, features)


def per_well_scores(table: pd.DataFrame, pred: np.ndarray) -> dict[str, dict]:
    """Scores of out-of-fold predictions, one entry per well."""
    return {w: _scores(table[table["well"] == w], pred[(table["well"] == w).to_numpy()])
            for w in table["well"].unique()}


def meets_criterion(scores: dict[str, dict], max_pct: float = 30.0) -> dict[str, bool]:
    """Acceptance: on every unseen well, the median stand-average ROP error is within max_pct percent."""
    return {w: s["stand_median_abs_pct_err"] <= max_pct for w, s in scores.items()}


def training_domain(table: pd.DataFrame, features: list[str] = FEATURES) -> dict:
    """What the model was trained on: wells, feet, and the 1st-99th percentile range of each feature."""
    rng = {}
    for f in features:
        v = table[f].dropna()
        rng[f] = {"p01": float(v.quantile(0.01)), "p99": float(v.quantile(0.99)), "share_recorded": float(len(v) / len(table))}
    return {"wells": sorted(table["well"].unique().tolist()), "n_feet": int(len(table)), "features": rng}


def outside_domain(domain: dict, table: pd.DataFrame) -> pd.DataFrame:
    """Share of feet in `table` outside the trained 1st-99th percentile range, per feature."""
    rows = []
    for f, r in domain["features"].items():
        v = table[f]
        rows.append({"feature": f, "recorded": float(v.notna().mean()),
                     "outside": float(((v < r["p01"]) | (v > r["p99"])).sum() / max(v.notna().sum(), 1))})
    return pd.DataFrame(rows)
