"""Engineering QC of a WellLog. Read-only: run_qc never changes the log it is given.

Every threshold used below is a named constant with the reason next to it, so an engineer
can check it, argue with it and change it in one place.

Checks (Finding.check):
  depth_unit        depth unit missing/unknown (error) or mixed ft/m in the header (warning)
  depth_reference   depth reference (KB/RT/GL/MSL) not stated in the header (warning)
  depth_type        MD/TVD not stated (info)
  depth_order       depth not strictly increasing (error); fully decreasing file (info)
  depth_step        header STEP disagrees with the data step (warning)
  depth_gap         a jump larger than GAP_FACTOR x the normal step (warning)
  irregular_step    step differs from the normal step by more than STEP_TOLERANCE (warning)
  null_run          run of nulls; at the top/bottom of a curve (info), inside it (warning),
                    whole curve (error)
  missing_unit      curve unit blank in the header (warning)
  out_of_bounds     value outside the physical range of its curve family (warning)
  saturation        curve stuck at its own maximum (e.g. resistivity at the 1950 ohm.m tool
                    limit) or minimum, SAT_MIN_RUN samples in a row or more (warning)
  flatline          the same value repeated FLAT_MIN_RUN or more samples (warning)
  spike             short excursion far from the local median (warning)
"""
from __future__ import annotations

import re
import warnings
from dataclasses import asdict, dataclass, field

import numpy as np

from .ingest import FEET, METRES, WellLog, _norm

SEVERITIES = ("error", "warning", "info")

# --- depth ---------------------------------------------------------------------------------
STEP_TOLERANCE = 0.02   # 2 % of the normal step: absorbs rounding of 0.1524 m / 0.5 ft steps
GAP_FACTOR = 1.5        # a step > 1.5 x normal means at least one sample is missing

# --- flatline / saturation -----------------------------------------------------------------
FLAT_MIN_RUN = 10       # 10 identical samples (5 ft / 1.5 m at usual steps): no real tool
                        # reading repeats exactly that long; a stuck or padded channel does
SAT_MIN_RUN = 5         # samples in a row at the curve max/min before we call it a tool limit

# --- spikes (Hampel-type filter) -------------------------------------------------------------
# A spike is an excursion of at most SPIKE_MAX_WIDTH samples whose distance from the rolling
# median is more than SPIKE_K local robust sigmas, and whose neighbours on both sides are back
# near the median (it jumps in and out; a bed ramps).
# Why k = 30 and not the textbook Hampel k = 3: on the two real fixtures, k = 3-8 flagged
# dozens of thin beds, and every excursion between 8 and 30 sigmas was a bed or a fracture
# seen by several tools at the same depth (e.g. FORGE 16A at 2405-2407 m on sonic and all
# four neutron curves). Clean digital tools have small local noise, so real glitches sit
# at hundreds of sigmas. Cost: small spikes on a noisy curve are not reported.
SPIKE_WINDOW = 11       # samples in the rolling median window (odd), ~1.7 m at 0.1524 m
SPIKE_K = 30.0          # local robust sigmas from the rolling median
SPIKE_MAX_WIDTH = 2     # wider excursions are beds or steps, not spikes
SPIKE_FLANK_FRACTION = 1 / 3  # neighbours must sit within 1/3 of the peak's excursion
MAD_TO_SIGMA = 1.4826   # MAD x 1.4826 = standard deviation for Gaussian noise
# Resistivity and conductivity span decades, so their spikes are judged on log10.
CONDUCTIVITY_UNITS = {"MM/M", "MMHO/M", "MS/M"}

# --- out-of-bounds merging -----------------------------------------------------------------
BOUNDS_MERGE_GAP = 5    # out-of-range samples closer than this are reported as one interval

