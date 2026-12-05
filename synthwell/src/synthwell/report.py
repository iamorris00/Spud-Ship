"""Documentation written next to the data: planted_defects.yaml, geology_model.yaml, units.yaml, DATA_CARD.md."""
from __future__ import annotations

from pathlib import Path

from . import dts, geology, logs, production
from .common import BANNER, BIT_M, CURVES, GL_ELEV_M, KB_ELEV_M, LICENCE, SHOE_MD, TD_MD, WELL_ID
from .export import ATTRIBUTION, write_yaml
from .geology import BEDS

SYNTH_SHIFT_NULL_SAMPLES = int(round(logs.SHIFT_M / 0.2))


BOUNDS_TEXT = {"RHOB": "1000-3200 kg/m3", "GR": "0-300 gAPI", "DT": "130-700 us/m"}


def _full_month_shut_ins(prod: dict) -> list[int]:
    return [s["month_index"] for s in prod["shut_ins"] if "whole month" in s["reason"]]


def planted(meta: dict) -> dict:
    spec = meta.get("spec")
    wid = spec.well_id if spec is not None else WELL_ID
    shoe = spec.shoe_md if spec is not None else SHOE_MD
    f = meta["files"]
    log_files = [f["las"], f["logs_parquet"], "logs.json"]
    lg = meta["logs"]
    sp, wo, sh = lg["spikes"], lg["washout"], lg.get("shift")
    d = meta["drilling"]
    k = d["kick"]
    defects = []
    if sh is not None:
        c, m, ns = sh["curve"], sh["shift_m"], sh["null_samples"]
        ref = "RHOB (or GR)" if c == "NPHI" else "GR (or RHOB)"
        defects.append(
            {"id": "D1", "kind": "depth_shift", "files": log_files,
             "curve": c, "shift_m": m,
             "meaning": f"{c} was recorded {m} m too deep: a feature truly at depth z appears at z + {m} m.",
             "fix": f"Shift {c} up (shallower) by {m} m. Do not interpolate across the {m} m of nulls at the top.",
             "side_effect": f"The first {ns} samples (MD {shoe} to {shoe + 0.2 * (ns - 1):.1f} m) of {c} are null.",
             "detect_with": f"Cross-correlate {c} with {ref} over thick beds; peak lag is +{m} m. Shale and sand boundaries disagree by {m} m."})
    if sp is not None:
        c = sp["curve"]
        defects.append(
            {"id": "D2", "kind": "spike_train", "files": log_files,
             "curve": c, "md_range_m": [float(sp["md"][0]), float(sp["md"][-1])], "n_spikes": int(sp["md"].size),
             "spike_md_m": [float(x) for x in sp["md"]], f"spike_delta_{CURVES[c][0].replace('/', '_')}": [float(x) for x in sp["delta"]],
             "meaning": f"Single-sample spikes, alternating in sign at random, regularly spaced (tool sticking / electrical noise). Some spikes leave the physical bounds {BOUNDS_TEXT[c]}.",
             "fix": f"Flag and remove the {int(sp['md'].size)} samples; do not smooth the whole curve. Leave nulls as nulls."})
    hole = None
    if wo is not None:
        model = meta.get("model")
        bi = None
        for i, (t, bb) in enumerate(meta["bed_md_ranges"]):
            if t <= wo["md_top"] < bb:
                bi = i
        beds = model.beds if model is not None else BEDS
        cal = BIT_M + wo["max_excess_m"]
        hole = {"id": "E1", "kind": "washout", "md_top_m": wo["md_top"], "md_base_m": wo["md_base"],
                "max_caliper_excess_m": wo["max_excess_m"], "bed": beds[bi].name if bi is not None else "",
                "effect": f"CALI up to ~{cal:.2f} m ({cal / 0.0254:.0f} in); RHOB reads low (toward mud density 1250 kg/m3), NPHI high, DT long, GR slightly low. Real hole damage, not a tool defect: do not 'fix' it by shifting or despiking."}
    gas_sand = {"bed": "B06 Gas sand", "md_top_m": round(meta["gas_sand_md"][0], 1), "md_base_m": round(meta["gas_sand_md"][1], 1),
                "signature": "Density-neutron crossover (neutron reads low), high RT (~17 ohm.m vs ~1 in the water sand), RT > RXO."}
    if not meta.get("default", True):
        gm, gwc = meta["gas_md"], meta["gwc_md"]
        traj = meta["traj"]
        if gm is None:
            gas_sand["signature"] = ("No gas: the whole sand lies below the gas-water contact. Water-bearing: no crossover, "
                                     "low RT (Archie with Sw = 1). This is the field's dry hole.")
            gas_sand["fluid"] = "water"
        else:
            gas_sand["gas_md_top_m"], gas_sand["gas_md_base_m"] = round(gm[0], 1), round(gm[1], 1)
            gas_sand["fluid"] = "gas" if gwc is None or gwc >= meta["gas_sand_md"][1] else "gas over water"
        gas_sand["gwc_tvdss_m"] = spec.gwc_tvdss_m
        if gwc is not None and meta["gas_sand_md"][0] < gwc < meta["gas_sand_md"][1]:
            gas_sand["gwc_penetrated"] = True
            gas_sand["gwc_md_m"], gas_sand["gwc_tvd_m"] = round(gwc, 1), round(float(traj.tvd(gwc)), 1)
            gas_sand["signature"] += (f" Gas-water contact inside the sand at {gwc:.1f} m MD: RT drops to water-sand values "
                                      "and the crossover closes below it.")
        else:
            gas_sand["gwc_penetrated"] = False
    drilling_ev = {
        "file": f["drilling"], "interval_s": 10,
        "connections": {"count": len(d["connections"]), "note": "Pumps stop at every connection; flow out stays > flow in (pumps off) for about 2 min and the pit gains ~0.35 m3 (flowback). NORMAL: not a kick. Flagging these is the planted mistake of lab 3.2.",
                        "starts_utc": [c["start"] for c in d["connections"]],
                        "hole_depth_md_m": [c["hole_depth_md"] for c in d["connections"]]},
        "mud_additions": {"count": len(d["mud_additions"]), "note": "Pit volume steps up ~3 m3 with no flow-out imbalance. NORMAL: not a kick.",
                          "starts_utc": d["mud_additions"]},
        "kick": None if k is None else
        {"id": "E2", "kind": "kick_like_pit_gain", "gas_sand_top_md_m": k["gas_top_md"],
         "onset_utc": k["onset"], "hole_depth_md_m_at_onset": k["hole_depth_md"],
         "detected_utc": k["detected"], "flow_check_start_utc": k["flow_check_start"],
         "shut_in_start_utc": k["shut_in_start"], "circulation_start_utc": k["circulation_start"],
         "back_to_drilling_utc": k["shut_in_end"],
         "pit_gain_m3_at_shut_in": round(float(k["pit_peak"] - k["pit_start"]), 2),
         "max_flow_out_minus_flow_in_pumps_on_m3_min": k["max_flow_imbalance_pumps_on_m3_min"],
         "max_flow_out_minus_flow_in_any_m3_min": k["max_flow_imbalance_m3_min"],
         "signature": "Penetrating the gas sand: ROP break, flow out > flow in with pumps ON, pit gain, slightly lower SPP; flow continues in the flow check with pumps off; then shut-in (SPP reads 2100 kPa shut-in drill-pipe pressure) and circulation at kill rate. The kill is simplified (pit volume returns to baseline by degassing)."},
    }
    pr = meta["production"]
    if pr.get("n_months", 60) == 0:
        prod_ev = {"file": f["production"], "rows": 0, "perforations_md_m": None, "shut_ins": [], "workover": None,
                   "note": "Dry hole: never produced. The production file has zero rows (not missing data)."}
    else:
        zeros = _full_month_shut_ins(pr)
        note = "Fit decline only on producing months, rates on days_on, not calendar days."
        if zeros:
            note += " " + " ".join(f"Month {m} is zero, not missing." for m in zeros)
        prod_ev = {"file": f["production"], "perforations_md_m": meta["perforations_md_m"],
                   "shut_ins": pr["shut_ins"], "workover": pr["workover"], "note": note}
    t = meta["dts"]
    return {
        "well": wid, "seed": meta["seed"], "banner": BANNER,
        "depth_reference": meta["kb_note"],
        "note": "Answer key for the labs. Do not give this file to the agent or learner under test.",
        "defects": defects,
        "events": {
            "hole": hole,
            "null_intervals": [dict(iv) for iv in lg["null_intervals"]],
            "gas_sand": gas_sand,
            "water_sand": {"bed": "B08 Water sand", "md_top_m": round(meta["water_sand_md"][0], 1), "md_base_m": round(meta["water_sand_md"][1], 1)},
            "drilling": drilling_ev,
            "production": prod_ev,
            "dts": {"file": f["dts"], "phases_utc": t["phases"],
                    "injection_point_md_m": t["inject_point_md_m"], "inject_temp_c": t["inject_temp_c"],
                    "baseline": t["baseline"], "leak": t["leak"],
                    "splice_artifact": t["splice_artifact"],
                    "note": "The leak anomaly is zero in the baseline phase and grows only during injection; the splice artifact is identical in every record. A tool problem looks like the second, a leak like the first."},
        },
    }


