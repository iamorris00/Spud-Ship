"""Frontier AI page "Production": zero-shot time-series foundation models vs the lab 5.1 forecasters, on the same wells.

Protocol = lab 5.1 (assistant/src/spudship_assistant/forecast.py): same by-well split (seed 51; 50 train / 20 calibration /
30 test wells), same rolling origins (first origin 36 months after the first record, every 6 months, 12 months of room
left), same horizon (12 months), same scoring (only published, producing target months; log-rate; P10-P90 should hold
80%). The foundation models are used zero-shot: no fitting, no training wells. The 20 calibration wells are used only to
widen the bands (split-conformal, per horizon), exactly as for Arps in lab 5.1.

Models (all Apache-2.0, CPU, open weights; licence read on each Hugging Face model page):
  chronos  amazon/chronos-bolt-small   (191 MB)  quantiles 0.1 / 0.5 / 0.9
  timesfm  google/timesfm-2.5-200m-pytorch (925 MB)  quantile head, indices 1 / 5 / 9 of (mean, 0.1 ... 0.9)
Each model is run in two input modes:
  raw     the monthly series as published, shut-in zeros included (what a user pastes in)
  masked  shut-in months (lab 5.1 definition) removed, then filled by straight-line interpolation
Months ANP did not publish are interpolated in both modes (the models need a regular grid).

Outputs (site/public/data/frontier/production/):
  results.json  numbers of the page: coverage raw and calibrated, median P50 error, buckets of difficulty, run times
  demo.json     per demo well, a lab-5.1-style fan file: origins with raw and calibrated bands for Arps and Chronos

Run (needs torch CPU, chronos-forecasting, timesfm; see the page for the exact versions):
  uv run --python 3.12 --with numpy --with torch --with chronos-forecasting --with "timesfm[torch]" \
      python site/scripts/frontier_production.py [--timesfm] [--cache DIR]
Seeded: the split and the Arps bootstrap use lab 5.1's seeds; the foundation models are deterministic on CPU.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]

def _load_lab51():
    """Load forecast.py by path: the spudship_assistant package __init__ imports lasio, which this script does not need."""
    spec = importlib.util.spec_from_file_location("lab51_forecast", ROOT / "assistant" / "src" / "spudship_assistant" / "forecast.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["lab51_forecast"] = mod  # dataclasses look the module up here
    spec.loader.exec_module(mod)
    return mod


F = _load_lab51()

DB = ROOT / "site" / "public" / "data" / "anp-production" / "production.sqlite"
OUT = ROOT / "site" / "public" / "data" / "frontier" / "production"
HORIZON = F.HORIZON
FLOOR = 0.01  # bbl/d; a band edge at 0 cannot be put on a log scale
# Demo wells (test wells only) and the origin each opens on, in months since the well's first record. Picked from the
# --explore output: 7-GC-8-RN is a noisy well where the zero-shot model does well (None = open on the origin where its raw
# band holds the most months more than Arps' raw band); the other three are origins where its raw band misses all 12
# months and calibrated Arps holds them: shut-ins just before the origin (7-TQ-141-BA, 7-ML-40D-BA) and a step change
# after the origin (9-CP-866-SE).
DEMO_WELLS = {"7-GC-8-RN": None, "7-TQ-141-BA": 167, "9-CP-866-SE": 137, "7-ML-40D-BA": 131}
MODELS = {"chronos": "amazon/chronos-bolt-small", "timesfm": "google/timesfm-2.5-200m-pytorch"}


# ------------------------------------------------------------------------------------------------ inputs

def context(s: F.Series, T: int, masked: bool) -> np.ndarray:
    """Regular monthly grid from the first record to T. Unpublished months (and, if masked, shut-in months) are filled by
    straight-line interpolation between their producing neighbours."""
    grid = np.arange(int(s.month[0]), T + 1)
    y = np.full(len(grid), np.nan)
    sel = s.month <= T
    pos = s.month[sel] - int(s.month[0])
    y[pos] = s.q[sel]
    if masked:
        y[pos[~s.producing[sel]]] = np.nan
    ok = ~np.isnan(y)
    return np.interp(grid, grid[ok], y[ok]).astype(np.float32)


class Chronos:
    name = "chronos"

    def __init__(self, cache: str | None):
        import torch
        from chronos import BaseChronosPipeline

        torch.set_num_threads(4)
        self.torch = torch
        self.pipe = BaseChronosPipeline.from_pretrained(MODELS["chronos"], device_map="cpu", torch_dtype=torch.float32,
                                                        cache_dir=cache)

    def predict(self, ctxs: list[np.ndarray]) -> np.ndarray:
        out = []
        for i in range(0, len(ctxs), 32):
            q, _ = self.pipe.predict_quantiles([self.torch.tensor(c) for c in ctxs[i : i + 32]], prediction_length=HORIZON,
                                               quantile_levels=[0.1, 0.5, 0.9])
            out.append(q.numpy())
        return np.concatenate(out)  # (n, 12, 3)


class TimesFM:
    name = "timesfm"

    def __init__(self, cache: str | None):
        import timesfm
        import torch

        torch.set_num_threads(4)
        self.model = timesfm.TimesFM_2p5_200M_torch.from_pretrained(MODELS["timesfm"], cache_dir=cache, torch_compile=False)
        self.model.compile(timesfm.ForecastConfig(max_context=1024, max_horizon=HORIZON, normalize_inputs=True,
                                                  use_continuous_quantile_head=True, force_flip_invariance=True,
                                                  infer_is_positive=True, fix_quantile_crossing=True))

    def predict(self, ctxs: list[np.ndarray]) -> np.ndarray:
        out = []
        for i in range(0, len(ctxs), 32):
            _, q = self.model.forecast(horizon=HORIZON, inputs=[c[-1024:] for c in ctxs[i : i + 32]])
            out.append(np.asarray(q)[:, :, [1, 5, 9]])
        return np.concatenate(out)


# --------------------------------------------------------------------------------------------- backtests

def jobs(wells: list[F.Series], step: int):
    return [(wi, s, T) for wi, s in enumerate(wells) for T in F.origins(s, step)]


def targets(s: F.Series, T: int):
    """(h, log rate) of the published, producing months among T+1..T+12: the scoring rule of lab 5.1."""
    out = []
    for h in range(1, HORIZON + 1):
        k = np.where(s.month == T + h)[0]
        if len(k) and s.producing[k[0]]:
            out.append((h, float(np.log(s.q[k[0]]))))
    return out


def rec_from(rows) -> dict:
    keys = ("well", "T", "h", "y", "lo", "p50", "hi")
    return {k: np.array([r[i] for r in rows]) for i, k in enumerate(keys)}


def backtest_model(model, wells: list[F.Series], masked: bool, step: int):
    js = jobs(wells, step)
    t0 = time.perf_counter()
    q = model.predict([context(s, T, masked) for _, s, T in js])
    seconds = time.perf_counter() - t0
    lq = np.log(np.maximum(q, FLOOR))
    lq = np.sort(lq, axis=2)
    rows = []
    for (wi, s, T), f in zip(js, lq):
        for h, y in targets(s, T):
            rows.append((wi, T, h, y, f[h - 1, 0], f[h - 1, 1], f[h - 1, 2]))
    return rec_from(rows), seconds, len(js), lq


def backtest_lab(wells: list[F.Series], step: int):
    """Lab 5.1's Arps and statistical forecasters (no ML: it would need scikit-learn and is not the comparison here)."""
    t0 = time.perf_counter()
    rec = F.backtest(wells, None, step)
    return rec, time.perf_counter() - t0


