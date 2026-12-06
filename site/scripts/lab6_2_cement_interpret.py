#!/usr/bin/env python3
"""Build the lab 6.2 interpretation track (the "after" panel) from the extracted FORGE 16B cement data.

    cd assistant && uv run --frozen python ../site/scripts/lab6_2_cement_interpret.py

Input: site/public/data/cement-bond/{cbl_tracks,usit_ai}.json (from lab6_2_cement_extract.py).
Output: site/public/data/cement-bond/interpretation.json, log-track-viewer contract, on the ultrasonic
map's 2 ft grid (m MD from KB), and the interval calls and top of cement printed for the lesson.

Everything is computed by assistant/src/spudship_assistant/cement.py; this script only resamples:
- CBL_XC: CBL median within +-1 ft of each 2 ft row, collar samples (+-3 ft of a CCL peak) removed;
- BI: bond index of CBL_XC (free pipe 47 mV from the vendor print, 100 % bond 1 mV ASSUMED);
- SOLID: % of the 72 ultrasonic bins >= 2.6 Mrayl; SOLID_100FT: its running median over 100 ft (TOC pick);
- LIQ_SECTOR: widest contiguous liquid sector, deg, in the tool frame (the map is not oriented).
Deterministic: no randomness.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "assistant" / "src"))
from spudship_assistant import cement as cb  # noqa: E402

DATA = ROOT / "site" / "public" / "data" / "cement-bond"


def vals(a, nd):
    return [None if not np.isfinite(v) else round(float(v), nd) for v in a]


def main() -> None:
    r = cb.evaluate(DATA)
    d = r["data"]
    z, az = d["depth_m"], d["ai_depth_m"]
    cbl = np.where(r["near_collar"], np.nan, d["CBL"])
    half = 1 * cb.FT
    cbl_xc = np.array([np.nanmedian(cbl[m]) if np.isfinite(cbl[m := np.abs(z - zi) <= half]).any() else np.nan
                       for zi in az])
    solid = cb.solid_fraction(d["ai"]) * 100
    smooth = cb._running_median(az, solid, cb.TOC_SMOOTH_M)
    src = json.loads((DATA / "cbl_tracks.json").read_text(encoding="utf-8"))
    curves = [
        ("CBL_XC", "mV", "CBL with collars removed (+-3 ft of each CCL peak), median per 2 ft", vals(cbl_xc, 1)),
        ("BI", "fraction", "Bond index: log(47 / CBL) / log(47 / 1); 100 % bond at 1 mV is ASSUMED", vals(cb.bond_index(cbl_xc), 3)),
        ("SOLID", "%", "Share of the 72 ultrasonic bins >= 2.6 Mrayl (vendor ZTCM)", vals(solid, 1)),
        ("SOLID_100FT", "%", "SOLID, running median over 100 ft: the top-of-cement pick uses this", vals(smooth, 1)),
        ("LIQ_SECTOR", "deg", "Widest contiguous liquid sector (< 2.6 Mrayl), tool frame, NOT oriented", vals(cb.liquid_sector_deg(d["ai"]), 0)),
    ]
    out = {
        "well": {**src["well"], "name": src["well"]["name"] + " - interpretation (spudship_assistant.cement)"},
        "depth": {"reference": "KB", "type": "MD", "unit": "m", "source_unit": "ft", "values": [round(float(v), 3) for v in az]},
        "null_value": -999.25,
        "curves": [{"mnemonic": m, "unit": u, "description": desc, "values": v} for m, u, desc, v in curves],
    }
    p = DATA / "interpretation.json"
    p.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"wrote {p.relative_to(ROOT)}  {p.stat().st_size:,} bytes")
    for iv in r["intervals"]:
        print(iv.describe())
    print(r["toc"].describe())


if __name__ == "__main__":
    main()
