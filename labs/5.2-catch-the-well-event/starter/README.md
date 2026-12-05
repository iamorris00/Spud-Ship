# Starter · Lab 5.2

1. Install the libraries (once):

   ```bash
   pip install pandas pyarrow huggingface_hub
   ```

   With uv: `uv add pandas pyarrow huggingface_hub`.

2. Run `python detect.py`. It downloads one real 3W instance (about 0.4 MB) from the Hugging Face mirror, makes 1-minute means and prints the labels. The scaler rows are a `TODO(human)`: you decide which minutes define "normal", and you prove the score never uses the future.

3. For the full evaluation (651 real instances, 259 MB), the course's script fetches only the files it needs into `SPUDSHIP_DATA_DIR`:

   ```bash
   uv run --with pandas --with pyarrow --with huggingface_hub python -I site/scripts/lab5_2_prepare.py
   ```

   Give your agent the [dataset card](https://huggingface.co/datasets/Yahya2491/3w-pipeline) and `dataset.ini` (column names, units, labels) before you prompt it.

## What is in the data

Petrobras 3W v2.0.0: each Parquet file is one **instance**, one well over a few hours to a few days, sampled every second. This lab uses only real instances (`WELL-*`) of six classes:

| Class | Event | Real instances | Used in the event score (have a transient and a steady state) |
|---|---|---|---|
| 0 | Normal operation | 594 | – (false alarms) |
| 1 | Abrupt increase of BSW | 4 | 4 |
| 2 | Spurious closure of DHSV | 22 | 11 |
| 5 | Rapid productivity loss | 11 | 7 |
| 6 | Quick restriction in PCK | 6 | 6 |
| 8 | Hydrate in production line | 14 | 12 |

Known traps, all real:

- **Units.** Pressures are in Pa (17,500,000 Pa = 175 bar), temperatures in °C. A constant written for one unit and applied to the other is a silent bug.
- **Labels.** `class` is per row: 0 normal, 100+n transient, n steady state. The first hour of every real instance has no label (12.25 % of real rows). `timestamp` is the index, not a column.
- **Sensors come and go.** Each instance has a different set of working sensors; some columns are all null or frozen.
- **Not one well.** False alarms concentrate on a few wells. Report them per well.

## Source

Petróleo Brasileiro S.A. (Petrobras). 3W Dataset v2.0.0, https://github.com/petrobras/3W. Data files licensed CC BY 4.0 (code Apache-2.0), as stated in the upstream README, section Licenses. Read from the byte-identical mirror [Yahya2491/3w-pipeline](https://huggingface.co/datasets/Yahya2491/3w-pipeline) (upstream commit d57c058). Manifest id: `petrobras-3w-hf`.
