#!/usr/bin/env python3
"""Extract the lab 6.2 cement bond data (REAL, Utah FORGE 16B(78)-32) and print the numbers the lesson quotes.

    uv run --no-project --with dlisio --with numpy python -I site/scripts/lab6_2_cement_extract.py [path/to/file.dlis]

Input (never committed; manifest id "forge16b-intcasing-cbl", unzip the GDR archive first):
  $SPUDSHIP_DATA_DIR/forge16b-intcasing/x/1175-inch-intermediate-casing/
      1044903_UnivUtah_Forge_16B 78 -32_IBC-CBL_MainPass_rev1.dlis   (719,860,024 bytes, Schlumberger, 08 May 2023)
Outputs (committed, each < 1.5 MB), all for the 11.75 in intermediate casing (shoe 4839 ft MD):
  site/public/data/cement-bond/cbl_tracks.json   log-track-viewer contract: CBL, TT, GR, CCLU, AIAV, 0.5 ft step (no decimation)
  site/public/data/cement-bond/vdl.json          waterfall contract: VDL depth x time, 200-1200 us, every 8th depth (2 ft)
  site/public/data/cement-bond/usit_ai.json      waterfall contract: USIT acoustic impedance AIBK depth x azimuth, every 4th depth (2 ft)

Deterministic: no randomness, so no seed is needed; reruns give the same bytes.

Source facts read from the DLIS (see data/notes/cement_bond_findings.md for the listings):
- Depth index TDEP is in 0.1 in (frame index unit); converted explicitly ft = TDEP * 0.1 / 12, m = ft * 0.3048.
  Logging measured from KB (KB 5445.5 ft, 30.5 ft above GL), so depths are MD from KB.
- Frame 60B (0.5 ft): CBL (mV), TT (us), GR_EDTC (gAPI), CCLU (in), AIAV and AIBK[72] (Mrayl).
- Frame 30B (0.25 ft): VDL[256], int16, no unit. Samples 0-3 are -999 in every row (treated as null).
  No time axis is attached to VDL; parameter DSIN "Digitizer Sample Interval" = 10 us. We take
  t = 10 us * sample index; the WF1 first break (~430 us) against TT1 (~440 us) is consistent with that.
  This is an inference, stated in the JSON note. The 200-1200 us window is the one on the vendor print.
- VDL values are scaled to percent of int16 full scale (v / 32767 * 100, rounded to integer); the
  raw data clip at +/-32767, so 100 means clipped.
- AIBK has 72 azimuth bins (5 deg each). The channel carries no orientation reference, so x is a bin
  angle in the tool frame, not oriented to high side or north.
Nulls: -999.25 (and -999 in VDL) become null.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import dlisio
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data"))
DLIS = DATA / "forge16b-intcasing" / "x" / "1175-inch-intermediate-casing" / "1044903_UnivUtah_Forge_16B 78 -32_IBC-CBL_MainPass_rev1.dlis"
OUT = ROOT / "site" / "public" / "data" / "cement-bond"
FT = 0.3048
NULL = -999.25
SHOE_FT = 4839.0          # 11.75 in casing bottom, vendor print casing record
OUTER_SHOE_FT = 1100.0    # 16 in casing bottom: 0-1100 ft the 11.75 in string sits inside the 16 in string
VDL_STEP, VDL_T0, VDL_T1, DT_US = 8, 200, 1200, 10
AI_STEP = 4
ZTCM = 2.6                # Mrayl, acoustic impedance threshold for cement (DLIS parameter ZTCM)
SOURCE_URL = "https://gdr.openei.org/submissions/1531"
ATTRIBUTION = ("Utah FORGE: Well 16B(78)-32 Logs from Schlumberger Technologies [Data set]. Geothermal Data "
               "Repository. Energy and Geoscience Institute at the University of Utah. "
               "https://gdr.openei.org/submissions/1531. Licensed CC BY 4.0.")


def clean(a: np.ndarray) -> np.ndarray:
    a = a.astype(float)
    a[(a <= -999.0) | ~np.isfinite(a)] = np.nan
    return a


def vals(a: np.ndarray, nd: int) -> list:
    return [None if not np.isfinite(v) else round(float(v), nd) for v in a]


def write(name: str, doc: dict) -> None:
    p = OUT / name
    p.write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"wrote {p.relative_to(ROOT)}  {p.stat().st_size:,} bytes")


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DLIS
    dlisio.common.set_encodings(["latin1"])
    with dlisio.dlis.load(str(path)) as files:
        frames = {f.name: f.curves() for f in files[0].frames if f.name in ("60B", "30B")}
    OUT.mkdir(parents=True, exist_ok=True)

    # (a) tracks, frame 60B, depth ascending, cased interval 0 ft to the deepest valid CBL
    g = frames["60B"]
    ft = g["TDEP"] * 0.1 / 12
    o = np.argsort(ft)
    ft = ft[o]
    c = {k: clean(g[k][o]) for k in ("CBL", "TT", "GR_EDTC", "CCLU", "AIAV")}
    keep = (ft >= 0) & (ft <= SHOE_FT)
    curves = [
        ("CBL", "mV", "CBL amplitude, 3 ft receiver (ASLT-B)", 2),
        ("TT", "us", "CBL transit time (ASLT-B)", 1),
        ("GR_EDTC", "gAPI", "Gamma ray, through casing (EDTC-B)", 1),
        ("CCLU", "in", "Casing collar locator, ultrasonic (USIT)", 3),
        ("AIAV", "Mrayl", "Acoustic impedance behind casing, azimuthal average (USIT)", 2),
    ]
    write("cbl_tracks.json", {
        "well": {"id": "forge-16b78-32", "name": "Utah FORGE 16B(78)-32, 11.75 in intermediate casing, 08 May 2023",
                 "source_url": SOURCE_URL, "licence": "CC-BY-4.0", "attribution": ATTRIBUTION},
        "depth": {"reference": "KB", "type": "MD", "unit": "m", "source_unit": "ft",
                  "values": [round(float(v) * FT, 3) for v in ft[keep]]},
        "null_value": NULL,
        "curves": [{"mnemonic": m, "unit": u, "source_unit": u, "description": d, "values": vals(c[m][keep], nd)}
                   for m, u, d, nd in curves],
    })

    # (b) VDL waterfall, frame 30B
    a = frames["30B"]
    vft = a["TDEP"] * 0.1 / 12
    o = np.argsort(vft)
    vft, vdl = vft[o], clean(a["VDL"][o])
    j0, j1 = VDL_T0 // DT_US, VDL_T1 // DT_US + 1
    rows = np.nonzero((vft >= 0) & (vft <= SHOE_FT))[0][::VDL_STEP]
    z = np.round(vdl[rows, j0:j1] / 32767 * 100)
    write("vdl.json", {
        "title": "FORGE 16B(78)-32 VDL, 11.75 in casing (real data)",
        "x": {"label": "Time after transmitter firing", "unit": "us", "values": [j * DT_US for j in range(j0, j1)]},
        "y": {"label": "Depth MD from KB", "unit": "m", "values": [round(float(v) * FT, 3) for v in vft[rows]], "direction": "down"},
        "z": {"label": "VDL amplitude (percent of digitizer full scale)", "unit": "%",
              "values": [[None if not np.isfinite(v) else int(v) for v in r] for r in z]},
        "colormap": "gray",
        "provenance": {"synthetic": False, "licence": "CC-BY-4.0",
                       "note": ("Schlumberger ASLT-B VDL, DLIS channel VDL (256 int16 samples per depth). Every 8th "
                                "depth kept (0.25 ft -> 2 ft), window 200-1200 us. Time axis assumes the DLIS "
                                "digitizer interval DSIN = 10 us from firing; the DLIS attaches no time axis. "
                                "Values: raw / 32767 * 100, raw clips at 32767. " + ATTRIBUTION)},
    })

    # (c) USIT acoustic impedance map, frame 60B
    ai = clean(g["AIBK"][np.argsort(g["TDEP"])])
    rows = np.nonzero(keep)[0][::AI_STEP]
    write("usit_ai.json", {
        "title": "FORGE 16B(78)-32 ultrasonic acoustic impedance, 11.75 in casing (real data)",
        "x": {"label": "Azimuth bin (tool frame)", "unit": "deg", "values": [2.5 + 5 * k for k in range(72)]},
        "y": {"label": "Depth MD from KB", "unit": "m", "values": [round(float(v) * FT, 3) for v in ft[rows]], "direction": "down"},
        "z": {"label": "Acoustic impedance behind casing", "unit": "Mrayl",
              "values": [[None if not np.isfinite(v) else round(float(v), 1) for v in r] for r in ai[rows]]},
        "colormap": "thermal",
        "provenance": {"synthetic": False, "licence": "CC-BY-4.0",
                       "note": ("Schlumberger USIT-E, DLIS channel AIBK (72 bins of 5 deg, no orientation reference "
                                "in the file). Every 4th depth kept (0.5 ft -> 2 ft), rounded to 0.1 Mrayl. Vendor "
                                "cement threshold ZTCM = 2.6 Mrayl. " + ATTRIBUTION)},
    })

    # numbers for the findings note
    aiv = ai[keep]
    print(f"cased interval 0-{SHOE_FT:.0f} ft; CBL valid {np.nanmin(ft[keep][np.isfinite(c['CBL'][keep])]):.1f}-"
          f"{np.nanmax(ft[keep][np.isfinite(c['CBL'][keep])]):.1f} ft")
    print(" zone_ft      CBL_med  CBL_p10  TT_med  AIAV_med  AIBK>=2.6")
    for lo in range(0, int(SHOE_FT), 250):
        m = (ft[keep] >= lo) & (ft[keep] < lo + 250)
        cb, tt, av = c["CBL"][keep][m], c["TT"][keep][m], c["AIAV"][keep][m]
        frac = np.nanmean(aiv[m] >= ZTCM) if np.isfinite(aiv[m]).any() else float("nan")
        print(f" {lo:4d}-{lo + 250:<4d}  {np.nanmedian(cb):7.1f}  {np.nanpercentile(cb, 10):7.1f}  {np.nanmedian(tt):6.0f}"
              f"  {np.nanmedian(av):8.2f}  {frac:8.2f}")


if __name__ == "__main__":
    main()
