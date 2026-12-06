"""Frontier AI, petrophysics: TabPFN v2 (a tabular foundation model) against lab 4.1's LightGBM, by well.

Same 30 FORCE 2020 wells, same cleaning, same five curves and the same GroupKFold(5) by well as
site/scripts/lithology_experiment.py and assistant/src/spudship_assistant/lithology.py.

TabPFN reads its training rows as context at prediction time, so it only takes a few thousand of them:
each fold's training rows are subsampled (seeded, uniform) to CONTEXT_SIZES. TabPFN v2 handles at most
10 classes and these wells have 12, so it is wrapped in tabpfn-extensions' ManyClassClassifier
(output coding: several 10-class TabPFN fits, combined).
To keep CPU time moderate, every model is scored on the same EVAL_EVERY-th held-out row of each fold;
LightGBM is also scored on every held-out row, to show the subsample does not move its numbers.

Run from the repo root (fetch first: uv run python data/fetch.py force2020-las --yes):
  uv run --no-project --python 3.12 --with tabpfn==10.3.0 --with tabpfn-extensions==0.6.3 --with lightgbm --with lasio \
    --with pandas --with scikit-learn --with psutil python site/scripts/frontier_petro.py [zip_path]
Model: TabPFN v2 classifier weights (Prior-Labs/TabPFN-v2-clf, Prior Labs License 1.1), CPU only.
Writes site/public/data/frontier/petrophysics/{results.json,confusion.json}. Raw data is never copied into the repo.
"""
import json
import os
import random
import sys
import time
import warnings
import zipfile
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
import psutil
import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "assistant" / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from spudship_assistant import lithology as lt  # noqa: E402
import lithology_experiment as le  # noqa: E402  (same well list, loader and cleaning as lab 4.1)

warnings.filterwarnings("ignore")

SEED = 42
CONTEXT_SIZES = [int(n) for n in os.environ.get("CONTEXT_SIZES", "1000,3000").split(",")]  # every fold
BIG_CONTEXT = 10000  # TabPFN v2's documented ceiling; on CPU only fold 1 is run at this size (cost probe)
EVAL_EVERY = 20  # score every 20th held-out row (0.76 m step -> about 15 m); TabPFN on CPU is slow
TABPFN_ESTIMATORS = 2  # ensemble members per TabPFN fit (the library default is larger)
CODE_REDUNDANCY = 2  # ManyClassClassifier codebook redundancy (default 4): fewer 10-class fits
THREADS = 4  # keep the machine usable
OUT_DIR = REPO / "site" / "public" / "data" / "frontier" / "petrophysics"


def load_data():
    random.seed(le.SEED)
    with zipfile.ZipFile(le.find_zip()) as zf:
        names = sorted(n for n in zf.namelist() if n.lower().endswith(".las"))
        random.shuffle(names)
        frames = []
        for n in names:
            df = le.load_well(zf, n)
            if df is not None:
                df["WELL"] = Path(n).stem
                frames.append(df)
            if len(frames) == le.N_WELLS:
                break
    return pd.concat(frames, ignore_index=True)


def tabpfn(seed):
    # On CPU, TabPFN refuses more than 1000 training rows unless told otherwise ("slow performance").
    os.environ["TABPFN_ALLOW_CPU_LARGE_DATASET"] = "1"
    from tabpfn import TabPFNClassifier
    from tabpfn.constants import ModelVersion
    from tabpfn_extensions.many_class import ManyClassClassifier

    base = TabPFNClassifier.create_default_for_version(ModelVersion.V2, device="cpu", n_estimators=TABPFN_ESTIMATORS, random_state=seed)
    return ManyClassClassifier(base, n_estimators_redundancy=CODE_REDUNDANCY, random_state=seed)


def scores(y, p, labels):
    from sklearn.metrics import accuracy_score, f1_score, precision_recall_fscore_support

    _, rec, _, sup = precision_recall_fscore_support(y, p, labels=labels, zero_division=0)
    return {
        "accuracy": round(float(accuracy_score(y, p)), 4),
        "macro_f1": round(float(f1_score(y, p, labels=labels, average="macro", zero_division=0)), 4),
        "recall": {lt.LITHOLOGY[int(c)]: round(float(r), 3) for c, r in zip(labels, rec)},
        "support": {lt.LITHOLOGY[int(c)]: int(s) for c, s in zip(labels, sup)},
    }


