"""SW-field: six synthetic wells (SW-1..SW-6) in one small synthetic gas field. SYNTHETIC DATA, NOT REAL.

Geology is shared and spatially coherent: the twelve SW-1 beds become a planar, gently dipping layer-cake
(horizons are planes in TVDSS, bed thickness varies linearly across the field). Each well samples that one
structure where its own wellbore crosses each horizon, so tops shift between wells by dip, thickness change,
KB elevation and trajectory, never at random. Gas sits in B06 above a flat field gas-water contact; one well
(SW-4) is in a separate compartment with a deeper contact; one well (SW-5) is downdip of the contact: a dry hole.

Coordinates: a local synthetic grid in metres (x east, y north), origin at the SW-1 wellhead. Not a real projection.
"""
from __future__ import annotations

import copy
import math
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import __version__, survey
from .common import STEP_M
from .geology import BEDS
from .spec import DtsSpec, LogDefects, ProdSpec, TrajSpec, WellSpec

FIELD_NAME = "SW-field (synthetic)"
REF_KB_M = 42.0                    # horizons at the grid origin = SW-1 bed TVDs (KB 42 m) converted to TVDSS
DIP_DEG = 2.0                      # regional dip
DIP_AZIMUTH_DEG = 70.0             # down-dip direction, clockwise from grid north
FIELD_GWC_TVDSS_M = 2240.0         # gas-water contact of the main compartment, m below MSL
SW4_GWC_TVDSS_M = 2262.0           # SW-4 compartment (separate pressure system; the fault is not modelled)
PROD_END = (2032, 8)               # last month of every production history
FIELD_OUTAGE = (2029, 6)           # facility outage: every producing well shut in for the whole month

# Thickness change per km along (down-dip u, strike v), fraction of the reference thickness. Index = bed.
THICKNESS_GRADIENT = [
    (0.02, 0.01), (-0.02, 0.0), (0.03, -0.02), (0.0, 0.03), (-0.03, 0.02), (0.04, -0.03),
    (0.0, 0.02), (0.03, -0.02), (0.05, 0.0), (-0.02, 0.01), (0.02, 0.0), (0.0, 0.0),
]
LAST_BASE_TVD = 2900.0


@dataclass
class Structure:
    """Planar dipping layer-cake. Horizon k (k = 0..11 bed tops, 12 = base of the last bed), TVDSS in m."""
    ref_tvdss: tuple = tuple([b.top_tvd - REF_KB_M for b in BEDS] + [LAST_BASE_TVD - REF_KB_M])
    dip_deg: float = DIP_DEG
    dip_azimuth_deg: float = DIP_AZIMUTH_DEG
    thickness_gradient: tuple = tuple(THICKNESS_GRADIENT)

    def uv_km(self, x, y):
        a = math.radians(self.dip_azimuth_deg)
        x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
        u = (x * math.sin(a) + y * math.cos(a)) / 1000.0           # down-dip distance
        v = (x * math.cos(a) - y * math.sin(a)) / 1000.0           # along strike
        return u, v

    def horizons_tvdss(self, x, y) -> np.ndarray:
        u, v = self.uv_km(x, y)
        ref = np.asarray(self.ref_tvdss)
        g = np.asarray(self.thickness_gradient)
        top0 = ref[0] + math.tan(math.radians(self.dip_deg)) * u * 1000.0
        th = np.diff(ref) * (1.0 + g[:, 0] * u[..., None] + g[:, 1] * v[..., None])
        return np.concatenate([top0[..., None], top0[..., None] + np.cumsum(th, axis=-1)], axis=-1)

    def doc(self) -> dict:
        return {"type": "planar dipping layer-cake", "units": "m; TVDSS positive down below mean sea level",
                "grid": "local synthetic grid, x east, y north, origin at the SW-1 wellhead; not a real projection",
                "dip_deg": self.dip_deg, "dip_azimuth_deg": self.dip_azimuth_deg,
                "horizon_tvdss_at_origin_m": {name: round(z, 2) for name, z in
                                              zip([b.name for b in BEDS] + ["Base B12"], self.ref_tvdss)},
                "thickness_rule": "thickness_k(x, y) = thickness_k(origin) x (1 + a_k u + b_k v), u down-dip km, v strike km",
                "thickness_gradient_per_km": {b.name: {"a_downdip": g[0], "b_strike": g[1]}
                                              for b, g in zip(BEDS, self.thickness_gradient)},
                "top_B01_rule": "TVDSS(x, y) = TVDSS(origin) + tan(dip) x u; every deeper boundary adds the local thicknesses"}


