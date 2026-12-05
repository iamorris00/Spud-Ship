"""Field-level documents and tables: wells.csv, tops.csv, field_model.yaml, planted_defects.yaml, DATA_CARD.md,
SHA256SUMS; plus the per-well data card and geology document for field wells. SYNTHETIC DATA, NOT REAL."""
from __future__ import annotations

import csv
import math
from pathlib import Path

from . import __version__, geology
from .common import BANNER, BIT_M, LICENCE
from .export import sha256_file, write_yaml
from .report import planted

TRAJ_TYPES = {"build_hold": "j_curve", "vertical": "vertical", "s_curve": "s_curve"}
WELL_COLUMNS = [
    ("well_id", "1", "Well identifier (SW-1 ... SW-6)"),
    ("x_m", "m", "Surface (wellhead) easting on the local synthetic grid; origin at the SW-1 wellhead"),
    ("y_m", "m", "Surface (wellhead) northing on the local synthetic grid"),
    ("kb_elev_m", "m", "Kelly bushing elevation above mean sea level (KB = GL + 6 m)"),
    ("gl_elev_m", "m", "Ground level elevation above mean sea level"),
    ("shoe_md_m", "m", "9 5/8 in casing shoe, MD from KB; the logged 8 1/2 in section starts here"),
    ("td_md_m", "m", "Total depth, MD from KB"),
    ("td_tvd_m", "m", "Total depth, TVD from KB"),
    ("td_x_m", "m", "Bottom-hole easting on the local grid"),
    ("td_y_m", "m", "Bottom-hole northing on the local grid"),
    ("trajectory_type", "1", "vertical | j_curve (build and hold) | s_curve (build, hold, drop)"),
    ("max_inc_deg", "deg", "Maximum inclination from vertical"),
    ("hold_azimuth_deg", "deg", "Azimuth of the build/hold section, clockwise from grid north"),
    ("status", "1", "gas producer | dry hole"),
    ("gas_column_tvt_m", "m", "True vertical thickness of gas in B06 at the well (0 = none)"),
    ("gwc_tvdss_m", "m", "Gas-water contact in force at the well, TVDSS (m below MSL)"),
    ("drill_start_utc", "UTC", "Start of the 8 1/2 in section time series"),
]


def _tvd(meta, md):
    return float(meta["traj"].tvd(md))


def well_row(meta: dict) -> dict:
    spec, traj = meta["spec"], meta["traj"]
    td = spec.td_md
    gm = meta["gas_md"]
    gas_tvt = 0.0 if gm is None else round(_tvd(meta, gm[1]) - _tvd(meta, gm[0]), 1)
    return {
        "well_id": spec.well_id, "x_m": spec.x_m, "y_m": spec.y_m, "kb_elev_m": spec.kb_elev_m, "gl_elev_m": spec.gl_elev_m,
        "shoe_md_m": spec.shoe_md, "td_md_m": td, "td_tvd_m": round(_tvd(meta, td), 1),
        "td_x_m": round(spec.x_m + float(traj.east_at(td)), 1), "td_y_m": round(spec.y_m + float(traj.north_at(td)), 1),
        "trajectory_type": TRAJ_TYPES[spec.traj.kind], "max_inc_deg": round(float(traj.inc.max()), 1),
        "hold_azimuth_deg": spec.traj.azimuth_deg, "status": "dry hole" if gm is None else "gas producer",
        "gas_column_tvt_m": gas_tvt, "gwc_tvdss_m": spec.gwc_tvdss_m, "drill_start_utc": spec.drill_start,
    }


TOPS_COLUMNS = [
    ("well_id", "1", "Well identifier"), ("pick", "1", "Formation top (bed name, B01..B12) or GWC"),
    ("pick_type", "1", "formation_top | gas_water_contact (only where the contact is penetrated inside B06)"),
    ("md_m", "m", "Measured depth from KB where the wellbore crosses the pick"),
    ("tvd_m", "m", "True vertical depth from KB"), ("tvdss_m", "m", "True vertical depth below mean sea level (TVD - KB elevation)"),
    ("x_m", "m", "Easting of the crossing point on the local grid"), ("y_m", "m", "Northing of the crossing point on the local grid"),
    ("in_logged_interval", "1", "True when the pick is below the casing shoe (inside the logged 8 1/2 in section)"),
]


