# Starter · Lab 6.1

1. Install the libraries (once): `pip install numpy pandas pyarrow` (or `uv add numpy pandas pyarrow`).

2. Generate the synthetic well (about 3.4 MB, seeded, nothing to download):

   ```bash
   cd synthwell
   uv run synthwell generate --seed 42 --out ~/.spudship/data/synthwell
   ```

3. Run `python flow_zones.py ~/.spudship/data/synthwell/SW-1_dts.parquet`. It builds the depth × time matrix, asserts its shape, and stops at a `TODO(human)`: the geothermal baseline is your decision.

## What is in the data

**SW-1 (synthetic).** `SW-1_dts.parquet`, long format: `elapsed_h`, `md_m` (MD along the fibre from KB), `tvd_m`, `temperature_c`. 337 records every 30 min × 1,501 depths every 2 m. The answer key is in `DATA_CARD.md` (DTS section):

- Baseline 0-24 h; cold-water injection 24-60 h into the perforations at 2,430-2,480 m MD; warmback 60-168 h.
- Geothermal: 14 °C + 0.031 °C per metre of **TVD**. The well is vertical to 1,400 m MD, then builds to 30°.
- A small tubing leak at 2,318 m MD and a splice artifact at 1,200-1,202 m MD (+1.1 °C in every record).

**Utah FORGE 16B(78)-32 (real).** Neubrex DTS during the April 2024 stimulation. The full archive is 5.17 GB (five 1.11 GB HDF5 files), so `site/scripts/lab6_1_fetch_forge16b_dts.py` reads only the first ~79 h of the first file with two HTTP range requests (126.5 MB). Times are UTC, depth is ft MD from KB, temperature is °F. The fibre's down leg ends near 10,050 ft MD; the rest is the return.

## Source

- SW-1: Spud & Ship synthwell, seed 42, CC BY 4.0. Synthetic: not a real well.
- FORGE 16B: Jurick, D., & Guzik, A. (2024). Utah FORGE: Well 16B(78)-32 Distributed Temperature Sensing Data from April and May 2024 [Data set]. Geothermal Data Repository. https://doi.org/10.15121/2407047. Licensed CC BY 4.0. Manifest id: `forge16b-dts-2024`.