def flags(s: F.Series, T: int) -> dict:
    """Difficulty labels of one (well, origin), from the history and, for the step change, from what happened next."""
    first = int(s.month[0])
    recent = (s.month > T - 12) & (s.month <= T)
    out = {"short": T - first + 1 <= 48, "recent_shut_in": bool((~s.producing[recent]).any())}
    prod = s.producing & (s.month <= T)
    level = float(np.median(np.log(s.q[prod])[-F.LEVEL_N:])) if prod.sum() else 0.0
    nxt = [y for _, y in targets(s, T)]
    out["step"] = bool(len(nxt) >= 6 and abs(float(np.median(nxt)) - level) > np.log(1.5))
    return out


def buckets(recs: dict[str, dict], wells: list[F.Series]) -> dict:
    cache: dict = {}

    def fl(wi, T):
        key = (int(wi), int(T))
        if key not in cache:
            cache[key] = flags(wells[key[0]], key[1])
        return cache[key]

    out = {}
    for name, rec in recs.items():
        inside = (rec["y"] >= rec["lo"]) & (rec["y"] <= rec["hi"])
        ape = np.abs(np.exp(rec["p50"] - rec["y"]) - 1)
        fs = [fl(w, T) for w, T in zip(rec["well"], rec["T"])]
        out[name] = {}
        for label in ("short", "recent_shut_in", "step"):
            m = np.array([f[label] for f in fs])
            out[name][label] = {"n_rows": int(m.sum()), "n_rows_other": int((~m).sum()),
                                "coverage": float(inside[m].mean()), "coverage_other": float(inside[~m].mean()),
                                "mdape_p50": float(np.median(ape[m])), "mdape_p50_other": float(np.median(ape[~m]))}
    return out