def well_tops(meta: dict) -> list[dict]:
    """Formation tops (and the gas-water contact where it is penetrated) along one field well."""
    spec, model, traj = meta["spec"], meta["model"], meta["traj"]

    def row(name, ptype, md):
        tvd = _tvd(meta, md)
        return {"well_id": spec.well_id, "pick": name, "pick_type": ptype, "md_m": round(md, 2), "tvd_m": round(tvd, 2),
                "tvdss_m": round(tvd - spec.kb_elev_m, 2), "x_m": round(spec.x_m + float(traj.east_at(md)), 1),
                "y_m": round(spec.y_m + float(traj.north_at(md)), 1), "in_logged_interval": bool(md >= spec.shoe_md)}

    out = [row(b.name, "formation_top", r[0]) for b, r in zip(model.beds, meta["bed_md_ranges"]) if r[0] < spec.td_md]
    g, gs = meta["gwc_md"], meta["gas_sand_md"]
    if g is not None and gs[0] < g < gs[1]:
        out.append(row("GWC", "gas_water_contact", g))
    return sorted(out, key=lambda r: r["md_m"])


def geology_doc_field(meta: dict) -> dict:
    spec, model = meta["spec"], meta["model"]
    tops = {t["pick"]: t for t in well_tops(meta)}
    beds = []
    for i, (b, r) in enumerate(zip(model.beds, meta["bed_md_ranges"])):
        t = tops.get(b.name)
        beds.append({"index": i, "name": b.name, "lithology": b.lith,
                     "top_md_m": round(r[0], 1), "base_md_m": round(r[1], 1),
                     "top_tvd_m": None if t is None else t["tvd_m"], "top_tvdss_m": None if t is None else t["tvdss_m"],
                     "porosity": b.phi, "vsh": b.vsh, "sw": b.sw, "fluid": b.fluid, "note": b.note})
    return {
        "well": spec.well_id, "banner": BANNER, "depth_reference": meta["kb_note"],
        "kb_elevation_above_msl_m": spec.kb_elev_m, "gl_elevation_above_msl_m": spec.gl_elev_m,
        "surface_location_m": {"x": spec.x_m, "y": spec.y_m, "grid": "local synthetic grid, not a real projection"},
        "model": "Dipping layer-cake shared by the whole field (see field_model.yaml at the field root); bed boundaries are "
                 "planes in TVDSS, evaluated where this wellbore crosses them.",
        "gas_water_contact_tvdss_m": spec.gwc_tvdss_m,
        "constants": {"Rw_ohm_m": geology.RW, "Rmf_ohm_m": geology.RMF, "archie_a_m_n": [1.0, 2.0, 2.0],
                      "Sxo_rule": "Sxo = Sw ** 0.25", "rho_mud_filtrate_kg_m3": geology.RHO_MF, "rho_gas_kg_m3": geology.RHO_GAS,
                      "HI_gas": geology.HI_GAS, "matrix_rho_dt_nphi_offset_gr": geology.MATRIX, "GR_shale_gAPI": geology.GR_SHALE},
        "beds": beds,
    }


