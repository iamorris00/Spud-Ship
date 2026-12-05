"""Lab 3.2 experiment: grow a kick detector in layers on synthetic wells, evaluate it by well, build the chart JSON.

SYNTHETIC DATA. Every well here comes from `synthwell` (CC BY 4.0, credit "Spud & Ship synthwell"); no open, real,
labelled kick data exists. Generate the fifteen wells once (about 3.4 MB each, outside git):

    cd synthwell
    for s in 7 11 13 17 23 29 31 37 42 43 44 101 102 103 104; do uv run synthwell generate --seed $s --out <DATA>/synthwell-$s; done

<DATA> is $SPUDSHIP_DATA_DIR (default ~/.spudship/data). Then, from the repository root:

    uv run --project assistant --with pyarrow --with pyyaml python -I site/scripts/lab3_2_kick_experiment.py

Split by WELL (each seed is one well with one kick, 38 connections and 11 mud additions):
    train       7 11 13 17   fit the ML layer's model of normal drilling
    validation  23 29 31 37  choose every alarm threshold: the most sensitive setting whose false-alarm rate is
                             within the limit with 95 % confidence (Poisson upper bound)
    test        42 43 44     read with the thresholds frozen
    fresh test  101-104      generated after the tuning rule was frozen (the test wells were read during development)
Seed 42 is the well documented in synthwell/DATA_CARD.md.

Prints the engineering table (false alarms per 12 h tour, lead time in minutes before the crew's own detection,
pit gain when the alarm fires) for every layer on every split, then the planted-mistake experiments, and writes
site/public/data/synthwell-kick/kick_window.{en,es}.json (time-series chart contract) for seed 42, 14:45-19:45 UTC.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "assistant" / "src"))
from spudship_assistant import kick as K  # noqa: E402

DATA = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data"))
TRAIN, VAL, TEST = [7, 11, 13, 17], [23, 29, 31, 37], [42, 43, 44]
FRESH = [101, 102, 103, 104]   # generated after the tuning rule was frozen; see labs/3.2-kick-early-warning/agent-log
FA_LIMIT = 0.5          # false alarms per 12 h tour (acceptance criterion)
LEAD_MIN = 3.0          # minutes before the crew's own detection (acceptance criterion)
GRIDS = {               # most sensitive first
    "threshold": [0.01, 0.0125, 0.015, 0.02, 0.03, 0.05, 0.08, 0.10, 0.15],
    "cusum": [4, 5, 6, 8, 10, 12, 15, 20, 30],
    "ml": [20, 30, 50, 70, 100, 150, 200],
}
CUSUM_K = 2.0
OUT = ROOT / "site" / "public" / "data" / "synthwell-kick"


def fmt(r: dict) -> str:
    lead = "missed" if r["lead_min_min"] is None else f"{r['lead_min_min']:.1f}-{r['lead_min_max']:.1f}"
    gain = "-" if r["gain_m3_max"] is None else f"{r['gain_m3_max']:.2f}"
    return (f"{r['false_alarms']:4d} FA in {r['tours']:5.1f} tours = {r['fa_per_tour']:5.2f}/tour | "
            f"lead {lead} min | max gain at alarm {gain} m3 | kicks {r['detected']}/{r['kicks']} | "
            f"precision {r['precision']:.2f}")


def main() -> None:
    wells = {s: K.load_well(DATA / f"synthwell-{s}", f"SW-{s}") for s in TRAIN + VAL + TEST + FRESH}
    feats = {s: K.make_features(w) for s, w in wells.items()}
    model = K.NoveltyModel().fit([wells[s] for s in TRAIN], [feats[s] for s in TRAIN])

    layers = {
        "naive": lambda s, v: K.naive_alarm(wells[s], v),
        "threshold": lambda s, v: K.threshold_alarm(feats[s], v),
        "cusum": lambda s, v: K.cusum_alarm(feats[s], CUSUM_K, v),
        "ml": lambda s, v: K.novelty_alarm(model, feats[s], v),
    }
    chosen = {"naive": 0.10}
    by_id = {w.well_id: s for s, w in wells.items()}
    for name in ("threshold", "cusum", "ml"):
        chosen[name] = K.tune_threshold([wells[s] for s in VAL], lambda w, v, n=name: layers[n](by_id[w.well_id], v),
                                        GRIDS[name], FA_LIMIT)
    print(f"Thresholds chosen on validation wells (FA limit {FA_LIMIT}/tour): {chosen}\n")

    for split, seeds in (("train", TRAIN), ("validation", VAL), ("test", TEST), ("fresh test", FRESH)):
        print(f"== {split} wells {seeds}")
        for name, fn in layers.items():
            res = [K.evaluate(wells[s], fn(s, chosen[name])) for s in seeds]
            r = K.summarize(res)
            ok = r["fa_per_tour"] <= FA_LIMIT and r["detected"] == r["kicks"] and r["lead_min_min"] >= LEAD_MIN
            print(f"  {name:9s} {fmt(r)} | criterion {'PASS' if ok else 'FAIL'}")
            print(f"  {'':9s} per well: " + ", ".join(
                f"{x['well']} {x['false_alarms']} FA / lead {'-' if x['lead_min'] is None else round(x['lead_min'], 1)}"
                for x in res))
        print()

    print("Crew detection (planted, 1.4 m3 pit gain) per test well, minutes after onset:",
          [round((wells[s].truth["detected"] - wells[s].truth["onset"]) / 60, 1) for s in TEST])

    # Planted STAT mistake: tune on the test event itself (seed 42 alone), report on the same well.
    leaky_grid = [0.005, 0.0075, 0.01, 0.0125, 0.015, 0.02]
    leaky = K.tune_threshold([wells[42]], lambda w, v: layers["threshold"](42, v), leaky_grid, FA_LIMIT, upper_bound=False)
    others = [s for s in wells if s != 42]
    same = K.summarize([K.evaluate(wells[42], layers["threshold"](42, leaky))])
    fresh = K.summarize([K.evaluate(wells[s], layers["threshold"](s, leaky)) for s in others])
    print(f"\nSTAT mistake: threshold tuned on SW-42 (the test well) to the {FA_LIMIT}/tour limit = {leaky} m3/min")
    print(f"  on SW-42 (the tuning well): {fmt(same)}")
    print(f"  on the {len(others)} other wells   : {fmt(fresh)}")
    print(f"  one well is {same['tours']:.1f} tours: even zero false alarms only bounds the rate below "
          f"{3 / same['tours']:.2f} per tour (rule of three, 95%)")

    # Planted ENG mistake: no connection mask, one well.
    eng = K.summarize([K.evaluate(wells[42], layers["naive"](42, 0.10))])
    print(f"\nENG mistake (no connection mask, dq > 0.10 for 30 s) on SW-42: {fmt(eng)}")

    write_window(wells[42], feats[42], {n: layers[n](42, chosen[n]) for n in layers}, chosen)


LANG = {
    "en": {
        "name": "SW-1 synthetic well, seed 42 (NOT A REAL WELL)",
        "time": "Minutes from 14:45 UTC, 1 Mar 2027 (synthetic)",
        "pit": "Active pit volume", "dq": "Flow out - flow in (raw)", "dq60": "Flow out - flow in, 60 s, connections masked",
        "hook": "Hookload", "naive": "Alarm: naive (no connection mask)", "threshold": "Alarm 1: threshold",
        "cusum": "Alarm 2: CUSUM", "ml": "Alarm 3: ML novelty",
        "ev": {"connection": "Connection (pumps off)", "mud_add": "Mud addition (+3 m3)", "onset": "Kick onset",
               "crew": "Crew detects (1.4 m3 gain)", "shut_in": "Shut-in"},
    },
    "es": {
        "name": "Pozo sintético SW-1, semilla 42 (NO ES UN POZO REAL)",
        "time": "Minutos desde las 14:45 UTC, 1 mar 2027 (sintético)",
        "pit": "Volumen de tanque activo", "dq": "Caudal de salida - entrada (crudo)",
        "dq60": "Caudal de salida - entrada, 60 s, conexiones enmascaradas",
        "hook": "Peso en el gancho", "naive": "Alarma: ingenua (sin máscara de conexión)", "threshold": "Alarma 1: umbral",
        "cusum": "Alarma 2: CUSUM", "ml": "Alarma 3: novedad (ML)",
        "ev": {"connection": "Conexión (bombas apagadas)", "mud_add": "Adición de lodo (+3 m3)", "onset": "Inicio del influjo",
               "crew": "La cuadrilla lo detecta (ganancia 1.4 m3)", "shut_in": "Cierre del pozo"},
    },
}


def write_window(well: K.Well, feat: K.Features, flags: dict, chosen: dict) -> None:
    """Seed 42, 14:45 to 19:45 UTC: connections, a mud addition, the kick, the shut-in and the circulation."""
    import pyarrow.parquet as pq
    import yaml

    folder = DATA / "synthwell-42"
    hook = pq.read_table(folder / "SW-1_drilling_10s.parquet", columns=["time_utc", "hookload_kn"])
    t_all = np.asarray(hook.column("time_utc").to_numpy(zero_copy_only=False), dtype="datetime64[s]")
    t0 = np.datetime64("2027-03-01T14:45:00")
    i0 = int(np.searchsorted(t_all, t0))
    i1 = int(np.searchsorted(t_all, np.datetime64("2027-03-01T19:45:00")))
    sl = slice(i0, i1)
    tmin = [round(float((t - t0) / np.timedelta64(1, "s")) / 60, 4) for t in t_all[sl]]

    def vals(x, nd):
        return [None if not np.isfinite(v) else round(float(v), nd) for v in np.asarray(x, dtype=float)[sl]]

    planted = yaml.safe_load((folder / "planted_defects.yaml").read_text(encoding="utf-8"))
    conn = K._find_key(planted, "connections") or {}
    muds = K._find_key(planted, "mud_additions") or {}
    tr = well.truth
    start_s = float((t0 - t_all[0]) / np.timedelta64(1, "s"))

    def events(L):
        ev = []
        for kind, key in (("connection", conn), ("mud_add", muds)):
            for s in key.get("starts_utc", []):
                m = float((np.datetime64(s, "s") - t0) / np.timedelta64(1, "s")) / 60
                if 0 <= m <= tmin[-1]:
                    ev.append({"t": round(m, 3), "kind": f"kick_{kind}", "label": L["ev"][kind]})
        for kind, key in (("onset", "onset"), ("crew", "detected"), ("shut_in", "shut_in")):
            ev.append({"t": round((tr[key] - start_s) / 60, 3), "kind": f"kick_{kind}", "label": L["ev"][kind]})
        return sorted(ev, key=lambda e: e["t"])

    d = well.data
    OUT.mkdir(parents=True, exist_ok=True)
    for lang, L in LANG.items():
        doc = {
            "well": {"id": "synthwell-42", "name": L["name"],
                     "source_url": "https://github.com/iamorris00/Spud-Ship/tree/main/synthwell",
                     "licence": "CC BY 4.0", "attribution": "Spud & Ship synthwell (synthetic data, seed 42)"},
            "time": {"label": L["time"], "unit": "min", "values": tmin, "step_s": 10, "time_zone": "UTC"},
            "channels": [
                {"id": "pit_volume", "label": L["pit"], "unit": "m3", "values": vals(d[K.PIT], 3)},
                {"id": "dq_raw", "label": L["dq"], "unit": "m3/min", "values": vals(d[K.FLOW_OUT] - d[K.FLOW_IN], 3)},
                {"id": "dq60_masked", "label": L["dq60"], "unit": "m3/min", "values": vals(feat.dq60, 3)},
                {"id": "hookload", "label": L["hook"], "unit": "kN", "values": vals(np.asarray(hook.column("hookload_kn")), 1)},
                *[{"id": f"alarm_{n}", "label": L[n], "unit": "0/1", "values": vals(flags[n].astype(float), 0)}
                  for n in ("naive", "threshold", "cusum", "ml")],
            ],
            "events": events(L),
            "stats": {"thresholds": chosen, "fa_limit_per_tour": FA_LIMIT, "lead_min_required": LEAD_MIN,
                      "split": {"train": TRAIN, "validation": VAL, "test": TEST}},
        }
        path = OUT / f"kick_window.{lang}.json"
        path.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size / 1024:.0f} KB, {len(tmin)} rows)")


if __name__ == "__main__":
    main()