# --- physical bounds by curve family ---------------------------------------------------------
# family: (mnemonic pattern, units that identify the family on their own, {unit: (lo, hi)})
# Units are compared upper case without spaces or dots. lo/hi None = no limit.
# Bounds are applied only when the curve unit is one listed for the family: a value
# cannot be judged against a range in a unit we do not know.
GAPI = {"GAPI", "API", "GAPIUNITS"}
OHMM = {"OHMM", "OHM-M", "OHMMETER", "OHMMETRE", "OHM/M"}
FAMILIES = {
    # Gamma ray: natural radioactivity, cannot be negative; > 1000 gAPI is beyond any
    # sedimentary or granitic rock (hot shales reach a few hundred).
    "gamma_ray": (r"^(GR|SGR|CGR|HSGR|HCGR|ECGR|GRC|GRD|GRS)(_\w+)?$", GAPI,
                  {u: (0.0, 1000.0) for u in GAPI}),
    # Resistivity: must be strictly positive (0 or negative is a processing artefact).
    # No upper bound here; tool limits are caught by the saturation check.
    "resistivity": (r"^(RES\w*|ILD|ILM|LLD|LLS|MSFL|RXO\w*|RT|RD|RS|AT\d0|AHT\d0|HDRS|HMRS"
                    r"|TBIT\d0|RLA\d|SFL\w*|RMUD|RM|RMF|RMC)$", OHMM,
                    {u: (0.0, None) for u in OHMM}),
    # Neutron porosity: -0.15 to 0.60 v/v. Slightly negative values occur in dense, low-
    # hydrogen rock after matrix correction; above 0.60 is not a rock porosity.
    "neutron": (r"^(NPHI|TNPH|NPOR|CN|CNC|CNCF|NPL|NPSS|NPLS|NPHS|PHIN|APLC)(_\w+)?$", set(),
                {"V/V": (-0.15, 0.6), "DEC": (-0.15, 0.6), "FRAC": (-0.15, 0.6),
                 "M3/M3": (-0.15, 0.6), "%": (-15.0, 60.0), "PU": (-15.0, 60.0)}),
    # Bulk density: 1.0 g/cc (water) to 3.2 g/cc (above anhydrite 2.98 and most heavy
    # minerals in logs); outside means pad off the wall or bad calibration.
    "bulk_density": (r"^(RHOB|RHOZ|RHO8|DEN|DENB|ZDEN|HDEN)$", set(),
                     {u: (1.0, 3.2) for u in ("G/CC", "G/CM3", "GM/CC", "G/C3", "GRAM/CC")}),
    # Compressional sonic slowness: 40 us/ft (faster than dolomite matrix ~43.5, the fastest
    # common rock) to 240 us/ft (slower than mud/water ~189-200). Shear (DTS, DTSM) is
    # excluded because soft-rock shear slowness legitimately exceeds 240.
    "sonic": (r"^(DT|DTC|DTCO|DT4P|DTL|DT24|AC|DTCO_\w+)$", set(),
              {u: (40.0, 240.0) for u in ("US/F", "US/FT", "USEC/FT", "US/FOOT", "USEC/F")}),
}
LOG_SCALE_FAMILIES = {"resistivity"}  # spikes are judged on log10 of these


@dataclass(frozen=True)
class Finding:
    check: str
    severity: str             # error | warning | info
    curve: str | None         # None for whole-file findings
    top_m: float | None
    base_m: float | None
    count: int                # samples (or steps) involved
    message: str
    evidence: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def curve_family(mnemonic: str, unit: str | None) -> str | None:
    """Family from the mnemonic, or from the unit when the unit alone is unambiguous."""
    m, u = mnemonic.upper(), _norm(unit)
    for name, (pattern, own_units, _) in FAMILIES.items():
        if re.match(pattern, m) or u in own_units:
            return name
    return None


def _runs(mask: np.ndarray, max_gap: int = 0) -> list[tuple[int, int]]:
    """(start, end) inclusive index pairs of True runs; runs closer than max_gap merge."""
    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return []
    breaks = np.flatnonzero(np.diff(idx) > max_gap + 1)
    starts = np.r_[idx[0], idx[breaks + 1]]
    ends = np.r_[idx[breaks], idx[-1]]
    return list(zip(starts.tolist(), ends.tolist()))


