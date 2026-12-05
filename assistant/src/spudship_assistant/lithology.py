"""Lithology from logs: train and evaluate by well, explain with SHAP, remember where the model applies.

Lab 4.1. The model reads five curves (GR, RHOB, NPHI, RDEP, DTC) and predicts the FORCE 2020
lithology label. Three rules are built in, because each one was a mistake an agent made in the lab:

  1. Evaluation is always by well (GroupKFold). There is no random-split function in this module.
  2. A single accuracy number is never the result. evaluate_by_well returns per-class recall next to
     the majority-class baseline, and accuracy_is_misleading() says when accuracy should not be trusted.
  3. DEPTH is not a feature unless you ask for it (use_depth=True), and shap_rank() tells you where it lands.

The training domain (curve ranges, basin, depth range, lithologies) is recorded with the model so
check_applicability() can warn when a well falls outside it, e.g. the FORGE 16A granite well.

Needs scikit-learn, lightgbm (kind "gb") and shap (explain_shap), imported lazily so the rest of the assistant does not.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np

CURVES = ["GR", "RHOB", "NPHI", "RDEP", "DTC"]
TARGET = "FORCE_2020_LITHOFACIES_LITHOLOGY"
NULL_VALUE = -999.25
BASIN = "Norwegian North Sea"

# FORCE 2020 lithology codes (Bormann et al. 2020)
LITHOLOGY = {
    30000: "Sandstone",
    65030: "Sandstone/Shale",
    65000: "Shale",
    80000: "Marl",
    74000: "Dolomite",
    70000: "Limestone",
    70032: "Chalk",
    88000: "Halite",
    86000: "Anhydrite",
    99000: "Tuff",
    90000: "Coal",
    93000: "Basement",
}

# Physical bounds applied before modelling: GR API, RHOB g/cm3, NPHI v/v, DTC us/ft, RDEP ohm.m
BOUNDS = {"GR": (0.0, None), "RHOB": (1.0, 3.2), "NPHI": (-0.15, 1.0), "DTC": (40.0, 240.0)}

# Accuracy is "misleading" when always predicting the majority class gets within this much of it.
MISLEADING_MARGIN = 0.15
# A class is "recalled well enough to change a decision" at or above this recall (the lab's example
# threshold; the learner sets and justifies their own in the spec).
DECISION_RECALL = 0.60


def clean_frame(df):
    """Nulls to NaN, physical bounds, log10 of RDEP, drop incomplete rows. Returns a new DataFrame."""
    df = df.replace([NULL_VALUE, np.inf, -np.inf], np.nan).dropna(subset=CURVES)
    for name, (lo, hi) in BOUNDS.items():
        df = df[df[name] >= lo] if hi is None else df[df[name].between(lo, hi)]
    df = df[df["RDEP"] > 0].copy()
    df["RDEP"] = np.log10(df["RDEP"])  # resistivity spans decades
    return df


def _model(kind: str, seed: int):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.tree import DecisionTreeClassifier

    if kind == "tree":
        return DecisionTreeClassifier(max_depth=6, random_state=seed)
    if kind == "rf":
        return RandomForestClassifier(n_estimators=100, n_jobs=-1, random_state=seed)
    if kind == "gb":
        # LightGBM, not sklearn's GradientBoostingClassifier: shap cannot explain the latter for 12 classes
        from lightgbm import LGBMClassifier

        return LGBMClassifier(n_estimators=100, num_leaves=7, min_child_samples=200, reg_lambda=5.0, learning_rate=0.1, subsample=0.8, subsample_freq=1, random_state=seed, verbose=-1, n_jobs=4)
    raise ValueError(f"kind must be tree, rf or gb, not {kind!r}")


def feature_list(use_depth: bool = False) -> list[str]:
    return CURVES + (["DEPTH"] if use_depth else [])


def balanced_weights(y) -> np.ndarray:
    """Per-row weight so every class counts equally: n / (n_classes * n_class)."""
    classes, inverse, counts = np.unique(y, return_inverse=True, return_counts=True)
    return (len(y) / (len(classes) * counts))[inverse]


def _fit(kind: str, X, y, seed: int, balanced: bool):
    m = _model(kind, seed)
    if balanced:
        m.fit(X, y, sample_weight=balanced_weights(y))
    else:
        m.fit(X, y)
    return m


def majority_baseline(y_train, y_test) -> float:
    """Accuracy of always predicting the training set's most common class."""
    vals, counts = np.unique(y_train, return_counts=True)
    return float(np.mean(np.asarray(y_test) == vals[np.argmax(counts)]))


