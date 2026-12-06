"""Frontier AI, drilling: a zero-shot time-series foundation model as a kick detector, next to lab 3.2's layers.

SYNTHETIC DATA. The wells are lab 3.2's `synthwell` wells (CC BY 4.0, credit "Spud & Ship synthwell"); generate them
first as the docstring of site/scripts/lab3_2_kick_experiment.py says. Same split, same connection mask, same
false-alarm rule (0.5 per 12 h tour with 95 % confidence), same lead-time definition.

Model: Chronos-Bolt (Small), amazon/chronos-bolt-small on Hugging Face, Apache-2.0 (model card and the
chronos-forecasting code repo). 48 M parameters, about 190 MB, CPU only. The weights go to $HF_HOME; point it at the
course cache so they stay out of git:

    HF_HOME=$SPUDSHIP_DATA_DIR/hf uv run -q --no-project --python 3.12 \\
        --with chronos-forecasting==2.2.2 --with pyarrow --with pyyaml \\
        python -I site/scripts/frontier_drilling.py

How the model becomes a detector (no training, no fine-tuning, nothing fitted on drilling data):
  1. Average the 10 s data to 30 s bins: flow out - flow in (m3/min) and active pit volume (m3).
  2. Every minute, give the model the last 64 min of each signal and ask for the next minute (2 bins):
     quantiles P10, P50, P90.
  3. Score = (observed - P50) / (P90 - P10), per signal; the anomaly score is the larger of the two.
     Positive means more flow out or more pit volume than the model expected.
  4. Alarm when the score stays above a limit for 60 s. The limit is tuned on the validation wells with
     lab 3.2's rule (`kick.tune_threshold`), then frozen for the test and fresh wells.
  Run twice: with lab 3.2's connection mask applied to the alarm, and with no mask (what you get if you point the
  model at the raw channels).

Every false alarm is attributed to the planted event it sits on: a connection (alarm starts within 10 min after
the pumps stop) or a mud addition (within 10 min after the pit step), otherwise "other".

Deterministic (Chronos-Bolt predicts quantiles directly, no sampling); torch and numpy are seeded anyway.
Prints the tables and CPU time, and writes site/public/data/frontier/drilling/fm_kick_window.{en,es}.json
(time-series chart contract) for seed 42, 14:45-19:45 UTC, the same window as lab 3.2's chart.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "assistant" / "src"))
sys.path.insert(0, str(ROOT / "site" / "scripts"))
from spudship_assistant import kick as K  # noqa: E402
import lab3_2_kick_experiment as L32  # noqa: E402  (split, grids, limits and table format of lab 3.2)

DATA = L32.DATA
OUT = ROOT / "site" / "public" / "data" / "frontier" / "drilling"
MODEL = "amazon/chronos-bolt-small"
BIN = 3            # 10 s samples per 30 s bin
CTX = 128          # bins of context (64 min)
H = 2              # bins forecast each time (1 min)
SUSTAIN = 2        # bins above the limit before the alarm sounds (60 s)
GRID = [1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0, 12.0, 16.0, 24.0, 32.0, 48.0]   # most sensitive first
THREADS = 4


def fmt(r: dict) -> str:
    """lab 3.2's table line; a detector that never alarms has no precision."""
    return L32.fmt({**r, 'precision': r['precision'] if r['precision'] is not None else float('nan')})


def binned(x: np.ndarray) -> np.ndarray:
    n = len(x) // BIN * BIN
    return x[:n].reshape(-1, BIN).mean(axis=1)


def forecast(pipe, series: list[np.ndarray]) -> list[np.ndarray]:
    """One-minute-ahead P10/P50/P90 for every bin of every series, issued every H bins from the last CTX bins.

    Returns, per series, an array (n_bins, 3); NaN for the first CTX bins (not enough history)."""
    import torch

    jobs, out = [], []
    for k, y in enumerate(series):
        out.append(np.full((len(y), 3), np.nan))
        jobs += [(k, i) for i in range(CTX, len(y), H)]
    for b in range(0, len(jobs), 512):
        batch = jobs[b:b + 512]
        ctx = torch.tensor(np.stack([series[k][i - CTX:i] for k, i in batch]), dtype=torch.float32)
        q, _ = pipe.predict_quantiles(ctx, prediction_length=H, quantile_levels=[0.1, 0.5, 0.9])
        q = q.numpy()
        for (k, i), qi in zip(batch, q):
            m = min(H, len(series[k]) - i)
            out[k][i:i + m] = qi[:m]
    return out


