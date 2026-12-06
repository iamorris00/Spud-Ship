#!/usr/bin/env python3
"""Frontier AI, well integrity: label-free clustering of a real cement evaluation log, next to the physics reading.

    uv run --no-project --with numpy --with scikit-learn python -I site/scripts/frontier_integrity.py

Inputs (committed, REAL, Utah FORGE 16B(78)-32, 11.75 in intermediate casing, CC BY 4.0; built by
site/scripts/lab6_2_cement_extract.py):
  site/public/data/cement-bond/vdl.json          VDL, depth x time, 2 ft step, 200-1200 us (t = 10 us x sample, inferred)
  site/public/data/cement-bond/usit_ai.json      ultrasonic acoustic impedance AIBK, depth x 72 unoriented bins, 2 ft
  site/public/data/cement-bond/cbl_tracks.json   CBL (mV), CCLU, AIAV, 0.5 ft step
Outputs (committed, each < 1.5 MB) in site/public/data/frontier/integrity/:
  usit_zoom.json, vdl_zoom.json   waterfall contract, the 500-1300 ft window (cement top and collars);
                                  usit_zoom shows impedance capped at 10 Mrayl (display only, stated in its note)
  strip_zoom.json                 waterfall contract, 2 columns: 1 = model cluster, 2 = physics call (codes below)
  tracks.json                     log-track-viewer contract, whole string: features, clusters, physics call, CBL, CCL

Method (no labels exist for this well, so nothing here is supervised):
  Features per 2 ft depth: VDL casing window 460-600 us (mean of the non-null samples), VDL formation
  window 650-1050 us (RMS of the non-null samples), ultrasonic median impedance over the 72 bins, and the
  spread (P90 - P10) over the bins. Standardised, then a Gaussian mixture (4 components, full covariance,
  seed 0, 5 inits). k-means (k = 4, seed 0) is run too and its agreement printed. BIC is printed for
  k = 2..8 to show that the number of clusters is a choice. Cluster codes are re-numbered by median
  impedance (0 = lowest), and the names printed next to them are the author's reading, not the model's.
  The VDL in the file has many null samples (blanked troughs, it appears); means skip them, they are never
  filled or trained on as numbers.
Physics call per 2 ft (the course's reading, lab 6.2): 0 = no solid behind casing (median impedance
  < 1.0 Mrayl), 1 = below the 2.6 Mrayl cement threshold (ZTCM), 2 = solid (>= 2.6 Mrayl), 3 = collar
  (|CCLU| > 2 within +/- 1 ft, overrides). The CBL is compared to the 47 mV free-pipe reference.
CPU only, seconds. Deterministic with the seeds above.
"""
from __future__ import annotations

import json
import warnings
from pathlib import Path

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "site" / "public" / "data" / "cement-bond"
OUT = ROOT / "site" / "public" / "data" / "frontier" / "integrity"
FT = 0.3048
SEED = 0
K = 4
FREE_PIPE_MV = 47.0   # CBRA, vendor free-pipe reference (CBL print)
ZTCM = 2.6            # vendor cement impedance threshold, Mrayl
ZOOM_FT = (500, 1300)
AI_CLIP = 10.0        # display only: collars reach 24 Mrayl and would flatten the colour scale
ATTR = ("Utah FORGE: Well 16B(78)-32 Logs from Schlumberger Technologies [Data set]. Geothermal Data Repository. "
        "Energy and Geoscience Institute at the University of Utah. https://gdr.openei.org/submissions/1531. Licensed CC BY 4.0.")


def load(name: str) -> dict:
    return json.loads((SRC / name).read_text(encoding="utf-8"))


def grid(z: list) -> np.ndarray:
    return np.array([[np.nan if a is None else a for a in r] for r in z], float)


def rows(a: np.ndarray, nd: int = 2) -> list:
    return [[None if not np.isfinite(v) else round(float(v), nd) for v in r] for r in a]


def col(a: np.ndarray, nd: int = 3) -> list:
    return [None if not np.isfinite(v) else round(float(v), nd) for v in a]


def dump(name: str, obj: dict) -> None:
    p = OUT / name
    p.write_text(json.dumps(obj, separators=(",", ":")), encoding="utf-8")
    print(f"  wrote {p.relative_to(ROOT)} ({p.stat().st_size:,} B)")


