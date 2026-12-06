#!/usr/bin/env python3
"""Lab 1.2 visual card: one held-out Parihaka inline as four waterfall-viewer files.

    python labs/1.2-cnn-seismic/starter/facies.py --split both      # trains, writes starter/out/viewer_sections.npz
    python site/scripts/lab12_seismic_viewer.py [--inline 120]       # writes site/public/data/parihaka/*.json
    python site/scripts/lab12_seismic_viewer.py --from-json          # rebuilds from the committed JSON (no training)

Input: viewer_sections.npz from facies.py: the inlines of the blocked test area (never seen in training),
on the 4 x 4 pooled grid, with the scaled amplitude, the interpreted facies and the blocked model's prediction.
With --from-json the same three sections are read back from the committed seismic.json, facies_true.json and
facies_pred.json (written by an earlier npz run; the values are stored exactly, so nothing is lost or retrained).
Output (each well under 1.5 MB):
    seismic.json         scaled amplitude (1st-99th percentile of the training inlines mapped to -1..1)
    facies_true.json     interpreted facies (SEAM/SEG 2020 labels), by name, fixed colours
    facies_pred.json     facies predicted by the tiny U-Net trained on the blocked split, same names and colours
    facies_mismatch.json prediction vs interpreter: where they differ, with the share of cells that agree
Axes: x = crossline index in the cube (centre of each pooled block), y = time from the top of the cube in ms
(sample index x 4 ms; the cube's start time is not stated by the mirror). Class names: the HF mirror's card
(data/manifest.yaml, parihaka-hf-labels). Colours: Okabe-Ito (colour-blind safe), the two mudstones in blues.
Every file opens with its profiles drawn at the same slice: the crossline and the time with the most
disagreement (ties: the first). Deterministic: no randomness here.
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
# value, name (mirror card), colour
CATEGORIES = [
    {"value": 0, "name": "Basement / other", "color": "#8c8c8c"},
    {"value": 1, "name": "Slope mudstone A", "color": "#56b4e9"},
    {"value": 2, "name": "Mass transport deposit", "color": "#d55e00"},
    {"value": 3, "name": "Slope mudstone B", "color": "#0072b2"},
    {"value": 4, "name": "Slope valley", "color": "#f0e442"},
    {"value": 5, "name": "Submarine canyon system", "color": "#009e73"},
]


def write(name, title, z, zlabel, zunit, colormap, note, x, y, **extra):
    doc = {
        "title": title,
        "x": {"label": "Crossline (index in cube)", "unit": "index", "values": x},
        "y": {"label": "Time from top of cube", "unit": "ms", "values": y, "direction": "down"},
        "z": {"label": zlabel, "unit": zunit, "values": z},
        "colormap": colormap,
        "provenance": {"synthetic": False, "note": note, "licence": LICENCE},
        **extra,
    }
    path = OUT / name
    path.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
    size = path.stat().st_size
    assert size < 1_500_000, f"{name} is {size} bytes"
    print(f"{path.relative_to(ROOT)}  {size:,} bytes")


def from_npz(inline):
    d = np.load(NPZ)
    k = int(np.flatnonzero(d["inlines"] == inline)[0])
    seis, true, pred = d["seis"][k], d["true"][k], d["pred"][k]
    h, w = seis.shape
    x = [int(c * POOL + POOL // 2) for c in range(w)]
    y = [int((r * POOL + POOL // 2) * DT_MS) for r in range(h)]
    return np.round(seis, 2), true.astype(int), pred.astype(int), x, y


def from_json(inline):
    docs = {n: json.loads((OUT / f"{n}.json").read_text(encoding="utf-8")) for n in ("seismic", "facies_true", "facies_pred")}
    for n, doc in docs.items():
        assert f"inline {inline}" in doc["title"], f"{n}.json is not inline {inline}: {doc['title']}"
        assert doc["x"]["values"] == docs["seismic"]["x"]["values"] and doc["y"]["values"] == docs["seismic"]["y"]["values"]
    seis = np.array(docs["seismic"]["z"]["values"], dtype=float)
    true = np.array(docs["facies_true"]["z"]["values"], dtype=int)
    pred = np.array(docs["facies_pred"]["z"]["values"], dtype=int)
    return seis, true, pred, docs["seismic"]["x"]["values"], docs["seismic"]["y"]["values"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inline", type=int, default=120)
    ap.add_argument("--from-json", action="store_true", help="read the sections from the committed JSON, not the npz")
    a = ap.parse_args()
    if not a.from_json and not NPZ.exists():
        raise SystemExit(f"{NPZ} not found: run facies.py --split both first, or use --from-json")
    seis, true, pred, x, y = (from_json if a.from_json else from_npz)(a.inline)
    OUT.mkdir(parents=True, exist_ok=True)

    names = {c["value"]: c["name"] for c in CATEGORIES}
    assert set(np.unique(true)) | set(np.unique(pred)) <= set(names), "a class with no name"
    agree = pred == true
    acc = float(agree.mean())
    n_agree, n = int(agree.sum()), int(agree.size)
    col_bad, row_bad = (~agree).mean(axis=0), (~agree).mean(axis=1)
    j, i = int(np.argmax(col_bad)), int(np.argmax(row_bad))
    initial = {"x": x[j], "y": y[i]}
    print(f"inline {a.inline}: {n_agree:,} of {n:,} cells agree = {acc:.1%}")
    print(f"initial slice: crossline {x[j]} ({col_bad[j]:.1%} of its cells differ), "
          f"time {y[i]} ms ({row_bad[i]:.1%} of its cells differ)")
    for c in CATEGORIES:
        m = true == c["value"]
        print(f"  {c['value']} {c['name']:<24} interpreter {int(m.sum()):6,} cells, model {int((pred == c['value']).sum()):6,}, "
              f"recall {float((pred[m] == c['value']).mean()) if m.any() else float('nan'):.1%}")

    write("seismic.json", f"Parihaka inline {a.inline}: seismic amplitude", seis.tolist(),
          "Amplitude", "scaled", "diverging", f"Held-out inline {a.inline} (index in cube). {SOURCE}", x, y,
          initial=initial)
    write("facies_true.json", f"Parihaka inline {a.inline}: interpreted facies", true.tolist(),
          "Facies", "class 0-5", "thermal", f"Interpreter labels for inline {a.inline}. {SOURCE}", x, y,
          categories=CATEGORIES, initial=initial)
    write("facies_pred.json", f"Parihaka inline {a.inline}: facies predicted by the tiny U-Net", pred.tolist(),
          "Facies", "class 0-5", "thermal",
          f"Model trained on inlines at least 20 away from this one (blocked split); {acc:.1%} of cells match the "
          f"interpreter. {SOURCE}", x, y, categories=CATEGORIES, initial=initial)
    write("facies_mismatch.json", f"Parihaka inline {a.inline}: where the U-Net differs from the interpreter", pred.tolist(),
          "Predicted facies", "class 0-5", "thermal",
          f"Same held-out inline: {acc:.1%} of cells agree ({n_agree:,} of {n:,}); the rest are picks the interpreter "
          f"would delete or move. {SOURCE}", x, y,
          categories=CATEGORIES, initial=initial,
          compare={"mode": "mismatch", "label": "Interpreted facies", "values": true.tolist()})


if __name__ == "__main__":
    main()