def _interval(depth: np.ndarray, s: int, e: int) -> tuple[float, float]:
    seg = depth[s:e + 1]
    return round(float(np.nanmin(seg)), 3), round(float(np.nanmax(seg)), 3)


def _fmt(top: float | None, base: float | None) -> str:
    return "" if top is None else f"{top:.2f}-{base:.2f} m"


def _rolling_nanmedian(x: np.ndarray, window: int) -> np.ndarray:
    half = window // 2
    padded = np.pad(x, half, constant_values=np.nan)
    windows = np.lib.stride_tricks.sliding_window_view(padded, window)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # all-NaN windows give NaN, fine
        return np.nanmedian(windows, axis=1)


# --- depth checks -----------------------------------------------------------------------------

def _depth_checks(log: WellLog) -> list[Finding]:
    out: list[Finding] = []
    dm, depth = log.depth_mnemonic, log.depth_m
    top, base = (round(float(np.nanmin(depth)), 3), round(float(np.nanmax(depth)), 3))

    if log.depth_unit_source is None:
        out.append(Finding("depth_unit", "error", dm, top, base, depth.size,
                           "Depth unit missing or not recognised: intervals are in raw file "
                           "units, not metres", {"header_units": log.depth_unit_header}))
    kinds = {("ft" if _norm(u) in FEET else "m" if _norm(u) in METRES else _norm(u))
             for u in log.depth_unit_header.values() if u}
    if len(kinds) > 1:
        out.append(Finding("depth_unit", "warning", dm, top, base, depth.size,
                           "Header mixes depth units: " + ", ".join(
                               f"{k} {v}" for k, v in log.depth_unit_header.items() if v),
                           {"header_units": log.depth_unit_header}))
    if log.depth_reference == "unknown":
        out.append(Finding("depth_reference", "warning", None, None, None, 0,
                           ("Depth reference (KB/RT/GL/MSL) not stated in the header"
                            if not log.depth_reference_raw else
                            f"Depth reference '{log.depth_reference_raw}' not recognised"),
                           {"header_value": log.depth_reference_raw}))
    if log.depth_type == "unknown":
        out.append(Finding("depth_type", "info", dm, None, None, 0,
                           "Depth curve does not say whether it is MD or TVD", {}))

    d = np.diff(depth)
    if d.size == 0:
        return out
    if np.all(d < 0):
        out.append(Finding("depth_order", "info", dm, top, base, d.size,
                           "Depth stored in decreasing order (logged up); checks use it as is",
                           {}))
        d = -d
    else:
        for s, e in _runs(~(d > 0)):
            t, b = _interval(depth, s, e + 1)
            out.append(Finding("depth_order", "error", dm, t, b, e - s + 1,
                               f"Depth not strictly increasing at {_fmt(t, b)} "
                               f"({e - s + 1} steps go up or repeat)",
                               {"depths": [round(float(v), 3) for v in depth[s:e + 2][:10]]}))

    pos = d[d > 0]
    if pos.size == 0:
        return out
    step = float(np.median(pos))
    if log.step_header_m and abs(abs(log.step_header_m) - step) > STEP_TOLERANCE * step:
        out.append(Finding("depth_step", "warning", dm, top, base, 0,
                           f"Header STEP {abs(log.step_header_m):.4f} m but data step is "
                           f"{step:.4f} m", {"header_step_m": log.step_header_m,
                                             "data_step_m": step}))
    for i in np.flatnonzero(d > GAP_FACTOR * step):
        t, b = _interval(depth, i, i + 1)
        missing = int(round(d[i] / step)) - 1
        out.append(Finding("depth_gap", "warning", dm, t, b, missing,
                           f"Depth jumps {d[i]:.3f} m at {_fmt(t, b)} (~{missing} samples "
                           f"missing at the {step:.4f} m step)", {"step_m": step,
                                                                  "jump_m": float(d[i])}))
    irregular = (d > 0) & (d <= GAP_FACTOR * step) & (np.abs(d - step) > STEP_TOLERANCE * step)
    for s, e in _runs(irregular):
        t, b = _interval(depth, s, e + 1)
        out.append(Finding("irregular_step", "warning", dm, t, b, e - s + 1,
                           f"Step differs from {step:.4f} m by more than "
                           f"{STEP_TOLERANCE:.0%} at {_fmt(t, b)}",
                           {"steps_m": [round(float(v), 4) for v in d[s:e + 1][:10]]}))
    return out