def main() -> None:
    warnings.filterwarnings("ignore", "All-NaN", RuntimeWarning)  # CBL ends a few ft above the VDL rows
    vdl, usit, logs = load("vdl.json"), load("usit_ai.json"), load("cbl_tracks.json")
    t = np.array(vdl["x"]["values"], float)
    V, A = grid(vdl["z"]["values"]), grid(usit["z"]["values"])
    n = min(len(V), len(A))
    dv, du = np.array(vdl["y"]["values"][:n]), np.array(usit["y"]["values"][:n])
    assert np.allclose(dv, du, atol=0.01), "VDL and ultrasonic depths differ"
    md = dv
    V, A = V[:n], A[:n]

    with np.errstate(all="ignore"):
        cas = np.nanmean(V[:, (t >= 460) & (t <= 600)], axis=1)
        frm = np.sqrt(np.nanmean(V[:, (t >= 650) & (t <= 1050)] ** 2, axis=1))
        ai_med = np.nanmedian(A, axis=1)
        ai_spr = np.nanpercentile(A, 90, axis=1) - np.nanpercentile(A, 10, axis=1)
    X = np.column_stack([cas, frm, ai_med, ai_spr])
    ok = np.isfinite(X).all(axis=1)
    print(f"Rows: {n} at 2 ft, {ok.sum()} with all four features ({md[ok][0] / FT:.0f}-{md[ok][-1] / FT:.0f} ft MD)")
    Xs = StandardScaler().fit_transform(X[ok])

    print("BIC by number of components (lower is better):")
    for k in range(2, 9):
        g = GaussianMixture(k, covariance_type="full", random_state=SEED, n_init=5).fit(Xs)
        print(f"  k={k}: {g.bic(Xs):,.0f}")

    gmm = GaussianMixture(K, covariance_type="full", random_state=SEED, n_init=5).fit(Xs)
    raw = gmm.predict(Xs)
    km = KMeans(K, random_state=SEED, n_init=10).fit_predict(Xs)
    print(f"GMM vs k-means agreement (adjusted Rand index): {adjusted_rand_score(raw, km):.2f}")
    order = np.argsort([np.median(ai_med[ok][raw == c]) for c in range(K)])
    remap = {int(c): i for i, c in enumerate(order)}
    lab = np.full(n, np.nan)
    lab[ok] = [remap[int(c)] for c in raw]

    # physics reading on the same 2 ft rows
    lz = np.array(logs["depth"]["values"], float)
    cur = {c["mnemonic"]: np.array([np.nan if v is None else v for v in c["values"]], float) for c in logs["curves"]}
    cbl, ccl = cur["CBL"], cur["CCLU"]
    cbl2 = np.array([np.nanmedian(cbl[np.abs(lz - d) <= 1.0 * FT]) for d in md])
    ccl2 = np.array([np.nanmax(np.abs(ccl[np.abs(lz - d) <= 1.0 * FT])) for d in md])
    collar = ccl2 > 2.0
    phys = np.where(ai_med < 1.0, 0, np.where(ai_med < ZTCM, 1, 2)).astype(float)
    phys[~np.isfinite(ai_med)] = np.nan
    phys[collar] = 3
    print(f"Collars from CCL (|CCLU| > 2 within 1 ft): {collar.sum()} rows")

    print("Clusters (codes ordered by median impedance; names are the author's guess):")
    fpt = md / FT
    for c in range(K):
        m = lab == c
        runs = np.flatnonzero(np.diff(np.r_[0, m.astype(int), 0]) == 1)
        print(f"  {c}: {m.sum():4d} rows, {fpt[m].min():5.0f}-{fpt[m].max():5.0f} ft, {len(runs)} runs | "
              f"VDL casing {np.nanmedian(cas[m]):5.1f} %, VDL formation RMS {np.nanmedian(frm[m]):5.1f} %, "
              f"AI median {np.nanmedian(ai_med[m]):.2f} Mrayl, AI spread {np.nanmedian(ai_spr[m]):.2f}, "
              f"CBL {np.nanmedian(cbl2[m]):4.1f} mV ({np.nanmedian(cbl2[m]) / FREE_PIPE_MV:.0%} of free pipe), "
              f"collar rows {int((collar & m).sum())}, physics solid {np.mean(phys[m] == 2):.0%}")
    print("Physics call vs cluster (rows):")
    names = ["no solid", "below 2.6", "solid", "collar"]
    for p in range(4):
        print(f"  {names[p]:9s}", [int(((phys == p) & (lab == c)).sum()) for c in range(K)])
    print(f"Collar rows whose cluster differs from the rows 4 ft above and below: "
          f"{int(sum(1 for i in np.flatnonzero(collar & ok) if 2 <= i < n - 2 and lab[i] != lab[i - 2] and lab[i] != lab[i + 2]))}"
          f" of {int((collar & ok).sum())}")
    for lo, hi in [(0, 450), (450, 950), (950, 3500), (3500, 4500), (4500, 4840)]:
        m = (fpt >= lo) & (fpt < hi) & ok
        share = [np.mean(lab[m] == c) for c in range(K)]
        print(f"  {lo:4d}-{hi:4d} ft: CBL {np.nanmedian(cbl2[m]):4.1f} mV, AI {np.nanmedian(ai_med[m]):.2f} Mrayl, "
              f"clusters {' '.join(f'{c}:{s:.0%}' for c, s in enumerate(share))}")
    # cement top: first depth from the top where the shallow (low) cluster falls under 20% of the next 50 ft
    low = int(np.bincount(lab[(fpt < 450) & ok].astype(int)).argmax())
    top = next(fpt[i] for i in range(n) if fpt[i] > 50 and np.mean(lab[i:i + 25] == low) < 0.2)
    top_p = next(fpt[i] for i in range(n) if np.mean(phys[i:i + 25] == 2) >= 0.8)
    print(f"Model: cluster {low} (dominant above 450 ft) falls under 20% of the next 50 ft at {top:.0f} ft; "
          f"physics: solid (>= {ZTCM} Mrayl) on 80% of the next 50 ft from {top_p:.0f} ft")
    for lo in range(400, 1200, 50):
        m = (fpt >= lo) & (fpt < lo + 50)
        print(f"    {lo}-{lo + 50} ft: clusters {' '.join(f'{c}:{np.mean(lab[m] == c):.0%}' for c in range(K))}, "
              f"solid {np.mean(phys[m] == 2):.0%}, AI {np.nanmedian(ai_med[m]):.2f}")
    print("Same model, other seeds (adjusted Rand index vs seed 0):",
          " ".join(f"{s}:{adjusted_rand_score(raw, GaussianMixture(K, covariance_type='full', random_state=s, n_init=5).fit(Xs).predict(Xs)):.2f}"
                   for s in range(1, 5)))

    OUT.mkdir(parents=True, exist_ok=True)
    print("Outputs:")
    z = (fpt >= ZOOM_FT[0]) & (fpt <= ZOOM_FT[1])
    y = {"label": "Depth MD from KB", "unit": "m", "values": [round(float(d), 3) for d in md[z]], "direction": "down"}
    note = f"Window {ZOOM_FT[0]}-{ZOOM_FT[1]} ft MD of site/public/data/cement-bond/%s, %s. {ATTR}"
    dump("usit_zoom.json", {**usit, "title": "Ultrasonic impedance, 500-1300 ft (real data)", "y": y,
                            "z": {**usit["z"], "values": rows(np.minimum(A[z], AI_CLIP), 1)},
                            "provenance": {"synthetic": False, "licence": "CC-BY-4.0", "note": note % (
                                "usit_ai.json", f"values above {AI_CLIP:.0f} Mrayl (collars) shown as {AI_CLIP:.0f} for colour contrast")}})
    dump("vdl_zoom.json", {**vdl, "title": "VDL, 500-1300 ft (real data)", "y": y,
                           "z": {**vdl["z"], "values": rows(V[z], 0)},
                           "provenance": {"synthetic": False, "licence": "CC-BY-4.0", "note": note % ("vdl.json", "unchanged values")}})
    dump("strip_zoom.json", {
        "title": "Model clusters vs physics call",
        "x": {"label": "1 = model cluster, 2 = physics call", "unit": "column", "values": [1, 2]},
        "y": y,
        "z": {"label": "Code (see caption)", "unit": "code", "values": rows(np.column_stack([lab[z], phys[z]]), 0)},
        "colormap": "thermal",
        "provenance": {"synthetic": False, "licence": "CC-BY-4.0", "note": (
            "Column 1: Gaussian-mixture cluster 0-3 on VDL and ultrasonic features, ordered by median impedance "
            "(site/scripts/frontier_integrity.py, seed 0). Column 2: physics call, 0 no solid (< 1.0 Mrayl), "
            "1 below 2.6 Mrayl, 2 solid (>= 2.6 Mrayl), 3 collar from CCL. " + ATTR)},
    })
    curves = [
        ("CLUS", "code", "Gaussian-mixture cluster 0-3 (0 = lowest median impedance), unsupervised", lab, 0),
        ("PHYS", "code", "Physics call: 0 no solid, 1 below 2.6 Mrayl, 2 solid, 3 collar", phys, 0),
        ("AI", "Mrayl", "Median ultrasonic impedance over 72 bins", ai_med, 2),
        ("AISP", "Mrayl", "P90 - P10 of impedance over 72 bins", ai_spr, 2),
        ("VDLC", "%", "VDL mean, 460-600 us (casing arrivals)", cas, 1),
        ("VDLF", "%", "VDL RMS, 650-1050 us (formation window)", frm, 1),
        ("CBL", "mV", "CBL amplitude, median within 1 ft (free pipe 47 mV)", cbl2, 1),
        ("CCL", "in", "max |CCLU| within 1 ft (collar locator)", ccl2, 2),
    ]
    dump("tracks.json", {
        "well": logs["well"],
        "depth": {"reference": "KB", "type": "MD", "unit": "m", "source_unit": "ft", "values": [round(float(d), 3) for d in md]},
        "null_value": -999.25,
        "curves": [{"mnemonic": m_, "unit": u_, "description": d_, "values": col(v_, nd)} for m_, u_, d_, v_, nd in curves],
    })


if __name__ == "__main__":
    main()
