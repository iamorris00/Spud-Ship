"""Lab 4.2 experiment: predict a missing log (RHOB, DTC) on FORCE 2020, check it on Utah FORGE 16A.

What it does, all seeded:
  1. Loads every FORCE 2020 well that has GR, RHOB, NPHI, RDEP and DTC; keeps every 5th sample;
     drops rows with a null or a value outside physical bounds in any of those curves.
  2. For RHOB and DTC: GroupKFold by well (5 folds). In each fold a MissingLogModel
     (assistant/src/spudship_assistant/missing_log.py) is fitted on the training wells (20 % of
     them held out for conformal calibration) and scored on the held-out wells, which it never saw.
     Also scored: the same model on its own training wells (the leak), a constant baseline and a
     linear regression (with its raw out-of-bounds count, before any clipping).
  3. Fits the final RHOB model on all wells, writes its training-domain record, and runs the
     applicability check on Utah FORGE 16A(78)-32 (granite), which has no measured density.

Run from the repo root (fetch first: uv run python data/fetch.py force2020-las --yes):
  uv run --with pandas --with scikit-learn --with lasio --with numpy python site/scripts/missing_log_experiment.py [zip_path]
Writes site/public/data/missing-log/{results.json, domain_rhob.json, heldout_rhob_logs.json}.
Raw FORCE logs are not copied into the repo; only one held-out well is published for the card.
"""

import io
import json
import os
import sys
import warnings
import zipfile
from pathlib import Path

import lasio
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GroupKFold

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "assistant" / "src"))
from spudship_assistant.applicability import check_applicability  # noqa: E402
from spudship_assistant.missing_log import BOUNDS, FEATURES, MissingLogModel, OutOfDomainError, score  # noqa: E402

warnings.filterwarnings("ignore")

SEED = 42
N_FOLDS = 5
SUBSAMPLE = 5  # keep every 5th row (0.152 m step -> 0.76 m)
MIN_ROWS = 1000
CURVES = ["GR", "RHOB", "NPHI", "RDEP", "DTC"]
UNITS = {"GR": "gAPI", "RHOB": "g/cm3", "NPHI": "m3/m3", "RDEP": "ohm.m", "DTC": "us/ft"}
# The petrophysical decision: porosity. A density error of 0.05 g/cm3 moves density porosity by
# 0.05 / (2.65 - 1.0) = 0.03 (3 porosity units, quartz matrix, fresh mud filtrate). A sonic
# error of 4 us/ft moves Wyllie porosity by 4 / (189 - 55.5) = 0.03. Bigger errors than these can
# flip a net-reservoir cut-off; smaller ones are inside normal log uncertainty.
TOLERANCE = {"RHOB": 0.05, "DTC": 4.0}
DESCRIPTION = ("FORCE 2020: Norwegian North Sea wells, sedimentary (shale, sandstone, marl, chalk, limestone), "
               "wireline GR, RHOB, NPHI, RDEP, DTC; depth MD in m")
OUT = REPO / "site" / "public" / "data" / "missing-log"
ZIP_NAME = "LAS_files_Force_2020_all_wells_train_test_blind_hidden_final.zip"
FORCE_ATTR = ("Bormann, P., Aursand, P., Dilib, F., Manral, S., & Dischington, P. (2020). FORCE 2020 Well well log and "
              "lithofacies dataset for machine learning competition [Data set]. Zenodo. https://doi.org/10.5281/zenodo.4351156. "
              "Licensed CC BY 4.0; original well logs from the Norwegian government under NLOD 2.0.")
FORGE = REPO / "data" / "samples" / "web" / "forge-16a78-32" / "logs.json"
FORGE_MAP = {"GR": "GR_TMG", "RDEP": "TBIT90", "NPHI": "TNPH", "DTC": "DTCO_MH"}


def find_zip() -> Path:
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    base = Path(os.environ.get("SPUDSHIP_DATA_DIR") or Path.home() / ".spudship" / "data")
    return base / "force2020-las" / ZIP_NAME


