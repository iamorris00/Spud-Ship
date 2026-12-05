"""Lab 4.1 experiment: lithology from logs, by well, with and without DEPTH, with SHAP.

Every number in labs/4.1-lithology-from-logs and its lesson pages comes from this script.

Run from the repo root (fetch first: uv run python data/fetch.py force2020-las --yes):
  uv run --with pandas --with scikit-learn --with shap --with lightgbm --with lasio --with numpy python site/scripts/lithology_experiment.py [zip_path]
Writes site/public/data/force2020-lithology/{results.json,logs.json}. Raw data is never copied into the repo.
The model code is assistant/src/spudship_assistant/lithology.py (the reference solution).
"""
import io
import json
import os
import random
import sys
import time
import warnings
import zipfile
from pathlib import Path

import lasio
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "assistant" / "src"))
from spudship_assistant import lithology as lt  # noqa: E402

warnings.filterwarnings("ignore")

SEED = 42
N_WELLS = int(os.environ.get("N_WELLS", 30))
SUBSAMPLE = 5  # keep every 5th row (0.152 m step -> 0.76 m)
MIN_ROWS = 2000
MIN_CLASSES = 3
SHAP_ROWS = 3000
OUT_DIR = REPO / "site" / "public" / "data" / "force2020-lithology"
ZIP_NAME = "LAS_files_Force_2020_all_wells_train_test_blind_hidden_final.zip"


def find_zip() -> Path:
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    base = Path(os.environ.get("SPUDSHIP_DATA_DIR") or Path.home() / ".spudship" / "data")
    return base / "force2020-las" / ZIP_NAME


def load_well(zf, name):
    las = lasio.read(io.StringIO(zf.read(name).decode("utf-8", errors="replace")))
    df = las.df()
    if not all(c in df.columns for c in lt.CURVES + [lt.TARGET]):
        return None
    df = df[lt.CURVES + [lt.TARGET]].copy()
    df["DEPTH"] = df.index.to_numpy(dtype=float)
    df = lt.clean_frame(df.iloc[::SUBSAMPLE].dropna(subset=[lt.TARGET]))
    df[lt.TARGET] = df[lt.TARGET].astype(int)
    if len(df) < MIN_ROWS or df[lt.TARGET].nunique() < MIN_CLASSES or not df[lt.TARGET].isin(lt.LITHOLOGY).all():
        return None
    return df


