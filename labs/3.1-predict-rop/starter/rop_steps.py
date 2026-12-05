"""Lab 3.1 starter: predict ROP on wells the model never saw, in small steps with a checkpoint after each.

Install once:  pip install pandas pyarrow huggingface_hub scikit-learn
Fetch data:    see README.md (three files from the Geothermal Data Repository; 16A streams from Hugging Face)
Run:           python rop_steps.py

Each step ends with a CHECKPOINT. If a checkpoint fails, stop and fix that step before you go on:
a model trained on a broken table is a broken model with a good-looking score.
"""
import os
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

DATA = Path(os.environ.get("SPUDSHIP_DATA_DIR") or Path.home() / ".spudship" / "data")
FT_TO_M, KLBF_TO_KN, GPM_TO_LPM, PSI_TO_KPA = 0.3048, 4.4482216, 3.785411784, 6.894757293
FEATURES = ["wob_kn", "rpm", "flow_lpm", "spp_kpa"]

# ---------------------------------------------------------------- step 1: load one well, look at it
df = pd.read_parquet("hf://datasets/KoopaK/spud-ship-forge16a/drilling_10s.parquet",
                     columns=["row", "total_depth", "on_bottom", "weight_on_bit", "top_drive_rpm", "flow_in", "pump_pressure"])
df = df.sort_values("row")
print(df.describe().T[["min", "50%", "max"]])
# CHECKPOINT 1: total_depth reaches 735,423 ft in this file. The well's TD is 10,987 ft MD. Which rows are spikes?

# ---------------------------------------------------------------- step 2: on bottom only
on = df["on_bottom"].eq(1).fillna(False)  # null flag counts as off bottom
print(f"on bottom: {on.mean():.1%} of samples")
# CHECKPOINT 2: off-bottom samples (connections, trips, circulating) are most of the file. None of them is drilling.

# ---------------------------------------------------------------- step 3: one row per foot of new hole
d = df["total_depth"].to_numpy(float)
step = np.diff(d, prepend=np.nan)
prev_on = np.r_[False, on.to_numpy()[:-1]]
step = np.where(on & prev_on & (step >= 0) & (step <= 5), step, 0.0)  # forward, small steps only
s = pd.DataFrame({"foot": np.floor(d), "step_ft": step, "wob_kn": df["weight_on_bit"] * KLBF_TO_KN,
                  "rpm": df["top_drive_rpm"], "flow_lpm": df["flow_in"] * GPM_TO_LPM,
                  "spp_kpa": df["pump_pressure"] * PSI_TO_KPA})[on.to_numpy()]
g = s.groupby("foot")
feet = g[FEATURES].median().assign(n=g.size(), rop_m_h=g["step_ft"].sum() * FT_TO_M / (g.size() * 10 / 3600))
feet = feet[(feet["n"] >= 2) & feet["rop_m_h"].between(0.15, 150)].reset_index()
feet["depth_m"] = feet.pop("foot") * FT_TO_M  # m MD from rig floor
print(feet[["rop_m_h", *FEATURES]].describe().T[["min", "50%", "max"]])
# CHECKPOINT 3: median ROP should be a drilling rate (tens of ft/h, a few to ~20 m/h), not a rig-day average.

# ---------------------------------------------------------------- step 4: the other wells
# Build the same per-foot table for 16B(78)-32, 56-32 and 58-32 (see README.md for each file's columns
# and how to tell on bottom), then stack all four with a `well` column.
# CHECKPOINT 4: print feet per well, depth range per well, and which features each well actually recorded.

# ---------------------------------------------------------------- step 5: the split
# TODO(human): choose how to split feet into train and test. Write the splitter yourself, then ask your
# agent to explain why it is the right one for a model that will be used on the NEXT well.
# Hint: sklearn.model_selection has KFold and GroupKFold. Which one keeps a whole well out of training?
splits = None

# ---------------------------------------------------------------- step 6: train, predict, score per well
# For each split: HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, random_state=42) on FEATURES.
# Score every held-out well on its own: the median absolute error of stand-average ROP (28 m stands), in %.
# CHECKPOINT 6: one number per well, compared with the spread you wrote in your acceptance criterion.
