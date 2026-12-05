"""Split experiment for the split simulator (labs 3.1, 4.1, 4.3).

Same model, three evaluations on real FORCE 2020 wells:
  (a) random 80/20 split of rows pooled across wells
  (b) GroupKFold by well
  (c) the leak: depth added as a feature, random split (and, for completeness, by well)

Run from the repo root (fetch the data first: uv run python data/fetch.py force2020-las --yes):
  uv run --with pandas --with scikit-learn --with lasio --with numpy python site/scripts/split_experiment.py [zip_path]
Writes site/public/data/force2020/split_results.json. Raw data is never copied into the repo.
"""

import io
import json
import os
import random
import sys
import warnings
import zipfile
from pathlib import Path

import lasio
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import GroupKFold, ShuffleSplit

warnings.filterwarnings("ignore")

SEED = 42
N_WELLS = 16
N_FOLDS = 5
SUBSAMPLE = 5  # keep every 5th row (0.152 m step -> 0.76 m)
STRIP_BLOCKS = 40
CURVES = ["GR", "RHOB", "NPHI", "RDEP", "DTC"]
TARGET = "FORCE_2020_LITHOFACIES_LITHOLOGY"
MIN_ROWS = 2000
MIN_CLASSES = 4
RF_PARAMS = dict(n_estimators=100, min_samples_leaf=1, n_jobs=-1, random_state=SEED)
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
REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "site" / "public" / "data" / "force2020" / "split_results.json"
ZIP_NAME = "LAS_files_Force_2020_all_wells_train_test_blind_hidden_final.zip"


def find_zip() -> Path:
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    base = Path(os.environ.get("SPUDSHIP_DATA_DIR") or Path.home() / ".spudship" / "data")
    return base / "force2020-las" / ZIP_NAME


def load_well(zf: zipfile.ZipFile, name: str):
    las = lasio.read(io.StringIO(zf.read(name).decode("utf-8", errors="replace")))
    df = las.df()
    if not all(c in df.columns for c in CURVES + [TARGET]):
        return None
    df = df[CURVES + [TARGET]].copy()
    df["DEPTH"] = df.index.to_numpy(dtype=float)
    df = df.iloc[::SUBSAMPLE].replace([-999.25, np.inf, -np.inf], np.nan).dropna()
    # physical bounds before modelling (GR API, RHOB g/cm3, NPHI v/v, DTC us/ft, RDEP ohm.m)
    df = df[(df["GR"] >= 0) & df["RHOB"].between(1.0, 3.2) & df["NPHI"].between(-0.15, 1.0) & df["DTC"].between(40, 240) & (df["RDEP"] > 0)]
    df["RDEP"] = np.log10(df["RDEP"])  # resistivity spans decades
    df[TARGET] = df[TARGET].astype(int)
    if len(df) < MIN_ROWS or df[TARGET].nunique() < MIN_CLASSES or not df[TARGET].isin(LITHOLOGY).all():
        return None
    return df


def baseline_acc(y_tr, y_te) -> float:
    vals, counts = np.unique(y_tr, return_counts=True)
    return float(np.mean(y_te == vals[np.argmax(counts)]))


def score(y_tr, y_te, pred) -> dict:
    return {
        "accuracy": round(float(accuracy_score(y_te, pred)), 4),
        "macro_f1": round(float(f1_score(y_te, pred, average="macro")), 4),
        "baseline": round(baseline_acc(y_tr, y_te), 4),
    }


def mean_of(folds: list) -> dict:
    return {k: round(float(np.mean([f[k] for f in folds])), 4) for k in ("accuracy", "macro_f1", "baseline")}