# ------------------------------------------------------------------ planted defects and events, per well
def events_list(meta: dict, pl: dict | None = None) -> list[dict]:
    """Every planted defect or documented event of one well as {id, kind, what, where}. Same text feeds every card."""
    pl = pl or planted(meta)
    ev = pl["events"]
    out = []

    def add(i, kind, what, where):
        out.append({"id": i, "kind": kind, "what": what, "where": where})

    for d in pl["defects"]:
        if d["kind"] == "depth_shift":
            add(d["id"], "depth_shift", f"{d['curve']} recorded {d['shift_m']} m too deep",
                f"whole curve; first {int(round(d['shift_m'] / 0.2))} samples null; fix: shift up {d['shift_m']} m")
        else:
            add(d["id"], "spike_train", f"{d['n_spikes']} single-sample spikes on {d['curve']}",
                f"MD {d['md_range_m'][0]:.1f}-{d['md_range_m'][1]:.1f} m, every {meta['logs']['spikes']['step_m']} m")
    if ev["hole"]:
        h = ev["hole"]
        add("E1", "washout", f"Washout in {h['bed']}: CALI up to ~{BIT_M + h['max_caliper_excess_m']:.2f} m, RHOB/NPHI/DT degraded (real hole damage, not a tool defect)",
            f"MD {h['md_top_m']:.0f}-{h['md_base_m']:.0f} m")
    for n in ev["null_intervals"]:
        curves = "all 7 curves" if len(n["curves"]) == 7 else ", ".join(n["curves"])
        add(n["id"], "null_interval", f"{n['reason']} ({curves} null)", f"MD {n['md_top']:.1f}-{n['md_base']:.1f} m")
    gs, spec = ev["gas_sand"], meta["spec"]
    if spec.structure is not None:
        if gs.get("fluid") == "water":
            add("H1", "dry_hole", "Dry hole: B06 lies entirely below the gas-water contact (water-bearing, no crossover). No production, zero rows in the production file",
                f"B06 MD {gs['md_top_m']}-{gs['md_base_m']} m; field GWC {spec.gwc_tvdss_m:.0f} m TVDSS")
        elif gs.get("gwc_penetrated"):
            add("G1", "gas_water_contact", f"Gas-water contact inside B06 at {gs['gwc_tvdss_m']:.0f} m TVDSS; gas above, water below",
                f"MD {gs['gwc_md_m']} m, TVD {gs['gwc_tvd_m']} m from KB; gas MD {gs['gas_md_top_m']}-{gs['gas_md_base_m']} m")
        else:
            add("G1", "gas_to_base", f"Gas to the base of B06 (contact {spec.gwc_tvdss_m:.0f} m TVDSS not reached)",
                f"B06 MD {gs['md_top_m']}-{gs['md_base_m']} m")
        if spec.gwc_tvdss_m != 2240.0:
            add("G2", "deeper_contact", f"Separate compartment: gas-water contact {spec.gwc_tvdss_m:.0f} m TVDSS, "
                f"{spec.gwc_tvdss_m - 2240.0:.0f} m deeper than the field contact (2240 m TVDSS)",
                "whole B06; the bounding fault is not modelled")
    k = ev["drilling"]["kick"]
    if k:
        add("E2", "kick_like_pit_gain", "Kick-like event on penetrating the gas sand: flow out > flow in with pumps on, pit gain, flow check, shut-in",
            f"onset {k['onset_utc']} UTC at {k['hole_depth_md_m_at_onset']} m MD; pit gain {k['pit_gain_m3_at_shut_in']} m3")
    pr = ev["production"]
    for j, s in enumerate(pr["shut_ins"], 1):
        add(f"S{j}", "shut_in", f"{s['reason']} ({s['days_off']} d off)", f"month {s['month_start']}")
    if pr.get("workover"):
        w = pr["workover"]
        add("W1", "workover", f"Workover: {w['reason']} ({w['days_off']} d off, rate x{w['rate_step_factor']})", f"month {w['month_start']}")
    t = ev["dts"]
    if t["leak"]:
        add("T1", "tubing_leak", f"Tubing leak: local cooling {t['leak']['delta_c_at_end_of_injection']} degC at the end of injection, none in the baseline",
            f"MD {t['leak']['md_m']} m (TVD {t['leak']['tvd_m']} m)")
    if t["splice_artifact"]:
        s = t["splice_artifact"]
        add("T2", "splice_artifact", f"Static splice artifact +{s['delta_c']} degC in every record", f"MD {s['md_m'][0]:.0f}-{s['md_m'][1]:.0f} m")
    return out


def _md_table(rows: list[dict], cols: list[str], heads: list[str]) -> str:
    lines = ["| " + " | ".join(heads) + " |", "|" + "---|" * len(heads)]
    lines += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]
    return "\n".join(lines)


def _tops_table(meta: dict) -> str:
    rows = well_tops(meta)
    return _md_table(rows, ["pick", "md_m", "tvd_m", "tvdss_m", "x_m", "y_m", "in_logged_interval"],
                     ["Pick", "MD (m)", "TVD KB (m)", "TVDSS (m)", "x (m)", "y (m)", "Logged"])