# --- curve checks -----------------------------------------------------------------------------

def _null_runs(name: str, v: np.ndarray, depth: np.ndarray) -> list[Finding]:
    nan = np.isnan(v)
    if nan.all():
        return [Finding("null_run", "error", name, *_interval(depth, 0, v.size - 1), v.size,
                        "Curve is entirely null", {})]
    out = []
    for s, e in _runs(nan):
        t, b = _interval(depth, s, e)
        edge = s == 0 or e == v.size - 1
        where = "at the top of the curve" if s == 0 else (
            "at the bottom of the curve" if e == v.size - 1 else "inside the curve")
        out.append(Finding("null_run", "info" if edge else "warning", name, t, b, e - s + 1,
                           f"{e - s + 1} null samples {where} ({_fmt(t, b)})",
                           {"edge": edge}))
    return out


def _bounds(name: str, unit: str | None, family: str | None, v: np.ndarray,
            depth: np.ndarray) -> list[Finding]:
    if family is None:
        return []
    limits = FAMILIES[family][2].get(_norm(unit))
    if limits is None:
        return []
    lo, hi = limits
    with np.errstate(invalid="ignore"):
        if family == "resistivity":
            bad = v <= lo  # resistivity must be strictly positive
        else:
            bad = (v < lo) | (v > hi)
    out = []
    for s, e in _runs(bad & ~np.isnan(v), BOUNDS_MERGE_GAP):
        t, b = _interval(depth, s, e)
        seg = v[s:e + 1][bad[s:e + 1]]
        rng = f"> {lo:g}" if hi is None else f"{lo:g} to {hi:g}"
        out.append(Finding("out_of_bounds", "warning", name, t, b, int(seg.size),
                           f"{seg.size} values outside {family} range {rng} {unit} "
                           f"(min {np.min(seg):g}, max {np.max(seg):g}) at {_fmt(t, b)}",
                           {"family": family, "lo": lo, "hi": hi, "unit": unit,
                            "min": float(np.min(seg)), "max": float(np.max(seg))}))
    return out


def _saturation_and_flatline(name: str, unit: str | None, v: np.ndarray,
                             depth: np.ndarray) -> tuple[list[Finding], np.ndarray]:
    """Returns findings and the mask of samples stuck at a curve limit."""
    out: list[Finding] = []
    finite = ~np.isnan(v)
    saturated = np.zeros(v.size, dtype=bool)
    if not finite.any():
        return out, saturated
    # Saturation: the curve sits at its own maximum (or minimum, e.g. a conductivity floor)
    # for SAT_MIN_RUN samples in a row somewhere. All samples at that value are counted.
    for label, value in (("maximum", float(np.nanmax(v))), ("minimum", float(np.nanmin(v)))):
        at = finite & (v == value)
        runs = _runs(at)
        longest = max(e - s + 1 for s, e in runs)
        if longest < SAT_MIN_RUN or saturated[at].any():
            continue
        saturated |= at
        n, idx = int(at.sum()), np.flatnonzero(at)
        frac = n / int(finite.sum())
        t, b = _interval(depth, idx[0], idx[-1])
        out.append(Finding("saturation", "warning", name, t, b, n,
                           f"Stuck at its {label} {value:g} {unit or ''} in {n} samples "
                           f"({frac:.0%} of valid data, {len(runs)} runs) between "
                           f"{_fmt(t, b)}: likely tool or processing limit",
                           {"value": value, "limit": label, "fraction": round(frac, 4),
                            "runs": len(runs), "longest_run": longest}))
    # flatline: runs of one identical value, excluding samples at a saturated limit
    new_value = np.r_[True, v[1:] != v[:-1]]   # True where a new run of values starts
    starts = np.flatnonzero(new_value)
    ends = np.r_[starts[1:] - 1, v.size - 1]
    for s, e in zip(starts.tolist(), ends.tolist()):
        n = e - s + 1
        if n >= FLAT_MIN_RUN and finite[s] and not saturated[s]:
            t, b = _interval(depth, s, e)
            out.append(Finding("flatline", "warning", name, t, b, n,
                               f"Value {v[s]:g} repeated {n} samples at {_fmt(t, b)}",
                               {"value": float(v[s])}))
    return out, saturated


