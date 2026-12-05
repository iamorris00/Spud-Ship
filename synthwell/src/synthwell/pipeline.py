"""Orchestrates one full SW-1 generation: every file, its documentation and a SHA256SUMS list."""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np

from . import __version__, dts, drilling, export, logs, production, report, survey
from .common import CURVES, DEPTH_REFERENCE, GL_ELEV_M, KB_ELEV_M, STEP_M
from .geology import BEDS, GeoModel, true_properties
from .spec import ProdSpec, WellSpec

FILE_SUFFIXES = {
    "las": "_openhole.las", "logs_parquet": "_openhole.parquet", "truth": "_openhole_truth.parquet",
    "survey": "_survey.parquet", "drilling": "_drilling_10s.parquet",
    "production": "_production_monthly.parquet", "dts": "_dts.parquet",
}


def files_for(well_id: str) -> dict:
    return {**{k: well_id + v for k, v in FILE_SUFFIXES.items()}, "logs_json": "logs.json"}


FILES = files_for("SW-1")


def kb_note(kb_elev_m: float = KB_ELEV_M, gl_elev_m: float = GL_ELEV_M) -> str:
    return f"MD from {DEPTH_REFERENCE}; KB is {kb_elev_m} m above MSL and {round(kb_elev_m - gl_elev_m, 3)} m above GL."


KB_NOTE = kb_note()


def well_model(spec: WellSpec) -> GeoModel:
    return GeoModel(structure=spec.structure, x0=spec.x_m, y0=spec.y_m, kb_elev_m=spec.kb_elev_m,
                    gwc_tvdss_m=spec.gwc_tvdss_m, gwc_transition_m=spec.gwc_transition_m, overrides=spec.bed_overrides)


def gas_interval_md(model: GeoModel, ranges, traj):
    """(top, base) MD of the gas-bearing part of the gas bed, or None when the bed is entirely below the contact."""
    if model.gas_index is None:
        return None
    top, base = ranges[model.gas_index]
    g = model.gwc_md(traj)
    if g is not None:
        if g <= top:
            return None
        base = min(base, g)
    return top, base