def geology_doc(meta: dict) -> dict:
    if not meta.get("default", True):
        from .fieldcard import geology_doc_field
        return geology_doc_field(meta)
    return {
        "well": WELL_ID, "banner": BANNER, "depth_reference": meta["kb_note"],
        "kb_elevation_above_msl_m": KB_ELEV_M, "gl_elevation_above_msl_m": GL_ELEV_M,
        "model": "Flat layer-cake; beds defined by TVD from KB; the well is vertical to 1400 m MD, builds 3 deg/30 m to 30 deg, then holds.",
        "constants": {"Rw_ohm_m": geology.RW, "Rmf_ohm_m": geology.RMF, "archie_a_m_n": [1.0, 2.0, 2.0],
                      "Sxo_rule": "Sxo = Sw ** 0.25", "rho_mud_filtrate_kg_m3": geology.RHO_MF, "rho_gas_kg_m3": geology.RHO_GAS,
                      "HI_gas": geology.HI_GAS, "matrix_rho_dt_nphi_offset_gr": geology.MATRIX, "GR_shale_gAPI": geology.GR_SHALE},
        "beds": [{"index": i, "name": b.name, "lithology": b.lith, "top_tvd_m": b.top_tvd, "base_tvd_m": b.base_tvd,
                  "top_md_m": round(r[0], 1), "base_md_m": round(r[1], 1), "porosity": b.phi, "vsh": b.vsh, "sw": b.sw,
                  "fluid": b.fluid, "note": b.note} for i, (b, r) in enumerate(zip(BEDS, meta["bed_md_ranges"]))],
    }


