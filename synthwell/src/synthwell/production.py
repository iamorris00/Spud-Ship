"""Monthly production, 60 months, gas well completed in the gas sand (B06).

Arps hyperbolic decline on the rate while producing; monthly volume = rate x days on production.
Planted: three shut-ins (partial, full-month, short), one workover (partial month off, then a rate step
and a restart of decline). Gas volumes are at standard conditions (15 C, 101.325 kPa), m3.
"""
from __future__ import annotations

import calendar

import numpy as np

from .common import rng_for

FIRST_MONTH = (2027, 9)
N_MONTHS = 60
QI_M3_D, DI_PER_MONTH, B = 185_000.0, 0.07, 0.85
WORKOVER_MONTH = 37                  # 1-based month index
WORKOVER_DAYS_OFF = 21
WORKOVER_STEP = 1.40                 # rate right after workover vs the pre-workover decline
DI_AFTER = 0.09
SHUT_INS = [  # month (1-based), days off, reason
    (9, 12, "Gas plant maintenance: partial shut-in"),
    (22, None, "Facility outage: whole month shut in (zero production, not missing)"),
    (47, 6, "Pipeline pigging: short shut-in"),
]


def arps(t_months, qi=QI_M3_D, di=DI_PER_MONTH, b=B):
    return qi / np.power(1.0 + b * di * np.asarray(t_months, dtype=float), 1.0 / b)


def generate(seed: int, ps=None) -> tuple[dict, dict]:
    """ps: spec.ProdSpec (None = the standalone SW-1 history). ps.n_months = 0 gives an empty table (dry hole)."""
    if ps is None:
        from .spec import ProdSpec
        ps = ProdSpec()
    rng = rng_for(seed, "production")
    qi, di, b = ps.qi_m3_d, ps.di_per_month, ps.b
    wo_m = ps.workover_month if ps.workover_month is not None else -10
    months, dim, days_on, status, gas, water, thp = [], [], [], [], [], [], []
    shut = {m: d for m, d, _ in ps.shut_ins}
    q_wo0 = float(ps.workover_step * arps(wo_m - 0.5, qi, di, b))
    for i in range(1, ps.n_months + 1):
        y = ps.first_month[0] + (ps.first_month[1] - 1 + i - 1) // 12
        mth = (ps.first_month[1] - 1 + i - 1) % 12 + 1
        nd = calendar.monthrange(y, mth)[1]
        off = 0
        st = "producing"
        if i in shut:
            off = nd if shut[i] is None else shut[i]
            st = "shut-in"
        if i == wo_m:
            off, st = ps.workover_days_off, "workover"
        on = nd - off
        t = i - 0.5
        if ps.workover_month is None or i < wo_m:
            q = float(arps(t, qi, di, b))
        else:
            q = float(q_wo0 / (1.0 + b * ps.di_after * (t - wo_m + 0.5)) ** (1.0 / b))
        if i - 1 in shut or i - 1 == wo_m:
            q *= 1.08                    # pressure build-up bump after a shut-in
        q *= float(np.exp(rng.normal(0.0, 0.04)))
        wgr0 = 0.05 + 0.75 / (1.0 + np.exp(-(i - ps.water_breakthrough_month) / 5.0))   # m3 water per 1000 m3 gas
        if ps.workover_month is not None and i >= wo_m:
            wgr0 *= 0.5
        wgr = wgr0 * float(np.exp(rng.normal(0.0, 0.08))) / 1000.0
        months.append(np.datetime64(f"{y:04d}-{mth:02d}-01"))
        dim.append(nd)
        days_on.append(on)
        status.append(st)
        gas.append(round(q * on, 0))
        water.append(round(q * on * wgr, 1))
        thp.append(round(3000.0 + 13500.0 * (q / qi) ** 0.8 + float(rng.normal(0, 60)), 0) if on > 0 else None)
    n = ps.n_months
    cols = {
        "well_id": np.array([ps.well_id] * n, dtype=f"<U{max(len(ps.well_id), 1)}"),
        "month_start": np.array(months, dtype="datetime64[D]"),
        "days_in_month": np.array(dim, dtype=np.int32), "days_on": np.array(days_on, dtype=np.int32),
        "status": np.array(status, dtype=str) if n else np.array([], dtype="<U9"),
        "gas_volume_m3": np.array(gas, dtype=float), "water_volume_m3": np.array(water, dtype=float),
        "thp_kpa": thp,
    }
    meta = {
        "shut_ins": [{"month_start": str(months[m - 1]), "month_index": m, "days_off": (dim[m - 1] if d is None else d),
                      "reason": r} for m, d, r in ps.shut_ins],
        "workover": None if ps.workover_month is None else
        {"month_start": str(months[wo_m - 1]), "month_index": wo_m,
         "days_off": ps.workover_days_off, "rate_step_factor": ps.workover_step, "reason": ps.workover_reason},
        "perforations_md_m": None, "n_months": n, "first_month": f"{ps.first_month[0]:04d}-{ps.first_month[1]:02d}",
        "qi_m3_d": qi, "di_per_month": di, "b": b, "water_breakthrough_month": ps.water_breakthrough_month,
    }
    return cols, meta