def score(y: np.ndarray, q: np.ndarray) -> np.ndarray:
    spread = np.maximum(q[:, 2] - q[:, 0], 1e-6)
    return (y - q[:, 1]) / spread


def to_10s(flag_bins: np.ndarray, n: int) -> np.ndarray:
    """Bin flags back to 10 s samples. A bin's verdict is known when the bin ends, so it starts at its last sample."""
    f = np.repeat(flag_bins, BIN)
    out = np.zeros(n, dtype=bool)
    m = min(n - (BIN - 1), len(f))
    out[BIN - 1:BIN - 1 + m] = f[:m]
    return out


def event_starts_s(seed: int, kind: str, t0: np.datetime64) -> np.ndarray:
    import yaml

    planted = yaml.safe_load((DATA / f"synthwell-{seed}" / "planted_defects.yaml").read_text(encoding="utf-8"))
    key = K._find_key(planted, kind) or {}
    return np.array([float((np.datetime64(str(s).rstrip("Z"), "s") - t0) / np.timedelta64(1, "s"))
                     for s in key.get("starts_utc", [])])


def attribute(well: K.Well, flag: np.ndarray, conn: np.ndarray, muds: np.ndarray) -> dict:
    """False alarms by what they sit on (connection / mud addition / other)."""
    tr = well.truth
    out = {"connection": 0, "mud_add": 0, "other": 0}
    for i in K.alarm_starts(flag, 300.0, well.step_s):
        t = i * well.step_s
        if tr["onset"] <= t <= tr["back_to_drilling"]:
            continue
        if ((t >= conn) & (t <= conn + 600)).any():
            out["connection"] += 1
        elif ((t >= muds) & (t <= muds + 600)).any():
            out["mud_add"] += 1
        else:
            out["other"] += 1
    return out