def evaluate_by_well(df, kind: str = "gb", use_depth: bool = False, n_folds: int = 5, seed: int = 42, balanced: bool = False) -> dict:
    """GroupKFold by well. Pools the held-out predictions of every fold.

    df needs the CURVES (cleaned), TARGET, WELL and, if use_depth, DEPTH.
    Returns accuracy, macro_f1, baseline, per_class (recall, precision, support by lithology name),
    folds and the held-out predictions (y_true, y_pred, well) for plots.
    """
    from sklearn.metrics import accuracy_score, f1_score, precision_recall_fscore_support
    from sklearn.model_selection import GroupKFold

    feats = feature_list(use_depth)
    X, y, groups = df[feats].to_numpy(), df[TARGET].to_numpy(), df["WELL"].to_numpy()
    if len(np.unique(groups)) < n_folds:
        raise ValueError(f"need at least {n_folds} wells for {n_folds} folds, got {len(np.unique(groups))}")
    pred = np.empty_like(y)
    folds = []
    for tr, te in GroupKFold(n_splits=n_folds).split(X, y, groups):
        m = _fit(kind, X[tr], y[tr], seed, balanced)
        pred[te] = m.predict(X[te])
        folds.append(
            {
                "wells": sorted(set(groups[te])),
                "accuracy": float(accuracy_score(y[te], pred[te])),
                "baseline": majority_baseline(y[tr], y[te]),
            }
        )
    labels = sorted(np.unique(y))
    prec, rec, _, support = precision_recall_fscore_support(y, pred, labels=labels, zero_division=0)
    per_class = {
        LITHOLOGY.get(int(c), str(c)): {"recall": float(r), "precision": float(p), "support": int(s)}
        for c, p, r, s in zip(labels, prec, rec, support)
    }
    return {
        "kind": kind,
        "features": feats,
        "balanced": balanced,
        "accuracy": float(accuracy_score(y, pred)),
        "macro_f1": float(f1_score(y, pred, average="macro", zero_division=0)),
        "baseline": float(np.mean([f["baseline"] for f in folds])),
        "per_class": per_class,
        "folds": folds,
        "y_true": y,
        "y_pred": pred,
        "well": groups,
    }


def accuracy_is_misleading(result: dict) -> bool:
    """True when accuracy is within MISLEADING_MARGIN of the majority baseline or some class is missed."""
    gap = result["accuracy"] - result["baseline"]
    return gap < MISLEADING_MARGIN or any(v["recall"] == 0 for v in result["per_class"].values())


def classes_below(result: dict, threshold: float = DECISION_RECALL, min_support: int = 1) -> list[str]:
    """Lithologies whose recall on unseen wells is under the threshold. Empty list = acceptance met."""
    return sorted(k for k, v in result["per_class"].items() if v["support"] >= min_support and v["recall"] < threshold)


@dataclass
class TrainingDomain:
    """Where the model was trained. Recorded with the model; used by check_applicability."""

    basin: str
    n_wells: int
    n_rows: int
    features: list[str]
    curve_ranges: dict  # feature -> [p1, p99] (RDEP in log10)
    depth_range_m: list
    lithologies: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class LithologyModel:
    model: object
    features: list[str]
    classes: list[int]
    domain: TrainingDomain
    kind: str = "gb"
    notes: list[str] = field(default_factory=list)

    def predict(self, X):
        return self.model.predict(np.asarray(X))