def _spikes(name: str, unit: str | None, family: str | None, v: np.ndarray,
            depth: np.ndarray, exclude: np.ndarray) -> list[Finding]:
    x = np.array(v, dtype=float)  # private copy: the input is never touched
    x[exclude] = np.nan           # samples at a saturated maximum are not spikes
    log_scale = family in LOG_SCALE_FAMILIES or _norm(unit) in CONDUCTIVITY_UNITS
    if log_scale:
        with np.errstate(invalid="ignore", divide="ignore"):
            x = np.where(x > 0, np.log10(x), np.nan)
    if np.count_nonzero(~np.isnan(x)) < SPIKE_WINDOW:
        return []
    med = _rolling_nanmedian(x, SPIKE_WINDOW)
    resid = np.abs(x - med)
    # local sigma, floored at the curve's typical deviation so flat stretches don't explode
    sigma = MAD_TO_SIGMA * np.fmax(_rolling_nanmedian(resid, SPIKE_WINDOW),
                                   np.nanmedian(resid))
    with np.errstate(invalid="ignore"):
        flagged = (resid > SPIKE_K * sigma) & (sigma > 0)
    out = []
    for s, e in _runs(flagged):
        if e - s + 1 > SPIKE_MAX_WIDTH or s == 0 or e == x.size - 1:
            continue
        peak = s + int(np.nanargmax(resid[s:e + 1]))
        flanks = resid[[s - 1, e + 1]]
        # abrupt in and out: both neighbours valid and back near the median. A ramp
        # (bed boundary, fracture seen by several tools, edge of a saturated zone) is not a spike.
        if np.isnan(flanks).any() or (flanks > SPIKE_FLANK_FRACTION * resid[peak]).any():
            continue
        t, b = _interval(depth, s, e)
        baseline = 10 ** med[peak] if log_scale else med[peak]
        out.append(Finding("spike", "warning", name, t, b, e - s + 1,
                           f"Spike to {v[peak]:g} against local median {baseline:.4g} "
                           f"at {_fmt(t, b)}",
                           {"value": float(v[peak]), "local_median": float(baseline),
                            "robust_sigmas": round(float(resid[peak] / sigma[peak]), 1),
                            "log10": log_scale}))
    return out


def run_qc(log: WellLog) -> list[Finding]:
    """Run every check. Reads the log only; returns findings sorted by severity."""
    findings = _depth_checks(log)
    depth = log.depth_m
    for name, curve in log.curves.items():
        v = curve.values
        family = curve_family(name, curve.unit)
        findings += _null_runs(name, v, depth)
        if curve.unit is None:
            findings.append(Finding("missing_unit", "warning", name, None, None, 0,
                                    "Unit is blank in the header; values cannot be checked "
                                    "against physical bounds", {"family": family}))
        findings += _bounds(name, curve.unit, family, v, depth)
        sat_flat, saturated = _saturation_and_flatline(name, curve.unit, v, depth)
        findings += sat_flat
        findings += _spikes(name, curve.unit, family, v, depth, saturated)
    order = {s: i for i, s in enumerate(SEVERITIES)}
    return sorted(findings, key=lambda f: (order[f.severity], f.curve or "",
                                           f.top_m if f.top_m is not None else -1e9))
