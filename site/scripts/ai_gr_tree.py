"""Sample of real FORCE 2020 rows for the "tree splitting on GR" explainer (How the AI works, page 3).

Picks a few wells by seeded shuffle and keeps a small, balanced sample of Shale and Sandstone rows
(GR only, plus well name and depth). The explainer trains nothing heavy: the browser finds the best GR
cut-off on these rows and grows a small forest of one-split trees on bootstrap resamples.

Run from the repo root (fetch the data first: uv run python data/fetch.py force2020-las --yes):
  uv run --with pandas --with lasio --with numpy python site/scripts/ai_gr_tree.py [zip_path]
Writes site/public/data/ai/gr_tree.json (a few KB). Only the sampled rows are published.
"""

import io
import json
import os
import random
import sys
import warnings
import zipfile
from pathlib import Path

import lasio
import numpy as np

warnings.filterwarnings("ignore")

SEED = 20
N_TRAIN_WELLS = 3
PER_CLASS_PER_WELL = 40  # training rows per lithology per well
NEW_WELL_PER_CLASS = 50  # rows per lithology from the held-out ("new") well
TARGET = "FORCE_2020_LITHOFACIES_LITHOLOGY"
CLASSES = {65000: "shale", 30000: "sand"}
MIN_PER_CLASS = 300
REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "site" / "public" / "data" / "ai" / "gr_tree.json"
ZIP_NAME = "LAS_files_Force_2020_all_wells_train_test_blind_hidden_final.zip"


def find_zip() -> Path:
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    base = Path(os.environ.get("SPUDSHIP_DATA_DIR") or Path.home() / ".spudship" / "data")
    return base / "force2020-las" / ZIP_NAME


def load_well(zf: zipfile.ZipFile, name: str):
    las = lasio.read(io.StringIO(zf.read(name).decode("utf-8", errors="replace")))
    df = las.df()
    if "GR" not in df.columns or TARGET not in df.columns:
        return None
    df = df[["GR", TARGET]].copy()
    df["MD"] = df.index.to_numpy(dtype=float)
    df = df.replace([-999.25, np.inf, -np.inf], np.nan).dropna()
    df = df[df["GR"].between(0, 300)]  # physical bounds (API) before any modelling
    df[TARGET] = df[TARGET].astype(int)
    df = df[df[TARGET].isin(CLASSES)]
    counts = df[TARGET].value_counts()
    if any(counts.get(c, 0) < MIN_PER_CLASS for c in CLASSES):
        return None
    return df


def sample(df, n: int, rng: np.random.Generator, well: str) -> list[dict]:
    rows = []
    for code, lith in CLASSES.items():
        part = df[df[TARGET] == code]
        idx = rng.choice(len(part), size=n, replace=False)
        for i in sorted(idx):
            r = part.iloc[int(i)]
            rows.append({"well": well, "md_m": round(float(r["MD"]), 1), "gr": round(float(r["GR"]), 1), "lith": lith})
    return sorted(rows, key=lambda r: (r["well"], r["md_m"]))


def main() -> None:
    zpath = find_zip()
    random.seed(SEED)
    rng = np.random.default_rng(SEED)
    picked = {}
    with zipfile.ZipFile(zpath) as zf:
        names = sorted(n for n in zf.namelist() if n.lower().endswith(".las"))
        random.shuffle(names)
        for n in names:
            df = load_well(zf, n)
            if df is not None:
                picked[Path(n).stem] = df
                print(f"  kept {Path(n).stem}: {len(df)} shale/sand rows", flush=True)
            if len(picked) == N_TRAIN_WELLS + 1:
                break
    wells = list(picked)
    train_wells, new_well = sorted(wells[:N_TRAIN_WELLS]), wells[N_TRAIN_WELLS]
    train = [r for w in train_wells for r in sample(picked[w], PER_CLASS_PER_WELL, rng, w)]
    new = sample(picked[new_well], NEW_WELL_PER_CLASS, rng, new_well)
    out = {
        "schema": 1,
        "dataset": {
            "id": "force2020-las",
            "title": "FORCE 2020 well log and lithofacies dataset (Norwegian North Sea)",
            "source_url": "https://zenodo.org/records/4351156",
            "licence": "CC-BY-4.0",
            "licence_url": "https://creativecommons.org/licenses/by/4.0/",
            "attribution": "Bormann, P., Aursand, P., Dilib, F., Manral, S., & Dischington, P. (2020). FORCE 2020 Well well log and lithofacies dataset for machine learning competition [Data set]. Zenodo. https://doi.org/10.5281/zenodo.4351156. Licensed CC BY 4.0; original well logs from the Norwegian government under NLOD 2.0.",
            "changes": f"{N_TRAIN_WELLS + 1} wells chosen by seeded shuffle; only rows labelled Shale (65000) or Sandstone (30000) with GR in 0-300 API kept; {PER_CLASS_PER_WELL} rows per lithology per training well and {NEW_WELL_PER_CLASS} per lithology from a held-out well, sampled at random (seed {SEED}); only GR, MD and the label are published.",
        },
        "settings": {
            "seed": SEED,
            "gr_unit": "API",
            "depth": "MD in m, depth reference as delivered in the FORCE 2020 LAS files",
            "classes": {str(k): v for k, v in CLASSES.items()},
        },
        "train_wells": train_wells,
        "new_well": new_well,
        "train": train,
        "new": new,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size / 1024:.1f} KB): {len(train)} training rows, {len(new)} new-well rows")


if __name__ == "__main__":
    main()
