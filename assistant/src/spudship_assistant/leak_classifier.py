"""Lab 6.2 reference solution: an acoustic leak classifier that is judged on sites it never heard.

Data: "Dataset of Leak Simulations in Experimental Testbed Water Network" (Aghashahi, Sela, Banks;
Mendeley Data xw44wv2g88, CC BY 4.0), the Hydrophone.zip part. A 47 m PVC testbed, two hydrophones
(H1, H2), two network layouts (BR branched, LO looped), four leak types and no-leak. Files are
headerless 32-bit little-endian PCM at 8 000 Hz; the publisher's own converter keeps the first
240 000 samples (30 s).

Pipeline: sound -> spectrogram windows -> band features -> classifier -> class.

  read_raw           bytes -> float samples in [-1, 1)
  parse_name         file name -> layout, leak type, flow, noise, hydrophone, experiment
  window_psd         one power spectrum per WINDOW_S seconds
  band_features      log10 of the power in each band; relative=True divides by the window's total
                     power first, so recording gain and level are not features
  held_out_scores    ROC AUC under four splits: random windows, by experiment, by layout, by hydrophone
  band_importance    permutation importance by frequency band, measured on the held-out recordings

Every threshold is a named constant with its reason next to it.
"""
from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

FS_HZ = 8000            # stated by the publisher; NOT stored in the .raw files (they have no header)
MAX_SAMPLES = 240_000   # 30 s at 8 kHz: what the publisher's converter keeps. Files hold 285k-490k samples.
WINDOW_S = 2.0          # 2 s windows -> 15 per recording, long enough to average pump and flow wobble
NPERSEG = 2048          # 3.9 Hz resolution: the energy sits below 100 Hz, where coarse bins would blur it
# 24 equal 8.2 Hz bands from 4 to 200 Hz. Above 200 Hz the hydrophones sit at -80 to -125 dB re full scale
# and a held-out check (see held_out_scores on HIGH_EDGES) shows no transferable leak signal there.
BAND_EDGES = np.linspace(4.0, 200.0, 25)
HIGH_EDGES = np.geomspace(200.0, 4000.0, 11)
EPS = 1e-12             # keeps log10 finite when a band is empty
SPLITS = ("random windows", "by experiment", "by layout", "by hydrophone")

_NAME = re.compile(r"^(BR|LO)_(CC|GL|LC|NL|OL)_(.+)_(NN|N)_(H[12])$")
LEAK_TYPES = {"CC": "circumferential crack", "GL": "gasket leak", "LC": "longitudinal crack",
              "OL": "orifice leak", "NL": "no leak"}


@dataclass(frozen=True)
class Recording:
    name: str
    layout: str       # BR branched / LO looped: the "site"
    leak_type: str    # CC, GL, LC, OL or NL
    flow: str         # ND (no demand), 0.18 LPS, 0.47 LPS, Transient
    noise: str        # N: background noise on, NN: off
    hydrophone: str   # H1 or H2: the "device"
    experiment: str   # same for H1 and H2: they listened to the same run at the same time

    @property
    def leak(self) -> int:
        return int(self.leak_type != "NL")


def parse_name(path: str | Path) -> Recording | None:
    """Parse e.g. 'BR_CC_0.18 LPS_N_H1.raw'. Returns None for the two ambient-noise files."""
    stem = Path(str(path).replace("\\", "/")).stem
    m = _NAME.match(stem)
    if not m:
        return None
    layout, leak_type, flow, noise, hydro = m.groups()
    return Recording(stem, layout, leak_type, flow, noise, hydro, f"{layout}_{leak_type}_{flow}_{noise}")


def read_raw(data: bytes | Path | str, max_samples: int = MAX_SAMPLES) -> np.ndarray:
    """Headerless PCM_32 little-endian -> float64 in [-1, 1). Sample rate is NOT in the file."""
    buf = data if isinstance(data, bytes) else Path(data).read_bytes()
    x = np.frombuffer(buf, dtype="<i4")[:max_samples].astype(np.float64) / 2**31
    return x - x.mean()   # the sensors carry a DC offset that differs per file