def units_doc() -> dict:
    return {
        "convention": "SI-based units in storage. Source unit conversions are explicit here, never silent. Depth is always MD or TVD from KB.",
        "open_hole": {m: {"unit": v[0], "las_unit": v[1], "decimals": v[2], "description": v[3]} for m, v in CURVES.items()},
        "drilling": "see Parquet field metadata (unit, description); rpm is an accepted non-SI unit",
        "files_carry_units_in": "LAS curve section; Parquet per-field metadata keys 'unit' and 'description'; logs.json curve 'unit'",
        "angles": "degrees (inclination from vertical, azimuth clockwise from grid north)",
    }


def write_all(out: Path, meta: dict, traj) -> None:
    write_yaml(out / "planted_defects.yaml", planted(meta))
    write_yaml(out / "geology_model.yaml", geology_doc(meta))
    write_yaml(out / "units.yaml", units_doc())
    if meta.get("default", True):
        card = data_card(meta)
    else:
        from .fieldcard import field_well_card
        card = field_well_card(meta)
    (out / "DATA_CARD.md").write_text(card, encoding="utf-8", newline="\n")


def preview_source(meta: dict, hashes: dict) -> str:
    sums = "\n".join(f"  - `{name}`: sha256 `{h}`" for name, h in hashes.items())
    return f"""# SW-1 preview (synthetic)

> {BANNER}

Tiny preview of the synthetic well SW-1 for the site: `SW-1_openhole.las` (LAS 2.0, 7 curves, SI units) and
`logs.json` (the log-track-viewer contract, every 2nd sample). Generated, not downloaded:
`uv run synthwell generate --seed {meta['seed']} --out <dir> --preview ../data/samples/synthwell` in `synthwell/`.

- Depth reference: {meta['kb_note']} MD in metres.
- Contains two planted QC defects (an NPHI depth shift and a RHOB spike train), a washout and null intervals.
  The answer key is `planted_defects.yaml` in the full output (not committed) and `synthwell/DATA_CARD.md`.
- Files (seed {meta['seed']}, synthwell {meta['version']}):
{sums}
- Licence: {LICENCE} (credit "Spud & Ship synthwell"). Full DATA CARD: `synthwell/DATA_CARD.md`.
"""


def _bed_table(meta: dict) -> str:
    rows = ["| Bed | Lithology | TVD KB (m) | MD KB (m) | Porosity | Vsh | Sw | Fluid |", "|---|---|---|---|---|---|---|---|"]
    for b, r in zip(BEDS, meta["bed_md_ranges"]):
        rows.append(f"| {b.name} | {b.lith} | {b.top_tvd:.0f}-{b.base_tvd:.0f} | {r[0]:.1f}-{r[1]:.1f} | {b.phi:.2f} | {b.vsh:.2f} | {b.sw:.2f} | {b.fluid} |")
    return "\n".join(rows)