STRUCTURE = Structure()


def _xy(u_m: float, v_m: float) -> tuple[float, float]:
    a = math.radians(DIP_AZIMUTH_DEG)
    return round(u_m * math.sin(a) + v_m * math.cos(a), 1), round(u_m * math.cos(a) - v_m * math.sin(a), 1)


# Field design. Positions are given in (down-dip u, strike v) metres and stored as grid x, y.
# Defect anchors: (bed index, offset m below the bed top along MD) or "shoe".
@dataclass
class FieldWell:
    well_id: str
    u_m: float
    v_m: float
    gl_m: float
    traj: TrajSpec
    role: str
    gwc_tvdss_m: float = FIELD_GWC_TVDSS_M
    overrides: dict = field(default_factory=dict)
    shift: tuple | None = None                # (curve, metres)
    spikes: tuple | None = None               # (curve, bed, offset, step, n)
    washout: tuple | None = None              # (fraction of B05, length m, max excess m)
    nulls: list = field(default_factory=list)  # (id, anchor bed or "shoe", offset, length, curves, reason)
    kick: bool = False
    drill_start: str = "2027-03-01T00:00:00"
    dts_start: str = "2027-08-10T00:00:00"
    leak_offset: float | None = None          # m below the B06 top (MD); negative = above the sand
    splice_md: float | None = None
    prod: dict | None = None                  # first month, workover, extra shut-ins, water breakthrough


N1 = ("N1", "shoe", 0.0, 36.0, ["DT"], "Sonic tool not yet in the section at the start of the run")
FIELD_WELLS = [
    FieldWell("SW-1", 0.0, 0.0, 36.0, TrajSpec(), "Discovery well near the crest; gas to the base of B06",
              shift=("NPHI", 2.0), spikes=("RHOB", 8, 58.0, 2.0, 10), washout=(0.445, 10.0, 0.115),
              nulls=[N1, ("N2", 9, 8.0, 1.4, "all", "Tool stuck / logging stopped: every curve null"),
                     ("N3", 11, 4.0, 6.0, ["RXO"], "Micro-resistivity pad lost contact")],
              kick=True, leak_offset=24.0, splice_md=1200.0,
              prod={"first": (2027, 9), "workover": (2030, 9), "shut_ins": [((2028, 5), 12, "Gas plant maintenance: partial shut-in"),
                                                                            ((2031, 7), 6, "Pipeline pigging: short shut-in")],
                    "wbt": 34.0}),
    FieldWell("SW-2", -900.0, -600.0, 31.0, TrajSpec(kind="vertical"), "Up-dip vertical appraisal well; thick gas column",
              overrides={5: {"phi_delta": 0.02, "sw": 0.22}, 7: {"phi_delta": 0.01}},
              shift=("RT", 1.4), spikes=("GR", 2, 12.0, 3.0, 6), washout=None,
              nulls=[N1, ("N4", 10, 30.0, 12.0, ["CALI"], "Caliper arm closed: caliper null")],
              kick=False, drill_start="2027-07-01T00:00:00", dts_start="2027-12-10T00:00:00", splice_md=1500.0,
              prod={"first": (2028, 1), "workover": None, "shut_ins": [((2030, 2), 9, "Compressor repair: partial shut-in")],
                    "wbt": 45.0}),
    FieldWell("SW-3", 2150.0, 900.0, 44.0, TrajSpec(kop_md=1000.0, hold_inc_deg=45.0, azimuth_deg=200.0),
              "Down-dip J-shaped well; gas over water, the field contact is inside B06",
              overrides={5: {"phi_delta": -0.03, "sw": 0.31}, 7: {"phi_delta": -0.02}},
              shift=("NPHI", 1.0), spikes=None, washout=(0.30, 8.0, 0.09),
              nulls=[N1, ("N2", 10, 20.0, 2.0, "all", "Tool stuck / logging stopped: every curve null")],
              kick=False, drill_start="2027-12-01T00:00:00", dts_start="2028-05-08T00:00:00", leak_offset=-35.0,
              prod={"first": (2028, 6), "workover": (2030, 3), "shut_ins": [], "wbt": 16.0,
                    "workover_reason": "Water shut-off: bottom perforations squeezed; gas rate steps up, decline restarts"}),
    FieldWell("SW-4", 1450.0, -1300.0, 39.0,
              TrajSpec(kind="s_curve", kop_md=1100.0, hold_inc_deg=35.0, azimuth_deg=40.0, drop_start_md=1900.0,
                       drop_deg_per_m=0.0667, final_inc_deg=8.0),
              "S-shaped well in a separate compartment: gas-water contact 22 m deeper than the field contact",
              gwc_tvdss_m=SW4_GWC_TVDSS_M, overrides={5: {"phi_delta": 0.01, "sw": 0.27}},
              shift=None, spikes=("RHOB", 2, 6.0, 1.5, 14), washout=(0.60, 12.0, 0.13),
              nulls=[N1, ("N3", 11, 10.0, 6.0, ["RXO"], "Micro-resistivity pad lost contact")],
              kick=True, drill_start="2028-04-01T00:00:00", dts_start="2028-09-10T00:00:00", splice_md=1350.0,
              prod={"first": (2028, 10), "workover": None, "shut_ins": [((2031, 1), 15, "Gas plant maintenance: partial shut-in")],
                    "wbt": 28.0}),
    FieldWell("SW-5", 3700.0, 300.0, 47.0, TrajSpec(kop_md=900.0, hold_inc_deg=50.0, azimuth_deg=300.0),
              "High-angle down-dip well: B06 lies entirely below the gas-water contact. Dry hole (no gas), no production",
              shift=("NPHI", 3.0), spikes=("RHOB", 9, 30.0, 2.5, 8), washout=(0.50, 10.0, 0.10),
              nulls=[N1, ("N2", 9, 70.0, 1.6, "all", "Tool stuck / logging stopped: every curve null")],
              kick=False, drill_start="2028-07-15T00:00:00", dts_start="2028-10-02T00:00:00", splice_md=900.0,
              prod=None),
    FieldWell("SW-6", 1000.0, 1700.0, 41.0, TrajSpec(kop_md=1300.0, hold_inc_deg=20.0, azimuth_deg=20.0),
              "Along-strike J-shaped well; gas over water; clean log suite (control well: no depth shift, no spikes)",
              overrides={5: {"phi_delta": -0.01, "sw": 0.29}, 11: {"phi_delta": 0.02}},
              shift=None, spikes=None, washout=(0.35, 9.0, 0.10),
              nulls=[("N3", 11, 6.0, 4.0, ["RXO"], "Micro-resistivity pad lost contact")],
              kick=True, drill_start="2028-11-01T00:00:00", dts_start="2029-02-08T00:00:00", leak_offset=-30.0,
              prod={"first": (2029, 3), "workover": (2031, 5), "shut_ins": [((2030, 11), 7, "Pipeline pigging: short shut-in")],
                    "wbt": 24.0}),
]


