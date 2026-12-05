"""Kick early warning, grown in layers (lab 3.2): threshold -> rolling statistics -> simple ML.

Input is 10 s drilling data in SI units: flow in / flow out (m3/min), active pit volume (m3), standpipe
pressure (kPa), ROP (m/h). Every detector is causal (it only looks backwards), so the alarm times it
reports are the ones a rig-site display would have shown.

Order of work, same as the lesson:
  1. `connection_mask`: pumps off and the minutes after them are NOT drilling. Flowback at a connection
     (flow out > flow in with the pumps off) and the pit drop when pumps come back are normal.
  2. `threshold_alarm`: smoothed flow imbalance above a fixed limit, sustained, outside the mask.
  3. `cusum_alarm`: the same signal as a robust z-score against the well's own recent baseline, accumulated.
  4. `NoveltyModel`: a Gaussian model of "normal drilling" fitted on training wells, scored by
     Mahalanobis distance. No kick labels are needed to fit it.
  5. `evaluate`: the engineering numbers first (false alarms per 12 h tour, lead time in minutes),
     then accuracy-style counts. `tune_threshold` picks the most sensitive setting whose false-alarm rate
     stays inside the limit with 95 % confidence, on validation wells only. Test wells are read once, at the end.

Lead time is measured against the moment the crew itself reacted (`detected` in the truth record), in
minutes: positive means the alarm came before the crew. The data are synthetic (synthwell); see the lab.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

STEP_S = 10.0
TOUR_H = 12.0

FLOW_IN, FLOW_OUT, PIT, SPP, ROP = "flow_in_m3_min", "flow_out_m3_min", "pit_volume_m3", "spp_kpa", "rop_m_h"


@dataclass
class Well:
    """One well's 10 s series (numpy arrays) and, if known, the kick truth as seconds from the first sample."""
    well_id: str
    data: dict[str, np.ndarray]
    truth: dict[str, float] | None = None  # onset, detected, shut_in, back_to_drilling (seconds)
    step_s: float = STEP_S

    def __len__(self) -> int:
        return len(self.data[FLOW_IN])

    @property
    def hours(self) -> float:
        return len(self) * self.step_s / 3600.0


def load_well(folder: str | Path, well_id: str | None = None) -> Well:
    """Read `SW-1_drilling_10s.parquet` and `planted_defects.yaml` written by `synthwell generate`.

    Needs pyarrow and pyyaml (not imported at module load, so the detectors only need numpy).
    """
    import pyarrow.parquet as pq
    import yaml

    folder = Path(folder)
    table = pq.read_table(folder / "SW-1_drilling_10s.parquet")
    t = np.asarray(table.column("time_utc").to_numpy(zero_copy_only=False), dtype="datetime64[s]")
    data = {c: np.asarray(table.column(c).to_numpy(zero_copy_only=False), dtype=float)
            for c in (FLOW_IN, FLOW_OUT, PIT, SPP, ROP)}
    planted = yaml.safe_load((folder / "planted_defects.yaml").read_text(encoding="utf-8"))
    kick = _find_key(planted, "kick")

    def sec(key: str) -> float:
        return float((np.datetime64(str(kick[key]).rstrip("Z"), "s") - t[0]) / np.timedelta64(1, "s"))

    truth = {"onset": sec("onset_utc"), "detected": sec("detected_utc"), "shut_in": sec("shut_in_start_utc"),
             "back_to_drilling": sec("back_to_drilling_utc")}
    return Well(well_id or folder.name, data, truth)


def _find_key(obj, key: str):
    """planted_defects.yaml nests the events; find the dict called `key` wherever it sits."""
    if isinstance(obj, dict):
        if key in obj and isinstance(obj[key], dict):
            return obj[key]
        for v in obj.values():
            found = _find_key(v, key)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = _find_key(v, key)
            if found is not None:
                return found
    return None


# ---- signal helpers (all causal) ------------------------------------------------------------------------

def rolling_mean(x: np.ndarray, n: int, min_count: int) -> np.ndarray:
    """Trailing mean over n samples ignoring NaN; NaN where fewer than `min_count` valid samples."""
    ok = np.isfinite(x)
    c = np.concatenate([[0.0], np.cumsum(np.where(ok, x, 0.0))])
    k = np.concatenate([[0], np.cumsum(ok)])
    idx = np.arange(len(x))
    lo = np.maximum(idx + 1 - n, 0)
    cnt = k[idx + 1] - k[lo]
    with np.errstate(invalid="ignore", divide="ignore"):
        out = (c[idx + 1] - c[lo]) / cnt
    return np.where(cnt >= min_count, out, np.nan)


