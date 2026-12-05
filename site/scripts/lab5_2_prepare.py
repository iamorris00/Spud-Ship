"""Lab 5.2: fetch the Petrobras 3W real instances we use, run the detector on all of them, and write the chart card.

Usage (from the repository root; first run downloads 259 MB, later runs reuse the cache):

    uv run --with pandas --with pyarrow --with huggingface_hub python -I site/scripts/lab5_2_prepare.py [--no-card]

Data: Petrobras 3W Dataset v2.0.0, CC BY 4.0 (checked in the upstream README, section Licenses:
https://github.com/petrobras/3W). Read from the byte-identical Hugging Face mirror Yahya2491/3w-pipeline (upstream commit
d57c058). Only the real instances (WELL-*) of classes 0 (normal), 1 (abrupt BSW increase), 2 (spurious DHSV closure),
5 (rapid productivity loss), 6 (quick restriction in PCK) and 8 (hydrate in production line): 651 files, 259 MB in
$SPUDSHIP_DATA_DIR/petrobras-3w-hf (default ~/.spudship/data). Raw files are never committed.

What it prints (every number in the lesson, spec, critique and quiz comes from here):
  0. the by-well tuning/test split, then 1. the threshold sweep on the TUNING wells' normal instances only (frozen after),
  2. event-level results on the TEST wells per class, causal vs leaky scaler, at the frozen threshold, and the budget verdict,
  3. false alarms per day per well, and the mixed-units variant (pressure floor written for degC),
  4. the chart-card instance and its numbers.

Output: site/public/data/petrobras-3w/event_card_{en,es}.json, the time-series chart contract
(components/timeseries-chart/README.md), 1-minute means, pressures converted from Pa to bar for display.

There is no training and no random split: the detector fits its scaler on the first hour of each instance and nothing
else. The one tuned number, the alarm threshold, is chosen on a tuning half of the wells and frozen; every reported number
is from the other half (split by well, seeded). Wells are reported separately because false alarms are not spread evenly.
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "assistant" / "src"))
from spudship_assistant import events as ev  # noqa: E402

DATA = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data")) / "petrobras-3w-hf"
OUT = HERE.parent / "public" / "data" / "petrobras-3w"
CLASSES = ["0", "1", "2", "5", "6", "8"]
NAMES = {"1": "Abrupt increase of BSW", "2": "Spurious closure of DHSV", "5": "Rapid productivity loss",
         "6": "Quick restriction in PCK", "8": "Hydrate in production line"}
GRID = [4, 6, 8, 10, 15, 20]
FA_BUDGET = 0.5   # false alarms per day a production engineer will tolerate (our stated assumption, see spec.md)


def fetch():
    from huggingface_hub import snapshot_download
    patterns = [f"data/{c}/WELL-*" for c in CLASSES] + ["data/dataset.ini", "data/LICENSE-CC-BY", "README.md"]
    snapshot_download("Yahya2491/3w-pipeline", repo_type="dataset", local_dir=str(DATA), allow_patterns=patterns)


def load_all():
    inst = []
    for c in CLASSES:
        for f in sorted(glob.glob(str(DATA / "data" / c / "WELL-*.parquet"))):
            df = pd.read_parquet(f)
            m = ev.to_minutes(df)
            cls = df["class"].astype("float").resample("60s", label="right", closed="left").max()
            name = os.path.basename(f)
            inst.append({"cls": c, "name": name, "well": name[:10], "min": m, "labels": cls,
                         "causal": ev.causal_scores(m), "leaky": ev.leaky_scores(m), "df": None})
    return inst


def usable_event(i):
    t = ev.event_times(i["labels"], int(i["cls"]))
    return t is not None and t[0] >= ev.CALIBRATION_MIN


def split_by_well(inst):
    """Tuning / test split BY WELL (no well is on both sides). Wells are shuffled with a seeded RNG; the first seed
    (0, 1, 2, ...) for which each side holds at least 30 % of the normal minutes and of the usable events wins.
    The rule looks at the data's structure only, never at a detector score."""
    wells = sorted({i["well"] for i in inst})
    nd = collections.Counter()
    ne = collections.Counter()
    for i in inst:
        if i["cls"] == "0":
            nd[i["well"]] += len(i["min"])
        elif usable_event(i):
            ne[i["well"]] += 1
    for seed in range(1000):
        order = [str(w) for w in np.random.default_rng(seed).permutation(wells)]
        tw = set(order[: len(order) // 2])
        ok = all(sum(nd[w] for w in side) >= 0.3 * sum(nd.values()) and sum(ne[w] for w in side) >= 0.3 * sum(ne.values())
                 for side in (tw, set(wells) - tw))
        if ok:
            return [i for i in inst if i["well"] in tw], [i for i in inst if i["well"] not in tw], seed
    raise RuntimeError("no balanced split found")


def normal_sweep(inst, key):
    rows = {}
    for th in GRID:
        a = m = 0
        for i in inst:
            if i["cls"] != "0":
                continue
            n, mins = ev.false_alarms_normal(i[key], threshold=th)
            a += n
            m += mins
        rows[th] = (a, m, ev.per_day(a, m))
    return rows


def evaluate(inst, key, th):
    per = collections.defaultdict(list)
    fa = collections.Counter(); mins = collections.Counter()
    for i in inst:
        if i["cls"] == "0":
            n, m = ev.false_alarms_normal(i[key], threshold=th)
        else:
            t = ev.event_times(i["labels"], int(i["cls"]))
            if t is None or t[0] < ev.CALIBRATION_MIN:
                continue
            r = ev.evaluate_event(i[key], t[0], t[1], threshold=th)
            per[i["cls"]].append(r)
            n, m = r.false_alarms, r.normal_minutes
        fa[i["well"]] += n; mins[i["well"]] += m
    return per, fa, mins


def summarize(label, per, fa, mins):
    tot_fa, tot_m = sum(fa.values()), sum(mins.values())
    print(f"[{label}] false alarms {tot_fa} in {tot_m / 1440:.1f} normal days = {ev.per_day(tot_fa, tot_m):.2f}/day")
    allr = [r for rs in per.values() for r in rs]
    leads = [r.lead_min for r in allr if r.detected]
    print(f"[{label}] events detected before the operator label: {len(leads)}/{len(allr)}; "
          f"median lead {np.median(leads) if leads else float('nan'):.0f} min")
    for c in sorted(per):
        ld = [r.lead_min for r in per[c] if r.detected]
        print(f"    class {c} {NAMES[c]:28s} detected {len(ld)}/{len(per[c])}  median lead "
              f"{np.median(ld) if ld else float('nan'):.0f} min  (min {min(ld) if ld else '-'}, max {max(ld) if ld else '-'})")
    return tot_fa, tot_m


def card(inst, th):
    best = None
    for i in inst:
        if i["cls"] not in ("2", "5"):
            continue
        t = ev.event_times(i["labels"], int(i["cls"]))
        if t is None or t[0] < ev.CALIBRATION_MIN or len(i["min"]) > 600:
            continue
        r = ev.evaluate_event(i["causal"], t[0], t[1], threshold=th)
        rl = ev.evaluate_event(i["leaky"], t[0], t[1], threshold=th)
        if r.detected and r.false_alarms == 0 and len(i["min"].columns) >= 5:
            key = (r.lead_min, len(i["min"].columns))
            if best is None or key > best[0]:
                best = (key, i, t, r, rl)
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-card", action="store_true")
    args = ap.parse_args()
    if not (DATA / "data" / "0").exists():
        fetch()
    inst = load_all()
    print(f"{len(inst)} real instances; normal days {sum(len(i['min']) for i in inst if i['cls'] == '0') / 1440:.1f}")
    tune, test, seed = split_by_well(inst)
    for name, part in (("tuning", tune), ("test", test)):
        w = sorted({i["well"] for i in part})
        nd = sum(len(i["min"]) for i in part if i["cls"] == "0") / 1440
        ne = sum(1 for i in part if i["cls"] != "0" and usable_event(i))
        print(f"  {name}: {len(w)} wells ({', '.join(x[5:] for x in w)}); {len(part)} instances, {nd:.1f} normal days, {ne} usable events")
    print(f"  split seed {seed} (first seed whose two sides each hold >= 30 % of the normal days and of the events)")

    print("\n== 1. threshold sweep on the TUNING wells' normal instances only (calibration = first 60 min of each)")
    for key in ("causal", "leaky"):
        for th, (a, m, d) in normal_sweep(tune, key).items():
            print(f"  {key:6s} threshold {th:>3}: {a:4d} false alarms in {m / 1440:6.1f} days = {d:.2f}/day")
    sweep = normal_sweep(tune, "causal")
    chosen = min((th for th, (_, _, d) in sweep.items() if d <= FA_BUDGET), default=None)
    print(f"  chosen threshold (smallest with <= {FA_BUDGET}/day on tuning wells): {chosen}; module THRESHOLD = {ev.THRESHOLD}")
    th = chosen if chosen is not None else max(GRID)
    inst = test   # frozen: everything below is test wells only
    print(f"\n  === from here on: TEST wells only, threshold {th} frozen ===")

    print(f"\n== 2. event-level results at threshold {th}")
    res = {}
    for key in ("causal", "leaky"):
        per, fa, mins = evaluate(inst, key, th)
        res[key] = summarize(key, per, fa, mins)
        if key == "causal":
            rate = ev.per_day(*res[key])
            print(f"  VERDICT vs budget of {FA_BUDGET}/day on test wells: {rate:.2f}/day -> {'within' if rate <= FA_BUDGET else 'FAILS'} the budget")
            print("  false alarms per well (alarms / normal days):")
            for w in sorted(fa):
                print(f"    {w}: {fa[w]:3d} / {mins[w] / 1440:6.1f} d = {ev.per_day(fa[w], mins[w]):.2f}/day")

    print("\n== 3. mixed units: pressure floor written for degC (0.5) applied to Pa")
    saved = dict(ev.SPREAD_FLOOR)
    try:
        ev.SPREAD_FLOOR["Pa"] = 0.5
        bad = [dict(i, causal=ev.causal_scores(i["min"])) for i in inst]
    finally:
        ev.SPREAD_FLOOR.update(saved)
    per, fa, mins = evaluate(bad, "causal", th)
    summarize("pa_floor_0.5", per, fa, mins)
    per, fa, mins = evaluate(bad, "causal", 1000)
    summarize("pa_floor_0.5, threshold 1000", per, fa, mins)

    if args.no_card:
        return
    print("\n== 4. chart card")
    best = card(inst, th)
    key, i, (onset, label), r, rl = best
    m, sc, sl = i["min"], i["causal"], i["leaky"]
    alarm = ev.alarms(sc, th)[0] if r.detected else None
    first_alarm = [a for a in ev.alarms(sc, th) if a >= onset][0]
    leaky_alarms = ev.alarms(sl, th)
    print(f"  instance {i['name']} class {i['cls']} ({NAMES[i['cls']]}): {len(m)} min, sensors {list(m.columns)}")
    print(f"  onset minute {onset}, alarm minute {first_alarm}, operator label minute {label}, lead {label - first_alarm} min")
    print(f"  leaky scaler: alarms at {leaky_alarms}; detected {rl.detected}; false alarms before onset {rl.false_alarms}")
    print(f"  causal peak score {sc.max():.1f}; leaky peak score {sl.max():.1f}")
    OUT.mkdir(parents=True, exist_ok=True)
    kinds = {"en": {"calibration_end": "Scaler fit ends (60 min)", "event_start": "Event starts (transient, class "
                    + str(int(i['cls']) + 100) + ")", "alarm": "Detector alarm", "operator_label": "Operator label (class " + i['cls'] + ")"},
             "es": {"calibration_end": "Termina el ajuste del escalador (60 min)", "event_start": "Empieza el evento (transitorio, clase "
                    + str(int(i['cls']) + 100) + ")", "alarm": "Alarma del detector", "operator_label": "Etiqueta del operador (clase " + i['cls'] + ")"}}
    chan = {"P-PDG": ("Downhole pressure (PDG)", "Presión de fondo (PDG)"), "P-TPT": ("Xmas-tree pressure (TPT)", "Presión en el árbol (TPT)"),
            "P-MON-CKP": ("Choke upstream pressure", "Presión aguas arriba del choke"), "P-ANULAR": ("Annulus pressure", "Presión del anular"),
            "T-TPT": ("Xmas-tree temperature (TPT)", "Temperatura en el árbol (TPT)"), "T-PDG": ("Downhole temperature (PDG)", "Temperatura de fondo (PDG)"),
            "P-JUS-CKGL": ("Gas-lift choke downstream pressure", "Presión aguas abajo del choke de gas lift"),
            "T-JUS-CKP": ("Choke downstream temperature", "Temperatura aguas abajo del choke")}
    cols = ev.usable_sensors(m)
    def vals(x, scale=1.0):
        return [None if not np.isfinite(v) else round(float(v) * scale, 3) for v in x]
    for lang, li in (("en", 0), ("es", 1)):
        channels = []
        for c in cols:
            pa = ev.SENSORS[c] == "Pa"
            channels.append({"id": c, "label": chan[c][li], "unit": "bar" if pa else "degC",
                             "description": "Converted from Pa (÷ 100,000) for display." if pa and lang == "en" else
                             ("Convertida de Pa (÷ 100.000) para mostrarla." if pa else ""),
                             "values": vals(m[c], 1e-5 if pa else 1.0)})
        unit = "× calibration spread" if lang == "en" else "× dispersión de calibración"
        channels.append({"id": "score_causal", "label": "Score, scaler on the past only" if lang == "en" else "Puntaje, escalador solo con el pasado",
                         "unit": unit, "values": vals(sc, 1.0)})
        channels.append({"id": "score_leaky", "label": "Score, scaler on the whole series (leak)" if lang == "en" else "Puntaje, escalador con toda la serie (fuga)",
                         "unit": unit, "values": vals(sl, 1.0)})
        evs = [{"t": ev.CALIBRATION_MIN, "kind": "calibration_end", "label": kinds[lang]["calibration_end"]},
               {"t": onset, "kind": "event_start", "duration": label - onset, "label": kinds[lang]["event_start"]},
               {"t": first_alarm, "kind": "alarm", "label": kinds[lang]["alarm"]},
               {"t": label, "kind": "operator_label", "label": kinds[lang]["operator_label"]}]
        doc = {
            "well": {"id": "3w-" + i["name"][:-8], "name": f"Petrobras 3W · {i['name'][:-8]} · " + NAMES[i["cls"]],
                     "source_url": "https://github.com/petrobras/3W", "licence": "CC BY 4.0",
                     "attribution": "Petróleo Brasileiro S.A. (Petrobras). 3W Dataset v2.0.0. Real instance " + i["name"] +
                     ". Resampled to 1-minute means; pressures converted from Pa to bar; anomaly scores added."},
            "time": {"label": "Time" if lang == "en" else "Tiempo", "unit": "min", "values": list(range(len(m)))},
            "channels": channels, "events": evs,
            "stats": {"instance": i["name"], "class": int(i["cls"]), "event": NAMES[i["cls"]], "minutes": len(m),
                      "event_start_min": onset, "alarm_min": first_alarm, "operator_label_min": label,
                      "lead_min": label - first_alarm, "threshold": th, "persist_min": ev.PERSIST_MIN,
                      "leaky_detected": rl.detected, "leaky_alarms_min": leaky_alarms,
                      "causal_peak": round(float(sc.max()), 1), "leaky_peak": round(float(sl.max()), 1)},
        }
        p = OUT / f"event_card_{lang}.json"
        p.write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
        print(f"  wrote {p.relative_to(ROOT)} ({p.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
