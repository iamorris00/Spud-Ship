"""Orchestrates one full SW-1 generation: every file, its documentation and a SHA256SUMS list."""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np

from . import __version__, dts, drilling, export, logs, production, report, survey
from .common import CURVES, DEPTH_REFERENCE, GL_ELEV_M, KB_ELEV_M, SHOE_MD, STEP_M, TD_MD
from .geology import BEDS, bed_md_ranges, true_properties

FILES = {
    "las": "SW-1_openhole.las", "logs_parquet": "SW-1_openhole.parquet", "truth": "SW-1_openhole_truth.parquet",
    "survey": "SW-1_survey.parquet", "drilling": "SW-1_drilling_10s.parquet",
    "production": "SW-1_production_monthly.parquet", "dts": "SW-1_dts.parquet", "logs_json": "logs.json",
}
KB_NOTE = f"MD from {DEPTH_REFERENCE}; KB is {KB_ELEV_M} m above MSL and {KB_ELEV_M - GL_ELEV_M} m above GL."


def generate(seed: int, out_dir, preview_dir=None) -> dict:
    """Write everything under out_dir (created if needed) and return the metadata dict used by the reports."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    st = survey.stations(seed)
    traj = survey.Trajectory(st)
    n = int(round((TD_MD - SHOE_MD) / STEP_M)) + 1
    md = np.round(SHOE_MD + np.arange(n) * STEP_M, 1)
    tvd = traj.tvd(md)
    truth = true_properties(seed, tvd)
    curves, lmeta = logs.make_logs(seed, md, truth)
    ranges = bed_md_ranges(traj)
    gas_i = next(i for i, b in enumerate(BEDS) if b.fluid == "gas")
    wet_i = next(i for i, b in enumerate(BEDS) if b.name.endswith("Water sand"))
    drill_cols, dmeta = drilling.simulate(seed, traj, ranges[gas_i][0])
    prod_cols, pmeta = production.generate(seed)
    perf = [float(np.ceil((ranges[gas_i][0] + 5) / 5) * 5), float(np.floor((ranges[gas_i][1] - 10) / 5) * 5)]
    pmeta["perforations_md_m"] = perf
    dts_cols, tmeta = dts.generate(seed, traj)

    ref = {"depth_reference": KB_NOTE}
    # ---- open-hole logs
    export.write_las(out / FILES["las"], md, curves, [f"Seed {seed}. Generator synthwell {__version__}."])
    units = {"md_m": "m", **{m: v[0] for m, v in CURVES.items()}}
    descs = {"md_m": f"Measured depth, MD from {DEPTH_REFERENCE}", **{m: v[3] for m, v in CURVES.items()}}
    export.write_parquet(out / FILES["logs_parquet"], {"md_m": md, **curves}, units, descs,
                         {**ref, "seed": seed, "null_policy": "nulls are real Parquet nulls (LAS file uses -999.25)",
                          "contains_planted_defects": "yes, see planted_defects.yaml"})
    export.write_logs_json(out / FILES["logs_json"], md, curves,
                           f"{KB_NOTE} Sample step {STEP_M} m. Planted QC defects present (planted_defects.yaml).")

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
    export.write_parquet(out / FILES["truth"], t_cols, t_units, t_desc,
                         {**ref, "seed": seed, "role": "answer key for the open-hole logs"})

    # ---- survey
    s_cols = {"md_m": st["md"], "inc_deg": st["inc"], "azi_deg": st["azi"], "tvd_m": np.round(st["tvd"], 3),
              "north_m": np.round(st["north"], 3), "east_m": np.round(st["east"], 3), "dls_deg_per_30m": np.round(st["dls"], 3)}
    s_units = {"md_m": "m", "inc_deg": "deg", "azi_deg": "deg", "tvd_m": "m", "north_m": "m", "east_m": "m",
               "dls_deg_per_30m": "deg/30m"}
    s_desc = {"md_m": f"Measured depth from {DEPTH_REFERENCE}", "inc_deg": "Inclination from vertical",
              "azi_deg": "Azimuth from grid north, clockwise", "tvd_m": f"True vertical depth from {DEPTH_REFERENCE}, minimum curvature",
              "north_m": "Northing from the wellhead", "east_m": "Easting from the wellhead",
              "dls_deg_per_30m": "Dogleg severity, minimum curvature"}
    export.write_parquet(out / FILES["survey"], s_cols, s_units, s_desc,
                         {"depth_reference": f"MD and TVD both from {DEPTH_REFERENCE} (m); {KB_NOTE}",
                          "method": "minimum curvature", "seed": seed})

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
    export.write_parquet(out / FILES["drilling"], d_cols, d_units, d_desc,
                         {"depth_reference": f"bit_depth_m and hole_depth_m are MD from {DEPTH_REFERENCE} (m); {KB_NOTE}",
                          "section": "8 1/2 in, 1900 m to 3000 m MD", "interval_s": 10, "seed": seed})

    # ---- production
    p_units = {"well_id": "1", "month_start": "date", "days_in_month": "d", "days_on": "d", "status": "1",
               "gas_volume_m3": "m3 (15 C, 101.325 kPa)", "water_volume_m3": "m3", "thp_kpa": "kPa"}
    p_desc = {"well_id": "Well identifier", "month_start": "First day of the month",
              "days_in_month": "Calendar days", "days_on": "Days on production in the month (calendar days minus shut-in days)",
              "status": "producing | shut-in | workover", "gas_volume_m3": "Monthly gas volume at standard conditions",
              "water_volume_m3": "Monthly produced water volume", "thp_kpa": "Average flowing tubing-head pressure (null when days_on = 0)"}
    export.write_parquet(out / FILES["production"], prod_cols, p_units, p_desc,
                         {"depth_reference": f"No depth axis. Perforated interval {perf[0]:.0f}-{perf[1]:.0f} m MD from {DEPTH_REFERENCE} (gas sand B06). {KB_NOTE}",
                          "seed": seed})

    # ---- DTS
    t_units2 = {"time_utc": "UTC", "elapsed_h": "h", "md_m": "m", "tvd_m": "m", "temperature_c": "degC"}
    t_desc2 = {"time_utc": "Record time, UTC", "elapsed_h": "Hours since the first record",
               "md_m": f"Measured depth along the fibre, MD from {DEPTH_REFERENCE}", "tvd_m": f"True vertical depth from {DEPTH_REFERENCE}",
               "temperature_c": "Fibre temperature"}
    export.write_parquet(out / FILES["dts"], dts_cols, t_units2, t_desc2,
                         {"depth_reference": f"md_m is MD along the fibre from {DEPTH_REFERENCE} (m); tvd_m is TVD from {DEPTH_REFERENCE}. {KB_NOTE}",
                          "layout": "long: one row per (time, depth); pivot to a depth x time matrix", "seed": seed})

    meta = {"seed": seed, "version": __version__, "kb_note": KB_NOTE, "survey": st, "bed_md_ranges": ranges,
            "perforations_md_m": perf, "logs": lmeta, "drilling": dmeta, "production": pmeta, "dts": tmeta,
            "n_log_samples": int(md.size), "td_tvd_m": float(traj.tvd(TD_MD)), "water_sand_md": ranges[wet_i],
            "gas_sand_md": ranges[gas_i], "files": dict(FILES), "n_drilling_rows": int(d_cols["time_utc"].size)}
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
        for name in (FILES["las"], FILES["logs_json"]):
            shutil.copyfile(out / name, pv / name)
            hashes[name] = export.sha256_file(pv / name)
        (pv / "SOURCE.md").write_text(report.preview_source(meta, hashes), encoding="utf-8", newline="\n")
    return meta