def load_well(zf: zipfile.ZipFile, name: str):
    las = lasio.read(io.StringIO(zf.read(name).decode("utf-8", errors="replace")))
    df = las.df()
    if not all(c in df.columns for c in CURVES):
        return None
    df = df[CURVES].copy()
    df["DEPTH"] = df.index.to_numpy(dtype=float)
    df = df.iloc[::SUBSAMPLE].replace([-999.25, np.inf, -np.inf], np.nan).dropna()
    df = df[(df["GR"] >= 0) & df["RHOB"].between(*BOUNDS["RHOB"]) & df["NPHI"].between(-0.15, 1.0)
            & df["DTC"].between(*BOUNDS["DTC"]) & (df["RDEP"] > 0)]
    return df if len(df) >= MIN_ROWS else None


def cols(df) -> dict:
    return {c: df[c].to_numpy(dtype=float) for c in CURVES}


def r4(d: dict) -> dict:
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in d.items()}


def unchecked(model: MissingLogModel, curves: dict) -> tuple:
    """Quantiles clipped to bounds but with no applicability check: used only to score every held-out well."""
    X = np.column_stack([np.log10(curves[f]) if f == "RDEP" else curves[f] for f in FEATURES[model.target]])
    out = np.clip(np.vstack(model._raw(X)), *BOUNDS[model.target])
    out.sort(axis=0)
    return out[0], out[1], out[2]


def run_target(target: str, wells: dict, data, groups) -> tuple[dict, dict]:
    y = data[target].to_numpy(dtype=float)
    feats = list(FEATURES[target])
    Xlin = np.column_stack([np.log10(data[f]) if f == "RDEP" else data[f] for f in feats])
    held = {k: np.full(len(y), np.nan) for k in ("p10", "p50", "p90", "const", "lin")}
    resub, per_well, checks, fold_cov, clipped = [], {}, {}, [], 0
    for k, (tr, te) in enumerate(GroupKFold(n_splits=N_FOLDS).split(data, y, groups)):
        sub = data.iloc[tr]
        m = MissingLogModel.fit(target, cols(sub), groups[tr], UNITS, f"{target.lower()}-force2020-fold{k}", DESCRIPTION, seed=SEED)
        a, b, c = unchecked(m, cols(sub))
        resub.append(score(y[tr], a, b, c, TOLERANCE[target]))
        for w in sorted(set(groups[te])):
            idx = np.flatnonzero(groups == w)
            cw = cols(data.iloc[idx])
            try:
                p = m.predict(cw, UNITS)
                checks[w] = {"status": p.applicability.status, "reasons": [r.message for r in p.applicability.reasons]}
                clipped += p.n_clipped
            except OutOfDomainError as e:
                checks[w] = {"status": "refuse", "reasons": [r.message for r in e.applicability.reasons]}
            a, b, c = unchecked(m, cw)
            held["p10"][idx], held["p50"][idx], held["p90"][idx] = a, b, c
            per_well[w] = r4(score(y[idx], a, b, c, TOLERANCE[target]))
        held["const"][te] = y[tr].mean()
        held["lin"][te] = LinearRegression().fit(Xlin[tr], y[tr]).predict(Xlin[te])
        fold_cov.append(round(float(np.mean((y[te] >= held["p10"][te]) & (y[te] <= held["p90"][te]))), 4))

    lo_b, hi_b = BOUNDS[target]
    lin_out = int(np.sum((held["lin"] < lo_b) | (held["lin"] > hi_b)))
    res = {
        "target": target,
        "features": feats,
        "tolerance": TOLERANCE[target],
        "held_out_wells": r4(score(y, held["p10"], held["p50"], held["p90"], TOLERANCE[target])),
        "training_wells_resubstitution": r4({k: float(np.mean([r[k] for r in resub])) for k in resub[0]}),
        "baseline_constant_mae": round(float(np.mean(np.abs(held["const"] - y))), 4),
        "baseline_linear": {"mae": round(float(np.mean(np.abs(held["lin"] - y))), 4),
                            "min": round(float(held["lin"].min()), 3), "max": round(float(held["lin"].max()), 3),
                            "outside_bounds": lin_out},
        "fold_coverage": fold_cov,
        "per_well": per_well,
        "wells_where_mae_below_tolerance": sum(v["mae"] < TOLERANCE[target] for v in per_well.values()),
        "applicability_on_held_out_wells": {s: sum(v["status"] == s for v in checks.values()) for s in ("ok", "warn", "refuse")},
        "applicability_detail": checks,
        "n_clipped_on_checked_wells": clipped,
    }
    return res, held