def window_psd(x: np.ndarray, fs: float = FS_HZ, window_s: float = WINDOW_S, nperseg: int = NPERSEG):
    """Welch spectrum of each consecutive window. Returns (freqs_hz, power[n_windows, n_freqs])."""
    from scipy import signal

    w = int(window_s * fs)
    n = len(x) // w
    rows = []
    for k in range(n):
        seg = signal.detrend(x[k * w:(k + 1) * w], type="linear")
        freqs, p = signal.welch(seg, fs, nperseg=nperseg)
        rows.append(p)
    return freqs, np.array(rows)


def band_features(freqs: np.ndarray, power: np.ndarray, edges: np.ndarray = BAND_EDGES,
                  relative: bool = True) -> np.ndarray:
    """log10 power per band. relative=True: each window's bands are divided by their sum first."""
    bands = np.stack([power[:, (freqs >= a) & (freqs < b)].sum(axis=1)
                      for a, b in zip(edges[:-1], edges[1:])], axis=1)
    if relative:
        bands = bands / bands.sum(axis=1, keepdims=True)
    return np.log10(bands + EPS)


@dataclass
class Corpus:
    X_abs: np.ndarray   # absolute band levels: carries gain, the shortcut
    X_rel: np.ndarray   # relative band shape: gain removed
    y: np.ndarray       # 1 leak, 0 no leak
    meta: list[Recording]   # one per window
    freqs: np.ndarray
    power: np.ndarray

    def groups(self, split: str) -> np.ndarray:
        key = {"by experiment": lambda r: r.experiment, "by layout": lambda r: r.layout,
               "by hydrophone": lambda r: r.hydrophone}[split]
        return np.array([key(r) for r in self.meta])


def load_corpus(zip_path: str | Path, fs: float = FS_HZ) -> Corpus:
    """Read every leak/no-leak recording straight from Hydrophone.zip (nothing is extracted)."""
    power, meta = [], []
    with zipfile.ZipFile(zip_path) as z:
        for info in sorted(z.infolist(), key=lambda i: i.filename):
            rec = parse_name(info.filename) if info.filename.endswith(".raw") else None
            if rec is None:
                continue
            freqs, p = window_psd(read_raw(z.read(info)), fs)
            power.append(p)
            meta += [rec] * len(p)
    power = np.vstack(power)
    return Corpus(band_features(freqs, power, relative=False), band_features(freqs, power, relative=True),
                  np.array([r.leak for r in meta]), meta, freqs, power)


