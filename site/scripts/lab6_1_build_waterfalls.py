#!/usr/bin/env python3
"""Build the lab 6.1 waterfalls and print every number the lesson quotes.

    uv run --no-project --with numpy --with pandas --with pyarrow python site/scripts/lab6_1_build_waterfalls.py

Inputs (never committed):
  $SPUDSHIP_DATA_DIR/synthwell/SW-1_dts.parquet    synthwell, seed 42 (cd synthwell && uv run synthwell generate --seed 42 --out ...)
  $SPUDSHIP_DATA_DIR/forge16b-dts/forge16b_dts_5min.npz   site/scripts/lab6_1_fetch_forge16b_dts.py
Outputs (committed, each < 1.5 MB):
  site/public/data/lab6-1/sw1_dts_departure.json   SYNTHETIC: T minus the stated geothermal baseline (TVD), degC
  site/public/data/lab6-1/forge16b_dts.json        REAL: FORGE 16B(78)-32, change in temperature since the first
                                                   trace (T - T at t=0), degC, first 79 h, cropped to the interval
                                                   with the events (CROP_TOP_M to the bottom of the down leg)

Deterministic: no randomness; numbers rounded to 0.01 degC. Detection uses the reference solution
assistant/src/spudship_assistant/dts.py (imported from the repository, not installed).
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "assistant" / "src"))
from spudship_assistant.dts import BaselineError, check_waterfall, confirm_zones, find_zones, fit_baseline  # noqa: E402

DATA = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data"))
OUT = ROOT / "site" / "public" / "data" / "lab6-1"
FT = 0.3048
EVENT_DT_C = 15.0     # a "cold event": at least this much below the first trace (the single-trace scatter is ~1 degC)
CROP_TOP_M = 2700.0   # top of the FORGE panel: the events start at 2,975 m; ~275 m of quiet fibre stay above for contrast


def rows(values: np.ndarray) -> list:
    return [[None if not np.isfinite(v) else round(float(v), 2) for v in r] for r in values]


def zones_txt(zones, to_md=None) -> str:
    out = []
    for q in zones:
        a, b, p = q.top_m, q.bottom_m, q.peak_depth_m
        if to_md:
            a, b, p = to_md(a), to_md(b), to_md(p)
        out.append(f"{a:.0f}-{b:.0f} m MD (peak {q.peak_departure_c:+.2f} degC at {p:.0f} m MD)")
    return "; ".join(out) or "none"


def synthetic() -> None:
    df = pd.read_parquet(DATA / "synthwell" / "SW-1_dts.parquet")
    W = df.pivot(index="md_m", columns="elapsed_h", values="temperature_c")      # depth x time
    md, hours = W.index.to_numpy(float), W.columns.to_numpy(float)
    tvd = df[df.elapsed_h == 0].set_index("md_m").tvd_m.reindex(md).to_numpy(float)
    V = check_waterfall(W.to_numpy(float), md, hours)
    pre = V[:, hours < 24].mean(axis=1)                                            # 48 pre-injection traces
    print("SW-1 (SYNTHETIC)")
    fit = fit_baseline(tvd, pre, (100, 1100), "TVD")
    print("  right baseline:", fit.describe())
    to_md = lambda z: float(np.interp(z, tvd, md))  # noqa: E731
    for h in (96, 108, 120, 144):
        j = int(np.argmin(np.abs(hours - h)))
        zs = find_zones(tvd, V[:, j], fit, "TVD", (100, 2812))
        kept = [q for q, ok in confirm_zones(zs, tvd, pre, fit) if ok]
        print(f"  t={hours[j]:g} h: {len(zs)} zone(s), {len(kept)} survive the pre-injection check: {zones_txt(kept, to_md)}")
    # the agent's baseline (critique.json): a line in MD through the last trace, whole well
    g, a = np.polyfit(md, V[:, -1], 1)
    print(f"  wrong baseline: last trace vs MD, 0-3000 m: {g * 1000:.1f} degC/km, intercept {a:.2f} degC")
    j54 = int(np.argmin(np.abs(md - 108)))
    dT = V[:, j54] - (a + g * md)
    print(f"  agent's slice: argmin|md-108| = column {j54} = t {hours[j54]:g} h; "
          f"dT<-0.5 in {int((dT < -0.5).sum())} samples, {md[dT < -0.5].min():.0f}-{md[dT < -0.5].max():.0f} m MD")
    j108 = int(np.argmin(np.abs(hours - 108)))
    dT = V[:, j108] - (a + g * md)
    print(f"  time fixed, baseline still wrong (t {hours[j108]:g} h): dT<-0.5 in {int((dT < -0.5).sum())} samples "
          f"from {md[dT < -0.5].min():.0f} to {md[dT < -0.5].max():.0f} m MD, dT>+0.5 in {int((dT > 0.5).sum())}")
    i = np.argmin(np.abs(md - 2318))
    print(f"  leak 2318 m at t=60 h: {V[i, int(np.argmin(np.abs(hours - 60)))]:.2f} degC vs "
          f"neighbours +/-10 m {V[i - 5, 120]:.2f} / {V[i + 5, 120]:.2f}")

    keep = (md >= 1100) & (md <= 2600)
    tcols = np.arange(0, hours.size, 2)
    dep = (V - fit.at(tvd)[:, None])[keep][:, tcols]
    doc = {
        "title": "SYNTHETIC SW-1 DTS: departure from the geothermal baseline",
        "x": {"label": "Time since start of record", "unit": "h", "values": [round(float(h), 2) for h in hours[tcols]]},
        "y": {"label": "Depth MD from KB", "unit": "m", "values": [round(float(z), 1) for z in md[keep]], "direction": "down"},
        "z": {"label": "T minus baseline", "unit": "°C", "values": rows(dep)},
        "colormap": "diverging",
        "provenance": {"synthetic": True, "licence": "CC-BY-4.0",
                       "note": ("synthwell SW-1, seed 42 (Spud & Ship synthwell, CC BY 4.0). Baseline: "
                                + fit.describe() + ". Injection 24-60 h, warmback 60-168 h; perforations 2430-2480 m MD, "
                                "leak 2318 m MD, splice 1200-1202 m MD (DATA_CARD.md). Every 2nd record shown.")},
    }
    write(doc, "sw1_dts_departure.json")


def real() -> None:
    npz = np.load(DATA / "forge16b-dts" / "forge16b_dts_5min.npz")
    tf, dft, tu = npz["temp_f"], npz["depth_ft"], npz["time_unix_s"]
    tc = (tf - 32.0) * 5.0 / 9.0
    md = dft * FT
    down = (dft >= 0) & (dft <= 10050)                     # down leg of the fibre, above the turnaround
    md, V = md[down], tc[:, down].T                       # -> depth x time
    hours = (tu - tu[0]) / 3600.0
    V = check_waterfall(V, md, hours)
    t0 = datetime.fromtimestamp(tu[0], timezone.utc)
    print(f"FORGE 16B(78)-32 (REAL): {t0:%Y-%m-%d %H:%M} UTC + {hours[-1]:.1f} h, {V.shape[1]} traces x {V.shape[0]} depths, "
          f"{md[0]:.1f}-{md[-1]:.1f} m MD")
    pre = np.nanmedian(V[:, :6], axis=1)                   # first 30 min
    for name, iv in (("7,000-9,000 ft", (7000 * FT, 9000 * FT)), ("1,000-9,000 ft", (1000 * FT, 9000 * FT)),
                     ("1,000-3,000 ft", (1000 * FT, 3000 * FT))):
        s = (md >= iv[0]) & (md <= iv[1])
        g, a = np.polyfit(md[s], pre[s], 1)
        sd = float(np.std(pre[s] - a - g * md[s]))
        print(f"  line on {name} MD ({iv[0]:.0f}-{iv[1]:.0f} m): {g * 1000:.1f} degC/km of MD, residual sd {sd:.2f} degC")
    try:
        fit_baseline(md, pre, (1000 * FT, 9000 * FT), "MD")
    except BaselineError as e:
        print("  fit_baseline refuses 1,000-9,000 ft:", e)
    fit = fit_baseline(md, pre, (7000 * FT, 9000 * FT), "MD")
    print("  baseline:", fit.describe())
    for h in (0, 24, 40, 60, hours[-1]):
        j = int(np.argmin(np.abs(hours - h)))
        prof = np.nanmedian(V[:, max(0, j - 2):j + 3], axis=1)
        zs = find_zones(md, prof, fit, "MD", (7000 * FT, md[-1]))
        res = confirm_zones(zs, md, pre, fit)
        txt = "; ".join(f"{q.top_m:.0f}-{q.bottom_m:.0f} m ({q.top_m / FT:,.0f}-{q.bottom_m / FT:,.0f} ft) "
                        f"peak {q.peak_departure_c:+.1f} degC at {q.peak_depth_m:.0f} m, {'kept' if ok else 'killed by pre-event trace'}"
                        for q, ok in res) or "none"
        print(f"  t={hours[j]:.1f} h: {txt}")

    # Waterfall: the change since the first trace, on the 20-min grid, every depth sample, cropped to the events.
    tcols = np.arange(0, hours.size, 4)
    dT = V[:, tcols] - V[:, [0]]
    cold = np.nonzero((dT <= -EVENT_DT_C).any(axis=1))[0]
    print(f"  change since the first trace (20-min grid): cells >= {EVENT_DT_C:.0f} degC colder lie in "
          f"{md[cold].min():.1f}-{md[cold].max():.1f} m MD ({md[cold].min() / FT:,.0f}-{md[cold].max() / FT:,.0f} ft)")
    quiet = (md >= CROP_TOP_M) & (md < md[cold].min())
    print(f"  {CROP_TOP_M:.0f}-{md[cold].min():.0f} m MD (shown above the events): change {np.nanmin(dT[quiet]):+.1f} to "
          f"{np.nanmax(dT[quiet]):+.1f} degC; whole fibre above the events: {np.nanmin(dT[md < md[cold].min()]):+.1f} to "
          f"{np.nanmax(dT[md < md[cold].min()]):+.1f} degC")
    keep = md >= CROP_TOP_M
    D = dT[keep]
    i, j = np.unravel_index(int(np.nanargmin(D)), D.shape)
    zc, tc_h = float(md[keep][i]), float(hours[tcols][j])
    print(f"  coldest event: {D[i, j]:+.2f} degC at {zc:.1f} m MD, t={tc_h:.2f} h "
          f"({V[keep][i, 0]:.2f} -> {V[keep][i, tcols[j]]:.2f} degC); largest rise {np.nanmax(D):+.2f} degC; "
          f"panel {md[keep][0]:.1f}-{md[keep][-1]:.1f} m MD, {int(keep.sum())} depths x {tcols.size} traces")
    # Colour limits: a few glitch cells (up to +122 degC) would set a +/-122 degC scale and wash the event out.
    # Clip symmetrically at the 98th percentile of |change| in the event zone, rounded to 10 degC.
    ev = np.abs(D[md[keep] >= md[cold].min()])
    clip = float(np.round(np.nanpercentile(ev, 98) / 10.0) * 10.0)
    print(f"  colour limits: 98th percentile of |change| at {md[cold].min():.0f}-{md[-1]:.0f} m MD = "
          f"{np.nanpercentile(ev, 98):.1f} degC -> +/-{clip:.0f} degC; {int((np.abs(D) > clip).sum())} of {D.size} cells beyond")
    doc = {
        "title": "Utah FORGE 16B(78)-32 DTS: change since the first trace (2 April 2024 17:57 UTC)",
        "x": {"label": "Time since 2024-04-02 17:57 UTC", "unit": "h", "values": [round(float(h), 3) for h in hours[tcols]]},
        "y": {"label": "Depth MD from KB (fibre)", "unit": "m", "values": [round(float(z), 1) for z in md[keep]], "direction": "down"},
        "z": {"label": "T minus first trace", "unit": "°C", "values": rows(D)},
        "colormap": "diverging",
        "initial": {"x": round(tc_h, 3), "y": round(zc, 1)},
        "range": [-clip, clip],
        "provenance": {"synthetic": False, "licence": "CC-BY-4.0",
                       "note": ("Jurick, D., & Guzik, A. (2024). Utah FORGE: Well 16B(78)-32 Distributed Temperature Sensing Data "
                                "from April and May 2024 [Data set]. Geothermal Data Repository. https://doi.org/10.15121/2407047. "
                                "CC BY 4.0. Changes: first 79 h of the first HDF5 file, every 40th 30 s trace (20 min), degF to "
                                f"degC, ft to m, down leg of the fibre only, cropped to {CROP_TOP_M:,.0f}-{md[-1]:,.0f} m MD; each "
                                f"trace minus the first trace (t = 0). Colour scale clipped at +/-{clip:.0f} degC (98th percentile "
                                f"of |change| below {md[cold].min():,.0f} m MD); larger changes show at full colour, the readout "
                                "and the profiles keep the true values.")},
    }
    write(doc, "forge16b_dts.json")


def write(doc: dict, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / name
    p.write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    size = p.stat().st_size
    assert size < 1_500_000, f"{name} is {size} bytes"
    print(f"  wrote {p.relative_to(ROOT)} ({size:,} bytes)")


if __name__ == "__main__":
    synthetic()
    real()
