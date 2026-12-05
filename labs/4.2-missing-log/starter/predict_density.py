"""Lab 4.2 starter: predict density (RHOB) from GR, NPHI, RDEP and DTC on FORCE 2020, with a P10-P90 band.

Fetch the data once (170 MB ZIP, cached in SPUDSHIP_DATA_DIR, default ~/.spudship/data):
    uv run python data/fetch.py force2020-las --yes
Install once:  pip install lasio pandas numpy scikit-learn
Run:           python predict_density.py [path/to/the.zip]
"""
import io
import os
import sys
import warnings
import zipfile
from pathlib import Path

import lasio
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

warnings.filterwarnings("ignore")
ZIP = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    os.environ.get("SPUDSHIP_DATA_DIR") or Path.home() / ".spudship" / "data"
) / "force2020-las" / "LAS_files_Force_2020_all_wells_train_test_blind_hidden_final.zip"
CURVES = ["GR", "RHOB", "NPHI", "RDEP", "DTC"]
FEATURES = ["GR", "NPHI", "RDEP", "DTC"]  # depth is NOT a feature: the tool must work at any depth
TARGET = "RHOB"
# Physical bounds (AGENTS.md): checked on the inputs before modelling, and on every prediction.
BOUNDS = {"GR": (0, None), "RHOB": (1.0, 3.2), "NPHI": (-0.15, 1.0), "DTC": (40, 240), "RDEP": (0.01, None)}

wells = {}
with zipfile.ZipFile(ZIP) as zf:
    for name in sorted(n for n in zf.namelist() if n.lower().endswith(".las")):
        df = lasio.read(io.StringIO(zf.read(name).decode("utf-8", errors="replace"))).df()
        if not set(CURVES) <= set(df.columns):
            continue
        df = df[CURVES].iloc[::5].dropna()  # lasio already turned -999.25 into NaN; keep every 5th sample
        for c, (lo, hi) in BOUNDS.items():
            df = df[(df[c] >= lo) if hi is None else df[c].between(lo, hi)]
        if len(df) >= 1000:
            wells[Path(name).stem] = df.assign(WELL=Path(name).stem)
data = pd.concat(wells.values(), ignore_index=True)
data["RDEP"] = np.log10(data["RDEP"])  # resistivity spans decades
print(f"{len(wells)} wells, {len(data):,} samples")

# TODO(human): choose how to split. Every sample of a well must be on the same side, or the
# score measures how well the model remembers a well, not how it predicts a new one.
# Hint: sklearn.model_selection.GroupKFold with groups=data["WELL"].
splits = None

# TODO(human): the decision tolerance. How big a density error would change your porosity
# (and your net-pay call)? Write it down before you look at the score.
TOLERANCE = None  # g/cm3

if splits is not None:
    for k, (tr, te) in enumerate(splits):
        X, y = data[FEATURES].to_numpy(), data[TARGET].to_numpy()
        q = {a: HistGradientBoostingRegressor(loss="quantile", quantile=a, random_state=0).fit(X[tr], y[tr]).predict(X[te])
             for a in (0.1, 0.5, 0.9)}
        p50 = np.clip(q[0.5], *BOUNDS[TARGET])
        cover = np.mean((y[te] >= q[0.1]) & (y[te] <= q[0.9]))
        print(f"fold {k}: wells {sorted(set(data.WELL.iloc[te]))[:3]}..., MAE {np.mean(np.abs(p50 - y[te])):.3f} g/cm3, "
              f"P10-P90 coverage {cover:.0%} (nominal 80%)")
