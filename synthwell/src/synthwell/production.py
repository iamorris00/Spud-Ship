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


def generate(seed: int) -> tuple[dict, dict]:
    rng = rng_for(seed, "production")
    months, dim, days_on, status, gas, water, thp = [], [], [], [], [], [], []
    shut = {m: d for m, d, _ in SHUT_INS}
    q_wo0 = float(WORKOVER_STEP * arps(WORKOVER_MONTH - 0.5))
    for i in range(1, N_MONTHS + 1):
        y = FIRST_MONTH[0] + (FIRST_MONTH[1] - 1 + i - 1) // 12
        mth = (FIRST_MONTH[1] - 1 + i - 1) % 12 + 1
        nd = calendar.monthrange(y, mth)[1]
        off = 0
        st = "producing"
        if i in shut:
            off = nd if shut[i] is None else shut[i]
            st = "shut-in"
        if i == WORKOVER_MONTH:
            off, st = WORKOVER_DAYS_OFF, "workover"
        on = nd - off
        t = i - 0.5
        if i < WORKOVER_MONTH:
            q = float(arps(t))
        else:
            q = float(q_wo0 / (1.0 + B * DI_AFTER * (t - WORKOVER_MONTH + 0.5)) ** (1.0 / B))
        if i - 1 in shut or i - 1 == WORKOVER_MONTH:
            q *= 1.08                    # pressure build-up bump after a shut-in
        q *= float(np.exp(rng.normal(0.0, 0.04)))
        wgr0 = 0.05 + 0.75 / (1.0 + np.exp(-(i - 34) / 5.0))     # m3 water per 1000 m3 gas, breakthrough ~ month 34
        if i >= WORKOVER_MONTH:
            wgr0 *= 0.5
        wgr = wgr0 * float(np.exp(rng.normal(0.0, 0.08))) / 1000.0
        months.append(np.datetime64(f"{y:04d}-{mth:02d}-01"))
        dim.append(nd)
        days_on.append(on)
        status.append(st)
        gas.append(round(q * on, 0))
        water.append(round(q * on * wgr, 1))
        thp.append(round(3000.0 + 13500.0 * (q / QI_M3_D) ** 0.8 + float(rng.normal(0, 60)), 0) if on > 0 else None)
    cols = {
        "well_id": np.array(["SW-1"] * N_MONTHS), "month_start": np.array(months, dtype="datetime64[D]"),
        "days_in_month": np.array(dim, dtype=np.int32), "days_on": np.array(days_on, dtype=np.int32),
        "status": np.array(status), "gas_volume_m3": np.array(gas), "water_volume_m3": np.array(water),
        "thp_kpa": thp,
    }
    meta = {
        "shut_ins": [{"month_start": str(months[m - 1]), "month_index": m, "days_off": (dim[m - 1] if d is None else d),
                      "reason": r} for m, d, r in SHUT_INS],
        "workover": {"month_start": str(months[WORKOVER_MONTH - 1]), "month_index": WORKOVER_MONTH,
                     "days_off": WORKOVER_DAYS_OFF, "rate_step_factor": WORKOVER_STEP,
                     "reason": "Tubing leak repaired and wellbore cleaned out; rate steps up, decline restarts"},
        "perforations_md_m": None,
    }
    return cols, meta