def make_model():
    """Small, CPU-only, and its weights can be read: standardised logistic regression."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    # class_weight: 80 % of the windows are leaks, so 'always leak' would score 0.80 accuracy
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.05, class_weight="balanced", max_iter=2000))


def held_out_folds(split: str, groups: np.ndarray | None, n: int, seed: int = 0):
    """Yield (train_idx, test_idx, label). 'random windows' is the split that hides the shortcut."""
    idx = np.arange(n)
    if split == "random windows":
        from sklearn.model_selection import StratifiedKFold  # y not needed for the shuffle itself

        for i, (tr, te) in enumerate(StratifiedKFold(5, shuffle=True, random_state=seed).split(idx, idx % 2)):
            yield tr, te, f"fold {i + 1}"
        return
    assert groups is not None
    if split == "by experiment":
        from sklearn.model_selection import GroupKFold

        for i, (tr, te) in enumerate(GroupKFold(5).split(idx, groups=groups)):
            yield tr, te, f"fold {i + 1}"
        return
    for g in np.unique(groups):   # leave one site / device out
        yield idx[groups != g], idx[groups == g], str(g)


def held_out_scores(X: np.ndarray, y: np.ndarray, corpus: Corpus, splits=SPLITS) -> dict[str, dict[str, float]]:
    """ROC AUC per fold for each split. Pooled over folds for the two group-by-experiment splits."""
    from sklearn.metrics import roc_auc_score

    out: dict[str, dict[str, float]] = {}
    for split in splits:
        groups = None if split == "random windows" else corpus.groups(split)
        scores = np.full(len(y), np.nan)
        per_fold = {}
        for tr, te, label in held_out_folds(split, groups, len(y)):
            model = make_model().fit(X[tr], y[tr])
            scores[te] = model.predict_proba(X[te])[:, 1]
            if split in ("by layout", "by hydrophone"):
                per_fold[f"held out {label}"] = float(roc_auc_score(y[te], scores[te]))
        per_fold["pooled"] = float(roc_auc_score(y, scores))
        out[split] = per_fold
    return out


def probe_accuracy(X: np.ndarray, target: np.ndarray, groups: np.ndarray) -> float:
    """Can the same features tell which layout/hydrophone a window came from? (grouped by experiment)"""
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GroupKFold, cross_val_predict
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    model = make_pipeline(StandardScaler(), LogisticRegression(C=0.05, max_iter=2000))
    pred = cross_val_predict(model, X, target, cv=GroupKFold(5), groups=groups)
    return float((pred == target).mean())


def band_importance(X: np.ndarray, y: np.ndarray, corpus: Corpus, edges: np.ndarray = BAND_EDGES,
                    n_repeats: int = 20, seed: int = 0) -> list[dict]:
    """Permutation importance by frequency band, on held-out recordings only.

    For every held-out layout and every held-out hydrophone: train on the rest, shuffle one band's
    column in the held-out windows, record how far the AUC falls. Mean over those four folds.
    Also returns the sign of the standardised weight on the full data (does more power here mean leak?).
    """
    from sklearn.metrics import roc_auc_score

    rng = np.random.default_rng(seed)
    drops = np.zeros((4, X.shape[1]))
    folds = [f for s in ("by layout", "by hydrophone") for f in held_out_folds(s, corpus.groups(s), len(y))]
    for k, (tr, te, _) in enumerate(folds):
        model = make_model().fit(X[tr], y[tr])
        base = roc_auc_score(y[te], model.predict_proba(X[te])[:, 1])
        for j in range(X.shape[1]):
            d = []
            for _ in range(n_repeats):
                Xp = X[te].copy()
                Xp[:, j] = rng.permutation(Xp[:, j])
                d.append(base - roc_auc_score(y[te], model.predict_proba(Xp)[:, 1]))
            drops[k, j] = np.mean(d)
    full = make_model().fit(X, y)
    coef = full[-1].coef_[0]
    return [{"band_hz": [round(float(a), 1), round(float(b), 1)], "auc_drop": float(drops[:, j].mean()),
             "weight_sign": int(np.sign(coef[j]))}
            for j, (a, b) in enumerate(zip(edges[:-1], edges[1:]))]


def true_frequency(shown_hz: float, fs_true: float, fs_assumed: float) -> float:
    """A spectrum computed with the wrong sample rate is stretched by fs_assumed/fs_true."""
    return shown_hz * fs_true / fs_assumed


def main(argv: list[str] | None = None) -> int:
    import argparse
    import json

    ap = argparse.ArgumentParser(description="Lab 6.2 reference run: python -m spudship_assistant.leak_classifier Hydrophone.zip")
    ap.add_argument("zip_path")
    ap.add_argument("--json", help="write the numbers here")
    args = ap.parse_args(argv)
    c = load_corpus(args.zip_path)
    res = {"windows": len(c.y), "leak_fraction": float(c.y.mean()), "recordings": len({r.name for r in c.meta})}
    res["absolute_bands"] = held_out_scores(c.X_abs, c.y, c)
    res["relative_bands"] = held_out_scores(c.X_rel, c.y, c)
    hf = band_features(c.freqs, c.power, HIGH_EDGES, relative=True)
    res["relative_200_4000_Hz"] = held_out_scores(hf, c.y, c, splits=SPLITS[2:])
    res["probe_layout_acc"] = probe_accuracy(c.X_abs, np.array([r.layout for r in c.meta]), c.groups("by experiment"))
    res["probe_hydrophone_acc"] = probe_accuracy(c.X_abs, np.array([r.hydrophone for r in c.meta]), c.groups("by experiment"))
    res["importance"] = band_importance(c.X_rel, c.y, c)
    print(json.dumps(res, indent=1))
    if args.json:
        Path(args.json).write_text(json.dumps(res, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
