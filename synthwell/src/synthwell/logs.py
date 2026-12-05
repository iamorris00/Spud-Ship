"""Open-hole logs from the petrophysical truth: tool response, hole effects, noise, planted defects, nulls.

Order of operations (it matters, tests rely on it):
  truth -> vertical response (smoothing) -> washout effects -> statistical noise
        -> planted defects (NPHI depth shift, RHOB spike train) -> null intervals -> rounding.
Everything is MD from KB, metres. NaN is the internal null; writers turn it into -999.25 or a real null.
"""
from __future__ import annotations

import numpy as np

from .common import BIT_M, CURVES, STEP_M, boxcar, rng_for, smooth_noise

RHO_MUD = 1250.0                      # kg/m3, water-based mud

# Hole condition event (documented, not a "QC defect": it is real hole damage)
WASHOUT = {"md_top": 2236.0, "md_base": 2246.0, "max_excess_m": 0.115}

# Planted QC defects
SHIFT_CURVE, SHIFT_M = "NPHI", 2.0    # recorded SHIFT_M too deep
SPIKE_CURVE, SPIKE_MD0, SPIKE_STEP, SPIKE_N = "RHOB", 2560.0, 2.0, 10
SPIKE_AMPLITUDE = {"RHOB": (450.0, 1100.0), "GR": (160.0, 320.0), "DT": (250.0, 600.0)}   # |delta| range per curve

# Null intervals (md_top, md_base, curves)
NULL_INTERVALS = [
    {"id": "N1", "md_top": 1900.0, "md_base": 1936.0, "curves": ["DT"],
     "reason": "Sonic tool not yet in the section at the start of the run"},
    {"id": "N2", "md_top": 2630.0, "md_base": 2631.4, "curves": list(CURVES),
     "reason": "Tool stuck / logging stopped: every curve null"},
    {"id": "N3", "md_top": 2700.0, "md_base": 2706.0, "curves": ["RXO"],
     "reason": "Micro-resistivity pad lost contact"},
]


def _idx(md: np.ndarray, md0: float) -> int:
    return int(round((md0 - md[0]) / STEP_M))


def make_logs(seed: int, md: np.ndarray, truth: dict, defects=None) -> tuple[dict, dict]:
    """Return (curves, meta). curves[mnemonic] is a float array with NaN for nulls.

    defects: a spec.LogDefects; None means the standalone SW-1 defects (module constants)."""
    if defects is None:
        from .spec import LogDefects
        defects = LogDefects()
    n = md.size
    r = lambda name: rng_for(seed, "logs." + name)  # noqa: E731
    perm = truth["permeable"].astype(float)
    shale = (truth["lith_code"] == 0).astype(float)

    # vertical response
    gr = boxcar(truth["gr"], 0.5)
    rhob = boxcar(truth["rhob"], 0.4)
    nphi = boxcar(truth["nphi"], 0.6)
    dt = boxcar(truth["dt"], 0.6)
    rt = 1.0 / boxcar(1.0 / truth["rt"], 1.2)       # conductivity averages
    rxo = 1.0 / boxcar(1.0 / truth["rxo"], 0.4)

    # caliper: mudcake under gauge in permeable beds, slight rugosity in shales, plus the washout
    cali = BIT_M - 0.004 * boxcar(perm, 0.6) + 0.003 * boxcar(shale, 0.6)
    cali = cali + 0.0008 * smooth_noise(r("cali"), n, 0.5)
    excess = np.zeros(n)
    wo = defects.washout
    if wo:
        i0, i1 = _idx(md, wo["md_top"]), _idx(md, wo["md_base"])
        x = np.linspace(0.0, 1.0, i1 - i0 + 1)
        rough = 1.0 + 0.12 * smooth_noise(r("washout"), x.size, 0.8)
        excess[i0:i1 + 1] = wo["max_excess_m"] * np.sin(np.pi * x) ** 2 * rough
    cali = cali + excess
    w = 0.6 * (1.0 - np.exp(-excess / 0.04))        # tool standoff: 0 in gauge, up to 0.6 in a big washout
    rhob = rhob + w * (RHO_MUD - rhob)              # density reads toward mud density
    nphi = nphi + 0.08 * w
    dt = dt + 60.0 * w
    gr = gr * (1.0 - 0.15 * w)

    # statistical and electronic noise
    gr = gr + (1.0 + 0.02 * gr) * r("gr").standard_normal(n)
    rhob = rhob + 10.0 * smooth_noise(r("rhob"), n, 0.4)
    nphi = nphi + 0.006 * smooth_noise(r("nphi"), n, 0.6)
    dt = dt + 2.0 * smooth_noise(r("dt"), n, 0.6)
    rt = rt * np.exp(0.03 * smooth_noise(r("rt"), n, 0.4))
    rxo = rxo * np.exp(0.04 * smooth_noise(r("rxo"), n, 0.3))
    curves = {"GR": gr, "RHOB": rhob, "NPHI": nphi, "RT": rt, "RXO": rxo, "DT": dt, "CALI": cali}

    meta: dict = {"washout": dict(wo) if wo else None}

    # planted defect 1: a curve recorded shift_m too deep (a feature at depth z shows at z + shift_m)
    meta["shift"] = None
    if defects.shift_curve and defects.shift_m:
        k = int(round(defects.shift_m / STEP_M))
        shifted = np.full(n, np.nan)
        shifted[k:] = curves[defects.shift_curve][:-k]
        curves[defects.shift_curve] = shifted
        meta["shift"] = {"curve": defects.shift_curve, "shift_m": defects.shift_m, "null_samples": k}

    # planted defect 2: a train of single-sample spikes
    meta["spikes"] = None
    if defects.spike_curve and defects.spike_n:
        rs = r("spikes")
        nsp = defects.spike_n
        spike_idx = np.array([_idx(md, defects.spike_md0 + j * defects.spike_step) for j in range(nsp)])
        lo, hi = SPIKE_AMPLITUDE[defects.spike_curve]
        amp = rs.uniform(lo, hi, nsp) * rs.choice([-1.0, 1.0], nsp)
        curves[defects.spike_curve][spike_idx] += amp
        meta["spikes"] = {"curve": defects.spike_curve, "index": spike_idx, "md": md[spike_idx], "delta": np.round(amp, 1),
                          "step_m": defects.spike_step}

    # round to the stored precision, then null intervals
    for m, (_, _, dec, _) in CURVES.items():
        curves[m] = np.round(curves[m], dec)
    for iv in defects.null_intervals:
        a, b = _idx(md, iv["md_top"]), _idx(md, iv["md_base"])
        for m in iv["curves"]:
            curves[m][a:b + 1] = np.nan
    meta["null_intervals"] = defects.null_intervals
    meta["caliper_excess_m"] = excess
    return curves, meta