# ------------------------------------------------------------------------------------------------ demo

def demo_file(wells: list[F.Series], models: dict, widen_q: dict, step: int, n_boot: int = 30) -> dict:
    out = {"wells": []}
    for s in wells:
        first, last = int(s.month[0]), int(s.month[-1])
        months = list(range(first, last + 1))
        pos = {int(m): i for i, m in enumerate(s.month)}
        item = {"well_id": s.well_id, "first_month": f"{first // 12}-{first % 12 + 1:02d}", "months": len(months),
                "q": [float(s.q[pos[m]]) if m in pos else None for m in months],
                "producing": [bool(s.producing[pos[m]]) if m in pos else None for m in months], "origins": []}
        Ts = list(F.origins(s, step))
        res = {}
        for name, (model, masked) in models.items():
            res[name] = np.sort(np.maximum(model.predict([context(s, T, masked) for T in Ts]).astype(float), FLOOR), axis=2)
        for i, T in enumerate(Ts):
            arps = F.forecast_arps(s, T, np.random.default_rng([F.SEED, 0, T]), n_boot)
            methods = {}
            if arps is not None:
                for tag, wq in (("raw", np.zeros(HORIZON)), ("cal", widen_q["arps"])):
                    f = arps.copy()
                    f[0] -= wq
                    f[2] += wq
                    methods[f"arps_{tag}"] = {k: [round(float(v), 1) for v in np.exp(f[j])] for j, k in enumerate(("p10", "p50", "p90"))}
            for name in models:
                lq = np.log(res[name][i]).T  # (3, 12)
                for tag, wq in (("raw", np.zeros(HORIZON)), ("cal", widen_q[name])):
                    f = lq.copy()
                    f[0] -= wq
                    f[2] += wq
                    methods[f"{name}_{tag}"] = {k: [round(float(v), 1) for v in np.exp(f[j])] for j, k in enumerate(("p10", "p50", "p90"))}
            item["origins"].append({"T": T - first, "methods": methods})
        open_T = DEMO_WELLS.get(s.well_id)
        if open_T is None:
            def inside(o, key):
                b = o["methods"].get(key)
                if b is None:
                    return 0
                return sum(1 for i in range(HORIZON) if o["T"] + 1 + i < len(item["q"]) and item["producing"][o["T"] + 1 + i]
                           and b["p10"][i] <= item["q"][o["T"] + 1 + i] <= b["p90"][i])
            open_T = max(item["origins"], key=lambda o: inside(o, "chronos_raw") - inside(o, "arps_raw"))["T"]
        item["open_T"] = open_T
        out["wells"].append(item)
    return out


