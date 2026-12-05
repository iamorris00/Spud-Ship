"""Lab 6.1 starter: flow zones from the SW-1 DTS warmback, against a baseline YOU state.

Install once:  pip install numpy pandas pyarrow
Data:          cd synthwell && uv run synthwell generate --seed 42 --out ~/.spudship/data/synthwell
Run:           python flow_zones.py ~/.spudship/data/synthwell/SW-1_dts.parquet
"""
import sys

import numpy as np
import pandas as pd

df = pd.read_parquet(sys.argv[1])
W = df.pivot(index="md_m", columns="elapsed_h", values="temperature_c")  # rows = depth, columns = time
md, hours = W.index.to_numpy(float), W.columns.to_numpy(float)
tvd = df[df.elapsed_h == 0].set_index("md_m").tvd_m.reindex(md).to_numpy(float)
assert W.shape == (md.size, hours.size), "matrix must be (depth, time)"
print(f"{md.size} depths ({md[0]:g}-{md[-1]:g} m MD) x {hours.size} records ({hours[0]:g}-{hours[-1]:g} h)")

# TODO(human): the geothermal baseline. Decide, and write down next to the code:
#   1. which records are undisturbed (read DATA_CARD.md: when does injection start?),
#   2. which depth reference the gradient lives in (MD or TVD?),
#   3. which quiet interval you fit on (avoid the top few metres, the splice and anything near the perforations).
pre = None              # e.g. the mean of the undisturbed records, one value per depth
z_ref = None            # md or tvd
interval = (None, None)  # (top, bottom) in m of z_ref

s = (z_ref >= interval[0]) & (z_ref <= interval[1])
g, a = np.polyfit(z_ref[s], pre[s], 1)
sd = float(np.std(pre[s] - (a + g * z_ref[s])))
print(f"Baseline: {a:.2f} degC + {g * 1000:.2f} degC/km, fitted on {interval} m, residual sd {sd:.2f} degC")

j = int(np.argmin(np.abs(hours - 108)))
assert abs(hours[j] - 108) < 0.5, f"picked t = {hours[j]} h, not 108 h"
dT = W.iloc[:, j].to_numpy() - (a + g * z_ref)
print(f"t = {hours[j]:g} h: coldest departure {dT.min():.2f} degC at {md[np.argmin(dT)]:g} m MD")
# Next (with your agent): group departing samples into zones with top, bottom and peak, and for each one
# run the test that would prove it wrong (see the lesson, step 4).
