"""DTS flow-zone detection against a stated geothermal baseline, plus a DAS event detector.

Rule of the module: a zone is only reported as a temperature departure from a baseline that was
fitted on a STATED quiet interval, in a STATED depth reference (MD or TVD), and every zone carries
its depth interval and the observation that would prove it wrong. The module never picks the
baseline for you; fit_baseline() needs the interval and the depth reference.

Axis convention (the waterfall viewer's): a waterfall is a matrix of shape (n_depth, n_time),
row i = depth[i], column j = time[j]. check_waterfall() raises AxisOrderError when the matrix looks
transposed, so a depth x time mix-up fails loudly instead of producing a plausible wrong picture.

Units: depth in m, temperature in degC, gradient in degC/km. Convert before calling.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

# --- thresholds, each with its reason -------------------------------------------------------
MIN_FIT_POINTS = 10        # a line through fewer samples says nothing about its own scatter
THRESHOLD_SIGMA = 5.0      # a departure must exceed 5 x the baseline fit's residual sd
MIN_DEPARTURE_C = 0.5      # and 0.5 degC: DTS noise floor is of the order of 0.1-0.3 degC
MIN_THICKNESS_M = 4.0      # shorter than 2 samples at 2 m is a spike, not a zone
MAX_RESIDUAL_SD_C = 1.0    # a "quiet" interval whose scatter around a line exceeds this is not quiet

DEPTH_REFS = ("MD", "TVD")


class AxisOrderError(ValueError):
    """The matrix is not (n_depth, n_time) for the axes given."""


class BaselineError(ValueError):
    """The stated baseline interval cannot support a geothermal line."""


@dataclass(frozen=True)
class BaselineFit:
    gradient_c_per_km: float
    intercept_c: float          # temperature at depth 0 of the stated reference
    interval_m: tuple[float, float]
    depth_ref: str
    residual_sd_c: float
    n: int

    def at(self, depth_m):
        return self.intercept_c + self.gradient_c_per_km / 1000.0 * np.asarray(depth_m, dtype=float)

    def describe(self) -> str:
        a, b = self.interval_m
        return (f"{self.intercept_c:.2f} degC + {self.gradient_c_per_km:.2f} degC/km x {self.depth_ref}, "
                f"fitted on {a:g}-{b:g} m {self.depth_ref} (n={self.n}, residual sd {self.residual_sd_c:.2f} degC)")


@dataclass(frozen=True)
class Zone:
    top_m: float
    bottom_m: float
    depth_ref: str
    peak_departure_c: float     # signed: observed - baseline at the largest |departure|
    peak_depth_m: float
    baseline: str               # BaselineFit.describe()
    falsifier: str              # the observation that would prove the zone wrong

    def as_dict(self) -> dict:
        return asdict(self)


def check_waterfall(values, depth, time) -> np.ndarray:
    """Return values as a float array after asserting shape == (len(depth), len(time)).

    Also asserts that both axes are strictly monotonic. A swapped call has
    values.shape == (len(time), len(depth)) and is reported as transposed.
    """
    v = np.asarray(values, dtype=float)
    d = np.asarray(depth, dtype=float)
    t = np.asarray(time, dtype=float)
    if v.ndim != 2:
        raise AxisOrderError(f"waterfall must be 2-D, got {v.ndim}-D")
    if v.shape != (d.size, t.size):
        hint = " (looks transposed: pass values.T or swap depth and time)" if v.shape == (t.size, d.size) else ""
        raise AxisOrderError(f"values shape {v.shape} != (n_depth, n_time) = ({d.size}, {t.size}){hint}")
    for name, ax in (("depth", d), ("time", t)):
        dd = np.diff(ax)
        if not (np.all(dd > 0) or np.all(dd < 0)):
            raise AxisOrderError(f"{name} axis is not strictly monotonic")
    return v


def fit_baseline(depth, temp, interval, depth_ref: str) -> BaselineFit:
    """Least-squares line T = a + g z on a stated interval of ONE profile.

    interval = (top, bottom) in m, in the same reference as depth. NaNs are ignored.
    Raises BaselineError when the interval has too few points or is too scattered to be quiet.
    """
    if depth_ref not in DEPTH_REFS:
        raise ValueError(f"depth_ref must be one of {DEPTH_REFS}, got {depth_ref!r}")
    z = np.asarray(depth, dtype=float)
    T = np.asarray(temp, dtype=float)
    if z.ndim != 1 or z.shape != T.shape:
        raise AxisOrderError(f"depth {z.shape} and temperature {T.shape} must be 1-D and the same length")
    if not np.all(np.diff(z) > 0):
        raise AxisOrderError("depth must be strictly increasing")
    top, bot = interval
    sel = (z >= top) & (z <= bot) & np.isfinite(T)
    if sel.sum() < MIN_FIT_POINTS:
        raise BaselineError(f"only {int(sel.sum())} valid samples in {top:g}-{bot:g} m (need {MIN_FIT_POINTS})")
    g, a = np.polyfit(z[sel], T[sel], 1)
    sd = float(np.std(T[sel] - (a + g * z[sel])))
    if sd > MAX_RESIDUAL_SD_C:
        raise BaselineError(f"residual sd {sd:.2f} degC on {top:g}-{bot:g} m exceeds {MAX_RESIDUAL_SD_C} degC: "
                            "the interval is not a quiet, linear stretch")
    return BaselineFit(float(g * 1000.0), float(a), (float(top), float(bot)), depth_ref, sd, int(sel.sum()))


def find_zones(depth, temp, fit: BaselineFit, depth_ref: str, apply_range) -> list[Zone]:
    """Zones where temp departs from the baseline, inside the stated apply_range (top, bottom) in m.

    A sample departs when |T - baseline| > max(THRESHOLD_SIGMA x fit.residual_sd_c, MIN_DEPARTURE_C).
    Consecutive departing samples of the same sign make one zone; zones thinner than MIN_THICKNESS_M
    are dropped. Nothing outside apply_range is ever reported.
    """
    if depth_ref != fit.depth_ref:
        raise AxisOrderError(f"profile is in {depth_ref} but the baseline was fitted in {fit.depth_ref}")
    z = np.asarray(depth, dtype=float)
    T = np.asarray(temp, dtype=float)
    if z.ndim != 1 or z.shape != T.shape:
        raise AxisOrderError(f"depth {z.shape} and temperature {T.shape} must be 1-D and the same length")
    thr = max(THRESHOLD_SIGMA * fit.residual_sd_c, MIN_DEPARTURE_C)
    dep = T - fit.at(z)
    inside = (z >= apply_range[0]) & (z <= apply_range[1]) & np.isfinite(dep)
    zones: list[Zone] = []
    for mask in (inside & (dep < -thr), inside & (dep > thr)):
        i = 0
        while i < z.size:
            if not mask[i]:
                i += 1
                continue
            j = i
            while j + 1 < z.size and mask[j + 1]:
                j += 1
            if z[j] - z[i] >= MIN_THICKNESS_M:
                k = i + int(np.argmax(np.abs(dep[i:j + 1])))
                zones.append(Zone(float(z[i]), float(z[j]), depth_ref, float(dep[k]), float(z[k]),
                                  fit.describe(), _falsifier(z[i], z[j], thr, depth_ref)))
            i = j + 1
    return sorted(zones, key=lambda q: q.top_m)


def _falsifier(top, bot, thr, ref) -> str:
    return (f"Wrong if a trace recorded before the event shows the same departure at {top:g}-{bot:g} m {ref} "
            f"(then it is geology or fibre, not flow), or if the departure stays within +/-{thr:.1f} degC "
            f"once the baseline is refitted on a different quiet interval.")


def confirm_zones(zones: list[Zone], depth, pre_event_temp, fit: BaselineFit) -> list[tuple[Zone, bool]]:
    """Apply each zone's own falsifier: keep it (True) only if the pre-event trace does NOT show a
    departure of at least half the zone's peak, with the same sign, anywhere inside the zone."""
    z = np.asarray(depth, dtype=float)
    dep = np.asarray(pre_event_temp, dtype=float) - fit.at(z)
    out = []
    for q in zones:
        pre = dep[(z >= q.top_m) & (z <= q.bottom_m) & np.isfinite(dep)]
        sign = 1.0 if q.peak_departure_c > 0 else -1.0
        same = pre.size > 0 and float(np.max(sign * pre)) >= 0.5 * abs(q.peak_departure_c)
        out.append((q, not same))
    return out


def detect_das_events(energy, depth, time, *, k: float = 6.0, min_channels: int = 3):
    """Events in a DAS energy matrix (n_depth, n_time): cells above median + k x MAD of their own
    channel, grouped into events that span >= min_channels adjacent channels in one time step.
    Returns a list of dicts {time, top_m, bottom_m, peak}. The matrix orientation is asserted."""
    e = check_waterfall(energy, depth, time)
    d = np.asarray(depth, dtype=float)
    t = np.asarray(time, dtype=float)
    med = np.nanmedian(e, axis=1, keepdims=True)
    mad = np.nanmedian(np.abs(e - med), axis=1, keepdims=True) * 1.4826 + 1e-12
    hit = (e - med) / mad > k
    events = []
    for j in range(t.size):
        col = hit[:, j]
        i = 0
        while i < d.size:
            if not col[i]:
                i += 1
                continue
            m = i
            while m + 1 < d.size and col[m + 1]:
                m += 1
            if m - i + 1 >= min_channels:
                events.append({"time": float(t[j]), "top_m": float(d[i]), "bottom_m": float(d[m]),
                               "peak": float(e[i:m + 1, j].max())})
            i = m + 1
    return events