def forge_check(model: MissingLogModel) -> dict:
    d = json.loads(FORGE.read_text(encoding="utf-8"))
    by = {c["mnemonic"]: c for c in d["curves"]}
    curves = {k: np.array([np.nan if v is None else v for v in by[m]["values"]], dtype=float) for k, m in FORGE_MAP.items()}
    units = {k: by[m]["unit"] for k, m in FORGE_MAP.items()}
    out = {"well": d["well"]["name"], "curve_map": FORGE_MAP, "units": units, "n_samples": len(d["depth"]["values"])}
    a = check_applicability(model.domain, curves, units)
    out["as_published"] = {"status": a.status, "reasons": [vars(r) for r in a.reasons]}
    # Best case for the model: convert neutron from % to v/v ourselves and check again.
    conv = dict(curves, NPHI=curves["NPHI"] / 100.0)
    b = check_applicability(model.domain, conv, dict(units, NPHI="v/v"))
    out["nphi_converted_to_vv"] = {"status": b.status, "reasons": [vars(r) for r in b.reasons],
                                   "outside_fraction": {k: round(v, 4) for k, v in b.outside_fraction.items()},
                                   "any_outside_fraction": round(b.any_outside_fraction, 4)}
    try:
        model.predict(conv, dict(units, NPHI="v/v"))
        out["predict"] = "ran"
    except OutOfDomainError:
        out["predict"] = "OutOfDomainError raised: no prediction"
    out["stats"] = {k: {"p1": round(float(np.nanpercentile(v, 1)), 3), "p50": round(float(np.nanmedian(v)), 3),
                        "p99": round(float(np.nanpercentile(v, 99)), 3)} for k, v in conv.items()}
    return out


def card(well: str, df, held: dict, idx: np.ndarray) -> dict:
    def curve(m, unit, desc, v):
        return {"mnemonic": m, "unit": unit, "description": desc, "values": [None if np.isnan(x) else round(float(x), 4) for x in v]}

    return {
        "well": {"id": f"force2020-{well}", "name": f"FORCE 2020 {well.replace('_', '/', 1)} (held-out well)",
                 "source_url": "https://zenodo.org/records/4351156", "licence": "CC-BY-4.0",
                 "attribution": FORCE_ATTR + f" Changes: every {SUBSAMPLE}th sample kept; rows with a null or out-of-bounds value dropped; "
                                "RHOB_P10/P50/P90 predicted by a model that never saw this well."},
        "depth": {"reference": "not stated in source", "type": "MD", "unit": "m",
                  "values": [round(float(x), 2) for x in df["DEPTH"]]},
        "null_value": -999.25,
        "curves": [
            curve("GR", "gAPI", "Gamma ray (input)", df["GR"].to_numpy()),
            curve("DTC", "us/ft", "Compressional sonic (input)", df["DTC"].to_numpy()),
            curve("RHOB", "g/cm3", "Bulk density, measured (never shown to the model)", df["RHOB"].to_numpy()),
            curve("RHOB_P10", "g/cm3", "Predicted density, P10", held["p10"][idx]),
            curve("RHOB_P50", "g/cm3", "Predicted density, P50", held["p50"][idx]),
            curve("RHOB_P90", "g/cm3", "Predicted density, P90", held["p90"][idx]),
        ],
    }


