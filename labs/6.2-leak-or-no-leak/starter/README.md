# Starter · Lab 6.2

1. Install the libraries (once):

   ```bash
   pip install numpy scipy scikit-learn
   ```

   With uv: `uv add numpy scipy scikit-learn`.

2. Fetch the data (64 MB, into `SPUDSHIP_DATA_DIR`, default `~/.spudship/data`):

   ```bash
   python data/fetch.py leak-hydrophone-acoustic
   ```

3. Run `python labs/6.2-leak-or-no-leak/starter/leak_starter.py`. It reads the recordings straight from the zip, prints how many windows each layout and hydrophone gives, and stops at the `TODO(human)`: you choose the split.

## What is in the data

A 47 m PVC water-distribution testbed (152.4 mm pipe) built in a laboratory. It stands in for a field line: this is not a well, and nothing here has been tried downhole.

- **Recordings:** 120 leak / no-leak hydrophone files plus 2 of ambient noise. Names say everything: `LO_OL_ND_NN_H1` = looped layout, orifice leak, no demand, no background noise, hydrophone H1.
- **Classes:** circumferential crack (CC), gasket leak (GL), longitudinal crack (LC), orifice leak (OL), no leak (NL). Four leak classes against one: 80% of the windows are leaks.
- **Site and device:** two layouts (BR branched, LO looped) and two hydrophones (H1, H2). H1 and H2 recorded the same run at the same time.

Known traps, all real:

- **No header.** Headerless 32-bit little-endian PCM. The sample rate, 8 000 Hz, is only on the dataset page. Any other value moves every frequency without an error.
- **Length.** The page says 30 s, but the files hold 285 000 to 490 000 samples. The publisher's converter keeps the first 240 000 (30 s); so does the starter.
- **Where the energy is.** Almost all of it is below 200 Hz. Above 200 Hz the level falls to -80 to -125 dB re full scale.
- **The installation is loud.** Absolute band levels tell which layout was recorded with 95.7% accuracy and which hydrophone with 96.3%. A model can learn the site instead of the leak.

## Source

Aghashahi, M., Sela, L., & Banks, M. K. (2022). Dataset of Leak Simulations in Experimental Testbed Water Network (Version 2) [Data set]. Mendeley Data. https://doi.org/10.17632/xw44wv2g88.2. Licensed CC BY 4.0 (checked on the dataset page, 5 December 2026). Changes: first 30 s of each recording, mean removed, 2 s windows, band features. Manifest id: `leak-hydrophone-acoustic`.