def main() -> None:
    import pyarrow.parquet as pq
    import torch
    from chronos import BaseChronosPipeline

    torch.manual_seed(0)
    np.random.seed(0)
    torch.set_num_threads(THREADS)
    cpu0, wall0 = time.process_time(), time.perf_counter()

    seeds = L32.TRAIN + L32.VAL + L32.TEST + L32.FRESH
    wells = {s: K.load_well(DATA / f"synthwell-{s}", f"SW-{s}") for s in seeds}
    feats = {s: K.make_features(w) for s, w in wells.items()}
    t0s = {}
    for s in seeds:
        t = pq.read_table(DATA / f"synthwell-{s}" / "SW-1_drilling_10s.parquet", columns=["time_utc"]).column(0)
        t0s[s] = np.asarray(t.to_numpy(zero_copy_only=False), dtype="datetime64[s]")[0]
    events = {s: (event_starts_s(s, "connections", t0s[s]), event_starts_s(s, "mud_additions", t0s[s])) for s in seeds}

    # ---- lab 3.2's layers, rebuilt exactly as lab3_2_kick_experiment.py does ----
    model = K.NoveltyModel().fit([wells[s] for s in L32.TRAIN], [feats[s] for s in L32.TRAIN])
    layers = {
        "threshold": lambda s, v: K.threshold_alarm(feats[s], v),
        "cusum": lambda s, v: K.cusum_alarm(feats[s], L32.CUSUM_K, v),
        "ml": lambda s, v: K.novelty_alarm(model, feats[s], v),
    }
    by_id = {w.well_id: s for s, w in wells.items()}
    chosen = {n: K.tune_threshold([wells[s] for s in L32.VAL], lambda w, v, n=n: layers[n](by_id[w.well_id], v),
                                  L32.GRIDS[n], L32.FA_LIMIT) for n in layers}
    cpu_lab = time.process_time() - cpu0

    # ---- the foundation model: zero-shot forecasts (train wells are not needed; nothing is fitted) ----
    fm_seeds = L32.VAL + L32.TEST + L32.FRESH
    c1, w1 = time.process_time(), time.perf_counter()
    pipe = BaseChronosPipeline.from_pretrained(MODEL, device_map="cpu", dtype=torch.float32)
    load_cpu, load_wall = time.process_time() - c1, time.perf_counter() - w1
    sig = {}
    for s in fm_seeds:
        d = wells[s].data
        sig[s] = (binned(d[K.FLOW_OUT] - d[K.FLOW_IN]), binned(d[K.PIT]))
    c1, w1 = time.process_time(), time.perf_counter()
    flat = forecast(pipe, [x for s in fm_seeds for x in sig[s]])
    fc_cpu, fc_wall = time.process_time() - c1, time.perf_counter() - w1
    n_fc = sum(len(range(CTX, len(x), H)) for s in fm_seeds for x in sig[s])
    fcs = {s: (flat[2 * k], flat[2 * k + 1]) for k, s in enumerate(fm_seeds)}
    zs = {}
    for s in fm_seeds:
        z_dq, z_pit = score(sig[s][0], fcs[s][0]), score(sig[s][1], fcs[s][1])
        mask_b = binned(feats[s].mask.astype(float)) > 0
        zs[s] = {"dq": z_dq, "pit": z_pit, "max": np.fmax(z_dq, z_pit), "mask": mask_b}

    def fm_flag(s: int, limit: float, masked: bool, which: str = "max") -> np.ndarray:
        z = zs[s][which]
        f = np.nan_to_num(z, nan=-np.inf) > limit
        if masked:
            f &= ~zs[s]["mask"]
        f = K.rolling_mean(f.astype(float), SUSTAIN, SUSTAIN) >= 1.0
        return to_10s(f, len(wells[s]))

    variants = {
        "fm_masked": lambda s, v: fm_flag(s, v, True),
        "fm_nomask": lambda s, v: fm_flag(s, v, False),
        "fm_dq_masked": lambda s, v: fm_flag(s, v, True, "dq"),
    }
    for n, fn in variants.items():
        chosen[n] = K.tune_threshold([wells[s] for s in L32.VAL], lambda w, v, fn=fn: fn(by_id[w.well_id], v),
                                     GRID, L32.FA_LIMIT)
    print(f"Thresholds chosen on validation wells {L32.VAL} (FA limit {L32.FA_LIMIT}/tour, 95 % bound): {chosen}\n")

    allfn = {**layers, **variants}
    table = {}
    for split, ss in (("validation", L32.VAL), ("test", L32.TEST), ("fresh test", L32.FRESH)):
        print(f"== {split} wells {ss}")
        for n, fn in allfn.items():
            if chosen[n] is None:
                print(f"  {n:13s} no setting in the grid meets the false-alarm limit on validation")
                continue
            flags = {s: fn(s, chosen[n]) for s in ss}
            res = [K.evaluate(wells[s], flags[s]) for s in ss]
            r = K.summarize(res)
            att = {k: sum(attribute(wells[s], flags[s], *events[s])[k] for s in ss)
                   for k in ("connection", "mud_add", "other")}
            ok = r["fa_per_tour"] <= L32.FA_LIMIT and r["detected"] == r["kicks"] and (r["lead_min_min"] or -1) >= L32.LEAD_MIN
            print(f"  {n:13s} {fmt(r)} | criterion {'PASS' if ok else 'FAIL'}")
            print(f"  {'':13s} false alarms on: {att} | per well: " + ", ".join(
                f"{x['well']} {x['false_alarms']} FA / lead {'-' if x['lead_min'] is None else round(x['lead_min'], 1)}"
                for x in res))
            table[(split, n)] = (r, att)
        print()

    # What the model does with no tuning at all: the no-mask variant at the limit tuned WITH the mask, and at 3.
    print("No mask, same limit as the masked detector, test + fresh wells:")
    for lim in (chosen["fm_masked"], 3.0):
        if lim is None:
            continue
        ss = L32.TEST + L32.FRESH
        flags = {s: fm_flag(s, lim, False) for s in ss}
        r = K.summarize([K.evaluate(wells[s], flags[s]) for s in ss])
        att = {k: sum(attribute(wells[s], flags[s], *events[s])[k] for s in ss) for k in ("connection", "mud_add", "other")}
        print(f"  limit {lim:5.1f}: {fmt(r)} | false alarms on: {att}")
    for which in ("dq", "pit"):
        ss = L32.TEST + L32.FRESH
        flags = {s: fm_flag(s, chosen["fm_masked"] or 3.0, True, which) for s in ss}
        r = K.summarize([K.evaluate(wells[s], flags[s]) for s in ss])
        att = {k: sum(attribute(wells[s], flags[s], *events[s])[k] for s in ss) for k in ("connection", "mud_add", "other")}
        print(f"  masked, {which:3s} score only, same limit: {fmt(r)} | false alarms on: {att}")

    cpu_all, wall_all = time.process_time() - cpu0, time.perf_counter() - wall0
    print(f"\nCPU time: lab 3.2 layers (load, features, fit, tune) {cpu_lab:.1f} s | model load {load_cpu:.1f} s CPU "
          f"({load_wall:.1f} s wall) | {n_fc} forecasts on {len(fm_seeds)} wells x 2 signals {fc_cpu:.1f} s CPU "
          f"({fc_wall:.1f} s wall, {THREADS} threads, {1000 * fc_cpu / n_fc:.1f} ms CPU per forecast) | "
          f"whole script {cpu_all:.1f} s CPU ({wall_all:.1f} s wall)")
    print(f"torch {torch.__version__}, {torch.get_num_threads()} threads, model {MODEL}")

    write_window(wells[42], sig[42], fcs[42], zs[42], fm_flag, feats[42], chosen, layers, table,
                 {"cpu_s": round(fc_cpu, 1), "forecasts": n_fc, "ms_per_forecast": round(1000 * fc_cpu / n_fc, 2)})