def data_card(meta: dict) -> str:
    p = planted(meta)
    ev = p["events"]
    kick = ev["drilling"]["kick"]
    d1, d2 = p["defects"]
    gs, ws = ev["gas_sand"], ev["water_sand"]
    wo = ev["hole"]
    nulls = "\n".join(f"| {n['id']} | {n['md_top']:.1f}-{n['md_base']:.1f} | {', '.join(n['curves']) if len(n['curves']) < 7 else 'all 7 curves'} | {n['reason']} |" for n in ev["null_intervals"])
    prod = ev["production"]
    wov = prod["workover"]
    rows = [(s["month_start"], f"| {s['month_start']} | {s['days_off']} d off | {s['reason']} |") for s in prod["shut_ins"]]
    rows.append((wov["month_start"], f"| {wov['month_start']} | {wov['days_off']} d off, then rate x{wov['rate_step_factor']} | "
                                     f"Workover: {wov['reason']} |"))
    shut = "\n".join(r for _, r in sorted(rows))
    leak, ph = ev["dts"]["leak"], ev["dts"]["phases_utc"]
    return f"""# DATA CARD: SW-1 synthetic well

> **{BANNER}**
> Generated by `synthwell` {meta['version']}, seed {meta['seed']}. Licence {LICENCE}: credit "Spud & Ship synthwell". {ATTRIBUTION}

## What is synthetic

Everything. There is no real well, field, operator, service company, tool or measurement behind any number here.
Rock-physics equations, noise, the well path, the rig, the production history and the fibre record are all generated.
No employer or confidential data and no real-company parameters were used. Treat the values as a teaching model:
plausible, internally consistent, and deliberately imperfect where a lab needs a defect to find.

## Datum

{meta['kb_note']} Every depth is metres from KB. MD is along the hole, TVD is vertical. Ground level {GL_ELEV_M} m and KB {KB_ELEV_M} m above mean sea level (onshore).

## Well and geological model

Vertical to 1400 m MD, then a build at 3 deg/30 m to 30 deg inclination, azimuth about 110 deg, hold to TD {TD_MD:.0f} m MD
({meta['td_tvd_m']:.1f} m TVD). 9 5/8 in shoe at {SHOE_MD:.0f} m MD; the open hole is 8 1/2 in ({BIT_M} m). Twelve flat beds (layer-cake):

{_bed_table(meta)}

Rock physics: Archie (a=1, m=2, n=2, Rw={geology.RW} ohm.m) for Rt of clean beds, Rxo from Rmf={geology.RMF} ohm.m with Sxo = Sw^0.25,
volumetric density and neutron, Wyllie sonic, linear Vsh gamma ray, compaction trends in shale. Tool response is a moving average
(0.4 to 1.2 m), then noise. See `geology_model.yaml` and `synthwell/README.md`.

## Files

| File | Content | Depth reference |
|---|---|---|
| `SW-1_openhole.las`, `SW-1_openhole.parquet` | GR, RHOB, NPHI, RT, RXO, DT, CALI every 0.2 m, {SHOE_MD:.0f}-{TD_MD:.0f} m MD | MD from KB |
| `SW-1_openhole_truth.parquet` | Answer key: bed, lithology, Vsh, porosity, Sw, noise-free curves | MD and TVD from KB |
| `SW-1_survey.parquet` | Directional survey, 30 m stations, minimum curvature | MD, TVD from KB |
| `SW-1_drilling_10s.parquet` | 10 s time series, 8 1/2 in section ({meta['n_drilling_rows']} rows) | bit/hole depth MD from KB |
| `SW-1_production_monthly.parquet` | 60 months of gas and water volumes | perforations {meta['perforations_md_m'][0]:.0f}-{meta['perforations_md_m'][1]:.0f} m MD from KB |
| `SW-1_dts.parquet` | Fibre temperature, depth x time, long format | MD along fibre, TVD, from KB |
| `logs.json` | Open-hole logs in the log-track-viewer contract | MD from KB |
| `planted_defects.yaml` | Answer key for every defect and event below | |
| `geology_model.yaml`, `units.yaml`, `SHA256SUMS` | Model, units, checksums | |

Units are SI-based (m, kPa, kN, m3, degC, kg/m3, us/m, v/v, ohm.m); gAPI is the API unit; rpm and degrees are accepted non-SI units.
Nulls are -999.25 in the LAS and real nulls in Parquet and logs.json. Do not average, plot or train on them.

## Planted QC defects (open-hole logs)

| ID | What | Where | Fix |
|---|---|---|---|
| D1 | Depth shift: {d1['curve']} recorded {d1['shift_m']} m too deep | whole curve; first {SYNTH_SHIFT_NULL_SAMPLES} samples null | shift up {d1['shift_m']} m |
| D2 | Spike train on {d2['curve']}: {d2['n_spikes']} single-sample spikes | MD {d2['md_range_m'][0]:.1f}-{d2['md_range_m'][1]:.1f} m, every {logs.SPIKE_STEP} m | remove the {d2['n_spikes']} samples |

## Other documented events (not defects)

| ID | What | Depth / time |
|---|---|---|
| E1 | Washout: CALI up to ~{0.2159 + wo['max_caliper_excess_m']:.2f} m with RHOB, NPHI, DT degraded | MD {wo['md_top_m']:.0f}-{wo['md_base_m']:.0f} m |
| gas | Gas sand: density-neutron crossover, high RT | MD {gs['md_top_m']}-{gs['md_base_m']} m |
| water | Water sand: DTS injection target (perforated {dts.INJECT_POINT_MD - 50:.0f}-{dts.INJECT_POINT_MD:.0f} m) | MD {ws['md_top_m']}-{ws['md_base_m']} m |

Null intervals:

| ID | MD (m) | Curves | Reason |
|---|---|---|---|
{nulls}

### Drilling time series (10 s)

- {ev['drilling']['connections']['count']} connections: pumps stop, flow out stays above flow in for about 2 min, pit gains ~0.35 m3 (flowback). Normal, not kicks.
- {ev['drilling']['mud_additions']['count']} mud additions: pit +3 m3 with no flow-out imbalance. Normal, not kicks.
- **Kick-like event (E2)**: onset {kick['onset_utc']} UTC at {kick['hole_depth_md_m_at_onset']} m MD (gas sand top {kick['gas_sand_top_md_m']} m); detected {kick['detected_utc']};
  flow check {kick['flow_check_start_utc']}; shut-in {kick['shut_in_start_utc']}; circulation {kick['circulation_start_utc']}; drilling resumes {kick['back_to_drilling_utc']}.
  Pit gain {kick['pit_gain_m3_at_shut_in']} m3 at shut-in; flow out exceeds flow in by up to {kick['max_flow_out_minus_flow_in_pumps_on_m3_min']} m3/min with pumps on
  ({kick['max_flow_out_minus_flow_in_any_m3_min']} m3/min in the flow check, pumps off, influx plus flowback).
  The kill is simplified (the gain is degassed away).

### Production (monthly, from 2027-09)

| Month | Shut-in | Reason |
|---|---|---|
{shut}

Gas is hyperbolic Arps (qi {production.QI_M3_D:,.0f} m3/d, Di {production.DI_PER_MONTH}/month, b {production.B}); volume = rate x days on production.
Water breaks through around month 34. Month 22 is zero production, not missing.

### DTS (7 days, 30 min, every 2 m)

Baseline {ph['baseline'][0]} to {ph['baseline'][1]} UTC (geothermal: {dts.SURFACE_C} degC + {dts.GRADIENT_C_PER_M} degC/m of **TVD**, not MD);
cold-water injection at {dts.INJECT_TEMP_C} degC {ph['injection'][0]} to {ph['injection'][1]}; warmback to {ph['warmback'][1]}.
Small tubing leak at {leak['md_m']} m MD ({leak['tvd_m']} m TVD): local cooling of {leak['delta_c_at_end_of_injection']} degC at the end of injection, none in the baseline.
Static splice artifact at {dts.SPLICE_MD:.0f}-{dts.SPLICE_MD + 2:.0f} m MD (+{dts.SPLICE_DELTA_C} degC in every record).

## Limitations

Flat layers, no faults or dip. Archie is exact in clean beds by construction and only approximate in the shaly ones.
The rig model is a state machine, not hydraulics. No annular pressure, no real gas behaviour in the kick.
The DTS model is a steady-state Ramey exchange with simple warmback. Production is one gas well with no interference.
Do not use any of it to calibrate real interpretation parameters.

## Reproduce

`cd synthwell && uv run synthwell generate --seed {meta['seed']} --out <dir>`. The same seed gives byte-identical files
(see `SHA256SUMS`) on the same Python and library versions.
"""
