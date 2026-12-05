"""Extract one representative drilling window from Utah FORGE 16A(78)-32 10 s data for the time-series chart demo.

Usage (from the repository root):

    uv run --with pandas --with pyarrow python -I site/scripts/build_drilling_sample.py [--src PARQUET] [--out JSON]

Input: the `drilling_10s` Parquet of the course's FORGE 16A dataset (see its README for column units). Default path:
$SPUDSHIP_DATA_DIR/hf/forge16a/drilling_10s.parquet (SPUDSHIP_DATA_DIR defaults to ~/.spudship/data).

Output: site/public/data/forge-16a78-32/drilling_window.json, the time-series chart contract
(components/timeseries-chart/README.md):

    {"well":     {id, name, source_url, licence, attribution},
     "time":     {label, unit: "s", values: [elapsed seconds], start_local, step_s, row_start, row_end},
     "channels": [{id, label, unit (null if the source does not state it), description, values: [..., null, ...]}],
     "on_bottom": {rule, threshold_ft, values: [1 | 0 | null], ...},
     "events":   [{t, kind, duration}],
     "stats":    {...}}

Window choice (2020-11-24 13:00 to 20:45 rig clock, 7.75 h, 2,769 rows). We scanned the whole record in 8 h steps and
kept windows with < 0.1 % nulls in the main channels, no `total_depth` spike, at least 60 ft drilled, slips-set periods
and the bit on bottom 30-75 % of the time, then read the candidates hour by hour. This one, in the 8-3/4 in hole through
granite at 6,192-6,360 ft MD, holds every state lab 2.2 needs, in order:
  - 13:00-18:30 drilling two stands (about 93 ft each), with short pick-ups off bottom inside each stand and two
    connections (slips set, 14:45 and 17:47);
  - 18:30-19:50 circulating off bottom, pumps on and pipe rotating, bit about 15 ft above bottom;
  - 19:50-20:30 pumps off and six stands pulled (slips set once per stand), bit to about 5,800 ft;
  - 20:30-20:45 circulating again at about 5,800 ft.
It starts after a 17.6 ft step in `total_depth` at 12:35 and stops before 20:48, where the slips flag stops matching
block movement and the bit-depth reconstruction below would drift. The window has one null row (all channels, 14:07:30),
kept as a gap, and no spikes; the full record keeps its spikes.

Bit depth: the source has no bit-depth channel, so it is reconstructed (this is the derivation, documented in the JSON):
  - hole depth = running maximum of `total_depth` (ft) over the reconstruction span;
  - whenever `total_depth` increases the bit is drilling, so bit depth = hole depth (re-anchor);
  - otherwise, while the slips are NOT set, the string hangs from the block: bit depth -= change in `block_position`
    (block down = bit deeper); while the slips are set the bit does not move;
  - bit depth is capped at hole depth.
  The reconstruction starts 6 h before the window so it is anchored when the window opens.
Bands and ROP averages use the rig's On Bottom flag (1 = on bottom; 0 or null = off), the lab 2.2 convention.
The derived rule bit_depth >= hole_depth - 0.5 ft is kept as a cross-check. The 0.5 ft threshold absorbs block-position noise (a few hundredths of
a foot per 10 s) and the hole-depth resolution, and is small next to a stand-length pull-off (tens of ft). The source
also has an `on_bottom` flag (rig contractor's logic, undocumented); agreement is reported in `on_bottom.agreement_with_source_flag`.
"""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
DEFAULT_SRC = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data")) / "hf" / "forge16a" / "drilling_10s.parquet"
DEFAULT_OUT = HERE.parent / "public" / "data" / "forge-16a78-32" / "drilling_window.json"

START_LOCAL = "2020-11-24 13:00:00"  # rig clock
END_LOCAL = "2020-11-24 20:45:00"  # exclusive
STEP_S = 10  # source rows are 10 s apart; `time_local` has only 1-minute resolution
WARMUP_ROWS = 6 * 360  # bit-depth reconstruction starts 6 h earlier
THRESHOLD_FT = 0.5
SLIPS_MIN_S = 60  # slips-set periods shorter than this are not marked as events

# (column, channel id, decimals). Labels are the source names from the Parquet field metadata.
CHANNELS = [
    ("total_depth", "hole_depth", 1),
    ("weight_on_bit", "wob", 1),
    ("top_drive_rpm", "rpm", 1),
    ("top_drive_torque_ft_lbs", "torque", 0),
    ("rop_depth_hour", "rop", 1),
    ("hookload", "hookload", 1),
    ("pump_pressure", "pump_pressure", 0),
    ("flow_in", "flow_in", 1),
    ("pit_volume_active", "pit_volume", 1),
]

WELL = {
    "id": "forge-16a78-32",
    "name": "Utah FORGE 16A(78)-32",
    "source_url": "https://gdr.openei.org/submissions/1283",
    "licence": "CC BY 4.0",
    "attribution": (
        "McLennan, J., Nash, G., Moore, J., Skowron, G., & Woolsey, S. (2021). Utah FORGE: Well 16A(78)-32 Drilling Data "
        "[Data set]. Geothermal Data Repository, Energy and Geoscience Institute at the University of Utah. "
        "https://doi.org/10.15121/1776602"
    ),
}