def lagged(x: np.ndarray, n: int) -> np.ndarray:
    """x shifted n samples into the future (value n samples ago); NaN at the start."""
    out = np.full(len(x), np.nan)
    if n < len(x):
        out[n:] = x[:-n] if n else x
    return out


def rolling_median_mad(x: np.ndarray, n: int, min_count: int, skip: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Trailing median and MAD-based sigma over the n samples that END `skip` samples ago (NaN ignored).

    `skip` keeps the very latest samples (a developing kick) out of their own baseline.
    """
    x = np.asarray(x, dtype=float)
    pad = np.concatenate([np.full(n + skip, np.nan), x])
    win = np.lib.stride_tricks.sliding_window_view(pad, n)[: len(x)]  # row i = x[i-skip-n : i-skip]
    enough = np.isfinite(win).sum(axis=1) >= min_count
    med = np.full(len(x), np.nan)
    sig = np.full(len(x), np.nan)
    if enough.any():
        w = win[enough]
        m = np.nanmedian(w, axis=1)
        med[enough] = m
        sig[enough] = 1.4826 * np.nanmedian(np.abs(w - m[:, None]), axis=1)
    return med, sig


def connection_mask(flow_in: np.ndarray, hold_s: float = 120.0, step_s: float = STEP_S) -> np.ndarray:
    """True while the pumps are not steady, plus `hold_s` after they are back.

    Pumps are steady when flow in is above 90 % of the well's own pumps-on level (median of the samples
    above half the maximum). At a connection flow out stays above flow in for ~2 min after the pumps stop
    (flowback) and falls below it for ~1.5 min after they restart, so a flow-imbalance detector must be
    silent for both.
    """
    nominal = np.median(flow_in[flow_in > 0.5 * np.nanmax(flow_in)])
    steady = flow_in > 0.9 * nominal
    mask = ~steady
    hold = int(round(hold_s / step_s))
    out = mask.copy()
    last_off = -10**9
    for i, m in enumerate(mask):
        if m:
            last_off = i
        elif i - last_off <= hold:
            out[i] = True
    return out


@dataclass
class Features:
    """Everything the layers read, computed once per well. NaN means 'not drilling' or 'not enough history'."""
    mask: np.ndarray
    dq: np.ndarray          # flow out - flow in, m3/min, NaN inside the mask
    dq60: np.ndarray        # 60 s trailing mean of dq
    dq_slope: np.ndarray    # dq60 now minus dq60 two minutes ago, m3/min
    pit_trend: np.ndarray   # pit volume change over 3 min, m3 (NaN inside the mask)
    spp_dev: np.ndarray     # standpipe pressure minus its 30 min median, MPa
    rop_ratio: np.ndarray   # 60 s ROP over its 30 min median
    z: np.ndarray = field(default_factory=lambda: np.zeros(0))  # robust z-score of dq60 vs the well's baseline

    def matrix(self) -> np.ndarray:
        return np.column_stack([self.dq60, self.dq_slope, self.pit_trend, self.spp_dev, self.rop_ratio])


def make_features(well: Well, mask_hold_s: float = 120.0) -> Features:
    s = well.step_s
    d = well.data
    mask = connection_mask(d[FLOW_IN], mask_hold_s, s)
    dq = np.where(mask, np.nan, d[FLOW_OUT] - d[FLOW_IN])
    n60 = int(round(60 / s))
    dq60 = rolling_mean(dq, n60, 4)
    dq_slope = dq60 - lagged(dq60, int(round(120 / s)))
    pit = np.where(mask, np.nan, d[PIT])
    pit_trend = pit - lagged(pit, int(round(180 / s)))
    n30 = int(round(1800 / s))
    spp_med, _ = rolling_median_mad(np.where(mask, np.nan, d[SPP]), n30, 30, skip=int(round(300 / s)))
    spp_dev = (rolling_mean(np.where(mask, np.nan, d[SPP]), n60, 4) - spp_med) / 1000.0
    rop = np.where(mask, np.nan, d[ROP])
    rop_med, _ = rolling_median_mad(rop, n30, 30, skip=int(round(300 / s)))
    rop_ratio = rolling_mean(rop, n60, 4) / rop_med
    # robust baseline of dq60: median/MAD of the previous 30 min, leaving out the last 5 min
    med, sig = rolling_median_mad(dq60, n30, 60, skip=int(round(300 / s)))
    sig = np.maximum(sig, 0.004)  # floor: the flow meters' own noise is ~0.012 m3/min per sample
    z = (dq60 - med) / sig
    return Features(mask, dq, dq60, dq_slope, pit_trend, spp_dev, rop_ratio, z)


# ---- layer 0: the naive version (what the planted mistake looks like) -------------------------------------

def naive_alarm(well: Well, limit: float = 0.10) -> np.ndarray:
    """Flow imbalance above `limit` m3/min for 30 s, with NO connection mask. Kept to show what it costs."""
    dq = well.data[FLOW_OUT] - well.data[FLOW_IN]
    return _sustained(rolling_mean(dq, 3, 3) > limit, 3)


# ---- layer 1: threshold ---------------------------------------------------------------------------------

def _sustained(flag: np.ndarray, n: int) -> np.ndarray:
    """True where `flag` has been True for the last n samples."""
    flag = np.asarray(flag, dtype=bool)
    return rolling_mean(flag.astype(float), n, n) >= 1.0


def threshold_alarm(feat: Features, limit: float = 0.10, sustain_s: float = 60.0, step_s: float = STEP_S) -> np.ndarray:
    """Layer 1: 60 s mean flow imbalance above `limit` m3/min for `sustain_s`, outside connections."""
    flag = np.nan_to_num(feat.dq60, nan=-1.0) > limit
    return _sustained(flag, int(round(sustain_s / step_s)))


# ---- layer 2: rolling statistics --------------------------------------------------------------------------

def cusum_alarm(feat: Features, k: float = 1.0, h: float = 12.0) -> np.ndarray:
    """Layer 2: one-sided CUSUM on the robust z-score of the flow imbalance.

    S grows while z stays above k (k z-units of slack per sample) and is reset inside connections and whenever
    the evidence is missing. Alarm when S > h.
    """
    out = np.zeros(len(feat.z), dtype=bool)
    s = 0.0
    for i, z in enumerate(feat.z):
        if not np.isfinite(z):
            s = 0.0
            continue
        s = max(0.0, s + z - k)
        out[i] = s > h
    return out


# ---- layer 3: simple ML (unsupervised novelty) ------------------------------------------------------------

class NoveltyModel:
    """Gaussian model of normal drilling; the score is the Mahalanobis distance squared.

    Fit on rows from training wells that are drilling (outside the mask) and outside the kick response.
    Covariance is shrunk toward its diagonal so a few correlated features do not make it singular.
    """

    def __init__(self, shrink: float = 0.1):
        self.shrink = shrink
        self.mean: np.ndarray | None = None
        self.prec: np.ndarray | None = None

    def fit(self, wells: list[Well], feats: list[Features]) -> "NoveltyModel":
        rows = []
        for w, f in zip(wells, feats):
            x = f.matrix()
            keep = np.isfinite(x).all(axis=1)
            if w.truth:
                t = np.arange(len(w)) * w.step_s
                keep &= ~((t >= w.truth["onset"] - 600) & (t <= w.truth["back_to_drilling"]))
            rows.append(x[keep])
        x = np.vstack(rows)
        self.mean = x.mean(axis=0)
        cov = np.cov(x, rowvar=False)
        cov = (1 - self.shrink) * cov + self.shrink * np.diag(np.diag(cov))
        self.prec = np.linalg.inv(cov)
        return self

    def score(self, feat: Features) -> np.ndarray:
        x = feat.matrix() - self.mean
        d2 = np.einsum("ij,jk,ik->i", x, self.prec, x)
        return np.where(np.isfinite(x).all(axis=1), d2, np.nan)


def novelty_alarm(model: NoveltyModel, feat: Features, limit: float, sustain_s: float = 60.0,
                  step_s: float = STEP_S) -> np.ndarray:
    """Layer 3: Mahalanobis distance squared above `limit` for `sustain_s`. Flow imbalance must also be positive."""
    flag = np.nan_to_num(model.score(feat), nan=0.0) > limit
    flag &= np.nan_to_num(feat.dq60, nan=-1.0) > 0.0
    return _sustained(flag, int(round(sustain_s / step_s)))


# ---- evaluation: engineering numbers first -----------------------------------------------------------------

def alarm_starts(flag: np.ndarray, merge_s: float = 300.0, step_s: float = STEP_S) -> list[int]:
    """Start index of each alarm. Flag runs closer than `merge_s` count as one alarm (one siren, not twenty)."""
    gap = int(round(merge_s / step_s))
    starts, last = [], -10**9
    for i in np.flatnonzero(flag):
        if i - last > gap:
            starts.append(int(i))
        last = i
    return starts


def evaluate(well: Well, flag: np.ndarray, merge_s: float = 300.0) -> dict:
    """False alarms, monitored hours and lead time for one well.

    Alarms that start between the kick onset and the return to drilling belong to the kick, not to the
    false-alarm count, and that response period is taken out of the monitored hours. The kick is detected
    if the alarm is on at any sample in [onset, shut-in]; lead time (min) = crew detection - first such
    sample, delay = that sample - onset, and the pit gain then is the influx the crew would shut in on.
    A miss has lead None.
    """
    s = well.step_s
    starts = alarm_starts(flag, merge_s, s)
    out = {"well": well.well_id, "hours": well.hours, "alarms": len(starts), "false_alarms": len(starts),
           "kicks": 0, "detected": 0, "lead_min": None, "delay_min": None, "gain_at_alarm_m3": None}
    if not well.truth:
        return out
    tr = well.truth
    on, end = tr["onset"], tr["back_to_drilling"]
    t_alarm = [i * s for i in starts]
    out["false_alarms"] = sum(not (on <= t <= end) for t in t_alarm)
    out["hours"] = well.hours - (end - on) / 3600.0
    out["kicks"] = 1
    i_on, i_shut = int(np.ceil(on / s)), int(tr["shut_in"] // s)
    hits = np.flatnonzero(flag[i_on:i_shut + 1])
    if len(hits):
        i = i_on + int(hits[0])
        out["detected"] = 1
        out["lead_min"] = (tr["detected"] - i * s) / 60.0
        out["delay_min"] = (i * s - on) / 60.0
        pit = well.data[PIT]
        out["gain_at_alarm_m3"] = float(pit[i] - pit[max(i_on - 1, 0)])
    return out


def summarize(results: list[dict]) -> dict:
    """Pool wells: false alarms per 12 h tour and lead time first, then detection counts and precision."""
    hours = sum(r["hours"] for r in results)
    fa = sum(r["false_alarms"] for r in results)
    leads = [r["lead_min"] for r in results if r["lead_min"] is not None]
    kicks = sum(r["kicks"] for r in results)
    det = sum(r["detected"] for r in results)
    alarms = sum(r["alarms"] for r in results)
    gains = [r["gain_at_alarm_m3"] for r in results if r["gain_at_alarm_m3"] is not None]
    return {"tours": hours / TOUR_H, "false_alarms": fa, "fa_per_tour": fa / (hours / TOUR_H),
            "lead_min_median": float(np.median(leads)) if leads else None,
            "lead_min_min": float(min(leads)) if leads else None,
            "lead_min_max": float(max(leads)) if leads else None,
            "gain_m3_max": float(max(gains)) if gains else None,
            "kicks": kicks, "detected": det, "recall": det / kicks if kicks else None,
            "precision": (alarms - fa) / alarms if alarms else None}


def poisson_upper(count: int, conf: float = 0.95) -> float:
    """One-sided upper confidence bound on a Poisson mean after observing `count` events (count 0 -> ~3.0)."""
    def cdf(lam: float) -> float:
        term, total = math.exp(-lam), 0.0
        for k in range(count + 1):
            total += term
            term *= lam / (k + 1)
        return total

    lo, hi = 0.0, count + 10.0 * math.sqrt(count + 1) + 10.0
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if cdf(mid) > 1 - conf else (lo, mid)
    return hi


def tune_threshold(wells: list[Well], make_flag, grid, max_fa_per_tour: float, merge_s: float = 300.0,
                   upper_bound: bool = True) -> float | None:
    """Most sensitive setting in `grid` (ordered most to least sensitive) that meets the false-alarm limit on `wells`.

    With `upper_bound` (default) the 95 % upper bound of the false-alarm rate must be within the limit, not just
    the observed rate: a few dozen tours cannot tell 0.4 from 0.8 alarms per tour. `make_flag(well, value)`
    returns the alarm flag. Call it on VALIDATION wells only.
    """
    for value in grid:
        r = summarize([evaluate(w, make_flag(w, value), merge_s) for w in wells])
        rate = poisson_upper(r["false_alarms"]) / r["tours"] if upper_bound else r["fa_per_tour"]
        if rate <= max_fa_per_tour:
            return value
    return None
