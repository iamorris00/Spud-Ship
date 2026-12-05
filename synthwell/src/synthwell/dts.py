"""Distributed temperature sensing (DTS): depth x time, a 7 day injection test with warmback.

Fibre runs on the outside of the production tubing from the wellhead to TD; depth is MD along the fibre
from KB, every 2 m. Temperature follows the geothermal gradient in TVD (not MD: the well is deviated).
Timeline (hours from the first record): baseline 0-24 h (well shut in and equilibrated), cold-water
injection into the water sand perforations 24-60 h (Ramey-type wellbore heat exchange), warmback 60-168 h.
Planted: a small tubing leak (local cooling that grows during injection and fades slowly in warmback)
and a static splice artifact (same value in every record, including the baseline).
"""
from __future__ import annotations

import numpy as np

from .common import TD_MD, rng_for

START_TIME = np.datetime64("2027-08-10T00:00:00")
SAMPLE_MIN = 30
DEPTH_STEP_M = 2.0
SURFACE_C, GRADIENT_C_PER_M = 14.0, 0.031     # ground temperature at KB, gradient per metre TVD
INJECT_START_H, INJECT_STOP_H, TOTAL_H = 24.0, 60.0, 168.0
INJECT_TEMP_C = 22.0
INJECT_POINT_MD = 2480.0                       # base of the perforations in the water sand B08 (2430-2480 m MD)
LEAK_MD, LEAK_SIGMA_M, LEAK_DELTA_C = 2318.0, 5.0, -1.3
SPLICE_MD, SPLICE_DELTA_C = 1200.0, 1.1


def geotherm(tvd) -> np.ndarray:
    return SURFACE_C + GRADIENT_C_PER_M * np.asarray(tvd, dtype=float)


def generate(seed: int, traj, spec=None) -> tuple[dict, dict]:
    """spec: spec.WellSpec (None = standalone SW-1): TD, start time, injection point, leak and splice (None = absent)."""
    rng = rng_for(seed, "dts")
    td = TD_MD if spec is None else spec.td_md
    t_start = START_TIME if spec is None else np.datetime64(spec.dts.start)
    inject_md = INJECT_POINT_MD if spec is None else spec.dts.inject_point_md
    leak_md = LEAK_MD if spec is None else spec.dts.leak_md
    splice_md = SPLICE_MD if spec is None else spec.dts.splice_md
    md = np.arange(0.0, td + 1e-6, DEPTH_STEP_M)
    tvd = traj.tvd(md)
    te = geotherm(tvd)
    th = np.arange(0.0, TOTAL_H + 1e-9, SAMPLE_MIN / 60.0)
    nt, nz = th.size, md.size
    k = int(np.searchsorted(md, inject_md))

    # injection: steady-state exchange with a relaxation distance A(t) that grows as the formation warms the stream
    a_t = 100.0 + 1400.0 * (1.0 - np.exp(-np.clip(th - INJECT_START_H, 0, None) / 6.0))
    tf = np.empty((nt, nz))
    tf[:, 0] = INJECT_TEMP_C
    for i in range(1, k + 1):
        dz = md[i] - md[i - 1]
        g = (te[i] - te[i - 1]) / dz
        e = np.exp(-dz / a_t)
        tf[:, i] = te[i] - g * a_t + (tf[:, i - 1] - te[i - 1] + g * a_t) * e
    below = np.arange(k + 1, nz)
    tf[:, below] = te[below][None, :] - (te[k] - tf[:, k])[:, None] * np.exp(-(md[below] - md[k]) / 80.0)[None, :]

    T = np.tile(te, (nt, 1))
    inj = (th >= INJECT_START_H) & (th < INJECT_STOP_H)
    T[inj] = tf[inj]
    end_row = int(np.searchsorted(th, INJECT_STOP_H, side="left")) - 1   # last injection record
    tf_end = tf[end_row]
    wb = th >= INJECT_STOP_H
    tau = 8.0 + 14.0 * np.exp(-0.5 * ((md - (inject_md - 25.0)) / 40.0) ** 2)        # cold water sits in the formation near the perfs
    t_wb = (th[wb] - th[end_row])[:, None]
    T[wb] = te[None, :] - (te - tf_end)[None, :] * np.exp(-t_wb / tau[None, :])

    # tubing leak anomaly
    peak = 1.0 - np.exp(-(th[end_row] - INJECT_START_H) / 3.0)
    if leak_md is not None:
        shape = np.exp(-0.5 * ((md - leak_md) / LEAK_SIGMA_M) ** 2)
        grow = np.where(inj, 1.0 - np.exp(-(th - INJECT_START_H) / 3.0), 0.0)
        fade = np.where(wb, peak * np.exp(-(th - th[end_row]) / 20.0), 0.0)
        T += LEAK_DELTA_C * (grow + fade)[:, None] * shape[None, :]

    # daily air-temperature swing in the top few metres, static splice artifact, measurement noise
    T += 3.5 * np.sin(2 * np.pi * (th - 6.0) / 24.0)[:, None] * np.exp(-md / 10.0)[None, :]
    if splice_md is not None:
        T[:, (md >= splice_md) & (md < splice_md + 4.0)] += SPLICE_DELTA_C
    T += rng.normal(0.0, 1.0, T.shape) * (0.05 + 0.00002 * md)[None, :]
    T = np.round(T, 2)

    times = t_start + np.round(th * 3600.0).astype("int64").astype("timedelta64[s]")
    cols = {
        "time_utc": np.repeat(times, nz), "elapsed_h": np.repeat(th, nz).astype(np.float32),
        "md_m": np.tile(md, nt).astype(np.float32), "tvd_m": np.tile(tvd, nt).astype(np.float32),
        "temperature_c": T.reshape(-1).astype(np.float32),
    }
    t_at = lambda h: str(t_start + np.timedelta64(int(round(h * 3600)), "s"))  # noqa: E731
    meta = {
        "baseline": {"surface_c": SURFACE_C, "gradient_c_per_m_tvd": GRADIENT_C_PER_M,
                     "note": "T = surface + gradient x TVD (not MD). A baseline fitted against MD is wrong in a deviated well."},
        "phases": {"baseline": [t_at(0), t_at(INJECT_START_H)], "injection": [t_at(INJECT_START_H), t_at(INJECT_STOP_H)],
                   "warmback": [t_at(INJECT_STOP_H), t_at(TOTAL_H)]},
        "inject_temp_c": INJECT_TEMP_C, "inject_point_md_m": inject_md,
        "leak": None if leak_md is None else
        {"md_m": leak_md, "tvd_m": round(float(traj.tvd(leak_md)), 1), "sigma_m": LEAK_SIGMA_M,
         "delta_c_at_end_of_injection": round(LEAK_DELTA_C * peak, 2)},
        "splice_artifact": None if splice_md is None else {"md_m": [splice_md, splice_md + 2.0], "delta_c": SPLICE_DELTA_C},
        "n_times": int(nt), "n_depths": int(nz),
    }
    return cols, meta
