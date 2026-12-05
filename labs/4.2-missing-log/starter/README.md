# Starter · Lab 4.2

1. Fetch the data once (170 MB ZIP, cached in `SPUDSHIP_DATA_DIR`, default `~/.spudship/data`):

   ```bash
   uv run python data/fetch.py force2020-las --yes
   ```

2. Install the libraries: `pip install lasio pandas numpy scikit-learn`.

3. Run `python predict_density.py`. It loads the wells that have GR, RHOB, NPHI, RDEP and DTC, filters them to physical bounds, and leaves two `TODO(human)`:
   - **the split.** Every sample of a well must fall on the same side. Write it yourself before the agent does.
   - **your tolerance.** How large a density error changes your porosity and your net-pay call? Write the number down before you look at a score.

4. Give your agent the spec and `AGENTS.md`. Ask for P10 / P50 / P90 and for a domain record stored with the model.

5. The reference solution is `assistant/src/spudship_assistant/missing_log.py` and `applicability.py`; the numbers in the lesson come from `site/scripts/missing_log_experiment.py`.

## What is in the data

FORCE 2020: Norwegian North Sea wells, units gAPI, g/cm3, m3/m3 (neutron, v/v), ohm.m and us/ft. 118 wells; 74 remain with at least 1,000 rows after nulls, physical bounds and keeping every 5th sample.

Known traps, all real:

- **Out-of-bounds readings.** Raw DTC runs from 7.4 to 320.5 us/ft; 176 samples are outside 40 to 240.
- **Wells are not rows.** Rows of one well are neighbours, not independent samples.
- **Not every well is sedimentary.** Utah FORGE 16A(78)-32 is granite: neutron in %, sonic near 52 us/ft, no density.

## Source

Bormann, P., Aursand, P., Dilib, F., Manral, S., & Dischington, P. (2020). FORCE 2020 Well well log and lithofacies dataset for machine learning competition [Data set]. Zenodo. https://doi.org/10.5281/zenodo.4351156. Licensed CC BY 4.0; original well logs from the Norwegian government under NLOD 2.0. Manifest id: `force2020-las`. FORGE: Gilmour et al. (2021), https://doi.org/10.15121/1777912, CC BY 4.0, manifest id `forge16a-web-logs`.
