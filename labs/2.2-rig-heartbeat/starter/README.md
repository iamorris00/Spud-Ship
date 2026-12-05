# Starter · Lab 2.2

1. Install the libraries (once):

   ```bash
   pip install pandas pyarrow huggingface_hub plotly
   ```

   With uv: `uv add pandas pyarrow huggingface_hub plotly`. `huggingface_hub` is what lets pandas read `hf://` paths.

2. Run `python explore.py`. It streams the data straight from Hugging Face (about 35 MB, nothing to unzip):

   ```python
   import pandas as pd
   df = pd.read_parquet("hf://datasets/KoopaK/spud-ship-forge16a/drilling_10s.parquet")
   ```

   It prints each channel's unit (or "unit not stated"), the min / median / max of each channel, and leaves a `TODO(human)` for the on-bottom mask.

3. Read the [dataset card](https://huggingface.co/datasets/KoopaK/spud-ship-forge16a) before you prompt your agent. Give the agent the card too.

## What is in the data

Utah FORGE well 16A(78)-32 (geothermal, Utah; granite below about 4,700 ft), rig sensors every 10 s from 25 Oct 2020 to 5 Jan 2021: 608,676 rows, 37 columns. Units are in each Parquet field's metadata.

Known traps, all real:

- **Time.** `time_local` has no time zone, 1-minute resolution (up to six rows share a timestamp), and steps back one hour on 2020-11-01 at 01:59 (row 54,933). Order by `row`.
- **On bottom.** There is no bit-depth channel. Use the rig's `on_bottom` flag (0/1; 1,049 nulls in the file).
- **Spikes kept.** ROP up to 147,629 ft/h, `total_depth` up to 735,423 ft (the well's TD is 10,987 ft MD), WOB down to -15,600 klbf.
- **Units not stated.** For example `pit_volume_active` (bbl likely) and `downhole_torque` (two published copies disagree).

## Source

Derived from: McLennan, J., Nash, G., Moore, J., Skowron, G., & Woolsey, S. (2021). Utah FORGE: Well 16A(78)-32 Drilling Data [Data set]. Geothermal Data Repository. Energy and Geoscience Institute at the University of Utah. https://doi.org/10.15121/1776602. Licensed CC BY 4.0. Changes: -999.25 to null, typed columns, snake_case names, time parsed (naive), converted to Parquet. Manifest id: `forge16a-hf-drilling-10s`.
