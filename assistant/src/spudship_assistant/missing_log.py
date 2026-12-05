"""Predict a missing log (density RHOB or sonic DTC) from the other logs, with an uncertainty band.

Three rules this module enforces, each one a planted mistake in lab 4.2:
  1. Physical bounds. Every prediction is clipped to BOUNDS and the number clipped is reported,
     so a sonic of -12 us/ft can never reach the user and a clipped value is never silent.
  2. Wells, not rows. Calibration wells are held out by well; evaluation (see
     site/scripts/missing_log_experiment.py) is by well too. Depth is never a feature.
  3. Applicability. predict() runs applicability.check_applicability first and raises
     OutOfDomainError on a refusal. Nothing is predicted for a well the model was not built for.

Uncertainty: three HistGradientBoosting quantile models (P10, P50, P90), widened by split
conformal calibration on wells the quantile models never saw (conformalized quantile
regression). The band is a claim about unseen wells; the experiment script measures it.

Needs scikit-learn (not an Assistant dependency yet: run with `uv run --with scikit-learn`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping

import numpy as np

from .applicability import Applicability, TrainingDomain, check_applicability, to_model_space

# Physical limits of each target: density g/cm3 (gas-bearing sand to anhydrite/pyrite-free rock),
# sonic us/ft (anhydrite/dolomite matrix to a washed-out or gas-cut zone).
BOUNDS = {"RHOB": (1.0, 3.2), "DTC": (40.0, 240.0)}
UNITS = {"RHOB": "g/cm3", "DTC": "us/ft"}
FEATURES = {
    "RHOB": ("GR", "NPHI", "RDEP", "DTC"),
    "DTC": ("GR", "NPHI", "RDEP", "RHOB"),
}
QUANTILES = (0.1, 0.5, 0.9)
NOMINAL_COVERAGE = 0.8  # P10 to P90
MIN_CALIBRATION_WELLS = 3


class OutOfDomainError(Exception):
    """predict() refused: the well is outside the model's training domain."""

    def __init__(self, applicability: Applicability):
        super().__init__("model not applicable to this well\n" + applicability.text())
        self.applicability = applicability


@dataclass(frozen=True)
class Prediction:
    p10: np.ndarray
    p50: np.ndarray
    p90: np.ndarray
    n_clipped: int                 # predictions moved back inside BOUNDS
    applicability: Applicability


def _matrix(target: str, curves: Mapping[str, object]) -> np.ndarray:
    return np.column_stack([to_model_space(f, curves[f]) for f in FEATURES[target]])


def _valid_rows(X: np.ndarray, y: np.ndarray | None = None) -> np.ndarray:
    ok = ~np.isnan(X).any(axis=1)
    return ok if y is None else ok & ~np.isnan(y)


class MissingLogModel:
    def __init__(self, target: str, domain: TrainingDomain, models: dict, conformal_q: float):
        self.target = target
        self.domain = domain
        self.models = models
        self.conformal_q = conformal_q   # added below P10 and above P90, in target units

    @classmethod
    def fit(cls, target: str, curves: Mapping[str, np.ndarray], groups: np.ndarray, units: Mapping[str, str | None],
            model_id: str, description: str, calibration_share: float = 0.2, seed: int = 0) -> "MissingLogModel":
        """curves: pooled samples of every training well (raw units); groups: well id per sample."""
        from sklearn.ensemble import HistGradientBoostingRegressor

        if target not in FEATURES:
            raise ValueError(f"target must be one of {sorted(FEATURES)}")
        groups = np.asarray(groups)
        wells = np.array(sorted(set(groups.tolist())))
        n_cal = max(MIN_CALIBRATION_WELLS, int(round(calibration_share * len(wells))))
        if len(wells) - n_cal < MIN_CALIBRATION_WELLS:
            raise ValueError("not enough wells to hold out calibration wells")
        rng = np.random.default_rng(seed)
        cal_wells = set(rng.choice(wells, size=n_cal, replace=False).tolist())
        is_cal = np.array([g in cal_wells for g in groups.tolist()])

        X = _matrix(target, curves)
        y = np.asarray(curves[target], dtype=float)
        ok = _valid_rows(X, y)
        tr, ca = ok & ~is_cal, ok & is_cal
        models = {q: HistGradientBoostingRegressor(loss="quantile", quantile=q, max_iter=200, learning_rate=0.08,
                                                   min_samples_leaf=100, random_state=seed).fit(X[tr], y[tr])
                  for q in QUANTILES}
        # CQR: how far outside [P10, P90] do calibration-well truths fall? Take the
        # ceil((n+1) * 0.8) / n quantile of those scores, so the band covers ~80 % of new samples.
        lo, hi = models[0.1].predict(X[ca]), models[0.9].predict(X[ca])
        score = np.maximum(lo - y[ca], y[ca] - hi)
        n = len(score)
        level = min(1.0, math.ceil((n + 1) * NOMINAL_COVERAGE) / n)
        q = float(np.quantile(score, level))
        domain = TrainingDomain.from_training(
            model_id, target, description, len(wells),
            {f: np.asarray(curves[f], dtype=float)[ok] for f in FEATURES[target]}, units)
        return cls(target, domain, models, q)

    def _raw(self, X: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        lo, mid, hi = (self.models[q].predict(X) for q in QUANTILES)
        return lo - self.conformal_q, mid, hi + self.conformal_q

    def predict(self, curves: Mapping[str, object], units: Mapping[str, str | None] | None = None) -> Prediction:
        """P10 / P50 / P90 of the target, NaN where an input is null. Raises OutOfDomainError on refuse."""
        app = check_applicability(self.domain, {k: v for k, v in curves.items() if k in FEATURES[self.target]}, units)
        if app.status == "refuse":
            raise OutOfDomainError(app)
        X = _matrix(self.target, curves)
        ok = _valid_rows(X)
        out = np.full((3, len(X)), np.nan)
        if ok.any():
            out[:, ok] = np.vstack(self._raw(X[ok]))
        lo_b, hi_b = BOUNDS[self.target]
        clipped = int(np.sum((out < lo_b) | (out > hi_b)))
        out = np.clip(out, lo_b, hi_b)
        out.sort(axis=0)   # quantiles from separate models can cross; order them (NaN stays NaN)
        return Prediction(out[0], out[1], out[2], clipped, app)


def score(y_true, p10, p50, p90, tolerance: float | None = None) -> dict:
    """Error and band quality on samples a model never saw. Nulls in any argument are skipped."""
    y, a, b, c = (np.asarray(v, dtype=float) for v in (y_true, p10, p50, p90))
    ok = ~(np.isnan(y) | np.isnan(a) | np.isnan(b) | np.isnan(c))
    y, a, b, c = y[ok], a[ok], b[ok], c[ok]
    err = b - y
    out = {
        "n": int(len(y)),
        "mae": float(np.mean(np.abs(err))),
        "rmse": float(np.sqrt(np.mean(err**2))),
        "r2": float(1 - np.sum(err**2) / np.sum((y - y.mean()) ** 2)),
        "coverage_p10_p90": float(np.mean((y >= a) & (y <= c))),
        "mean_band_width": float(np.mean(c - a)),
    }
    if tolerance is not None:
        out["share_within_tolerance"] = float(np.mean(np.abs(err) <= tolerance))
    return out
