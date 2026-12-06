"""ROP split experiment for lab 3.1 (Predict ROP) and its split simulator card.

Four real Utah FORGE wells, one gradient boosting ROP model (assistant/src/spudship_assistant/rop.py), evaluated:
  (a) random 5-fold split of feet pooled across wells (the leak)
  (b) GroupKFold by well (with 4 wells: leave one well out)
  (c) the same two with depth added as a feature
  (d) the off-bottom mistake: features and ROP built without the on-bottom mask, scored by well

Fetch the data first (about 72 MB transferred, 175 MB on disk):
  uv run python data/fetch.py forge56-32-drilling-10s-csv
  uv run python data/fetch.py forge58-32-pason-per-foot-csv
  uv run python data/fetch.py forge16b-drilling-las
  16A(78)-32 is the Hugging Face Parquet (manifest id forge16a-hf-drilling-10s), read from
  $SPUDSHIP_DATA_DIR/hf/forge16a/drilling_10s.parquet if present, else streamed from hf://.
Run from the repo root:
  uv run --with pandas --with pyarrow --with scikit-learn --with huggingface_hub python site/scripts/lab3_1_split_experiment.py
Writes site/public/data/forge-rop/split_results.json (scores and ROP-band strips only, no raw data): per well, the
true band strip, the predicted band strip of each scenario (out-of-fold predictions; by well = the well held out),
and the median stand error of each scenario, which the simulator draws as true vs predicted and an error chart.
Deterministic: fixed seeds, no sampling.
"""

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "assistant" / "src"))
from spudship_assistant import rop  # noqa: E402

DATA = Path(os.environ.get("SPUDSHIP_DATA_DIR") or Path.home() / ".spudship" / "data")
OUT = REPO / "site" / "public" / "data" / "forge-rop" / "split_results.json"
HF_16A = "hf://datasets/KoopaK/spud-ship-forge16a/drilling_10s.parquet"
SEED = 42
STRIP_BLOCKS = 40
BANDS = ["Slow", "Medium", "Fast"]  # ROP terciles of all feet pooled
BAND_COLORS = ["#d55e00", "#f0e442", "#56b4e9"]  # Okabe-Ito vermillion, yellow, sky blue: distinct for colour-blind readers
ACCEPT_PCT = 30.0
ON_BOTTOM_TOL_FT = 0.5  # bit within half a foot of hole depth
# Captions for the split simulator, replacing its lithology wording (see components/split-simulator/README.md).
LABEL_OVERRIDES = {
    "en": {
        "accuracy": "Band accuracy",
        "baseline": "Always the most common band",
        "baselineHint": "score of a model that always answers the most common ROP band (slow, medium or fast)",
        "calloutRandom": "Random split: feet from the same well land in both train and test. A test foot has a twin one foot away in the training set, with almost the same WOB, RPM and ROP, so the model is partly remembering the well, not learning to predict ROP.",
        "calloutByWell": "By-well split: the test wells are never seen in training. This is what you face with a new well, so this is the score to trust.",
        "calloutDepth": "Depth is a leak. With a random split it lets the model look up the neighbouring feet of the same well. With a by-well split that lookup is impossible.",
        "wellsAria": "One panel per well. Each row is a block of hole, shallow at the top. First column: the true ROP band, with a mark for train or test. Then the band predicted with a random split and with a by-well split; hatched blocks are wrong.",
        "mismatch": "predicted band ≠ true band",
        "wellAgree": "{well}: the random-split prediction gets the ROP band right in {r} of {n} blocks; the by-well prediction in {w} of {n}.",
        "errorTitle": "Median error of stand-average ROP (28 m stands), per well",
        "errorLimit": "acceptance limit {v}",
    },
    "es": {
        "accuracy": "Exactitud de banda",
        "baseline": "Siempre la banda más común",
        "baselineHint": "puntuación de un modelo que siempre responde la banda de ROP más común (lenta, media o rápida)",
        "calloutRandom": "División aleatoria: pies del mismo pozo caen en entrenamiento y en prueba. Un pie de prueba tiene un gemelo a un pie de distancia en el entrenamiento, con casi el mismo WOB, RPM y ROP, así que el modelo en parte recuerda el pozo en vez de aprender a predecir la ROP.",
        "calloutByWell": "División por pozo: los pozos de prueba nunca se ven en el entrenamiento. Es lo que enfrentas con un pozo nuevo, así que esta es la puntuación en la que confiar.",
        "calloutDepth": "La profundidad es una fuga. Con división aleatoria deja al modelo buscar los pies vecinos del mismo pozo. Con división por pozo esa búsqueda es imposible.",
        "wellsAria": "Un panel por pozo. Cada fila es un bloque de hueco, lo somero arriba. Primera columna: la banda de ROP real, con una marca de entrenamiento o prueba. Después, la banda predicha con división aleatoria y con división por pozo; los bloques rayados están errados.",
        "mismatch": "banda predicha ≠ banda real",
        "wellAgree": "{well}: la predicción con división aleatoria acierta la banda de ROP en {r} de {n} bloques; la predicción por pozo, en {w} de {n}.",
        "errorTitle": "Error mediano de la ROP promedio por parada (paradas de 28 m), por pozo",
        "errorLimit": "límite de aceptación {v}",
    },
}


