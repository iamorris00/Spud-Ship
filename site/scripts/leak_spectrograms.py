#!/usr/bin/env python3
"""Precompute the two spectrograms for the lab 6.2 visual card (waterfall viewer JSON).

    uv run --with numpy --with scipy python site/scripts/leak_spectrograms.py [path/to/Hydrophone.zip]

Default zip: $SPUDSHIP_DATA_DIR/leak-hydrophone-acoustic/Hydrophone.zip (python data/fetch.py leak-hydrophone-acoustic).
Writes site/public/data/leak-acoustics/{leak,no_leak}.json (deterministic, no random numbers).

Source: Aghashahi, Sela & Banks, "Dataset of Leak Simulations in Experimental Testbed Water Network",
Mendeley Data, doi:10.17632/xw44wv2g88.2, CC BY 4.0. Changes: first 30 s of each recording (as the
publisher's converter does), mean removed, spectrogram in dB, 0-400 Hz only.

Both recordings: looped layout, no demand, no background noise, hydrophone H1.
  leak     LO_OL_ND_NN_H1  (orifice leak)
  no leak  LO_NL_ND_NN_H1
Spectrogram: Hann window 2048 samples (0.256 s, 3.9 Hz bins), hop 1024 samples, power spectral density
in dB re 1 full-scale^2/Hz (10 log10), rounded to 0.1 dB. Time is the window centre.
"""
from __future__ import annotations

import json
import os
import sys
import zipfile
from pathlib import Path

import numpy as np
from scipy import signal

FS = 8000
MAX_SAMPLES = 240_000
F_MAX = 400.0
RECORDINGS = {"leak": "Hydrophone/Looped/Orifice Leak/LO_OL_ND_NN_H1.raw",
              "no_leak": "Hydrophone/Looped/No-leak/LO_NL_ND_NN_H1.raw"}
TITLES = {"leak": "Orifice leak (LO_OL_ND_NN_H1)", "no_leak": "No leak (LO_NL_ND_NN_H1)"}
OUT = Path(__file__).resolve().parents[1] / "public" / "data" / "leak-acoustics"


def main() -> None:
    default = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data")) / "leak-hydrophone-acoustic" / "Hydrophone.zip"
    zpath = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    OUT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zpath) as z:
        for key, member in RECORDINGS.items():
            x = np.frombuffer(z.read(member), dtype="<i4")[:MAX_SAMPLES].astype(float) / 2**31
            f, t, S = signal.spectrogram(x - x.mean(), FS, nperseg=2048, noverlap=1024, window="hann")
            keep = f <= F_MAX
            db = 10 * np.log10(S[keep] + 1e-20)
            doc = {
                "title": TITLES[key],
                "x": {"label": "Time", "unit": "s", "values": [round(float(v), 3) for v in t]},
                "y": {"label": "Frequency", "unit": "Hz", "values": [round(float(v), 2) for v in f[keep]], "direction": "up"},
                "z": {"label": "Power spectral density", "unit": "dB re FS²/Hz", "values": [[round(float(v), 1) for v in row] for row in db]},
                "colormap": "thermal",
                "provenance": {
                    "synthetic": False,
                    "note": "Lab-scale water-network testbed, hydrophone H1, looped layout, no demand, no background noise, 8 kHz, first 30 s, 0-400 Hz. Aghashahi, Sela & Banks, Mendeley Data, doi:10.17632/xw44wv2g88.2. Changes: mean removed, spectrogram in dB, cropped to 0-400 Hz.",
                    "licence": "CC-BY-4.0",
                },
            }
            path = OUT / f"{key}.json"
            path.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
            print(path.name, f"{path.stat().st_size / 1e6:.2f} MB", f"{len(f[keep])} freqs x {len(t)} frames", f"dB {db.min():.1f}..{db.max():.1f}")


if __name__ == "__main__":
    main()