def field_well_card(meta: dict) -> str:
    spec, wr = meta["spec"], well_row(meta)
    pl = planted(meta)
    evs = events_list(meta, pl)
    f = meta["files"]
    return f"""# DATA CARD: {spec.well_id}, a well of the synthetic SW-field

> **{BANNER}**
> Generated by `synthwell` {meta['version']} (field mode), seed {meta['seed']} (per-well seed derived from the field seed). Licence {LICENCE}: credit "Spud & Ship synthwell".
> Field-level card, tops and coordinates: the field's `DATA_CARD.md`, `wells.csv`, `tops.csv`.

## Role

{spec.role}.

## Datum and well

{meta['kb_note']} Every depth is metres from KB. Ground level {spec.gl_elev_m} m above MSL. Surface location x {spec.x_m} m, y {spec.y_m} m on the local synthetic grid.
Trajectory `{wr['trajectory_type']}`, max inclination {wr['max_inc_deg']} deg, 9 5/8 in shoe at {spec.shoe_md:.0f} m MD, TD {spec.td_md:.0f} m MD
({wr['td_tvd_m']} m TVD). The open hole is 8 1/2 in ({BIT_M} m). Status: {wr['status']}.

## Formation tops at this well

{_tops_table(meta)}

## Planted defects and events at this well

{_md_table(evs, ['id', 'kind', 'what', 'where'], ['ID', 'Kind', 'What', 'Where'])}

The same list with full detail is in `planted_defects.yaml` (an answer key; do not give it to the learner under test).

## Files

`{f['las']}`, `{f['logs_parquet']}` (GR, RHOB, NPHI, RT, RXO, DT, CALI every 0.2 m), `{f['truth']}` (answer key), `{f['survey']}`,
`{f['drilling']}` ({meta['n_drilling_rows']} rows, 10 s), `{f['production']}` ({meta['production'].get('n_months', 0)} rows), `{f['dts']}`,
`logs.json`, `planted_defects.yaml`, `geology_model.yaml`, `units.yaml`, `SHA256SUMS`. Units are SI-based (m, kPa, kN, m3, degC, kg/m3,
us/m, v/v, ohm.m); gAPI is the API unit; rpm and degrees are accepted non-SI units. Nulls are -999.25 in the LAS and real nulls in Parquet and logs.json.

## Limitations

See the field `DATA_CARD.md`. Planar layers, no faults, no real structure; teaching data only.
"""


