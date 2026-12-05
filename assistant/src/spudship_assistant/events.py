"""Well-event detector for the Digital Well Assistant (lab 5.2): causal, multivariate, event-level.

Built for Petrobras 3W instances (1 Hz sensors, pressures in Pa, temperatures in degC). Read-only: no function
here changes the frame it is given.

The rule that matters: the score at minute t uses minutes <= t and nothing else. The scaler (mean and spread of each
sensor) is fit on the first CALIBRATION_MIN minutes of the instance, which in 3W is the hour the source leaves
unlabeled. `leaky_scores` fits the scaler on the whole series; it exists only to show what that does, and the tests
fail if `causal_scores` ever looks past t.

Pipeline:
  to_minutes      1 Hz frame -> 1-minute means (a bar at minute t holds the samples before t)
  causal_scores   robust z-score per sensor against the calibration window, then the maximum over sensors
  alarms          start minute of every episode that stays above THRESHOLD for PERSIST_MIN minutes in a row
  evaluate_event  lead time against the operator's label, and false alarms before the event starts
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

# Sensors used, with their source units. 3W stores pressure in Pa and temperature in degC.
SENSORS = {
    "P-PDG": "Pa", "T-PDG": "degC", "P-TPT": "Pa", "T-TPT": "degC",
    "P-MON-CKP": "Pa", "T-JUS-CKP": "degC", "P-JUS-CKGL": "Pa", "P-ANULAR": "Pa",
}
# Smallest spread allowed per unit, so a sensor that was flat in calibration cannot make a tiny wiggle look huge.
# 1e5 Pa is 1 bar; 0.5 degC is about the transmitter resolution. One number per unit, never one for all.
SPREAD_FLOOR = {"Pa": 1.0e5, "degC": 0.5}

CALIBRATION_MIN = 60   # the first hour of every 3W instance is unlabeled: we use it to fit the scaler
THRESHOLD = 8.0        # in calibration-spreads; smallest of a fixed grid with <= 0.5 alarms/day on the TUNING wells (split by well), frozen before the test wells
PERSIST_MIN = 5        # minutes in a row above the threshold before an alarm is raised
MIN_CALIB_COVERAGE = 0.9  # a sensor needs 90 % of calibration minutes, else it is not used


def to_minutes(df: pd.DataFrame, sensors=tuple(SENSORS)) -> pd.DataFrame:
    """1 Hz frame with a DatetimeIndex -> 1-minute means. The bar labelled t holds samples in [t-1 min, t)."""
    cols = [c for c in sensors if c in df.columns]
    return df[cols].resample("60s", label="right", closed="left").mean()


def usable_sensors(minutes: pd.DataFrame, calibration: int = CALIBRATION_MIN) -> list[str]:
    """Sensors present and varying in the calibration window. Looks at the calibration window only."""
    ref = minutes.iloc[:calibration]
    return [c for c in minutes.columns
            if ref[c].notna().mean() >= MIN_CALIB_COVERAGE and ref[c].std() > 0]


def _floor(cols) -> pd.Series:
    return pd.Series([SPREAD_FLOOR[SENSORS[c]] for c in cols], index=list(cols))


def _combine(z: pd.DataFrame) -> pd.Series:
    return z.abs().max(axis=1, skipna=True).where(z.notna().any(axis=1))


def causal_scores(minutes: pd.DataFrame, calibration: int = CALIBRATION_MIN) -> pd.Series:
    """Per-minute anomaly score; NaN during calibration. Uses only the calibration window and the current minute."""
    cols = usable_sensors(minutes, calibration)
    if not cols:
        return pd.Series(np.nan, index=minutes.index)
    ref = minutes[cols].iloc[:calibration]
    mu = ref.mean()
    sd = ref.std().clip(lower=_floor(cols))
    score = _combine((minutes[cols] - mu) / sd)
    score.iloc[:calibration] = np.nan
    return score


def leaky_scores(minutes: pd.DataFrame, calibration: int = CALIBRATION_MIN) -> pd.Series:
    """The planted STAT mistake: scaler fit on the WHOLE series, so every minute is scored with statistics that
    include the future (and the event itself). Same sensors, same floors, same calibration blanking as causal."""
    cols = usable_sensors(minutes, calibration)
    if not cols:
        return pd.Series(np.nan, index=minutes.index)
    mu = minutes[cols].mean()
    sd = minutes[cols].std().clip(lower=_floor(cols))
    score = _combine((minutes[cols] - mu) / sd)
    score.iloc[:calibration] = np.nan
    return score


def alarms(score: pd.Series, threshold: float = THRESHOLD, persist: int = PERSIST_MIN) -> list[int]:
    """Positions (minutes from the start) at which an alarm is raised: the persist-th minute of each run above
    the threshold. A run raises one alarm; it must drop to or below the threshold before another can start."""
    above = (score.fillna(0.0) > threshold).to_numpy()
    out, run, inside = [], 0, False
    for i, a in enumerate(above):
        run = run + 1 if a else 0
        if run >= persist and not inside:
            out.append(i)
            inside = True
        if not a:
            inside = False
    return out


@dataclass
class EventResult:
    detected: bool          # first alarm falls in [onset, label)
    lead_min: int | None    # label minute minus alarm minute (positive: the detector was first)
    false_alarms: int       # alarms between the end of calibration and the onset
    normal_minutes: int     # minutes at risk of a false alarm in this instance


def event_times(cls: pd.Series, label: int) -> tuple[int, int] | None:
    """(onset, operator label) in minutes. Onset = first transient minute (class label+100); operator label =
    first steady-state minute (class == label). None if the instance has no steady state or no transient."""
    c = cls.to_numpy()
    tr = np.where(c == label + 100)[0]
    st = np.where(c == label)[0]
    if len(tr) == 0 or len(st) == 0:
        return None
    return int(tr[0]), int(st[0])


def evaluate_event(score: pd.Series, onset: int, label: int, calibration: int = CALIBRATION_MIN,
                   threshold: float = THRESHOLD, persist: int = PERSIST_MIN) -> EventResult:
    """Event-level evaluation of one instance. An alarm before the onset is a false alarm; the first alarm in
    [onset, label) is the detection."""
    ep = alarms(score, threshold, persist)
    early = [e for e in ep if calibration <= e < onset]
    hit = [e for e in ep if onset <= e < label]
    return EventResult(bool(hit), label - hit[0] if hit else None, len(early), max(onset - calibration, 0))


def false_alarms_normal(score: pd.Series, calibration: int = CALIBRATION_MIN, threshold: float = THRESHOLD,
                        persist: int = PERSIST_MIN) -> tuple[int, int]:
    """(alarms, minutes at risk) on an instance that is normal throughout."""
    ep = [e for e in alarms(score, threshold, persist) if e >= calibration]
    return len(ep), max(len(score) - calibration, 0)


def per_day(alarm_count: int, minutes: int) -> float:
    return alarm_count / (minutes / 1440.0) if minutes else float("nan")
