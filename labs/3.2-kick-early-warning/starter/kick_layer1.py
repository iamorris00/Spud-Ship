"""Lab 3.2 starter: layer 1 of a kick alarm (a threshold on flow out - flow in), scored the way a driller scores it.

SYNTHETIC DATA: synthwell wells (see README.md for how to generate them).
Install once:  pip install pandas pyarrow pyyaml
Run:           python kick_layer1.py ~/.spudship/data/synthwell-23 ~/.spudship/data/synthwell-29
"""
import sys
from pathlib import Path

import pandas as pd
import yaml

LIMIT = 0.10          # m3/min, flow out above flow in
SUSTAIN = 6           # samples (10 s each) the 60 s mean must stay above LIMIT
MERGE = pd.Timedelta("5min")   # flags closer than this are one alarm


def find(obj, key):
    """planted_defects.yaml nests its events; return the dict called `key`."""
    if isinstance(obj, dict):
        if isinstance(obj.get(key), dict):
            return obj[key]
        for v in obj.values():
            if (found := find(v, key)) is not None:
                return found
    return None


def connection_mask(df: pd.DataFrame) -> pd.Series:
    # TODO(human): return a boolean Series, True where the rig is NOT drilling with steady pumps.
    # Read the well's DATA_CARD.md first: what do flow in and flow out do when the pumps stop at a connection,
    # and for how long after they restart? Then decide your rule and write it here.
    return pd.Series(False, index=df.index)


def score(folder: Path) -> dict:
    df = pd.read_parquet(folder / "SW-1_drilling_10s.parquet")
    kick = find(yaml.safe_load((folder / "planted_defects.yaml").read_text(encoding="utf-8")), "kick")
    onset, crew, shut, back = (pd.Timestamp(kick[k]) for k in
                               ("onset_utc", "detected_utc", "shut_in_start_utc", "back_to_drilling_utc"))

    dq = (df["flow_out_m3_min"] - df["flow_in_m3_min"]).where(~connection_mask(df))   # NaN, never 0, when masked
    dq60 = dq.rolling(6, min_periods=4).mean()                                          # causal: past samples only
    flag = (dq60 > LIMIT).astype(int).rolling(SUSTAIN).sum() == SUSTAIN

    t = df.loc[flag, "time_utc"]
    starts = t[t.diff().isna() | (t.diff() > MERGE)]
    false_alarms = int(((starts < onset) | (starts > back)).sum())
    tours = ((df.time_utc.iloc[-1] - df.time_utc.iloc[0]) - (back - onset)) / pd.Timedelta("12h")
    hits = t[(t >= onset) & (t <= shut)]
    lead = (crew - hits.iloc[0]).total_seconds() / 60 if len(hits) else None
    return {"well": folder.name, "false_alarms": false_alarms, "tours": round(tours, 2), "lead_min": lead}


if __name__ == "__main__":
    rows = [score(Path(p).expanduser()) for p in sys.argv[1:]]
    for r in rows:
        print(r)
    fa, tours = sum(r["false_alarms"] for r in rows), sum(r["tours"] for r in rows)
    print(f"{fa} false alarms in {tours:.1f} tours = {fa / tours:.2f} per tour; "
          f"lead before the crew (min): {[None if r['lead_min'] is None else round(r['lead_min'], 1) for r in rows]}")