def load_16a(on_bottom_mask: bool = True) -> pd.DataFrame:
    local = DATA / "hf" / "forge16a" / "drilling_10s.parquet"
    cols = ["row", "total_depth", "on_bottom", "weight_on_bit", "top_drive_rpm", "flow_in", "pump_pressure"]
    df = pd.read_parquet(local if local.exists() else HF_16A, columns=cols).sort_values("row")
    on = df["on_bottom"].eq(1).fillna(False) if on_bottom_mask else pd.Series(True, index=df.index)
    return pd.DataFrame({"hole_depth_ft": df["total_depth"], "on_bottom": on, "wob_klbf": df["weight_on_bit"],
                         "rpm": df["top_drive_rpm"], "flow_gpm": df["flow_in"], "spp_psi": df["pump_pressure"]})


def load_16b(on_bottom_mask: bool = True) -> pd.DataFrame:
    path = DATA / "forge16b-drilling-las" / "16B_Drilling_template.las"
    with open(path, encoding="utf-8", errors="replace") as fh:
        start = next(i for i, line in enumerate(fh) if line.startswith("~A"))
    names = ["TIME", "DEPT", "BDEP", "ROP", "WOB", "RPM", "SPP", "HL", "DIFP", "FLOW", "TPO", "C10", "C10B", "ITVD", "YYMMDD", "HHMMSS"]
    df = pd.read_csv(path, sep=r"\s+", skiprows=start + 1, header=None, names=names,
                     usecols=["TIME", "DEPT", "BDEP", "WOB", "RPM", "SPP", "TPO"], na_values=[-999.25])
    df = df.sort_values("TIME", kind="stable")
    on = (df["DEPT"] - df["BDEP"]).abs().le(ON_BOTTOM_TOL_FT) if on_bottom_mask else pd.Series(True, index=df.index)
    return pd.DataFrame({"hole_depth_ft": df["DEPT"], "on_bottom": on, "wob_klbf": df["WOB"], "rpm": df["RPM"],
                         "flow_gpm": df["TPO"], "spp_psi": df["SPP"]})


def load_56_32(on_bottom_mask: bool = True) -> pd.DataFrame:
    path = DATA / "forge56-32-drilling-10s-csv" / "56-32_10sec_data_27029986.csv"
    # Some rows have commas inside the trailing Memos field; keep the first 16 fields.
    df = pd.read_csv(path, engine="python", on_bad_lines=lambda f: f[:16], na_values=[-999.25])
    on = (df["Hole Depth"] - df["Bit Depth"]).abs().le(ON_BOTTOM_TOL_FT) if on_bottom_mask else pd.Series(True, index=df.index)
    # No pump flow (the Flow column is return flow in percent) and no standpipe pressure in this export.
    return pd.DataFrame({"hole_depth_ft": df["Hole Depth"], "on_bottom": on, "wob_klbf": df["Weight on Bit"],
                         "rpm": df["Rotary RPM"], "flow_gpm": np.nan, "spp_psi": np.nan})


def load_58_32() -> pd.DataFrame:
    """Already one row per foot (processed by the publisher); no time samples, so no on-bottom choice to make."""
    df = pd.read_csv(DATA / "forge58-32-pason-per-foot-csv" / "Well_58-32_processed_pason_log.csv")
    t = pd.DataFrame({
        "well": "58-32",
        "depth_m": df["Depth(ft)"] * rop.FT_TO_M,
        "wob_kn": df["weight on bit (k-lbs)"] * rop.KLBF_TO_KN,
        "rpm": df["Rotary Speed (rpm)"],
        "flow_lpm": df["Flow In (gal/min)"] * rop.GPM_TO_LPM,
        "spp_kpa": df["Pump Press (psi)"] * rop.PSI_TO_KPA,
        "n_samples": np.nan,
        rop.TARGET: df["ROP(1 ft)"] * rop.FT_TO_M,
    })
    return rop.in_bounds(t)