def well_seed(seed: int, well_id: str) -> int:
    """Independent, reproducible per-well seed derived from the field seed."""
    return int(np.random.SeedSequence([int(seed), zlib.crc32(well_id.encode())]).generate_state(1)[0])


def _month_index(first: tuple, ym: tuple) -> int:
    return (ym[0] - first[0]) * 12 + (ym[1] - first[1]) + 1


def _plan_trajectory(spec: WellSpec, td: float) -> survey.Trajectory:
    md = np.arange(0.0, td + 1e-6, survey.STATION_SPACING_M)
    inc, azi = survey.plan(md, spec.traj)
    st = survey.min_curvature(md, inc, azi % 360.0)
    st.update({"md": md, "inc": inc, "azi": azi % 360.0})
    return survey.Trajectory(st)


def _geometry(spec: WellSpec, model) -> tuple[float, float]:
    """Shoe MD (65 m TVD above the B02 top, 10 m steps) and TD MD (110 m TVD into B12, 30 m steps) from the plan."""
    plan = _plan_trajectory(spec, 6000.0)
    b = model.boundaries(plan.north, plan.east)            # (n, 13)
    f_b02 = plan.tvd_dense - (b[:, 1] - 65.0)
    f_td = plan.tvd_dense - (b[:, 11] + 110.0)
    shoe = math.floor(float(np.interp(0.0, f_b02, plan.md)) / 10.0) * 10.0
    td = math.ceil(float(np.interp(0.0, f_td, plan.md)) / 30.0) * 30.0
    return shoe, td