LANG = {
    "en": {
        "name": "SW-1 synthetic well, seed 42 (NOT A REAL WELL)",
        "time": "Minutes from 14:45 UTC, 1 Mar 2027 (synthetic), 30 s bins",
        "dq": "Flow out - flow in, observed", "dq_p50": "Flow out - flow in, model forecast (P50)",
        "pit": "Active pit volume, observed", "pit_p50": "Active pit volume, model forecast (P50)",
        "z_nomask": "Anomaly score, no mask", "z_masked": "Anomaly score, connections masked",
        "kick": "Kick window (onset to shut-in)", "fm_nomask": "Alarm: model, no mask",
        "fm_masked": "Alarm: model, connections masked", "cusum": "Alarm: lab 3.2 CUSUM",
        "ev": {"connection": "Connection (pumps off)", "mud_add": "Mud addition (+3 m3)", "onset": "Kick onset",
               "crew": "Crew detects (1.4 m3 gain)", "shut_in": "Shut-in"},
    },
    "es": {
        "name": "Pozo sintético SW-1, semilla 42 (NO ES UN POZO REAL)",
        "time": "Minutos desde las 14:45 UTC, 1 mar 2027 (sintético), intervalos de 30 s",
        "dq": "Caudal de salida - entrada, observado", "dq_p50": "Caudal de salida - entrada, pronóstico del modelo (P50)",
        "pit": "Volumen de tanque activo, observado", "pit_p50": "Volumen de tanque activo, pronóstico del modelo (P50)",
        "z_nomask": "Puntaje de anomalía, sin máscara", "z_masked": "Puntaje de anomalía, conexiones enmascaradas",
        "kick": "Ventana del influjo (inicio a cierre)", "fm_nomask": "Alarma: modelo, sin máscara",
        "fm_masked": "Alarma: modelo, conexiones enmascaradas", "cusum": "Alarma: CUSUM del lab 3.2",
        "ev": {"connection": "Conexión (bombas apagadas)", "mud_add": "Adición de lodo (+3 m3)", "onset": "Inicio del influjo",
               "crew": "La cuadrilla lo detecta (ganancia 1.4 m3)", "shut_in": "Cierre del pozo"},
    },
}


