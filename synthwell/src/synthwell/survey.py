"""Directional survey: vertical, then a build, then a tangent hold. Minimum curvature, metres.

Plan: drift 0.3 deg -> KOP 1400 m MD -> build 3 deg/30 m to 30 deg -> hold, azimuth 110 deg
(slow walk). Survey stations every 30 m with instrument noise. All depths MD/TVD from KB.
"""
from __future__ import annotations

import numpy as np

from .common import STEP_M, TD_MD, rng_for

KOP_MD = 1400.0
BUILD_DEG_PER_M = 0.1
HOLD_INC_DEG = 30.0
AZI_DEG = 110.0
STATION_SPACING_M = 30.0


def _tangent(inc_deg: np.ndarray, azi_deg: np.ndarray) -> np.ndarray:
    i, a = np.radians(inc_deg), np.radians(azi_deg)
    return np.stack([np.sin(i) * np.cos(a), np.sin(i) * np.sin(a), np.cos(i)], axis=1)  # N, E, down


def _rf(dl: np.ndarray) -> np.ndarray:
    """Minimum-curvature ratio factor 2/DL * tan(DL/2); 1 for a straight segment."""
    safe = np.where(dl < 1e-9, 1.0, dl)
    return np.where(dl < 1e-9, 1.0, 2.0 / safe * np.tan(safe / 2.0))


def min_curvature(md, inc_deg, azi_deg) -> dict:
    """Minimum-curvature positions at the stations. Returns tvd, north, east (m, from the wellhead) and dls (deg/30 m)."""
    md, inc_deg, azi_deg = (np.asarray(v, dtype=float) for v in (md, inc_deg, azi_deg))
    t = _tangent(inc_deg, azi_deg)
    dl = np.arccos(np.clip((t[:-1] * t[1:]).sum(axis=1), -1.0, 1.0))
    dmd = np.diff(md)
    step = (dmd / 2.0)[:, None] * (t[:-1] + t[1:]) * _rf(dl)[:, None]
    pos = np.vstack([np.zeros(3), np.cumsum(step, axis=0)])
    dls = np.concatenate([[0.0], np.degrees(dl) / dmd * 30.0])
    return {"north": pos[:, 0], "east": pos[:, 1], "tvd": pos[:, 2], "dls": dls}


def plan(md, tspec=None) -> tuple[np.ndarray, np.ndarray]:
    """Planned (noise-free) inclination and azimuth, degrees, at MD. Default: the SW-1 build-and-hold."""
    md = np.asarray(md, dtype=float)
    if tspec is None:
        kop, build, hold, azi0, walk = KOP_MD, BUILD_DEG_PER_M, HOLD_INC_DEG, AZI_DEG, 0.002
        kind = "build_hold"
    else:
        kop, build, hold = tspec.kop_md, tspec.build_deg_per_m, tspec.hold_inc_deg
        azi0, walk, kind = tspec.azimuth_deg, tspec.azi_walk_deg_per_m, tspec.kind
    inc0 = 0.3 + 0.0002 * np.minimum(md, kop)
    inc_kop = 0.3 + 0.0002 * kop
    if kind == "vertical":
        inc = np.where(md <= kop, inc0, inc_kop)
    else:
        inc = np.where(md <= kop, inc0, np.minimum(inc_kop + build * (md - kop), hold))
    if kind == "s_curve":
        drop = np.maximum(hold - tspec.drop_deg_per_m * (md - tspec.drop_start_md), tspec.final_inc_deg)
        inc = np.where(md > tspec.drop_start_md, drop, inc)
    azi = azi0 + walk * np.maximum(md - kop, 0.0)
    return inc, azi


def stations(seed: int, spec=None) -> dict:
    """Noisy survey stations (MD, inclination, azimuth) and their minimum-curvature solution."""
    rng = rng_for(seed, "survey")
    td = TD_MD if spec is None else spec.td_md
    tspec = None if spec is None else spec.traj
    md = np.arange(0.0, td + 1e-6, STATION_SPACING_M)
    inc, azi = plan(md, tspec)
    azi0 = AZI_DEG if tspec is None else tspec.azimuth_deg
    inc = inc + rng.normal(0.0, 0.08, md.size)
    azi = azi + rng.normal(0.0, 0.3, md.size)
    inc[0], azi[0] = 0.0, azi0   # surface station
    inc = np.round(np.clip(inc, 0.0, None), 3)
    azi = np.round(azi % 360.0, 3)
    out = min_curvature(md, inc, azi)
    out.update({"md": md, "inc": inc, "azi": azi})
    return out


class Trajectory:
    """Dense (every STEP_M) minimum-curvature path, so any MD maps to TVD consistently with the stations."""

    def __init__(self, st: dict):
        md_st = st["md"]
        n = int(round(md_st[-1] / STEP_M)) + 1
        self.md = np.arange(n) * STEP_M
        t = _tangent(st["inc"], st["azi"])
        seg = np.clip(np.searchsorted(md_st, self.md, side="right") - 1, 0, md_st.size - 2)
        f = (self.md - md_st[seg]) / (md_st[seg + 1] - md_st[seg])
        t1, t2 = t[seg], t[seg + 1]
        dl = np.arccos(np.clip((t1 * t2).sum(axis=1), -1.0, 1.0))
        s = np.sin(dl)
        small = s < 1e-9
        s_safe = np.where(small, 1.0, s)
        w1 = np.where(small, 1.0 - f, np.sin((1.0 - f) * dl) / s_safe)  # slerp along the arc
        w2 = np.where(small, f, np.sin(f * dl) / s_safe)
        td = w1[:, None] * t1 + w2[:, None] * t2
        td /= np.linalg.norm(td, axis=1, keepdims=True)
        dl2 = np.arccos(np.clip((td[:-1] * td[1:]).sum(axis=1), -1.0, 1.0))
        step = (STEP_M / 2.0) * (td[:-1] + td[1:]) * _rf(dl2)[:, None]
        pos = np.vstack([np.zeros(3), np.cumsum(step, axis=0)])
        self.north, self.east, self.tvd_dense = pos[:, 0], pos[:, 1], pos[:, 2]
        self.inc = np.degrees(np.arccos(np.clip(td[:, 2], -1, 1)))

    def tvd(self, md) -> np.ndarray:
        return np.interp(md, self.md, self.tvd_dense)

    def north_at(self, md) -> np.ndarray:
        return np.interp(md, self.md, self.north)

    def east_at(self, md) -> np.ndarray:
        return np.interp(md, self.md, self.east)

    def inc_at(self, md) -> np.ndarray:
        return np.interp(md, self.md, self.inc)

    def md_at_tvd(self, tvd) -> np.ndarray:
        """Inverse map (TVD is strictly increasing with MD in this well)."""
        return np.interp(tvd, self.tvd_dense, self.md)
