"""Per-well specification. The defaults ARE the standalone SW-1 (`synthwell generate`): flat layer-cake,
build-and-hold trajectory, the documented defects. The field generator (`field.py`) builds other specs.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

from . import logs as _logs
from .common import GL_ELEV_M, KB_ELEV_M, SHOE_MD, TD_MD


@dataclass
class TrajSpec:
    kind: str = "build_hold"          # build_hold | vertical | s_curve
    kop_md: float = 1400.0
    build_deg_per_m: float = 0.1
    hold_inc_deg: float = 30.0
    azimuth_deg: float = 110.0
    azi_walk_deg_per_m: float = 0.002
    drop_start_md: float | None = None     # s_curve only
    drop_deg_per_m: float = 0.0
    final_inc_deg: float = 0.0


@dataclass
class LogDefects:
    """Planted defects and events of the open-hole logs. None / 0 switches a defect off."""
    washout: dict | None = field(default_factory=lambda: dict(_logs.WASHOUT))   # {"md_top","md_base","max_excess_m"}
    shift_curve: str | None = _logs.SHIFT_CURVE
    shift_m: float = _logs.SHIFT_M                       # curve recorded shift_m too deep
    spike_curve: str | None = _logs.SPIKE_CURVE
    spike_md0: float = _logs.SPIKE_MD0
    spike_step: float = _logs.SPIKE_STEP
    spike_n: int = _logs.SPIKE_N
    null_intervals: list = field(default_factory=lambda: copy.deepcopy(_logs.NULL_INTERVALS))


@dataclass
class ProdSpec:
    well_id: str = "SW-1"
    first_month: tuple = (2027, 9)
    n_months: int = 60
    qi_m3_d: float = 185_000.0
    di_per_month: float = 0.07
    b: float = 0.85
    workover_month: int | None = 37
    workover_days_off: int = 21
    workover_step: float = 1.40
    di_after: float = 0.09
    workover_reason: str = "Tubing leak repaired and wellbore cleaned out; rate steps up, decline restarts"
    shut_ins: list = field(default_factory=lambda: [
        (9, 12, "Gas plant maintenance: partial shut-in"),
        (22, None, "Facility outage: whole month shut in (zero production, not missing)"),
        (47, 6, "Pipeline pigging: short shut-in"),
    ])
    water_breakthrough_month: float = 34.0


@dataclass
class DtsSpec:
    start: str = "2027-08-10T00:00:00"
    inject_point_md: float = 2480.0        # base of a 50 m perforated interval in the water sand
    leak_md: float | None = 2318.0
    splice_md: float | None = 1200.0


@dataclass
class WellSpec:
    well_id: str = "SW-1"
    kb_elev_m: float = KB_ELEV_M
    gl_elev_m: float = GL_ELEV_M
    x_m: float = 0.0                       # surface location, local grid easting, m
    y_m: float = 0.0                       # surface location, local grid northing, m
    traj: TrajSpec = field(default_factory=TrajSpec)
    shoe_md: float = SHOE_MD
    td_md: float = TD_MD
    structure: object = None               # field.Structure, or None for the flat SW-1 layer-cake
    bed_overrides: dict = field(default_factory=dict)    # bed index -> {"phi_delta", "vsh_delta", "sw"}
    gwc_tvdss_m: float | None = None       # gas-water contact, m below MSL; None = gas to the base of the sand
    gwc_transition_m: float = 2.0
    defects: LogDefects = field(default_factory=LogDefects)
    kick: bool = True
    drill_start: str = "2027-03-01T00:00:00"
    log_date: str = "2027-03-12"
    prod: ProdSpec | None = field(default_factory=ProdSpec)
    dts: DtsSpec = field(default_factory=DtsSpec)
    role: str = "standalone SW-1"

    @property
    def is_default(self) -> bool:
        return self.structure is None