# ------------------------------------------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--timesfm", action="store_true", help="also run TimesFM 2.5 (about 8 s per forecast on this CPU: hours for the full backtest)")
    ap.add_argument("--cache", default=None, help="model cache dir (default: the Hugging Face default)")
    ap.add_argument("--step", type=int, default=6)
    ap.add_argument("--explore", action="store_true", help="print the worst Chronos misses per test well and stop")
    args = ap.parse_args(argv)

    series = F.load_series(DB)
    train, cal, test = F.split_wells(series)
    print("wells", len(train), len(cal), len(test), "| test:", [s.well_id for s in test])

    models, load_s = {}, {}
    for cls in (Chronos,) + ((TimesFM,) if args.timesfm else ()):
        t0 = time.perf_counter()
        m = cls(args.cache)
        load_s[cls.name] = time.perf_counter() - t0
        models[cls.name] = m
        print(f"loaded {cls.name} in {load_s[cls.name]:.1f} s")

    runs = {}  # name -> (cal rec, test rec)
    timing = {}
    for mname, model in models.items():
        for mode, masked in (("raw", False),) + (() if args.explore else (("masked", True),)):
            key = f"{mname}_{mode}"
            c_rec, c_s, c_n, _ = backtest_model(model, cal, masked, args.step)
            t_rec, t_s, t_n, _ = backtest_model(model, test, masked, args.step)
            runs[key] = (c_rec, t_rec)
            timing[key] = {"forecasts_test": t_n, "seconds_test": round(t_s, 2), "forecasts_cal": c_n,
                           "seconds_cal": round(c_s, 2), "ms_per_forecast": round(1000 * (t_s + c_s) / (t_n + c_n), 1)}
            print(f"{key}: {t_n} test forecasts in {t_s:.1f} s, {c_n} calibration in {c_s:.1f} s")
    c_lab, c_lab_s = backtest_lab(cal, args.step)
    t_lab, t_lab_s = backtest_lab(test, args.step)
    n_all = len(jobs(cal, args.step)) + len(jobs(test, args.step))
    timing["lab51"] = {"seconds_cal_and_test": round(c_lab_s + t_lab_s, 2), "ms_per_forecast_arps_and_stat": round(1000 * (c_lab_s + t_lab_s) / n_all, 1)}
    for k in ("arps", "stat"):
        runs[k] = (c_lab[k], t_lab[k])
    print("lab 5.1 methods:", timing["lab51"])

    results = {"raw": {}, "calibrated": {}, "widen_log": {}}
    widen_q = {}
    for key, (c_rec, t_rec) in runs.items():
        q = F.conformal_widen(c_rec)
        widen_q[key] = q
        results["raw"][key] = F.score(t_rec)
        results["calibrated"][key] = F.score(F.widen(t_rec, q))
        results["widen_log"][key] = [round(float(x), 3) for x in q]
        r, c = results["raw"][key], results["calibrated"][key]
        print(f"{key:15s} n={r['n']} raw cov {r['coverage']:.3f} (h1-3 {r['coverage_by_horizon']['1-3']:.2f} "
              f"h7-12 {r['coverage_by_horizon']['7-12']:.2f}) | calibrated cov {c['coverage']:.3f} | "
              f"MdAPE(P50) {r['median_ape_p50']:.3f} bias {r['median_bias_p50']:+.3f} | band P90/P10 raw {r['median_band_ratio']:.2f} cal {c['median_band_ratio']:.2f}")

    results["buckets_raw"] = buckets({k: runs[k][1] for k in runs}, test)
    for key, b in results["buckets_raw"].items():
        print(f"{key:15s} " + " | ".join(f"{lab} n={v['n_rows']} cov {v['coverage']:.2f} vs {v['coverage_other']:.2f} "
                                         f"MdAPE {v['mdape_p50']:.2f} vs {v['mdape_p50_other']:.2f}" for lab, v in b.items()))

    # How often is each foundation model's P50 better than Arps' P50, forecast by forecast (same well, origin, horizon)?
    def keyed(rec):
        return {(int(w), int(T), int(h)): (float(y), float(p)) for w, T, h, y, p in zip(rec["well"], rec["T"], rec["h"], rec["y"], rec["p50"])}

    ka = keyed(runs["arps"][1])
    results["head_to_head_vs_arps"] = {}
    for key in runs:
        if key in ("arps",):
            continue
        kb = keyed(runs[key][1])
        common = [k for k in ka if k in kb]
        win = np.mean([abs(kb[k][1] - kb[k][0]) < abs(ka[k][1] - ka[k][0]) for k in common])
        results["head_to_head_vs_arps"][key] = {"n": len(common), "share_p50_closer_than_arps": round(float(win), 3)}
    print("head to head vs Arps:", results["head_to_head_vs_arps"])

    if args.explore:
        rec = runs["chronos_raw"][1]
        arec = runs["arps"][1]
        print("\nEXPLORE per test well: n rows, chronos raw coverage, arps raw coverage, MdAPE chronos, MdAPE arps, shut-in months, months")
        for wi, s in enumerate(test):
            m = rec["well"] == wi
            ma = arec["well"] == wi
            if not m.any():
                print(wi, s.well_id, "no origins")
                continue
            cov = lambda r, mm: ((r["y"][mm] >= r["lo"][mm]) & (r["y"][mm] <= r["hi"][mm])).mean()
            ap_ = lambda r, mm: np.median(np.abs(np.exp(r["p50"][mm] - r["y"][mm]) - 1))
            print(f"{wi:2d} {s.well_id:18s} n={m.sum():3d} cov chr {cov(rec, m):.2f} arps {cov(arec, ma) if ma.any() else float('nan'):.2f} "
                  f"MdAPE chr {ap_(rec, m):.2f} arps {ap_(arec, ma) if ma.any() else float('nan'):.2f} shut-in {int((~s.producing).sum())} of {len(s.q)}")
        print("\nEXPLORE origins where Chronos (raw) misses most and Arps (calibrated) does not: well, T, scored, inside chr, inside arps cal, "
              "shut-ins in last 6 months of history, flags")
        acal = F.widen(arec, widen_q["arps"])
        rows = []
        for (wi, T) in sorted({(int(w), int(t)) for w, t in zip(rec["well"], rec["T"])}):
            m = (rec["well"] == wi) & (rec["T"] == T)
            ma = (acal["well"] == wi) & (acal["T"] == T)
            ins = lambda r, mm: int(((r["y"][mm] >= r["lo"][mm]) & (r["y"][mm] <= r["hi"][mm])).sum())
            s = test[wi]
            last6 = (s.month > T - 6) & (s.month <= T)
            rows.append((ins(acal, ma) - ins(rec, m), s.well_id, T - int(s.month[0]), int(m.sum()), ins(rec, m), ins(acal, ma),
                         int((~s.producing[last6]).sum()), flags(s, T)))
        for r in sorted(rows, key=lambda r: -r[0])[:25]:
            print(*r[1:])
        return

    by_id = {s.well_id: s for s in test}
    demo_models = {"chronos": (models["chronos"], False)}
    demo = demo_file([by_id[w] for w in DEMO_WELLS], demo_models, {"arps": widen_q["arps"], "chronos": widen_q["chronos_raw"]}, 3)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "demo.json").write_text(json.dumps(demo, separators=(",", ":")), encoding="utf-8")

    results["meta"] = {"wells": {"train": len(train), "calibration": len(cal), "test": len(test)}, "step_months": args.step,
                       "horizon": HORIZON, "models": {k: v for k, v in MODELS.items() if k in models}, "load_seconds": {k: round(v, 1) for k, v in load_s.items()},
                       "timing": timing, "platform": platform.processor() or platform.machine(), "cpu_threads": 4, "test_wells": [s.well_id for s in test],
                       "demo_wells": DEMO_WELLS}
    (OUT / "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
