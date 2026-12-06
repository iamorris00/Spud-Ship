#!/usr/bin/env python3
"""Lab 6.2 starter: read the cement bond of FORGE 16B(78)-32 (11.75 in casing) from the CBL AND the ultrasonic map.

    python labs/6.2-read-the-cement-bond/starter/cement_starter.py [site/public/data/cement-bond]

It loads the three logs, finds the collars on the CCL, computes the bond index and the ultrasonic solid
fraction, and prints them per 100 ft window. It stops at the TODO(human): the rule that turns that
evidence into a call. That rule is yours.
"""
import json
import sys
from pathlib import Path

import numpy as np

FT = 0.3048
FREE_PIPE_MV = 47.0   # CBRA on the vendor print
BOND_100_MV = 1.0     # ASSUMED: this well has no well-bonded interval to calibrate on. Say so in your report.
ZTCM_MRAYL = 2.6      # vendor cement threshold (DLIS parameter ZTCM)

folder = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[3] / "site/public/data/cement-bond")
tracks = json.loads((folder / "cbl_tracks.json").read_text(encoding="utf-8"))
usit = json.loads((folder / "usit_ai.json").read_text(encoding="utf-8"))


def nan(values):
    return np.array([np.nan if v is None else v for v in values], dtype=float)


z = np.array(tracks["depth"]["values"])            # m MD from KB, 0.5 ft step
logs = {c["mnemonic"]: nan(c["values"]) for c in tracks["curves"]}
cbl, ccl = logs["CBL"], logs["CCLU"]
az = np.array(usit["y"]["values"])                 # m MD from KB, 2 ft step
ai = np.array([nan(r) for r in usit["z"]["values"]])   # depth x 72 bins, Mrayl, tool frame (NOT oriented)

# Collars: |CCLU| peaks above 3 (between collars it stays under 0.45), one per 6 ft.
peaks = [i for i in range(1, len(ccl) - 1)
         if abs(ccl[i]) > 3 and abs(ccl[i]) >= abs(ccl[i - 1]) and abs(ccl[i]) >= abs(ccl[i + 1])]
keep = []
for i in peaks:
    if keep and z[i] - z[keep[-1]] < 6 * FT:
        if abs(ccl[i]) > abs(ccl[keep[-1]]):
            keep[-1] = i                           # the stronger swing marks the collar
        continue
    keep.append(i)
collars = z[keep]
near = np.zeros(z.size, bool)
for c in collars:
    near |= np.abs(z - c) <= 3 * FT
print(f"{collars.size} collars, median spacing {np.median(np.diff(collars)) / FT:.1f} ft")

cbl_xc = np.where(near | ~(cbl > 0), np.nan, cbl)  # collars and non-physical readings removed
bi = np.clip(np.log(FREE_PIPE_MV / cbl_xc) / np.log(FREE_PIPE_MV / BOND_100_MV), 0, 1)
solid = np.nanmean(np.where(np.isfinite(ai), ai >= ZTCM_MRAYL, np.nan), axis=1)


def call(bi_med, solid_med):
    """Return (call, reason) for one window from its median bond index and ultrasonic solid fraction.

    Calls: "free pipe", "bonded", "possible microannulus", "possible channel", "unknown".
    """
    # TODO(human): write the rule. Decide, and write in the reason:
    #  - which solid fraction means "solid behind casing", and which means "liquid";
    #  - what you call a high CBL (low BI) where the ultrasonic map says solid, and which test would settle it;
    #  - what you call a low CBL where the map says liquid;
    #  - what evidence a "channel" needs (hint: the widest contiguous liquid sector), and what you can NOT say
    #    about where it is, because the map has no orientation reference.
    raise NotImplementedError("TODO(human): your rule for combining the CBL and the ultrasonic map")


print("  depth ft      BI   solid")
for top in np.arange(0, z.max(), 100 * FT):
    m, ma = (z >= top) & (z < top + 100 * FT), (az >= top) & (az < top + 100 * FT)
    b, s = np.nanmedian(bi[m]), np.nanmedian(solid[ma])
    print(f"  {top / FT:5.0f}-{(top / FT) + 100:5.0f}  {b:5.2f}  {s:5.0%}  ", end="")
    print(*call(b, s), sep=": ")