def field_meta(path: Path, column: str) -> dict[str, str]:
    meta = pq.read_schema(path).field(column).metadata or {}
    return {k.decode(): v.decode() for k, v in meta.items()}


def reconstruct_bit_depth(hole_raw: np.ndarray, block: np.ndarray, slips: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return (hole_depth, bit_depth) in ft. See the module docstring for the method."""
    n = len(hole_raw)
    hole = np.fmax.accumulate(np.where(np.isfinite(hole_raw), hole_raw, -np.inf))
    hole = np.where(np.isfinite(hole), hole, np.nan)
    bit = np.full(n, np.nan)
    cur = math.nan
    for i in range(1, n):
        deepening = np.isfinite(hole_raw[i]) and np.isfinite(hole_raw[i - 1]) and hole_raw[i] > hole_raw[i - 1]
        if deepening:
            cur = hole[i]
        elif math.isfinite(cur):
            moved = np.isfinite(block[i]) and np.isfinite(block[i - 1])
            if slips[i] != 1 and moved:
                cur -= block[i] - block[i - 1]
            cur = min(cur, hole[i])
        bit[i] = cur
    return hole, bit


def rounded(values: np.ndarray, decimals: int) -> list[float | int | None]:
    out: list[float | int | None] = []
    for v in values:
        if v is None or not np.isfinite(v):
            out.append(None)
        elif decimals == 0:
            out.append(int(round(float(v))))
        else:
            out.append(round(float(v), decimals))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--src", type=Path, default=DEFAULT_SRC)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    cols = ["row", "time_local", "block_position", "slips_set", "on_bottom", *[c for c, _, _ in CHANNELS]]
    df = pd.read_parquet(args.src, columns=cols)
    df = df.sort_values("row").reset_index(drop=True)  # `row` is the true time order; time_local is not monotonic
    # Clock stamps are only monotonic away from the 1 Nov step back, which is outside this window.
    in_window = (df["time_local"] >= pd.Timestamp(START_LOCAL)) & (df["time_local"] < pd.Timestamp(END_LOCAL))
    row_start, row_end = int(df.loc[in_window, "row"].min()), int(df.loc[in_window, "row"].max())
    assert in_window.sum() == row_end - row_start + 1, "window rows must be contiguous"
    n_rows = row_end - row_start + 1
    span = df[(df["row"] >= row_start - WARMUP_ROWS) & (df["row"] <= row_end)].reset_index(drop=True)
    assert span["row"].is_monotonic_increasing and span["row"].diff().dropna().eq(1).all(), "rows must be contiguous"

    hole, bit = reconstruct_bit_depth(
        span["total_depth"].to_numpy(float),
        span["block_position"].to_numpy(float),
        span["slips_set"].to_numpy(float, na_value=np.nan),
    )
    span["hole_depth"] = hole
    span["bit_depth"] = bit
    w = span[span["row"] >= row_start].reset_index(drop=True)
    assert len(w) == n_rows

    # Elapsed time: the clock minute plus 10 s per row already seen in that minute. Some minutes hold fewer than
    # six rows (samples missing at source), so the row offset alone would drift (about 3 min over this window).
    assert w["time_local"].is_monotonic_increasing, "window must not contain a clock step back"
    per_min = w.groupby("time_local").cumcount().to_numpy()
    assert per_min.max() < 6, "more than six rows in one clock minute"
    elapsed = ((w["time_local"] - w["time_local"].iloc[0]).dt.total_seconds().to_numpy() + per_min * STEP_S).astype(int)
    assert (np.diff(elapsed) > 0).all()

    derived = np.where(np.isfinite(w["bit_depth"]) & np.isfinite(w["hole_depth"]),
                       (w["bit_depth"] >= w["hole_depth"] - THRESHOLD_FT).astype(float), np.nan)
    src_flag = w["on_bottom"].to_numpy(float, na_value=np.nan)
    both = np.isfinite(derived) & np.isfinite(src_flag)
    agreement = float((derived[both] == src_flag[both]).mean())
    # Bands and averages use the rig's own On Bottom flag (lab 2.2 convention): 1 = on bottom, 0 or null = off.
    on_bottom = np.where(src_flag == 1, 1.0, 0.0)

    channels = []
    for col, cid, dec in CHANNELS:
        meta = field_meta(args.src, col)
        unit = meta.get("unit", "-")
        label = meta.get("source_name", col)
        desc = f"Source column '{label}'. Unit basis: {meta.get('unit_basis', 'not stated')}."
        if cid == "hole_depth":
            desc += " Plotted as the running maximum over the window (the hole cannot get shallower)."
            values = w["hole_depth"].to_numpy(float)
        else:
            values = w[col].to_numpy(float, na_value=np.nan)
        ch = {"id": cid, "label": label, "unit": None if unit in ("", "-") else unit,
              "description": desc, "values": rounded(values, dec)}
        if cid == "hole_depth":
            ch.update(depth_type="MD", depth_reference=None)  # the drilling file does not state the datum
        channels.append(ch)
        if cid == "hole_depth":
            channels.append({
                "id": "bit_depth", "label": "Bit depth (derived)", "unit": "ft", "depth_type": "MD", "depth_reference": None,
                "description": ("Not in the source. Reconstructed from Block Position and Slips Set, re-anchored to "
                                "hole depth whenever Total Depth increases (see site/scripts/build_drilling_sample.py)."),
                "values": rounded(w["bit_depth"].to_numpy(float), 1),
            })

    # Events: slips-set periods of at least SLIPS_MIN_S (connections, and stand handling while off bottom).
    slips = w["slips_set"].fillna(0).to_numpy(int)
    events = []
    i = 0
    while i < n_rows:
        if slips[i] == 1:
            j = i
            while j + 1 < n_rows and slips[j + 1] == 1:
                j += 1
            dur = (j - i + 1) * STEP_S
            if dur >= SLIPS_MIN_S:
                events.append({"t": int(elapsed[i]), "kind": "slips_set", "duration": dur})
            i = j + 1
        else:
            i += 1

    rop = w["rop_depth_hour"].to_numpy(float, na_value=np.nan)
    ok = np.isfinite(rop)
    on = ok & (on_bottom == 1)
    der_on = ok & (derived == 1)
    drilled = float(w["hole_depth"].iloc[-1] - w["hole_depth"].iloc[0])
    hours = float(elapsed[-1] + STEP_S) / 3600
    stats = {
        "rop_mean_all_rows_ft_h": round(float(rop[ok].mean()), 1),
        "rop_mean_on_bottom_ft_h": round(float(rop[on].mean()), 1),
        "rop_mean_on_bottom_derived_ft_h": round(float(rop[der_on].mean()), 1),
        "rows_with_rop": int(ok.sum()),
        "rows_on_bottom": int(on.sum()),
        "on_bottom_fraction": round(float(np.nanmean(on_bottom)), 3),
        "hole_drilled_ft": round(drilled, 1),
        "window_hours": round(hours, 2),
        "net_rate_ft_h": round(drilled / hours, 1),
        "depth_rate_on_bottom_ft_h": round(drilled / (on.sum() * STEP_S / 3600), 1),
        "slips_set_events": len(events),
        "note": "Means over rows (10 s samples); rows with a null ROP are left out.",
    }

    start = w["time_local"].iloc[0]
    out = {
        "well": WELL,
        "time": {
            "label": "Elapsed time from window start",
            "unit": "s",
            "values": elapsed.tolist(),
            "start_local": start.strftime("%Y-%m-%dT%H:%M:%S"),
            "time_zone": None,
            "clock_note": ("Rig clock, no time zone stated, 1-minute resolution. Elapsed time = clock minute + 10 s "
                           "per earlier row in the same minute; minutes with fewer than six rows leave short gaps."),
            "step_s": STEP_S,
            "row_start": int(w["row"].iloc[0]),
            "row_end": int(w["row"].iloc[-1]),
        },
        "channels": channels,
        "on_bottom": {
            "rule": "source 'On Bottom' flag == 1 (null counts as off bottom)",
            "derived_rule": f"bit_depth >= hole_depth - {THRESHOLD_FT} ft (bit depth reconstructed)",
            "threshold_ft": THRESHOLD_FT,
            "derived_agreement_with_flag": round(agreement, 3),
            "values": [None if not np.isfinite(v) else int(v) for v in on_bottom],
        },
        "events": events,
        "stats": stats,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(out, separators=(",", ":"), ensure_ascii=False)
    args.out.write_text(text, encoding="utf-8")
    print(f"window rows {out['time']['row_start']}-{out['time']['row_end']}, {start} -> {w['time_local'].iloc[-1]} (rig clock)")
    print(f"hole {w['hole_depth'].iloc[0]:.1f} -> {w['hole_depth'].iloc[-1]:.1f} ft; on bottom {stats['on_bottom_fraction']:.1%}; "
          f"derived rule agrees with flag on {agreement:.1%} of rows")
    print(f"ROP mean, all rows: {stats['rop_mean_all_rows_ft_h']} ft/h; on bottom only: {stats['rop_mean_on_bottom_ft_h']} ft/h "
          f"(derived bit-depth rule: {stats['rop_mean_on_bottom_derived_ft_h']} ft/h)")
    print(f"depth check: {drilled:.1f} ft in {hours:.2f} h, net {stats['net_rate_ft_h']} ft/h, "
          f"per on-bottom hour {stats['depth_rate_on_bottom_ft_h']} ft/h")
    print(f"slips-set events >= {SLIPS_MIN_S} s: {len(events)}")
    for c in channels:
        print(f"  {c['id']:<14} {c['label']:<28} unit={c['unit']} nulls={sum(v is None for v in c['values'])}")
    print(f"wrote {args.out} ({len(text.encode()):,} bytes)")


if __name__ == "__main__":
    main()
