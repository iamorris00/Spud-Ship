# Starter · Lab 3.1

1. Install the libraries (once): `pip install pandas pyarrow huggingface_hub scikit-learn`, or `uv add` the same.
2. Fetch the three files that are not on Hugging Face (about 36 MB transferred, 140 MB on disk), from the repo root:

   ```bash
   python data/fetch.py forge56-32-drilling-10s-csv
   python data/fetch.py forge58-32-pason-per-foot-csv
   python data/fetch.py forge16b-drilling-las
   ```

   16A(78)-32 streams from Hugging Face (`KoopaK/spud-ship-forge16a`, `drilling_10s.parquet`, 35 MB).
3. Run `python rop_steps.py` and work down it. Each step ends with a `CHECKPOINT` comment: run it, read the numbers, and only then go on. The `TODO(human)` in step 5 is the split. Write it yourself before your agent does.
4. The finished reference solution is `assistant/src/spudship_assistant/rop.py` (tests in `assistant/tests/test_rop.py`). Do not open it until you have a result of your own to compare.

## What is in the data

| Well | File | Sampling | What it has | What it lacks |
|---|---|---|---|---|
| 16A(78)-32 | Parquet | 10 s | WOB, RPM, flow, pump pressure, `on_bottom` flag | bit depth |
| 16B(78)-32 | Pason LAS | 10 s | WOB, RPM, pump output, standpipe pressure, bit and hole depth | an on-bottom flag (use bit depth within 0.5 ft of hole depth) |
| 56-32 | Pason CSV | 10 s | WOB, rotary RPM, bit and hole depth | pump flow and pressure (null, not zero) |
| 58-32 | processed CSV | one row per foot | WOB, RPM, flow, pump pressure, ROP | on-bottom samples (already per foot) |

Known traps, all real:

- **Spikes.** 16A has hole depth up to 735,423 ft in a well that is 10,987 ft deep, and ROP up to 147,629 ft/h. Drop impossible feet before you group.
- **Nulls.** `-999.25` in the 16B and 56-32 files is a null. 56-32 has rows with an extra comma in the trailing Memos field: keep the first 16 fields.
- **Units.** Everything is in ft, klbf, gal/min and psi. Convert once, to SI. 58-32 "surface torque" is a hydraulic gauge in psi: this lab does not use torque.
- **Four wells is few.** A conclusion drawn from four wells is narrow. Say so in your report.

## Source

All four wells: Utah FORGE drilling data, Geothermal Data Repository, Energy and Geoscience Institute at the University of Utah, CC BY 4.0. Submissions 1283 (16A), 1516 (16B), 1295 (56-32), 1113 (58-32), each at `https://gdr.openei.org/submissions/<n>`.