def main():
    random.seed(SEED)
    t0 = time.time()
    with zipfile.ZipFile(find_zip()) as zf:
        names = sorted(n for n in zf.namelist() if n.lower().endswith(".las"))
        random.shuffle(names)
        frames = []
        for n in names:
            df = load_well(zf, n)
            if df is not None:
                df["WELL"] = Path(n).stem
                frames.append(df)
            if len(frames) == N_WELLS:
                break
    data = pd.concat(frames, ignore_index=True)
    print(f"{data.WELL.nunique()} wells, {len(data)} rows, loaded in {time.time() - t0:.0f}s", flush=True)

    codes, counts = np.unique(data[lt.TARGET], return_counts=True)
    shares = {lt.LITHOLOGY[int(c)]: round(float(n / len(data)), 4) for c, n in sorted(zip(codes, counts), key=lambda t: -t[1])}
    print("class shares:", shares)

    runs = {}
    for key, kw in [
        ("tree", dict(kind="tree")),
        ("rf", dict(kind="rf")),
        ("gb", dict(kind="gb")),
        ("gb_depth", dict(kind="gb", use_depth=True)),
        ("gb_balanced", dict(kind="gb", balanced=True)),
    ]:
        t = time.time()
        runs[key] = lt.evaluate_by_well(data, **kw)
        r = runs[key]
        print(f"{key}: acc {r['accuracy']:.3f} macroF1 {r['macro_f1']:.3f} baseline {r['baseline']:.3f} misleading={lt.accuracy_is_misleading(r)} ({time.time() - t:.0f}s)", flush=True)
        print("   recall:", {k: round(v["recall"], 2) for k, v in r["per_class"].items()}, flush=True)

    # The mistake the lab plants: shuffle rows across wells and add DEPTH. Not in lithology.py on purpose.
    from sklearn.model_selection import train_test_split

    feats_d = lt.feature_list(True)
    Xtr, Xte, ytr, yte = train_test_split(data[feats_d].to_numpy(), data[lt.TARGET].to_numpy(), test_size=0.2, random_state=SEED)
    leak = lt._model("gb", SEED).fit(Xtr, ytr)
    leak_acc = float(np.mean(leak.predict(Xte) == yte))
    leak_m = lt.LithologyModel(leak, feats_d, [int(c) for c in leak.classes_], None)
    leak_sh = lt.explain_shap(leak_m, Xte, max_rows=SHAP_ROWS, seed=SEED)
    leak_rank = {k: int(v) for k, v in leak_sh["rank"].items()}
    print(f"LEAK random 80/20 + DEPTH: acc {leak_acc:.3f}; SHAP rank {leak_rank}", flush=True)

    # SHAP of the boosted model, with and without DEPTH (fit on all wells; ranks describe the model, not a score)
    shap_out = {}
    models = {}
    for key, use_depth in [("gb", False), ("gb_depth", True)]:
        m = lt.train(data, "gb", use_depth=use_depth)
        models[key] = m
        sh = lt.explain_shap(m, data[m.features].to_numpy(), max_rows=SHAP_ROWS, seed=SEED)
        shap_out[key] = {"importance": {k: round(v, 4) for k, v in sh["importance"].items()}, "rank": sh["rank"]}
        print(f"SHAP {key}: rank {sh['rank']}  importance {shap_out[key]['importance']}", flush=True)

    # applicability: a granite-like sample (Utah FORGE 16A type) against the North Sea training domain
    dom = models["gb"].domain
    forge = {"GR": [30, 60, 90, 150], "RHOB": [2.55, 2.62, 2.65, 2.7], "NPHI": [0.01, 0.03, 0.05, 0.08], "RDEP": [200, 800, 2000, 5000], "DTC": [52, 55, 58, 62]}
    applic = lt.check_applicability(dom, forge, basin="Utah FORGE (granite)")
    print("applicability, granite-like sample:", applic)

    # one held-out well for the viewer: moderate length, varied lithology
    r = runs["gb"]
    well_scores = []
    for w in sorted(set(r["well"])):
        mk = r["well"] == w
        well_scores.append((w, int(mk.sum()), len(set(r["y_true"][mk])), float(np.mean(r["y_true"][mk] == r["y_pred"][mk]))))
    cand = [x for x in well_scores if 2500 <= x[1] <= 3600 and x[2] >= 5] or [x for x in well_scores if x[2] >= 4]
    show = sorted(cand, key=lambda x: -x[2])[0][0]
    print("viewer well:", [x for x in well_scores if x[0] == show])

    wdf = data[data.WELL == show].reset_index(drop=True)
    # trained on every other well, so the model never saw this one
    m_hold = lt.train(data[data.WELL != show], "gb")
    sh = lt.explain_shap(m_hold, wdf[m_hold.features].to_numpy(), max_rows=len(wdf))
    cls_ids = {int(c): i for i, c in enumerate(codes[np.argsort(-counts)])}
    pred_hold = m_hold.predict(wdf[m_hold.features].to_numpy())
    acc_hold = float(np.mean(pred_hold == wdf[lt.TARGET].to_numpy()))
    print(f"held-out model on {show}: acc {acc_hold:.3f}")
    names_by_id = {i: lt.LITHOLOGY[c] for c, i in cls_ids.items()}
    legend = ", ".join(f"{i}={n}" for i, n in names_by_id.items())

    def rnd(a, n=3):
        return [None if not np.isfinite(x) else round(float(x), n) for x in a]

    curves = [
        {"mnemonic": "GR", "unit": "gAPI", "description": "Gamma ray", "values": rnd(wdf.GR, 2)},
        {"mnemonic": "RDEP", "unit": "ohm.m", "description": "Deep resistivity", "values": rnd(10 ** wdf.RDEP, 3)},
        {"mnemonic": "RHOB", "unit": "g/cm3", "description": "Bulk density", "values": rnd(wdf.RHOB, 3)},
        {"mnemonic": "NPHI", "unit": "v/v", "description": "Neutron porosity", "values": rnd(wdf.NPHI, 3)},
        {"mnemonic": "DTC", "unit": "us/ft", "description": "Compressional sonic", "values": rnd(wdf.DTC, 1)},
        {"mnemonic": "LITH_TRUE", "unit": "class", "description": f"Lithology label (class number, {legend})", "values": [cls_ids[int(c)] for c in wdf[lt.TARGET]]},
        {"mnemonic": "LITH_PRED", "unit": "class", "description": f"Lithology predicted by a model that never saw this well (class number, {legend})", "values": [cls_ids[int(c)] for c in pred_hold]},
    ]
    for j, f in enumerate(m_hold.features):
        curves.append({"mnemonic": f"SHAP_{f}", "unit": "log-odds", "description": f"SHAP of {f} for the predicted class (log-odds; positive pushes toward the prediction)", "values": rnd(sh["per_row"][:, j], 3)})
    logs = {
        "well": {
            "id": show,
            "name": f"FORCE 2020 well {show} (North Sea), held out by the model",
            "source_url": "https://zenodo.org/records/4351156",
            "licence": "CC-BY-4.0",
            "attribution": "Bormann, P., Aursand, P., Dilib, F., Manral, S., & Dischington, P. (2020). FORCE 2020 Well well log and lithofacies dataset for machine learning competition [Data set]. Zenodo. https://doi.org/10.5281/zenodo.4351156. Licensed CC BY 4.0; original well logs from the Norwegian government under NLOD 2.0. Changes: every 5th sample, rows with a null in a used curve dropped, lithology as class numbers, SHAP values added.",
        },
        "depth": {"reference": "KB", "type": "MD", "unit": "m", "values": rnd(wdf.DEPTH, 2)},
        "null_value": -999.25,
        "curves": curves,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "logs.json").write_text(json.dumps(logs, separators=(",", ":")), encoding="utf-8")

    def pack(r):
        return {
            "accuracy": round(r["accuracy"], 4),
            "macro_f1": round(r["macro_f1"], 4),
            "baseline": round(r["baseline"], 4),
            "recall": {k: round(v["recall"], 3) for k, v in r["per_class"].items()},
            "support": {k: v["support"] for k, v in r["per_class"].items()},
            "classes_below_threshold": lt.classes_below(r),
            "fold_accuracy": [round(f["accuracy"], 3) for f in r["folds"]],
        }

    res = {
        "n_wells": int(data.WELL.nunique()),
        "n_rows": int(len(data)),
        "subsample_every": SUBSAMPLE,
        "seed": SEED,
        "decision_recall": lt.DECISION_RECALL,
        "shares": shares,
        "runs": {k: pack(v) for k, v in runs.items()},
        "leak_random_depth_accuracy": round(leak_acc, 4),
        "leak_random_depth_shap_rank": leak_rank,
        "shap": shap_out,
        "applicability_granite_sample": applic,
        "viewer_well": {"name": show, "rows": int(len(wdf)), "accuracy_held_out": round(acc_hold, 4), "legend": names_by_id},
        "domain": dom.to_dict(),
    }
    (OUT_DIR / "results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("wrote", OUT_DIR, (OUT_DIR / "logs.json").stat().st_size, "bytes logs")


if __name__ == "__main__":
    main()