def generate(seed: int, out_dir, preview_dir=None, spec: WellSpec | None = None) -> dict:
    """Write everything under out_dir (created if needed) and return the metadata dict used by the reports.

    spec None is the standalone SW-1 (unchanged since 0.1.0); field wells pass their own WellSpec."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    default = spec is None
    spec = spec or WellSpec()
    files = files_for(spec.well_id)
    KB_NOTE = kb_note(spec.kb_elev_m, spec.gl_elev_m)
    shoe, td = spec.shoe_md, spec.td_md
    model = well_model(spec)

    st = survey.stations(seed, None if default else spec)
    traj = survey.Trajectory(st)
    n = int(round((td - shoe) / STEP_M)) + 1
    md = np.round(shoe + np.arange(n) * STEP_M, 1)
    tvd = traj.tvd(md)
    north, east = (None, None) if model.flat else (traj.north_at(md), traj.east_at(md))
    truth = true_properties(seed, tvd, model, north, east)
    curves, lmeta = logs.make_logs(seed, md, truth, None if default else spec.defects)
    ranges = model.md_ranges(traj)
    gas_i = next(i for i, b in enumerate(BEDS) if b.fluid == "gas")
    wet_i = next(i for i, b in enumerate(BEDS) if b.name.endswith("Water sand"))
    gas_md = gas_interval_md(model, ranges, traj)
    drill_cols, dmeta = drilling.simulate(seed, traj, None if gas_md is None else gas_md[0],
                                          None if default else spec, model)
    prod_cols, pmeta = production.generate(seed, spec.prod if spec.prod is not None else
                                           ProdSpec(well_id=spec.well_id, n_months=0, workover_month=None, shut_ins=[]))
    perf = None
    if gas_md is not None and spec.prod is not None:
        perf = [float(np.ceil((gas_md[0] + 5) / 5) * 5), float(np.floor((gas_md[1] - 10) / 5) * 5)]
    pmeta["perforations_md_m"] = perf
    dts_cols, tmeta = dts.generate(seed, traj, None if default else spec)

    ref = {"depth_reference": KB_NOTE}
    wid = spec.well_id
    # ---- open-hole logs
    export.write_las(out / files["las"], md, curves, [f"Seed {seed}. Generator synthwell {__version__}."],
                     wid, spec.kb_elev_m, spec.gl_elev_m, spec.log_date)
    units = {"md_m": "m", **{m: v[0] for m, v in CURVES.items()}}
    descs = {"md_m": f"Measured depth, MD from {DEPTH_REFERENCE}", **{m: v[3] for m, v in CURVES.items()}}
    export.write_parquet(out / files["logs_parquet"], {"md_m": md, **curves}, units, descs,
                         {**ref, "seed": seed, "null_policy": "nulls are real Parquet nulls (LAS file uses -999.25)",
                          "contains_planted_defects": "yes, see planted_defects.yaml"}, wid)
    export.write_logs_json(out / files["logs_json"], md, curves,
                           f"{KB_NOTE} Sample step {STEP_M} m. Planted QC defects present (planted_defects.yaml).", wid)

    # ---- truth (answer key)
    t_cols = {"md_m": md, "tvd_m": np.round(tvd, 3), "bed_index": truth["bed"].astype(np.int16),
              "lith_code": truth["lith_code"].astype(np.int8)}
    for k in ("vsh", "phi", "sw", "sxo", "gr", "rhob", "nphi", "dt", "rt", "rxo"):
        t_cols[{"gr": "gr_ideal", "rhob": "rhob_ideal", "nphi": "nphi_ideal", "dt": "dt_ideal", "rt": "rt_ideal",
                "rxo": "rxo_ideal"}.get(k, k)] = np.round(truth[k], 5)
    t_units = {"md_m": "m", "tvd_m": "m", "bed_index": "1", "lith_code": "1", "vsh": "v/v", "phi": "v/v", "sw": "v/v",
               "sxo": "v/v", "gr_ideal": "gAPI", "rhob_ideal": "kg/m3", "nphi_ideal": "v/v", "dt_ideal": "us/m",
               "rt_ideal": "ohm.m", "rxo_ideal": "ohm.m"}
    t_desc = {k: "ANSWER KEY (not a measurement): " + ("TVD from KB" if k == "tvd_m" else
              "bed number, 0-based, see geology_model.yaml" if k == "bed_index" else
              "0 shale, 1 sandstone, 2 limestone" if k == "lith_code" else
              "MD from KB" if k == "md_m" else "noise-free value before tool response, noise and defects")
              for k in t_cols}
    export.write_parquet(out / files["truth"], t_cols, t_units, t_desc,
                         {**ref, "seed": seed, "role": "answer key for the open-hole logs"}, wid)

    # ---- survey
    s_cols = {"md_m": st["md"], "inc_deg": st["inc"], "azi_deg": st["azi"], "tvd_m": np.round(st["tvd"], 3),
              "north_m": np.round(st["north"], 3), "east_m": np.round(st["east"], 3), "dls_deg_per_30m": np.round(st["dls"], 3)}
    s_units = {"md_m": "m", "inc_deg": "deg", "azi_deg": "deg", "tvd_m": "m", "north_m": "m", "east_m": "m",
               "dls_deg_per_30m": "deg/30m"}
    s_desc = {"md_m": f"Measured depth from {DEPTH_REFERENCE}", "inc_deg": "Inclination from vertical",
              "azi_deg": "Azimuth from grid north, clockwise", "tvd_m": f"True vertical depth from {DEPTH_REFERENCE}, minimum curvature",
              "north_m": "Northing from the wellhead", "east_m": "Easting from the wellhead",
              "dls_deg_per_30m": "Dogleg severity, minimum curvature"}
    export.write_parquet(out / files["survey"], s_cols, s_units, s_desc,
                         {"depth_reference": f"MD and TVD both from {DEPTH_REFERENCE} (m); {KB_NOTE}",
                          "method": "minimum curvature", "seed": seed}, wid)

    # ---- drilling
    d_cols = {"time_utc": drill_cols["time_utc"], **{k: drill_cols[k] for k in drilling.CHANNELS}}
    d_units = {"time_utc": "UTC", "bit_depth_m": "m", "hole_depth_m": "m", "wob_kn": "kN", "rpm": "rev/min",
               "torque_knm": "kN.m", "rop_m_h": "m/h", "hookload_kn": "kN", "spp_kpa": "kPa",
               "flow_in_m3_min": "m3/min", "flow_out_m3_min": "m3/min", "pit_volume_m3": "m3"}
    d_desc = {"time_utc": "Sample time, UTC, 10 s interval", "bit_depth_m": f"Bit depth, MD from {DEPTH_REFERENCE}",
              "hole_depth_m": f"Hole depth (bottom of the hole), MD from {DEPTH_REFERENCE}", "wob_kn": "Weight on bit",
              "rpm": "Rotary speed (accepted non-SI unit; rad/s = rpm x 2 pi / 60)", "torque_knm": "Surface torque",
              "rop_m_h": "Rate of penetration (zero when off bottom)", "hookload_kn": "Hookload",
              "spp_kpa": "Standpipe pressure", "flow_in_m3_min": "Pump flow in", "flow_out_m3_min": "Flow out (flowline)",
              "pit_volume_m3": "Active pit volume"}
    export.write_parquet(out / files["drilling"], d_cols, d_units, d_desc,
                         {"depth_reference": f"bit_depth_m and hole_depth_m are MD from {DEPTH_REFERENCE} (m); {KB_NOTE}",
                          "section": f"8 1/2 in, {shoe:.0f} m to {td:.0f} m MD", "interval_s": 10, "seed": seed}, wid)

    # ---- production
    p_units = {"well_id": "1", "month_start": "date", "days_in_month": "d", "days_on": "d", "status": "1",
               "gas_volume_m3": "m3 (15 C, 101.325 kPa)", "water_volume_m3": "m3", "thp_kpa": "kPa"}
    p_desc = {"well_id": "Well identifier", "month_start": "First day of the month",
              "days_in_month": "Calendar days", "days_on": "Days on production in the month (calendar days minus shut-in days)",
              "status": "producing | shut-in | workover", "gas_volume_m3": "Monthly gas volume at standard conditions",
              "water_volume_m3": "Monthly produced water volume", "thp_kpa": "Average flowing tubing-head pressure (null when days_on = 0)"}
    perf_note = (f"Perforated interval {perf[0]:.0f}-{perf[1]:.0f} m MD from {DEPTH_REFERENCE} (gas sand B06)." if perf
                 else "Not completed as a producer: dry hole, zero rows.")
    export.write_parquet(out / files["production"], prod_cols, p_units, p_desc,
                         {"depth_reference": f"No depth axis. {perf_note} {KB_NOTE}",
                          "seed": seed}, wid)

    # ---- DTS
    t_units2 = {"time_utc": "UTC", "elapsed_h": "h", "md_m": "m", "tvd_m": "m", "temperature_c": "degC"}
    t_desc2 = {"time_utc": "Record time, UTC", "elapsed_h": "Hours since the first record",
               "md_m": f"Measured depth along the fibre, MD from {DEPTH_REFERENCE}", "tvd_m": f"True vertical depth from {DEPTH_REFERENCE}",
               "temperature_c": "Fibre temperature"}
    export.write_parquet(out / files["dts"], dts_cols, t_units2, t_desc2,
                         {"depth_reference": f"md_m is MD along the fibre from {DEPTH_REFERENCE} (m); tvd_m is TVD from {DEPTH_REFERENCE}. {KB_NOTE}",
                          "layout": "long: one row per (time, depth); pivot to a depth x time matrix", "seed": seed}, wid)

    meta = {"seed": seed, "version": __version__, "kb_note": KB_NOTE, "survey": st, "bed_md_ranges": ranges,
            "perforations_md_m": perf, "logs": lmeta, "drilling": dmeta, "production": pmeta, "dts": tmeta,
            "n_log_samples": int(md.size), "td_tvd_m": float(traj.tvd(td)), "water_sand_md": ranges[wet_i],
            "gas_sand_md": ranges[gas_i], "files": dict(files), "n_drilling_rows": int(d_cols["time_utc"].size),
            "spec": spec, "default": default, "model": model, "gas_md": gas_md, "traj": traj,
            "gwc_md": model.gwc_md(traj)}
    report.write_all(out, meta, traj)

    sums = []
    for p in sorted(out.iterdir()):
        if p.is_file() and p.name != "SHA256SUMS":
            sums.append(f"{export.sha256_file(p)}  {p.name}")
    (out / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="ascii", newline="\n")

    if preview_dir is not None:
        pv = Path(preview_dir)
        pv.mkdir(parents=True, exist_ok=True)
        hashes = {}
        for name in (files["las"], files["logs_json"]):
            shutil.copyfile(out / name, pv / name)
            hashes[name] = export.sha256_file(pv / name)
        (pv / "SOURCE.md").write_text(report.preview_source(meta, hashes), encoding="utf-8", newline="\n")
    return meta