def build_table(on_bottom_mask: bool = True) -> pd.DataFrame:
    parts = [
        rop.per_foot(load_16a(on_bottom_mask), "16A(78)-32"),
        rop.per_foot(load_16b(on_bottom_mask), "16B(78)-32"),
        rop.per_foot(load_56_32(on_bottom_mask), "56-32"),
        load_58_32(),
    ]
    return pd.concat(parts, ignore_index=True)


def band(rop_m_h: np.ndarray, edges: np.ndarray) -> np.ndarray:
    return np.digitize(rop_m_h, edges)


def class_score(y_band, p_band, train_band) -> dict:
    vals, counts = np.unique(train_band, return_counts=True)
    return {
        "accuracy": round(float(accuracy_score(y_band, p_band)), 4),
        "macro_f1": round(float(f1_score(y_band, p_band, average="macro", labels=[0, 1, 2], zero_division=0)), 4),
        "baseline": round(float(np.mean(y_band == vals[np.argmax(counts)])), 4),
    }


def scenario(t: pd.DataFrame, pred: np.ndarray, fold: np.ndarray, edges: np.ndarray) -> dict:
    y = band(t[rop.TARGET].to_numpy(), edges)
    p = band(pred, edges)
    folds = [class_score(y[fold == k], p[fold == k], y[fold != k]) for k in sorted(set(fold))]
    mean = {k: round(float(np.mean([f[k] for f in folds])), 4) for k in ("accuracy", "macro_f1", "baseline")}
    return {"folds": folds, "mean": mean}


def block_strip(bands: np.ndarray, blocks: list[np.ndarray]) -> list[int]:
    """Most common band in each block of consecutive feet (ties go to the slower band)."""
    return [int(np.bincount(bands[b], minlength=3).argmax()) for b in blocks]


def print_scores(title: str, scores: dict) -> None:
    print(f"\n{title}")
    print("| well | feet | mean ROP (m/h) | MAE (m/h) | stands | median stand error (%) |")
    print("|---|---:|---:|---:|---:|---:|")
    for w, s in scores.items():
        print(f"| {w} | {s['n_feet']} | {s['mean_rop_m_h']:.1f} | {s['mae_m_h']:.1f} | {s['n_stands']} | {s['stand_median_abs_pct_err']:.0f} |")