# ------------------------------------------------------------------ field-level files
def _write_csv(path: Path, columns, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow([c[0] for c in columns])
        for r in rows:
            w.writerow([r[c[0]] for c in columns])


def field_card(fmeta: dict) -> str:
    wells = fmeta["wells"]
    rows = [well_row(m) for m in wells]
    st = fmeta["structure"]
    wt = _md_table(rows, ["well_id", "x_m", "y_m", "kb_elev_m", "td_md_m", "td_tvd_m", "trajectory_type", "max_inc_deg", "status", "gas_column_tvt_m", "gwc_tvdss_m"],
                   ["Well", "x (m)", "y (m)", "KB (m)", "TD MD (m)", "TD TVD (m)", "Trajectory", "Max inc (deg)", "Status", "Gas TVT (m)", "GWC TVDSS (m)"])
    parts = []
    for m in wells:
        evs = events_list(m)
        parts.append(f"### {m['spec'].well_id}: {m['spec'].role}\n\n" +
                     _md_table(evs, ["id", "kind", "what", "where"], ["ID", "Kind", "What", "Where"]))
    alltops = [r for m in wells for r in well_tops(m)]
    picks = [b.name for b in wells[0]["model"].beds]
    tvd_rows = []
    for p in picks:
        d = {r["well_id"]: r for r in alltops if r["pick"] == p}
        tvd_rows.append({"pick": p, **{m["spec"].well_id: (f"{d[m['spec'].well_id]['md_m']:.0f} / {d[m['spec'].well_id]['tvdss_m']:.0f}"
                                                         if m["spec"].well_id in d else "-") for m in wells}})
    ids = [m["spec"].well_id for m in wells]
    tt = _md_table(tvd_rows, ["pick"] + ids, ["Top (MD m / TVDSS m)"] + ids)
    return f"""# DATA CARD: SW-field, a synthetic gas field of {len(wells)} wells

> **{BANNER}**
> Generated by `synthwell` {fmeta['version']} (`synthwell field --seed {fmeta['seed']} --wells {len(wells)}`). Licence {LICENCE}: credit "Spud & Ship synthwell".

## What is synthetic

Everything. No real field, operator, service company, tool or measurement stands behind any number. The wells share one geological
model, so a lab can split **by well** (hold out whole wells) without the wells being copies of each other. Every defect and event
below is planted on purpose; the answer key is `planted_defects.yaml` (field) and one in each well folder.

## Datum and grid

Depths are metres from KB of each well (MD along the hole, TVD vertical); TVDSS (below mean sea level) is TVD minus the well's KB elevation
and is the common reference across wells. KB is 6 m above ground level; ground level varies between the wells. Coordinates `x` (east) and
`y` (north) are metres on a **local synthetic grid** with its origin at the SW-1 wellhead: not a real projection, no real location.

## Geology (shared)

A planar layer-cake of the twelve SW-1 beds (B01..B12; see each well's `geology_model.yaml`). Regional dip {st.dip_deg} deg down toward azimuth
{st.dip_azimuth_deg:.0f} deg; bed thicknesses change linearly across the field (up to a few percent per km). Horizons are planes in TVDSS, so
tops are spatially coherent: each well samples them where its own wellbore crosses them (deviated wells cross them away from the wellhead),
which is why `tops.csv` carries the crossing point x, y. Porosity, Vsh and Sw differ between wells (documented in each `geology_model.yaml`);
shale and rock-physics rules are those of SW-1 (Archie a=1, m=2, n=2, Rw={geology.RW} ohm.m).
Gas is in B06 above a flat gas-water contact at {fmeta['field_gwc_tvdss_m']:.0f} m TVDSS. B08 is the wet DTS injection target in every well.

## Wells

{wt}

## Formation tops (MD / TVDSS, m)

{tt}

Full table with TVD from KB and crossing coordinates: `tops.csv`. The gas-water contact is listed there as a pick where a well penetrates it.

## Planted defects and events, per well

{(chr(10) * 2).join(parts)}

Normal behaviour that is NOT a defect, in every well: connection flowback and mud additions in the drilling data (see each `planted_defects.yaml`).
Production histories end {"2032-08"}; a facility outage shuts every producing well in for the whole of {"2029-06"} (zero production, not missing).

## Files

| Path | Content |
|---|---|
| `wells.csv` | One row per well: location, KB, TD, trajectory type, status, contact (units in `wells_units.yaml`) |
| `tops.csv` | Formation tops per well, MD, TVD KB and TVDSS, crossing x, y |
| `field_model.yaml` | The structure: dip, thickness rule, horizons at the origin |
| `planted_defects.yaml` | Field answer key: every planted defect and event per well |
| `SW-n/` | Per-well folder, same files as `synthwell generate` (LAS, Parquet, truth, survey, 10 s drilling, monthly production, DTS, logs.json, per-well card and key) |
| `SHA256SUMS` | Checksums of every file in the field output |

## Limitations

Planar horizons with a constant dip; no faults (SW-4's separate contact is declared, not modelled); no seismic; one gas sand. Archie is exact in clean
beds by construction. The rig model is a state machine, the DTS model a simple Ramey exchange, production one decline family per well with no
interference. Do not use any of it to calibrate real interpretation parameters.

## Reproduce

`cd synthwell && uv run synthwell field --seed {fmeta['seed']} --wells {len(wells)} --out <dir>`. The same seed gives byte-identical files on the same Python
and library versions (see `SHA256SUMS`).
"""


def write_field(out: Path, fmeta: dict) -> None:
    wells = fmeta["wells"]
    _write_csv(out / "wells.csv", WELL_COLUMNS, [well_row(m) for m in wells])
    _write_csv(out / "tops.csv", TOPS_COLUMNS, [r for m in wells for r in well_tops(m)])
    write_yaml(out / "wells_units.yaml", {
        "wells.csv": {c[0]: {"unit": c[1], "description": c[2]} for c in WELL_COLUMNS},
        "tops.csv": {c[0]: {"unit": c[1], "description": c[2]} for c in TOPS_COLUMNS}})
    write_yaml(out / "field_model.yaml", {
        "banner": BANNER, "name": "SW-field (synthetic)", "seed": fmeta["seed"], "synthwell_version": fmeta["version"],
        "structure": fmeta["structure"].doc(),
        "contacts": {"field_gwc_tvdss_m": fmeta["field_gwc_tvdss_m"],
                     "per_well_gwc_tvdss_m": {m["spec"].well_id: m["spec"].gwc_tvdss_m for m in wells},
                     "note": "A flat contact in TVDSS. SW-4 is in a separate compartment with a deeper contact; the fault is not modelled."}})
    write_yaml(out / "planted_defects.yaml", {
        "banner": BANNER, "seed": fmeta["seed"], "synthwell_version": fmeta["version"],
        "note": "Answer key for the labs. Do not give this file to the agent or learner under test. Full detail per well: <well>/planted_defects.yaml",
        "wells": {m["spec"].well_id: {"role": m["spec"].role, "status": well_row(m)["status"], "events": events_list(m)} for m in wells}})
    (out / "DATA_CARD.md").write_text(field_card(fmeta), encoding="utf-8", newline="\n")
    sums = [f"{sha256_file(p)}  {p.relative_to(out).as_posix()}" for p in sorted(out.rglob("*"))
            if p.is_file() and p != out / "SHA256SUMS"]
    (out / "SHA256SUMS").write_text("\n".join(sorted(sums, key=lambda s: s.split("  ", 1)[1])) + "\n", encoding="ascii", newline="\n")