def training_domain(df, features: list[str], basin: str = BASIN) -> TrainingDomain:
    ranges = {f: [float(np.percentile(df[f], 1)), float(np.percentile(df[f], 99))] for f in features if f != "DEPTH"}
    depth = [float(df["DEPTH"].min()), float(df["DEPTH"].max())] if "DEPTH" in features else []
    return TrainingDomain(
        basin=basin,
        n_wells=int(df["WELL"].nunique()),
        n_rows=int(len(df)),
        features=list(features),
        curve_ranges=ranges,
        depth_range_m=depth,
        lithologies=sorted(LITHOLOGY.get(int(c), str(c)) for c in np.unique(df[TARGET])),
    )


def train(df, kind: str = "gb", use_depth: bool = False, seed: int = 42, balanced: bool = False, basin: str = BASIN) -> LithologyModel:
    """Fit on every well in df and record the training domain."""
    feats = feature_list(use_depth)
    m = _fit(kind, df[feats].to_numpy(), df[TARGET].to_numpy(), seed, balanced)
    notes = ["evaluate with evaluate_by_well before trusting this model"]
    if use_depth:
        notes.append("DEPTH is a feature: predictions depend on where in the well they are, not only on the rock")
    return LithologyModel(m, feats, [int(c) for c in m.classes_], training_domain(df, feats, basin), kind, notes)


def check_applicability(domain: TrainingDomain, curves: dict, basin: str | None = None, max_outside: float = 0.2) -> list[str]:
    """Warnings for a well the model was not trained for. Empty list = nothing found, not a guarantee.

    curves maps mnemonic -> array in the model's units (RDEP in ohm.m; log10 is taken here).
    """
    warnings = []
    if basin is None:
        warnings.append("basin not stated: cannot confirm the well is like the training wells")
    elif basin.strip().lower() != domain.basin.lower():
        warnings.append(f"basin {basin!r} is not the training basin {domain.basin!r}")
    for f in domain.features:
        if f == "DEPTH":
            continue
        if f not in curves:
            warnings.append(f"curve {f} is missing")
            continue
        v = np.asarray(curves[f], dtype=float)
        v = v[np.isfinite(v) & (v != NULL_VALUE)]
        if f == "RDEP":
            v = np.log10(v[v > 0])
        if len(v) == 0:
            warnings.append(f"curve {f} has no valid samples")
            continue
        lo, hi = domain.curve_ranges[f]
        outside = float(np.mean((v < lo) | (v > hi)))
        # 2 % is outside by construction (P1..P99); only flag well beyond that
        if outside > max_outside:
            warnings.append(f"{f}: {outside:.0%} of samples outside the training P1-P99 range [{lo:.3g}, {hi:.3g}]")
    return warnings


def explain_shap(model: LithologyModel, X, max_rows: int = 3000, seed: int = 42) -> dict:
    """SHAP for a tree model (kind tree, rf or gb).

    Returns features, rows (indices into X), pred (class codes), per_row (n, features: SHAP of the
    predicted class, log-odds for gb) and importance (mean |SHAP| over rows and classes) with a rank.
    """
    import shap

    X = np.asarray(X, dtype=float)
    rng = np.random.default_rng(seed)
    rows = np.sort(rng.choice(len(X), size=min(max_rows, len(X)), replace=False))
    sv = shap.TreeExplainer(model.model).shap_values(X[rows])
    arr = np.stack(sv, axis=-1) if isinstance(sv, list) else np.asarray(sv)
    if arr.ndim == 2:  # a binary model, one output
        arr = arr[..., None]
    importance = np.abs(arr).mean(axis=(0, 2))
    pred = model.predict(X[rows])
    pred_idx = np.array([model.classes.index(int(p)) for p in pred])
    per_row = arr[np.arange(arr.shape[0]), :, pred_idx]
    return {
        "features": model.features,
        "rows": rows,
        "pred": pred,
        "per_row": per_row,
        "importance": dict(zip(model.features, importance.tolist())),
        "rank": {f: int(r) + 1 for r, f in enumerate(np.array(model.features)[np.argsort(-importance)])},
    }