def main() -> None:
    zpath = find_zip()
    random.seed(SEED)
    with zipfile.ZipFile(zpath) as zf:
        names = sorted(n for n in zf.namelist() if n.lower().endswith(".las"))
        random.shuffle(names)
        wells = {}
        for n in names:
            df = load_well(zf, n)
            if df is not None:
                wells[Path(n).stem] = df
                print(f"  kept {Path(n).stem}: {len(df)} rows", flush=True)
            if len(wells) == N_WELLS:
                break
    order = sorted(wells)
    all_df = []
    for w in order:
        d = wells[w].copy()
        d["WELL"] = w
        all_df.append(d)
    import pandas as pd

    data = pd.concat(all_df, ignore_index=True)
    y = data[TARGET].to_numpy()
    groups = data["WELL"].to_numpy()
    X = data[CURVES].to_numpy()
    Xd = data[CURVES + ["DEPTH"]].to_numpy()

    def run(splits, features):
        folds, held = [], []
        for tr, te in splits:
            m = RandomForestClassifier(**RF_PARAMS).fit(features[tr], y[tr])
            pred = m.predict(features[te])
            folds.append(score(y[tr], y[te], pred))
            held.append((te, pred, tr))
        return folds, held

    rand = list(ShuffleSplit(n_splits=N_FOLDS, test_size=0.2, random_state=SEED).split(X))
    grp = list(GroupKFold(n_splits=N_FOLDS).split(X, y, groups))
    scen, held_by_well = {}, None
    for key, splits, feats in [
        ("random", rand, X),
        ("by_well", grp, X),
        ("random_depth", rand, Xd),
        ("by_well_depth", grp, Xd),
    ]:
        folds, held = run(splits, feats)
        scen[key] = {"folds": folds, "mean": mean_of(folds)}
        if key == "by_well":
            held_by_well = held
        print(f"  {key}: {scen[key]['mean']}", flush=True)

    # per-well scores from the by-well folds, and the wells held out in each fold
    by_well_folds = [sorted(set(groups[te])) for te, _, _ in held_by_well]
    per_well = {}
    for te, pred, tr in held_by_well:
        for w in set(groups[te]):
            mk = groups[te] == w
            per_well[w] = score(y[tr], y[te][mk], pred[mk])

    # classes, most common first
    codes, counts = np.unique(y, return_counts=True)
    ranked = sorted(zip(codes, counts), key=lambda t: -t[1])
    idx = {int(c): i for i, (c, _) in enumerate(ranked)}
    classes = [{"id": i, "code": int(c), "name": LITHOLOGY[int(c)], "share": round(float(n / len(y)), 4)} for i, (c, n) in enumerate(ranked)]
    shale_codes = (65000,)  # Shale only; Sandstone/Shale is its own class

    well_out = []
    for w in order:
        d = wells[w]
        lab = np.array([idx[int(v)] for v in d[TARGET]])
        blocks = np.array_split(np.arange(len(lab)), STRIP_BLOCKS)
        strip = [int(np.bincount(lab[b]).argmax()) for b in blocks]
        well_out.append(
            {
                "name": w,
                "n_rows": int(len(d)),
                "depth_min_m": round(float(d["DEPTH"].min()), 1),
                "depth_max_m": round(float(d["DEPTH"].max()), 1),
                "shale_share": round(float(d[TARGET].isin(shale_codes).mean()), 4),
                "strip": strip,
                "by_well": per_well[w],
            }
        )

    out = {
        "schema": 1,
        "dataset": {
            "id": "force2020-las",
            "title": "FORCE 2020 well log and lithofacies dataset (Norwegian North Sea)",
            "source_url": "https://zenodo.org/records/4351156",
            "licence": "CC-BY-4.0",
            "licence_url": "https://creativecommons.org/licenses/by/4.0/",
            "attribution": "Bormann, P., Aursand, P., Dilib, F., Manral, S., & Dischington, P. (2020). FORCE 2020 Well well log and lithofacies dataset for machine learning competition [Data set]. Zenodo. https://doi.org/10.5281/zenodo.4351156. Licensed CC BY 4.0; original well logs from the Norwegian government under NLOD 2.0.",
            "changes": f"{N_WELLS} wells chosen by seeded shuffle; every {SUBSAMPLE}th sample kept; rows with a null in any used curve dropped; log10 of RDEP; only scores and a {STRIP_BLOCKS}-block lithology strip per well are published, not the logs.",
        },
        "settings": {
            "model": "RandomForestClassifier",
            "model_params": {k: v for k, v in RF_PARAMS.items() if k != "n_jobs"},
            "seed": SEED,
            "features": CURVES,
            "depth_feature": "DEPT (m MD)",
            "target": TARGET,
            "n_wells": len(order),
            "n_rows": int(len(y)),
            "subsample_every": SUBSAMPLE,
            "random_split": f"ShuffleSplit, {N_FOLDS} repeats, 20% test, pooled rows",
            "by_well_split": f"GroupKFold, {N_FOLDS} folds, grouped by well (deterministic)",
            "baseline": "accuracy of always predicting the training set's most common class",
            "shale_share_note": "share of rows labelled Shale (65000)",
            "overall_shale_share": round(float(np.isin(y, shale_codes).mean()), 4),
            "strip_blocks": STRIP_BLOCKS,
        },
        "classes": classes,
        "wells": well_out,
        "by_well_folds": by_well_folds,
        "scenarios": scen,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")

    print("\n| scenario | accuracy | macro-F1 | majority baseline | folds (acc) |")
    print("|---|---:|---:|---:|---|")
    for key, label in [
        ("random", "random 80/20"),
        ("by_well", "by well (GroupKFold)"),
        ("random_depth", "random + depth (leak)"),
        ("by_well_depth", "by well + depth"),
    ]:
        m = scen[key]["mean"]
        accs = ", ".join(f"{f['accuracy']:.3f}" for f in scen[key]["folds"])
        print(f"| {label} | {m['accuracy']:.3f} | {m['macro_f1']:.3f} | {m['baseline']:.3f} | {accs} |")
    print(f"\nshale share overall {out['settings']['overall_shale_share']:.3f}; per well:",
          ", ".join(f"{w['name']}={w['shale_share']:.2f}" for w in well_out))


if __name__ == "__main__":
    main()
