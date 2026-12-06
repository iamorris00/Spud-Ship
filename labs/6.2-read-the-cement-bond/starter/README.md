# Starter · Lab 6.2

1. Install the library (once):

   ```bash
   pip install numpy
   ```

   With uv: `uv add numpy`.

2. The data is already in the repository (about 2 MB, CC BY 4.0): `site/public/data/cement-bond/`. To rebuild it from the 720 MB DLIS, fetch `forge16b-intcasing-cbl` (490 MB zip, into `SPUDSHIP_DATA_DIR`) and run `site/scripts/lab6_2_cement_extract.py`.

3. Run `python labs/6.2-read-the-cement-bond/starter/cement_starter.py`. It finds the collars on the CCL, removes the CBL around them, computes the bond index and the ultrasonic solid fraction, and stops at the `TODO(human)`: the rule that turns the evidence into a call.

## What is in the data

Utah FORGE 16B(78)-32, a geothermal well in Utah. The logs are of the 11.75 in, 65 lbm/ft intermediate casing (0–4,839 ft, in 14.75 in hole), run on 08 May 2023 with fresh water in the casing. Above 1,100 ft it sits inside the 16 in casing, so the "annulus" there is between two strings.

| File | What | Step |
|---|---|---|
| `cbl_tracks.json` | CBL amplitude (mV, 3 ft receiver), TT (us), GR (gAPI), CCLU (casing collar locator) and AIAV (ultrasonic average impedance, Mrayl) | 0.5 ft |
| `vdl.json` | VDL waveforms, depth × time, 200–1200 us, % of full scale | 2 ft |
| `usit_ai.json` | Ultrasonic acoustic impedance behind casing, depth × 72 azimuth bins of 5°, Mrayl | 2 ft |

Depth is m MD from KB (KB is 30.5 ft above ground level); the source unit (ft) is kept in the metadata.

Known traps, all real:

- **Collars.** The CBL drops below 10 mV for a foot or two at every collar (about every 40 ft). That is the pipe, not cement. Remove it before you read bond.
- **No good-bond interval.** The CBL reads 38–48 mV (250 ft medians) over the whole string, near the 47 mV free-pipe reference. You cannot calibrate the 100 % bond amplitude on this log: state the value you assume.
- **Two logs that disagree.** Below about 950 ft the ultrasonic map says solid (250 ft medians of 3.1–4.9 Mrayl over 950–3,500 ft) where the CBL says free pipe. That pattern has a name. No pressure pass is recorded, so it stays a hypothesis.
- **No orientation.** The 72 bins are in the tool frame. The file has no high-side or north reference applied, so a channel has a width, never a side.
- **VDL time axis.** The DLIS attaches no time axis to the VDL. The digitizer interval DSIN = 10 us is assumed; the first arrival near 430 us agrees with TT.
- **Near surface.** The CBL reads about 0 mV in the top 25 ft. That is not perfect bond: the ultrasonic map sees no solid there.

## Source

Utah FORGE: Well 16B(78)-32 Logs from Schlumberger Technologies [Data set]. Geothermal Data Repository. Energy and Geoscience Institute at the University of Utah. https://gdr.openei.org/submissions/1531. Licensed CC BY 4.0. Changes: 11.75 in casing interval only, ft to m, VDL and ultrasonic map decimated (see `site/scripts/lab6_2_cement_extract.py`). Manifest ids: `forge16b-intcasing-cbl`, `lab6-2-cement-bond-web`.
