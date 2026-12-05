# Starter · Lab 4.1

1. Install the libraries (once):

   ```bash
   pip install lasio pandas numpy scikit-learn shap
   ```

   With uv: `uv add lasio pandas numpy scikit-learn shap`.

2. Fetch the data (162 MB, one ZIP of 118 LAS files; cached in `~/.spudship/data`):

   ```bash
   python data/fetch.py force2020-las --yes
   ```

3. Run `python explore.py`. It reads 20 wells, cleans them (nulls, physical bounds, log10 resistivity), prints the class shares, and leaves a `TODO(human)`: choose the features and the split, and write down which lithologies you care about and what recall each needs, before you see a score.

## What is in the data

FORCE 2020: Norwegian North Sea wells with a lithology label every 0.152 m (12 lithologies; codes in `explore.py` and in the spec). Curves used: GR (gAPI), RHOB (g/cm3), NPHI (v/v), RDEP (ohm.m, taken as log10), DTC (us/ft). Depth is MD in metres.

Known traps, all real:

- **Shale dominates.** About 6 samples in 10 are Shale. Always predicting Shale scores about 0.61 accuracy.
- **Rare lithologies.** Dolomite, anhydrite and basement are each 0.2% of samples or less. A recall on them rests on very few samples.
- **Depth.** `DEPTH` is a column in the frame you build. Do not use it as a feature.
- **Nulls.** -999.25 means no reading.

## Source

Bormann, P., Aursand, P., Dilib, F., Manral, S., & Dischington, P. (2020). FORCE 2020 Well well log and lithofacies dataset for machine learning competition [Data set]. Zenodo. https://doi.org/10.5281/zenodo.4351156. Licensed CC BY 4.0; original well logs from the Norwegian government under NLOD 2.0. Manifest id: `force2020-las`.

## The reference solution

`assistant/src/spudship_assistant/lithology.py` (and `tests/test_lithology.py`) is the Digital Well Assistant's version: by-well evaluation, per-class recall, majority baseline, SHAP, and a recorded training domain with an applicability check. Open it after you have written your own.