def write_window(well, sig, fc, z, fm_flag, feat, chosen, layers, table, cost) -> None:
    """Seed 42, 14:45 to 19:45 UTC, at 30 s: signals, the model's forecasts, the scores and the alarms."""
    import pyarrow.parquet as pq

    folder = DATA / "synthwell-42"
    t_all = np.asarray(pq.read_table(folder / "SW-1_drilling_10s.parquet", columns=["time_utc"]).column(0)
                       .to_numpy(zero_copy_only=False), dtype="datetime64[s]")
    t0 = np.datetime64("2027-03-01T14:45:00")
    start_s = float((t0 - t_all[0]) / np.timedelta64(1, "s"))
    b0 = int(start_s // (10 * BIN))
    b1 = b0 + 5 * 120
    sl = slice(b0, b1)
    tmin = [round(i * 0.5, 2) for i in range(b1 - b0)]

    def vals(x, nd):
        return [None if not np.isfinite(v) else round(float(v), nd) for v in np.asarray(x, dtype=float)[sl]]

    def clipz(x):
        return np.clip(x, -20, 20)

    def at_bins(flag10):  # 10 s flag -> bin flag (on if on at the bin's last sample)
        return flag10[BIN - 1::BIN][: len(sig[0])].astype(float)

    z_masked = np.where(z["mask"], np.nan, z["max"])
    tr = well.truth
    kick = np.zeros(len(sig[0]))
    kick[int(tr["onset"] // 30):int(tr["shut_in"] // 30) + 1] = 1
    n = len(well)
    flags = {"fm_nomask": at_bins(fm_flag(42, chosen["fm_nomask"], False)),
             "fm_masked": at_bins(fm_flag(42, chosen["fm_masked"], True)),
             "cusum": at_bins(layers["cusum"](42, chosen["cusum"])[:n])}
    conn, muds = event_starts_s(42, "connections", t_all[0]), event_starts_s(42, "mud_additions", t_all[0])

    def events(L):
        ev = []
        for kind, starts in (("connection", conn), ("mud_add", muds)):
            for s in starts:
                m = (s - start_s) / 60
                if 0 <= m <= tmin[-1]:
                    ev.append({"t": round(m, 3), "kind": f"kick_{kind}", "label": L["ev"][kind]})
        for kind, key in (("onset", "onset"), ("crew", "detected"), ("shut_in", "shut_in")):
            ev.append({"t": round((tr[key] - start_s) / 60, 3), "kind": f"kick_{kind}", "label": L["ev"][kind]})
        return sorted(ev, key=lambda e: e["t"])

    def row(split, name):
        r, att = table[(split, name)]
        return {"fa_per_tour": round(r["fa_per_tour"], 2), "false_alarms": r["false_alarms"],
                "tours": round(r["tours"], 1), "detected": r["detected"], "kicks": r["kicks"],
                "lead_min": None if r["lead_min_min"] is None else [round(r["lead_min_min"], 1), round(r["lead_min_max"], 1)],
                "false_alarms_on": att}

    OUT.mkdir(parents=True, exist_ok=True)
    for lang, L in LANG.items():
        doc = {
            "well": {"id": "synthwell-42", "name": L["name"],
                     "source_url": "https://github.com/iamorris00/Spud-Ship/tree/main/synthwell",
                     "licence": "CC BY 4.0", "attribution": "Spud & Ship synthwell (synthetic data, seed 42); "
                     "forecasts by Chronos-Bolt (Small), Apache-2.0"},
            "time": {"label": L["time"], "unit": "min", "values": tmin, "step_s": 30, "time_zone": "UTC"},
            "channels": [
                {"id": "dq", "label": L["dq"], "unit": "m3/min", "values": vals(sig[0], 3)},
                {"id": "dq_p50", "label": L["dq_p50"], "unit": "m3/min", "values": vals(fc[0][:, 1], 3)},
                {"id": "pit", "label": L["pit"], "unit": "m3", "values": vals(sig[1], 2)},
                {"id": "pit_p50", "label": L["pit_p50"], "unit": "m3", "values": vals(fc[1][:, 1], 2)},
                {"id": "z_nomask", "label": L["z_nomask"], "unit": "(obs - P50) / (P90 - P10)", "values": vals(clipz(z["max"]), 2)},
                {"id": "z_masked", "label": L["z_masked"], "unit": "(obs - P50) / (P90 - P10)", "values": vals(clipz(z_masked), 2)},
                {"id": "kick_window", "label": L["kick"], "unit": "0/1", "values": vals(kick, 0)},
                *[{"id": f"alarm_{k}", "label": L[k], "unit": "0/1", "values": vals(v, 0)} for k, v in flags.items()],
            ],
            "events": events(L),
            "stats": {"model": MODEL, "model_licence": "Apache-2.0", "context_min": CTX * BIN * 10 / 60,
                      "horizon_min": H * BIN * 10 / 60, "thresholds": chosen, "fa_limit_per_tour": L32.FA_LIMIT,
                      "lead_min_required": L32.LEAD_MIN,
                      "split": {"validation": L32.VAL, "test": L32.TEST, "fresh": L32.FRESH},
                      "results": {sp: {nm: row(sp, nm) for (s2, nm) in table if s2 == sp}
                                  for sp in ("test", "fresh test")},
                      "cost": cost},
        }
        path = OUT / f"fm_kick_window.{lang}.json"
        path.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size / 1024:.0f} KB, {len(tmin)} rows)")


if __name__ == "__main__":
    main()
