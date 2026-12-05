"""Lab 6.2 starter: leak or no leak, from hydrophone recordings.

    pip install numpy scipy scikit-learn
    python data/fetch.py leak-hydrophone-acoustic        # 64 MB, CC BY 4.0
    python labs/6.2-leak-or-no-leak/starter/leak_starter.py [path/to/Hydrophone.zip]

Reads the recordings straight from the zip (nothing to extract), cuts each into 2 s windows,
turns each window into 24 band features (4-200 Hz), then stops at the TODO(human): you choose
what a "recording the model never heard" means before anything is scored.
"""
import os
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
from scipy import signal

FS_HZ = 8000            # from the dataset page. The .raw files have NO header: nothing in them says 8000.
MAX_SAMPLES = 240_000   # first 30 s, as the publisher's converter does
WINDOW = 2 * FS_HZ      # 2 s windows
EDGES = np.linspace(4, 200, 25)   # 24 bands of 8.2 Hz
NAME = re.compile(r"^(BR|LO)_(CC|GL|LC|NL|OL)_(.+)_(NN|N)_(H[12])$")

default = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data")) / "leak-hydrophone-acoustic" / "Hydrophone.zip"
zpath = Path(sys.argv[1]) if len(sys.argv) > 1 else default

X, y, layout, hydrophone, experiment = [], [], [], [], []
with zipfile.ZipFile(zpath) as z:
    for member in sorted(z.namelist()):
        m = NAME.match(Path(member).stem)
        if not m:   # folders and the two ambient-noise files
            continue
        lay, leak_type, flow, noise, hyd = m.groups()
        x = np.frombuffer(z.read(member), dtype="<i4")[:MAX_SAMPLES] / 2**31
        x = x - x.mean()
        for k in range(len(x) // WINDOW):
            f, p = signal.welch(signal.detrend(x[k * WINDOW:(k + 1) * WINDOW]), FS_HZ, nperseg=2048)
            bands = np.array([p[(f >= a) & (f < b)].sum() for a, b in zip(EDGES[:-1], EDGES[1:])])
            X.append(np.log10(bands / bands.sum() + 1e-12))   # band SHARE: the recording's gain cancels
            y.append(int(leak_type != "NL"))
            layout.append(lay)
            hydrophone.append(hyd)
            experiment.append(f"{lay}_{leak_type}_{flow}_{noise}")   # H1 and H2 heard the same run

X, y = np.array(X), np.array(y)
layout, hydrophone, experiment = map(np.array, (layout, hydrophone, experiment))
print(f"{len(y)} windows from {len(set(zip(experiment, hydrophone)))} recordings, {y.mean():.0%} leak")
for name, col in (("layout", layout), ("hydrophone", hydrophone)):
    print(f"windows per {name}:", {str(k): int(n) for k, n in zip(*np.unique(col, return_counts=True))})

# TODO(human): choose the groups. Every window of one group must land on the SAME side of the split.
# Options: None (random windows), experiment, layout, hydrophone. Which one answers
# "does it find leaks on a site or device it never heard?" Write down why before you run it.
GROUPS = None

if GROUPS is None:
    sys.exit("Set GROUPS first (see the TODO(human) above). A random split is not an answer to the acceptance criterion.")

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

for g in np.unique(GROUPS):
    train, test = GROUPS != g, GROUPS == g
    model = make_pipeline(StandardScaler(), LogisticRegression(C=0.05, class_weight="balanced", max_iter=2000))
    model.fit(X[train], y[train])
    auc = roc_auc_score(y[test], model.predict_proba(X[test])[:, 1])
    print(f"held out {g}: {test.sum()} windows, ROC AUC {auc:.2f}")
