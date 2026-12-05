"""Lab 5.2 starter: score one real Petrobras 3W instance minute by minute, using only the past.

Install once:  pip install pandas pyarrow huggingface_hub
Run:           python detect.py
"""
import numpy as np
import pandas as pd
from huggingface_hub import hf_hub_download

# One real instance of class 2 (spurious closure of the DHSV), 6 hours at 1 Hz. About 0.5 MB.
FILE = "data/2/WELL-00011_20140823230118.parquet"
SENSORS = {"P-PDG": "Pa", "T-PDG": "degC", "P-TPT": "Pa", "T-TPT": "degC",
           "P-MON-CKP": "Pa", "T-JUS-CKP": "degC", "P-JUS-CKGL": "Pa", "P-ANULAR": "Pa"}
SPREAD_FLOOR = {"Pa": 1.0e5, "degC": 0.5}   # smallest spread allowed, per unit (1 bar; transmitter resolution)
CALIBRATION_MIN = 60                         # the first hour of every 3W instance has no label
THRESHOLD, PERSIST_MIN = 8.0, 5

path = hf_hub_download("Yahya2491/3w-pipeline", FILE, repo_type="dataset")
df = pd.read_parquet(path)          # timestamp is the index; sensor names are Portuguese abbreviations
print(df["class"].astype("Int64").value_counts(dropna=False).sort_index())
# class 0 normal, 102 transient into the event, 2 steady-state event (the operator's label), <NA> unlabeled

# 1-minute means. The bar labelled t holds the samples before t, so a bar never contains the future.
cols = [c for c in SENSORS if c in df and df[c].notna().mean() > 0.5 and df[c].std() > 0]
m = df[cols].resample("60s", label="right", closed="left").mean()
labels = df["class"].astype("float").resample("60s", label="right", closed="left").max()

# TODO(human): choose the rows that define "normal" for the scaler (mean and spread of each sensor).
# Hard rule from the spec: the score at minute t may use minutes <= t and nothing else.
# Ask yourself what happens to a minute-30 score if you fit on the whole series, and how you would prove it did not.
reference = None   # e.g. m.iloc[:???]

if reference is not None:
    mu = reference.mean()
    floor = pd.Series({c: SPREAD_FLOOR[SENSORS[c]] for c in cols})
    sd = reference.std().clip(lower=floor)
    score = ((m - mu) / sd).abs().max(axis=1)
    score.iloc[:CALIBRATION_MIN] = np.nan
    above = (score > THRESHOLD).fillna(False)
    alarm = above.rolling(PERSIST_MIN).sum().eq(PERSIST_MIN).idxmax() if above.any() else None
    onset = labels[labels == 102].index[0]
    label = labels[labels == 2].index[0]
    print("event starts", onset, "| operator label", label, "| first alarm", alarm)