def resolve(seed: int, fw: FieldWell) -> tuple[int, WellSpec]:
    """Turn a field design entry into a complete WellSpec (defect depths placed in this well's own beds)."""
    from .pipeline import gas_interval_md, well_model
    ws = well_seed(seed, fw.well_id)
    x, y = _xy(fw.u_m, fw.v_m)
    spec = WellSpec(well_id=fw.well_id, kb_elev_m=fw.gl_m + 6.0, gl_elev_m=fw.gl_m, x_m=x, y_m=y, traj=fw.traj,
                    structure=STRUCTURE, bed_overrides=copy.deepcopy(fw.overrides), gwc_tvdss_m=fw.gwc_tvdss_m,
                    kick=fw.kick, drill_start=fw.drill_start, role=fw.role)
    model = well_model(spec)
    spec.shoe_md, spec.td_md = _geometry(spec, model)
    traj = survey.Trajectory(survey.stations(ws, spec))
    ranges = model.md_ranges(traj)
    snap = lambda v: round(round(v / STEP_M) * STEP_M, 1)  # noqa: E731
    top = lambda i, off: snap(ranges[i][0] + off)  # noqa: E731

    d = LogDefects(washout=None, shift_curve=None, shift_m=0.0, spike_curve=None, spike_n=0, null_intervals=[])
    if fw.shift:
        d.shift_curve, d.shift_m = fw.shift
    if fw.spikes:
        c, bi, off, step, n = fw.spikes
        d.spike_curve, d.spike_md0, d.spike_step, d.spike_n = c, top(bi, off), step, n
    if fw.washout:
        frac, length, exc = fw.washout
        t, b = ranges[4]
        w0 = float(round(t + frac * (b - t - length)))
        d.washout = {"md_top": w0, "md_base": w0 + length, "max_excess_m": exc}
    from .common import CURVES
    for nid, anchor, off, length, curves, reason in fw.nulls:
        a = spec.shoe_md + off if anchor == "shoe" else top(anchor, off)
        d.null_intervals.append({"id": nid, "md_top": snap(a), "md_base": snap(a + length),
                                 "curves": list(CURVES) if curves == "all" else list(curves), "reason": reason})
    spec.defects = d

    t_dr = np.datetime64(fw.drill_start)
    spec.log_date = str((t_dr + np.timedelta64(11, "D")).astype("datetime64[D]"))
    gas = gas_interval_md(model, ranges, traj)
    wet = ranges[7]
    spec.dts = DtsSpec(start=fw.dts_start, inject_point_md=math.floor((wet[1] - 20.0) / 10.0) * 10.0,
                       leak_md=None if fw.leak_offset is None else float(round(ranges[5][0] + fw.leak_offset)),
                       splice_md=fw.splice_md)
    if fw.prod is None or gas is None:
        spec.prod = None
        spec.kick = False if gas is None else spec.kick
    else:
        p = fw.prod
        first = p["first"]
        n = _month_index(first, PROD_END)
        gas_tvt = float(traj.tvd(gas[1]) - traj.tvd(gas[0]))
        phi = model.beds[5].phi
        qi = round(185_000.0 * (gas_tvt / 62.0) ** 0.7 * (phi / 0.24) ** 2 / 1000.0) * 1000.0
        shut = [(_month_index(first, ym), days, r) for ym, days, r in p["shut_ins"]]
        shut.append((_month_index(first, FIELD_OUTAGE), None, "Facility outage: whole month shut in (zero production, not missing)"))
        shut.sort()
        wo = None if p["workover"] is None else _month_index(first, p["workover"])
        spec.prod = ProdSpec(well_id=fw.well_id, first_month=first, n_months=n, qi_m3_d=qi, workover_month=wo,
                             shut_ins=shut, water_breakthrough_month=p["wbt"],
                             **({"workover_reason": p["workover_reason"]} if "workover_reason" in p else {}))
    return ws, spec


def generate_field(seed: int, out_dir, n_wells: int = 6) -> dict:
    """Write one folder per well (same files as `synthwell generate`) plus the field-level files. Returns field meta."""
    from . import fieldcard
    from .pipeline import generate
    if not 1 <= n_wells <= len(FIELD_WELLS):
        raise ValueError(f"--wells must be 1..{len(FIELD_WELLS)}")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    metas = []
    for fw in FIELD_WELLS[:n_wells]:
        ws, spec = resolve(seed, fw)
        meta = generate(ws, out / fw.well_id, spec=spec)
        meta["field_seed"] = seed
        metas.append(meta)
    fmeta = {"seed": seed, "version": __version__, "n_wells": n_wells, "structure": STRUCTURE,
             "field_gwc_tvdss_m": FIELD_GWC_TVDSS_M, "wells": metas}
    fieldcard.write_field(out, fmeta)
    return fmeta
