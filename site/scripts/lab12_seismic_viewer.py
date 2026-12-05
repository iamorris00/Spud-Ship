#!/usr/bin/env python3
"""Lab 1.2 visual card: one held-out Parihaka inline as three waterfall-viewer files.

    python labs/1.2-cnn-seismic/starter/facies.py --split both      # trains, writes starter/out/viewer_sections.npz
    python site/scripts/lab12_seismic_viewer.py [--inline 120]       # writes site/public/data/parihaka/*.json

Input: viewer_sections.npz from facies.py: the inlines of the blocked test area (never seen in training),
on the 4 x 4 pooled grid, with the scaled amplitude, the interpreted facies and the blocked model's prediction.
Output (each well under 1.5 MB):
    seismic.json   scaled amplitude (1st-99th percentile of the training inlines mapped to -1..1)
    facies_true.json   interpreted facies 0..5 (SEAM/SEG 2020 labels)
    facies_pred.json   facies 0..5 predicted by the tiny U-Net trained on the blocked split
Axes: x = crossline index in the cube (centre of each pooled block), y = time from the top of the cube in ms
(sample index x 4 ms; the cube's start time is not stated by the mirror). Deterministic: no randomness here.
"""
import argparse
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
NPZ = ROOT / "labs" / "1.2-cnn-seismic" / "starter" / "out" / "viewer_sections.npz"
OUT = ROOT / "site" / "public" / "data" / "parihaka"
POOL, DT_MS = 4, 4
LICENCE = "CC BY 4.0"
SOURCE = ("Parihaka 3D (New Zealand Petroleum & Minerals), facies labels from the SEAM AI / SEG 2020 challenge, "
          "via Mendeley Data doi:10.17632/gnvyh3msrj.1 (CC BY 4.0) and the HF mirror SRaha23/parihaka-taranaki. "
          "Pooled 4 x 4.")


def write(name, title, z, zlabel, zunit, colormap, note, x, y):
    doc = {
        "title": title,
        "x": {"label": "Crossline (index in cube)", "unit": "index", "values": x},
        "y": {"label": "Time from top of cube", "unit": "ms", "values": y, "direction": "down"},
        "z": {"label": zlabel, "unit": zunit, "values": z},
        "colormap": colormap,
        "provenance": {"synthetic": False, "note": note, "licence": LICENCE},
    }
    path = OUT / name
    path.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
    print(f"{path.relative_to(ROOT)}  {path.stat().st_size:,} bytes")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inline", type=int, default=120)
    a = ap.parse_args()
    d = np.load(NPZ)
    k = int(np.flatnonzero(d["inlines"] == a.inline)[0])
    seis, true, pred = d["seis"][k], d["true"][k], d["pred"][k]
    h, w = seis.shape
    x = [int(c * POOL + POOL // 2) for c in range(w)]
    y = [int((r * POOL + POOL // 2) * DT_MS) for r in range(h)]
    OUT.mkdir(parents=True, exist_ok=True)
    acc = float((pred == true).mean())
    write("seismic.json", f"Parihaka inline {a.inline}: seismic amplitude", np.round(seis, 2).tolist(),
          "Amplitude", "scaled", "diverging", f"Held-out inline {a.inline} (index in cube). {SOURCE}", x, y)
    write("facies_true.json", f"Parihaka inline {a.inline}: interpreted facies", true.astype(int).tolist(),
          "Facies", "class 0-5", "thermal", f"Interpreter labels for inline {a.inline}. {SOURCE}", x, y)
    write("facies_pred.json", f"Parihaka inline {a.inline}: facies predicted by the tiny U-Net", pred.astype(int).tolist(),
          "Facies", "class 0-5", "thermal",
          f"Model trained on inlines at least 20 away from this one (blocked split); {acc:.1%} of cells match the "
          f"interpreter. {SOURCE}", x, y)


if __name__ == "__main__":
    main()
