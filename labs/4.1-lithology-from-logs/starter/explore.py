"""Lab 4.1 starter: load FORCE 2020 wells and evaluate a lithology model BY WELL.

Install once:  pip install lasio pandas numpy scikit-learn shap
Fetch data:    python data/fetch.py force2020-las --yes      (162 MB, CC BY 4.0, cached in ~/.spudship/data)
Run:           python explore.py [path/to/LAS_files_Force_2020_all_wells_train_test_blind_hidden_final.zip]
"""
import io
import random
import sys
import zipfile
from pathlib import Path

import lasio
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, recall_score
from sklearn.model_selection import GroupKFold

ZIP = Path(sys.argv[1]) if len(sys.argv) > 1 else (
    Path.home() / ".spudship" / "data" / "force2020-las" / "LAS_files_Force_2020_all_wells_train_test_blind_hidden_final.zip"
)
CURVES = ["GR", "RHOB", "NPHI", "RDEP", "DTC"]
TARGET = "FORCE_2020_LITHOFACIES_LITHOLOGY"
N_WELLS, SUBSAMPLE, SEED = 20, 5, 42

frames = []
with zipfile.ZipFile(ZIP) as zf:
    names = sorted(n for n in zf.namelist() if n.lower().endswith(".las"))
    random.Random(SEED).shuffle(names)
    for n in names:
        df = lasio.read(io.StringIO(zf.read(n).decode("utf-8", errors="replace"))).df()
        if not all(c in df.columns for c in CURVES + [TARGET]):
            continue
        df = df[CURVES + [TARGET]].iloc[::SUBSAMPLE].replace([-999.25, np.inf, -np.inf], np.nan).dropna()
        df["DEPTH"] = df.index.to_numpy(dtype=float)
        df = df[(df.GR >= 0) & df.RHOB.between(1.0, 3.2) & df.NPHI.between(-0.15, 1.0) & df.DTC.between(40, 240) & (df.RDEP > 0)]
        if len(df) < 2000:
            continue
        df["RDEP"] = np.log10(df["RDEP"])
        df["WELL"] = Path(n).stem
        frames.append(df)
        if len(frames) == N_WELLS:
            break
data = pd.concat(frames, ignore_index=True)
y = data[TARGET].astype(int).to_numpy()
print(f"{data.WELL.nunique()} wells, {len(data)} rows")
print("class shares:\n", pd.Series(y).value_counts(normalize=True).round(3).to_string())

# TODO(human): choose the features and the split. Two rules from the spec:
#   1. the split is by well (every row of a well is on the same side);
#   2. DEPTH is not a feature.
# Then decide which lithologies you care about and what recall each needs BEFORE you look at the scores.
features = None            # e.g. a list of column names
groups = None              # e.g. a column of well names
CARE = {}                  # e.g. {"Sandstone": 0.60, ...}  (lithology code -> minimum recall)

if features is not None and groups is not None:
    X = data[features].to_numpy()
    pred = np.empty_like(y)
    for tr, te in GroupKFold(n_splits=5).split(X, y, groups):
        pred[te] = RandomForestClassifier(n_estimators=100, n_jobs=-1, random_state=SEED).fit(X[tr], y[tr]).predict(X[te])
    vals, counts = np.unique(y, return_counts=True)
    print("accuracy   :", round(accuracy_score(y, pred), 3))
    print("majority   :", round(counts.max() / len(y), 3), "(always predict the most common class)")
    print("macro-F1   :", round(f1_score(y, pred, average="macro"), 3))
    for code, r in zip(vals, recall_score(y, pred, labels=vals, average=None, zero_division=0)):
        print(f"recall {code}: {r:.2f}  (n={int((y == code).sum())})")