def main() -> None:
    t = build_table()
    print(t.groupby("well").agg(feet=("rop_m_h", "size"), top_m=("depth_m", "min"), base_m=("depth_m", "max"),
                                rop_median=("rop_m_h", "median")).round(1).to_string())
    feats, feats_d = rop.FEATURES, rop.FEATURES + ["depth_m"]

    runs = {
        "random": rop.predict_random(t, feats, SEED),
        "by_well": rop.predict_by_well(t, feats),
        "random_depth": rop.predict_random(t, feats_d, SEED),
        "by_well_depth": rop.predict_by_well(t, feats_d),
    }
    per_well = {k: rop.per_well_scores(t, pred) for k, (pred, _) in runs.items()}
    for k in runs:
        print_scores(k, per_well[k])
    print("\ncriterion (median stand error <= 30%) by well:", rop.meets_criterion(per_well["by_well"]))

    # The ENG mistake: no on-bottom mask, everything else equal.
    t_off = build_table(on_bottom_mask=False)
    pred_off, _ = rop.predict_by_well(t_off, feats)
    print_scores("by_well, NO on-bottom mask (off-bottom rows kept)", rop.per_well_scores(t_off, pred_off))
    print(t_off.groupby("well")[["rop_m_h", "wob_kn", "rpm"]].median().round(1).to_string())
    print(t.groupby("well")[["rop_m_h", "wob_kn", "rpm"]].median().round(1).to_string())

    dom = rop.training_domain(t[t["well"] != "56-32"])
    print("\ndomain of a model trained without 56-32, checked on 56-32:")
    print(rop.outside_domain(dom, t[t["well"] == "56-32"]).round(3).to_string(index=False))

    # Simulator JSON: ROP bands (terciles of all feet) stand in for the classes.
    edges = np.quantile(t[rop.TARGET], [1 / 3, 2 / 3])
    yb = band(t[rop.TARGET].to_numpy(), edges)
    scen = {k: scenario(t, pred, fold, edges) for k, (pred, fold) in runs.items()}
    pred_bw, fold_bw = runs["by_well"]
    wells_out = []
    for w in t["well"].unique():
        mk = (t["well"] == w).to_numpy()
        d = t[mk]
        blocks = np.array_split(np.arange(len(d)), STRIP_BLOCKS)
        strip = block_strip(yb[mk], blocks)
        predicted = {k: block_strip(band(pred[mk], edges), blocks) for k, (pred, _) in runs.items()}
        s = per_well["by_well"][w]
        wells_out.append({
            "name": w, "n_rows": int(len(d)),
            "depth_min_m": round(float(d["depth_m"].min()), 1), "depth_max_m": round(float(d["depth_m"].max()), 1),
            "shale_share": round(float(np.mean(yb[mk] == 0)), 4),
            "strip": strip,
            "by_well": class_score(yb[mk], band(pred_bw[mk], edges), yb[~mk]),
            "rop": {"mean_m_h": round(s["mean_rop_m_h"], 2), "mae_m_h": round(s["mae_m_h"], 2),
                    "stand_median_abs_pct_err": round(s["stand_median_abs_pct_err"], 1), "n_stands": s["n_stands"],
                    "random_stand_median_abs_pct_err": round(per_well["random"][w]["stand_median_abs_pct_err"], 1)},
            "predicted": predicted,
            # two decimals so the chart's whole-number rounding agrees with the tables (52.46 -> 52, not 52.5 -> 53)
            "error": {k: round(per_well[k][w]["stand_median_abs_pct_err"], 2) for k in runs},
        })
        agree = {k: f"{sum(a == b for a, b in zip(strip, v))}/{STRIP_BLOCKS}" for k, v in predicted.items()}
        print(f"{w}: blocks where predicted band = true band {agree}; median stand error % "
              f"{ {k: round(per_well[k][w]['stand_median_abs_pct_err'], 1) for k in runs} }")
    by_well_folds = [sorted(t.loc[fold_bw == k, "well"].unique().tolist()) for k in sorted(set(fold_bw))]
    out = {
        "schema": 1,
        "dataset": {
            "id": "forge-rop",
            "title": "Utah FORGE drilling data, four wells: 16A(78)-32, 16B(78)-32, 56-32, 58-32",
            "source_url": "https://gdr.openei.org/submissions/1283",
            "licence": "CC-BY-4.0",
            "licence_url": "https://creativecommons.org/licenses/by/4.0/",
            "attribution": "Utah FORGE drilling data, Geothermal Data Repository, Energy and Geoscience Institute at the University of Utah, licensed CC BY 4.0: Well 16A(78)-32 Drilling Data (McLennan et al. 2021, https://doi.org/10.15121/1776602); Well 16B(78)-32 Drilling Data (https://gdr.openei.org/submissions/1516); Well 56-32 Drilling Data and Logs (https://gdr.openei.org/submissions/1295); Drilling Data for Student Competition, well 58-32 (https://gdr.openei.org/submissions/1113).",
            "changes": f"10 s rig data aggregated to one row per foot of new hole, on-bottom samples only (58-32 published per foot); units converted to SI; feet outside physical bounds dropped. Classes are ROP bands (terciles of all feet: slow < {edges[0]:.1f} m/h <= medium < {edges[1]:.1f} m/h <= fast), not lithologies. Only scores, per-well stand errors and {STRIP_BLOCKS}-block true and predicted ROP-band strips per well are published.",
        },
        "settings": {
            "model": "HistGradientBoostingRegressor (scored as ROP bands for this card)",
            "model_params": rop.MODEL_PARAMS,
            "seed": SEED,
            "features": feats,
            "depth_feature": "depth_m (m MD from rig floor)",
            "target": "rop_m_h, on-bottom footage / on-bottom hours per foot",
            "n_wells": int(t["well"].nunique()),
            "n_rows": int(len(t)),
            "band_edges_m_h": [round(float(e), 2) for e in edges],
            "random_split": "KFold, 5 folds, shuffled, feet pooled across wells",
            "by_well_split": f"GroupKFold by well, {len(by_well_folds)} folds (leave one well out)",
            "baseline": "accuracy of always predicting the training set's most common ROP band",
            "shale_share_note": "for this dataset: share of feet in the Slow band",
            "strip_blocks": STRIP_BLOCKS,
            "acceptance": "median absolute error of stand-average ROP (28 m stands) <= 30% on each unseen well",
        },
        "label_overrides": LABEL_OVERRIDES,
        "well_labels": "name",
        "error_figure": {"unit": "%", "threshold": ACCEPT_PCT, "decimals": 0},
        "classes": [{"id": i, "code": i, "name": n, "share": round(float(np.mean(yb == i)), 4), "color": BAND_COLORS[i]}
                    for i, n in enumerate(BANDS)],
        "wells": wells_out,
        "by_well_folds": by_well_folds,
        "scenarios": scen,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"\nwrote {OUT} ({OUT.stat().st_size} bytes)")
    for k, v in scen.items():
        print(f"  {k}: {v['mean']}")


if __name__ == "__main__":
    main()