def peak_mb():
    mi = psutil.Process().memory_info()
    return round(getattr(mi, "peak_wset", mi.rss) / 2**20)


def main():
    from sklearn.metrics import confusion_matrix
    from sklearn.model_selection import GroupKFold, train_test_split

    torch.set_num_threads(THREADS)
    t0 = time.time()
    data = load_data()
    X, y, groups = data[lt.CURVES].to_numpy(), data[lt.TARGET].to_numpy(), data["WELL"].to_numpy()
    codes, counts = np.unique(y, return_counts=True)
    labels = [int(c) for c in codes[np.argsort(-counts)]]  # most common first
    print(f"{data.WELL.nunique()} wells, {len(data)} rows, {len(labels)} classes, loaded in {time.time() - t0:.0f}s", flush=True)

    folds = list(GroupKFold(n_splits=5).split(X, y, groups))
    eval_idx = np.concatenate([te[::EVAL_EVERY] for _, te in folds])
    rng = np.random.default_rng(SEED)
    ctx_idx = {n: [rng.choice(tr, size=min(n, len(tr)), replace=False) for tr, _ in folds] for n in CONTEXT_SIZES}

    # LightGBM exactly as lab 4.1 (all training rows of the fold)
    pred_gb = np.empty_like(y)
    t = time.process_time()
    for tr, te in folds:
        pred_gb[te] = lt._fit("gb", X[tr], y[tr], SEED, False).predict(X[te])
    gb_cpu = time.process_time() - t
    gb_all = scores(y, pred_gb, labels)
    gb_eval = scores(y[eval_idx], pred_gb[eval_idx], labels)
    print(f"LightGBM all rows: acc {gb_all['accuracy']} macroF1 {gb_all['macro_f1']} ({gb_cpu:.0f}s CPU)", flush=True)
    print(f"LightGBM eval rows: acc {gb_eval['accuracy']} macroF1 {gb_eval['macro_f1']}", flush=True)
    print("   recall:", gb_eval["recall"], flush=True)

    runs = []
    pred_tab = {}
    for n in CONTEXT_SIZES:
        # LightGBM on the same few rows: is it the model or the row count?
        p_small = np.empty_like(y)
        for (tr, te), ci in zip(folds, ctx_idx[n]):
            p_small[te[::EVAL_EVERY]] = lt._fit("gb", X[ci], y[ci], SEED, False).predict(X[te[::EVAL_EVERY]])
        gb_small = scores(y[eval_idx], p_small[eval_idx], labels)

        p = np.empty_like(y)
        cpu0, wall0 = time.process_time(), time.time()
        for (tr, te), ci in zip(folds, ctx_idx[n]):
            p[te[::EVAL_EVERY]] = tabpfn(SEED).fit(X[ci], y[ci]).predict(X[te[::EVAL_EVERY]])
            print(f"   ctx {n}: fold done at {time.time() - wall0:.0f}s", flush=True)
        cpu, wall = time.process_time() - cpu0, time.time() - wall0
        pred_tab[n] = p
        s = scores(y[eval_idx], p[eval_idx], labels)
        absent = sorted({lt.LITHOLOGY[c] for c in labels for ci in ctx_idx[n] if not np.any(y[ci] == c)})
        ctx_counts = {lt.LITHOLOGY[c]: int(np.median([np.sum(y[ci] == c) for ci in ctx_idx[n]])) for c in labels}
        runs.append(
            {
                "context_rows": n,
                "tabpfn": s,
                "lightgbm_same_rows": gb_small,
                "cpu_s": round(cpu),
                "wall_s": round(wall),
                "peak_memory_mb": peak_mb(),
                "median_context_rows_per_class": ctx_counts,
                "classes_missing_from_some_context": absent,
            }
        )
        print(f"TabPFN ctx {n}: acc {s['accuracy']} macroF1 {s['macro_f1']} | LightGBM same rows acc {gb_small['accuracy']} macroF1 {gb_small['macro_f1']} | {cpu:.0f}s CPU {wall:.0f}s wall, peak {peak_mb()} MB", flush=True)
        print("   recall:", s["recall"], flush=True)
        print("   context rows per class (median over folds):", ctx_counts, "missing:", absent, flush=True)

    # cost probe at the documented ceiling: fold 1 only, compared with the smaller contexts on the same rows
    tr, te = folds[0]
    te1 = te[::EVAL_EVERY]
    ci = np.random.default_rng(SEED).choice(tr, size=min(BIG_CONTEXT, len(tr)), replace=False)
    cpu0, wall0 = time.process_time(), time.time()
    p_big = tabpfn(SEED).fit(X[ci], y[ci]).predict(X[te1])
    cpu, wall = time.process_time() - cpu0, time.time() - wall0
    probe = {
        "fold": 1,
        "eval_rows": int(len(te1)),
        "accuracy_by_context": {str(n): round(float(np.mean(pred_tab[n][te1] == y[te1])), 4) for n in CONTEXT_SIZES} | {str(BIG_CONTEXT): round(float(np.mean(p_big == y[te1])), 4)},
        "macro_f1_by_context": {str(n): scores(y[te1], pred_tab[n][te1], labels)["macro_f1"] for n in CONTEXT_SIZES} | {str(BIG_CONTEXT): scores(y[te1], p_big, labels)["macro_f1"]},
        "lightgbm_accuracy": round(float(np.mean(pred_gb[te1] == y[te1])), 4),
        "lightgbm_macro_f1": scores(y[te1], pred_gb[te1], labels)["macro_f1"],
        "cpu_s": round(cpu),
        "wall_s": round(wall),
        "peak_memory_mb": peak_mb(),
    }
    print(f"TabPFN ctx {BIG_CONTEXT}, fold 1 only:", probe, flush=True)

    # the generalisation gap: the same models on a random row split (rows of every well on both sides)
    n_gap = CONTEXT_SIZES[-1]
    tr_r, te_r = train_test_split(np.arange(len(y)), test_size=0.2, random_state=SEED)
    ci = np.random.default_rng(SEED).choice(tr_r, size=n_gap, replace=False)
    te_r = te_r[: len(eval_idx)]
    rand = scores(y[te_r], tabpfn(SEED).fit(X[ci], y[ci]).predict(X[te_r]), labels)
    rand_gb = scores(y[te_r], lt._fit("gb", X[tr_r], y[tr_r], SEED, False).predict(X[te_r]), labels)
    print(f"RANDOM split (leaky): TabPFN ctx {n_gap} acc {rand['accuracy']} macroF1 {rand['macro_f1']} | LightGBM acc {rand_gb['accuracy']} macroF1 {rand_gb['macro_f1']}", flush=True)

    big = CONTEXT_SIZES[-1]
    names = [lt.LITHOLOGY[c] for c in labels]
    cm = lambda p: confusion_matrix(y[eval_idx], p[eval_idx], labels=labels).tolist()  # noqa: E731
    conf = {
        "matrices": [
            {"title": "LightGBM (lab 4.1)", "subtitle": f"trained on all rows of the other wells (median {int(np.median([len(tr) for tr, _ in folds])):,})", "labels": names, "counts": cm(pred_gb)},
            {"title": "TabPFN v2", "subtitle": f"{big:,} context rows from the other wells, no tuning", "labels": names, "counts": cm(pred_tab[big])},
        ]
    }
    res = {
        "n_wells": int(data.WELL.nunique()),
        "n_rows": int(len(data)),
        "eval_rows": int(len(eval_idx)),
        "eval_every": EVAL_EVERY,
        "seed": SEED,
        "threads": THREADS,
        "cpu": f"{os.cpu_count()} logical cores, torch {torch.__version__}",
        "tabpfn_estimators": TABPFN_ESTIMATORS,
        "many_class_redundancy": CODE_REDUNDANCY,
        "versions": {"tabpfn": version("tabpfn"), "tabpfn_extensions": version("tabpfn-extensions"), "lightgbm": version("lightgbm")},
        "folds": [sorted(set(groups[te])) for _, te in folds],
        "lightgbm_all_rows": gb_all,
        "lightgbm": gb_eval,
        "lightgbm_cpu_s": round(gb_cpu),
        "runs": runs,
        "big_context_probe": {"context_rows": BIG_CONTEXT, **probe},
        "random_split": {"context_rows": n_gap, "eval_rows": int(len(te_r)), "tabpfn": rand, "lightgbm": rand_gb},
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    (OUT_DIR / "confusion.json").write_text(json.dumps(conf, separators=(",", ":")), encoding="utf-8")
    print("wrote", OUT_DIR, f"in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