def main() -> None:
    import pandas as pd

    with zipfile.ZipFile(find_zip()) as zf:
        names = sorted(n for n in zf.namelist() if n.lower().endswith(".las"))
        wells = {}
        for n in names:
            df = load_well(zf, n)
            if df is not None:
                wells[Path(n).stem] = df
    print(f"wells kept: {len(wells)} of {len(names)}", flush=True)
    order = sorted(wells)
    data = pd.concat([wells[w].assign(WELL=w) for w in order], ignore_index=True)
    groups = data["WELL"].to_numpy()
    print(f"rows: {len(data)}", flush=True)

    results, helds = {}, {}
    for target in ("RHOB", "DTC"):
        results[target], helds[target] = run_target(target, wells, data, groups)
        r = results[target]
        print(target, "held-out:", r["held_out_wells"], flush=True)
        print(target, "training wells:", r["training_wells_resubstitution"])
        print(target, "const MAE", r["baseline_constant_mae"], "linear", r["baseline_linear"], "fold cov", r["fold_coverage"])
        print(target, "wells MAE<tol:", r["wells_where_mae_below_tolerance"], "of", len(r["per_well"]),
              "applicability:", r["applicability_on_held_out_wells"], "clipped:", r["n_clipped_on_checked_wells"])

    final = MissingLogModel.fit("RHOB", cols(data), groups, UNITS, "rhob-force2020", DESCRIPTION, seed=SEED)
    forge = forge_check(final)
    print("FORGE as published:", forge["as_published"]["status"])
    for r in forge["as_published"]["reasons"]:
        print("  ", r["severity"], r["code"], r["message"])
    print("FORGE NPHI converted:", forge["nphi_converted_to_vv"]["status"], forge["predict"])
    for r in forge["nphi_converted_to_vv"]["reasons"]:
        print("  ", r["severity"], r["code"], r["message"])
    print("FORGE stats:", forge["stats"])
    print("final domain:", {k: (round(f.lo, 3), round(f.hi, 3)) for k, f in final.domain.features.items()}, "conformal q", round(final.conformal_q, 4))

    # Card: the held-out well whose RHOB MAE is the median, among wells the check did not refuse.
    pw = results["RHOB"]["per_well"]
    cand = sorted((v["mae"], w) for w, v in pw.items() if results["RHOB"]["applicability_detail"][w]["status"] != "refuse")
    mae, cw = cand[len(cand) // 2]
    idx = np.flatnonzero(groups == cw)
    print("card well:", cw, pw[cw])

    OUT.mkdir(parents=True, exist_ok=True)
    meta = {
        "schema": 1,
        "dataset": {"id": "force2020-las", "source_url": "https://zenodo.org/records/4351156", "licence": "CC-BY-4.0",
                    "attribution": FORCE_ATTR},
        "settings": {"seed": SEED, "folds": f"GroupKFold({N_FOLDS}) by well", "subsample_every": SUBSAMPLE,
                     "n_wells": len(order), "n_rows": int(len(data)), "model": "HistGradientBoosting quantile P10/P50/P90 + split-conformal widening on 20% of training wells",
                     "tolerance_note": "0.05 g/cm3 RHOB or 4 us/ft DTC = 0.03 porosity (quartz matrix 2.65 / 55.5, fluid 1.0 / 189)"},
        "card_well": cw,
        "results": results,
        "final_rhob_model": {"conformal_q": round(final.conformal_q, 4), "domain": final.domain.to_dict()},
        "forge_16a": forge,
    }
    (OUT / "results.json").write_text(json.dumps(meta, separators=(",", ":")), encoding="utf-8")
    (OUT / "domain_rhob.json").write_text(json.dumps(final.domain.to_dict(), indent=1), encoding="utf-8")
    (OUT / "heldout_rhob_logs.json").write_text(json.dumps(card(cw, data.iloc[idx], helds["RHOB"], idx), separators=(",", ":")), encoding="utf-8")
    for f in sorted(OUT.iterdir()):
        print(f"wrote {f.relative_to(REPO)} ({f.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
