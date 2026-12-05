"""Lab 2.2 starter: load the FORGE 16A(78)-32 10 s drilling data and look at it before you plot it.

Install once:  pip install pandas pyarrow huggingface_hub
Run:           python explore.py
"""
import pandas as pd
import pyarrow.parquet as pq
from huggingface_hub import HfFileSystem

URL = "hf://datasets/KoopaK/spud-ship-forge16a/drilling_10s.parquet"
CHANNELS = ["weight_on_bit", "top_drive_rpm", "top_drive_torque_ft_lbs", "rop_depth_hour",
            "hookload", "pump_pressure", "total_depth", "pit_volume_active"]

df = pd.read_parquet(URL, columns=["row", "time_local", "on_bottom", *CHANNELS])
df = df.sort_values("row")  # row is the true time order; time_local steps back 1 h on 2020-11-01

# Units live in each field's metadata. An empty unit means the source gave none.
with HfFileSystem().open(URL.removeprefix("hf://")) as fh:
    schema = pq.read_schema(fh)
for name in CHANNELS:
    meta = {k.decode(): v.decode() for k, v in (schema.field(name).metadata or {}).items()}
    unit = meta.get("unit") or "unit not stated"
    print(f"{name:26s} {unit:16s} {meta.get('unit_basis', '')}")

# Quick QC: the values as the rig recorded them, spikes included.
print(df[CHANNELS].describe().T[["min", "50%", "max"]])

# A two-day drilling window, 8-9 Dec 2020 (no DST step inside it).
win = df[(df.time_local >= "2020-12-08") & (df.time_local < "2020-12-10")]

# TODO(human): build a boolean mask over `win` that is True only while the bit is on bottom.
# Read the dataset card first: which column tells you, and what does it hold when it is missing?
on_bottom = None

if on_bottom is not None:
    print("mean ROP, all rows      :", round(win["rop_depth_hour"].mean(), 1), "ft/h")
    print("mean ROP, on bottom only:", round(win.loc[on_bottom, "rop_depth_hour"].mean(), 1), "ft/h")
