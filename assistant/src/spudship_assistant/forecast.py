"""Production forecasting with P10/P50/P90 bands and a rolling-origin backtest (lab 5.1).

Three forecasters for the monthly oil rate (bbl/d) of one well, each returning a P10, P50 and P90 per horizon month:

  arps  hyperbolic decline fitted to the last 36 months, shut-in months EXCLUDED from the fit; bands from a residual
        bootstrap of the fit (parameter uncertainty plus scatter).
  stat  statistical baseline: persist the recent level (median of the last 6 producing months, in log space); bands
        from that well's own past errors at the same horizon.
  ml    gradient-boosted quantile regression of log(rate at t+h / recent level) on features of the history. It is
        trained on training wells only.

Raw bands are then checked and, if needed, widened (split-conformal, per horizon) on calibration wells. Everything is
scored on test wells that took no part in training or calibration, using rolling origins: forecast from month T using
only months <= T, compare with what happened in T+1..T+12.

A shut-in month is a month with oil = 0, or fewer than half the calendar hours on production (hours known only from
2015-07). The forecasts are of producing-rate; shut-in risk is NOT in the band, so only producing target months are
scored. A reader must know that.

Dependencies: numpy; scikit-learn for the `ml` method only (imported lazily).
Run:  cd assistant && uv run --with scikit-learn python -m spudship_assistant.forecast --db ../site/public/data/anp-production/production.sqlite
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SEED = 51
HORIZON = 12
FIT_WINDOW = 36  # months of history the decline is fitted to
MIN_FIT_POINTS = 12  # producing months needed inside the window
MIN_HISTORY = 36  # first origin is this many months after the first record
LEVEL_N = 6  # producing months in the "recent level"
MIN_HOURS_FRAC = 0.5
LEVELS = (0.1, 0.5, 0.9)
METHODS = ("arps", "stat", "ml")

B_GRID = np.round(np.arange(0.0, 1.51, 0.1), 2)  # b = 0 is exponential decline
DI_GRID = np.geomspace(1e-4, 0.5, 80)  # nominal decline per month at t = 0; never negative: no rising forecasts


@dataclass
class Series:
    well_id: str
    month: np.ndarray  # month index (year * 12 + month - 1), increasing, may have gaps (unpublished months)
    q: np.ndarray  # oil rate, bbl/d; 0 is a published shut-in month
    producing: np.ndarray  # bool


def month_index(period: str) -> int:
    y, m = period.split("-")
    return int(y) * 12 + int(m) - 1


def producing_mask(q: np.ndarray, hours: np.ndarray, days: np.ndarray, min_frac: float = MIN_HOURS_FRAC) -> np.ndarray:
    """True for months that count as producing. `hours` is NaN where unknown (before 2015-07); unknown never means shut in."""
    ok = q > 0
    known = ~np.isnan(hours)
    return ok & ~(known & (hours < min_frac * 24 * days))


def load_series(db: str | Path) -> list[Series]:
    con = sqlite3.connect(str(db))
    rows = con.execute("SELECT well_id, period, oil_bpd, hours, days FROM monthly ORDER BY well_id, period").fetchall()
    con.close()
    out: list[Series] = []
    for well in sorted({r[0] for r in rows}):
        r = [x for x in rows if x[0] == well]
        q = np.array([x[2] for x in r], float)
        hours = np.array([np.nan if x[3] is None else x[3] for x in r], float)
        days = np.array([x[4] for x in r], float)
        out.append(Series(well, np.array([month_index(x[1]) for x in r]), q, producing_mask(q, hours, days)))
    return out


def split_wells(series: list[Series], n_train: int = 50, n_cal: int = 20, seed: int = SEED):
    """Split BY WELL: all months of a well land in one group. Returns (train, calibration, test)."""
    order = np.random.default_rng(seed).permutation(len(series))
    pick = lambda idx: [series[i] for i in sorted(idx)]
    return pick(order[:n_train]), pick(order[n_train : n_train + n_cal]), pick(order[n_train + n_cal :])


# ----------------------------------------------------------------------------------------------------- Arps

def arps_rate(qi: float, di: float, b: float, t) -> np.ndarray:
    """q(t) = qi / (1 + b di t)^(1/b); exponential when b = 0. t in months."""
    t = np.asarray(t, float)
    if b < 1e-9:
        return qi * np.exp(-di * t)
    return qi / (1.0 + b * di * t) ** (1.0 / b)


def _shape(t: np.ndarray) -> np.ndarray:
    """log of the unit-rate hyperbolic curve for every (b, di) in the grids: shape (nb, nd, len(t))."""
    b = B_GRID[:, None, None]
    di = DI_GRID[None, :, None]
    tt = t[None, None, :]
    with np.errstate(divide="ignore", invalid="ignore"):
        hyper = -np.log1p(b * di * tt) / np.where(b < 1e-9, 1.0, b)
    return np.where(b < 1e-9, -di * tt, hyper)


def fit_arps(t: np.ndarray, q: np.ndarray, shut_in: np.ndarray | None = None, exclude_shut_ins: bool = True,
             shape: np.ndarray | None = None) -> dict:
    """Fit q(t) = qi / (1 + b di t)^(1/b) by grid search over (b, di), qi in closed form.

    exclude_shut_ins=True fits log q on the producing months only (the right way). exclude_shut_ins=False is the
    planted mistake of lab 5.1: it keeps every month, shut-in zeros included, and fits q in linear space.
    Returns qi (rate at t = 0), di, b, residual standard deviation and residuals in log space (producing months).
    `shape` is `_shape(t)` for the fitted points, when the caller already has it (bootstrap refits on the same t).
    """
    t = np.asarray(t, float)
    q = np.asarray(q, float)
    if exclude_shut_ins:
        keep = q > 0 if shut_in is None else ~shut_in
        t, q = t[keep], q[keep]
        y = np.log(q)
        s = _shape(t) if shape is None else shape
        logqi = (y - s).mean(axis=2)
        sse = ((y - s - logqi[..., None]) ** 2).sum(axis=2)
        i, j = np.unravel_index(np.argmin(sse), sse.shape)
        qi = float(np.exp(logqi[i, j]))
    else:
        u = np.exp(_shape(t))
        qi_all = (u * q).sum(axis=2) / (u * u).sum(axis=2)
        sse = ((q - qi_all[..., None] * u) ** 2).sum(axis=2)
        i, j = np.unravel_index(np.argmin(sse), sse.shape)
        qi = float(qi_all[i, j])
    b, di = float(B_GRID[i]), float(DI_GRID[j])
    pos = q > 0
    resid = np.log(q[pos]) - np.log(np.maximum(arps_rate(qi, di, b, t[pos]), 1e-9))
    return {"qi": qi, "di": di, "b": b, "sigma": float(resid.std()), "resid": resid}


def _window(s: Series, T: int):
    """Months T-35..T of the series: (t since window start, q, producing)."""
    sel = (s.month <= T) & (s.month > T - FIT_WINDOW)
    return s.month[sel], s.q[sel], s.producing[sel]


def forecast_arps(s: Series, T: int, rng: np.random.Generator, n_boot: int = 30, exclude_shut_ins: bool = True):
    """(3, HORIZON) log-rate P10/P50/P90 for months T+1..T+12, or None when the window has too few producing months."""
    m, q, prod = _window(s, T)
    if prod.sum() < MIN_FIT_POINTS:
        return None
    t0 = m[0]
    t = (m - t0).astype(float)
    fit = fit_arps(t, q, shut_in=~prod, exclude_shut_ins=exclude_shut_ins)
    th = (T + np.arange(1, HORIZON + 1) - t0).astype(float)
    if not exclude_shut_ins:  # one curve, no bootstrap: the mistaken version is only here to be compared
        p50 = np.log(np.maximum(arps_rate(fit["qi"], fit["di"], fit["b"], th), 1e-9))
        return np.stack([p50 - 1.2816 * fit["sigma"], p50, p50 + 1.2816 * fit["sigma"]])
    tp, yp = t[prod], np.log(q[prod])
    base = np.log(arps_rate(fit["qi"], fit["di"], fit["b"], tp))
    res = fit["resid"]
    shape = _shape(tp)
    draws = np.empty((n_boot, HORIZON))
    for k in range(n_boot):
        yb = base + rng.choice(res, size=len(res))
        f = fit_arps(tp, np.exp(yb), shape=shape)
        curve = np.log(np.maximum(arps_rate(f["qi"], f["di"], f["b"], th), 1e-9))
        draws[k] = curve + rng.choice(res, size=HORIZON)
    return np.quantile(draws, LEVELS, axis=0)


# ---------------------------------------------------------------------------------------------- statistical

def _level(logq_prod: np.ndarray) -> float:
    return float(np.median(logq_prod[-LEVEL_N:]))


def forecast_stat(s: Series, T: int):
    """Persist the recent level; bands are the well's own past errors by horizon bucket (1-3, 4-6, 7-12)."""
    sel = s.month <= T
    m, q, prod = s.month[sel], s.q[sel], s.producing[sel]
    if prod.sum() < MIN_FIT_POINTS:
        return None
    lq = np.log(np.where(prod, q, 1.0))
    level = _level(lq[prod])
    errs: dict[int, list[float]] = {h: [] for h in range(1, HORIZON + 1)}
    pm = m[prod]
    for a in range(LEVEL_N, len(pm)):
        lv = float(np.median(np.log(q[prod][a - LEVEL_N : a])))
        for b in range(a, len(pm)):
            h = int(pm[b] - pm[a - 1])
            if h <= HORIZON:
                errs[h].append(float(np.log(q[prod][b]) - lv))
            else:
                break
    out = np.empty((3, HORIZON))
    buckets = [(1, 3), (4, 6), (7, 12)]
    for lo, hi in buckets:
        e = np.array([x for h in range(lo, hi + 1) for x in errs[h]])
        if len(e) < 10:
            e = np.array([x for h in range(1, HORIZON + 1) for x in errs[h]])
        if len(e) < 10:
            return None
        qs = np.quantile(e, LEVELS)
        for h in range(lo, hi + 1):
            out[:, h - 1] = level + qs
    return out


# --------------------------------------------------------------------------------------------------------- ML

def features(s: Series, T: int):
    """Feature vector (without horizon) at origin T, plus the recent level; None when the history is too thin."""
    sel = s.month <= T
    m, q, prod = s.month[sel], s.q[sel], s.producing[sel]
    if prod.sum() < MIN_FIT_POINTS:
        return None
    lq = np.log(q[prod])
    pm = m[prod]
    level = _level(lq)
    last24 = pm > T - 24
    if last24.sum() >= 6:
        slope = float(np.polyfit(pm[last24] - T, lq[last24], 1)[0])
        vol = float(lq[last24].std())
    else:
        slope, vol = 0.0, 0.0
    in12 = (m > T - 12) & prod
    older = (pm <= T - 6) & (pm > T - 18)
    shift = float(lq[-LEVEL_N:].mean() - lq[older].mean()) if older.sum() >= 3 else 0.0
    shut = m[~prod]
    since_shut = float(min(T - shut.max(), 36)) if len(shut) else 36.0
    return np.array([level, slope, vol, in12.sum() / 12.0, shift, float(T - s.month[0]), since_shut]), level


class MLQuantiles:
    """Three gradient-boosted quantile models for log(rate at T+h) - level, one per P10/P50/P90."""

    def __init__(self, seed: int = SEED):
        self.seed = seed
        self.models = []

    def fit(self, train: list[Series], step: int = 2):
        from sklearn.ensemble import HistGradientBoostingRegressor  # lazy: only the ml method needs scikit-learn

        X, y = [], []
        for s in train:
            for T in range(int(s.month[0]) + MIN_HISTORY - 1, int(s.month[-1]), step):
                f = features(s, T)
                if f is None:
                    continue
                x, level = f
                for h in range(1, HORIZON + 1):
                    k = np.where(s.month == T + h)[0]
                    if len(k) and s.producing[k[0]]:
                        X.append(np.append(x, h))
                        y.append(np.log(s.q[k[0]]) - level)
        X, y = np.array(X), np.array(y)
        self.models = [
            HistGradientBoostingRegressor(loss="quantile", quantile=a, max_iter=150, learning_rate=0.05, max_depth=3,
                                          min_samples_leaf=40, random_state=self.seed).fit(X, y)
            for a in LEVELS
        ]
        return self

    def predict(self, s: Series, T: int):
        f = features(s, T)
        if f is None:
            return None
        x, level = f
        X = np.array([np.append(x, h) for h in range(1, HORIZON + 1)])
        out = np.stack([m.predict(X) for m in self.models]) + level
        return np.sort(out, axis=0)  # quantile crossing is possible; sort so P10 <= P50 <= P90


# ----------------------------------------------------------------------------------------------- backtest

def origins(s: Series, step: int = 6):
    """Origin months T: at least MIN_HISTORY months after the first record and HORIZON months before the last."""
    return range(int(s.month[0]) + MIN_HISTORY - 1, int(s.month[-1]) - HORIZON + 1, step)


def forecast_all(s: Series, T: int, ml: MLQuantiles | None, seed_key: int = 0, n_boot: int = 30) -> dict:
    rng = np.random.default_rng([SEED, seed_key, T])
    out = {"arps": forecast_arps(s, T, rng, n_boot), "stat": forecast_stat(s, T)}
    if ml is not None:
        out["ml"] = ml.predict(s, T)
    return out


def backtest(wells: list[Series], ml: MLQuantiles | None, step: int = 6, n_boot: int = 30) -> dict:
    """Rolling-origin backtest. Returns {method: {well, T, h, y, lo, p50, hi}} as arrays, log-rate units,
    one row per (origin, horizon) whose target month was published AND producing."""
    rec: dict[str, dict[str, list]] = {}
    for wi, s in enumerate(wells):
        for T in origins(s, step):
            fc = forecast_all(s, T, ml, wi, n_boot)
            for name, f in fc.items():
                if f is None:
                    continue
                r = rec.setdefault(name, {k: [] for k in ("well", "T", "h", "y", "lo", "p50", "hi")})
                for h in range(1, HORIZON + 1):
                    k = np.where(s.month == T + h)[0]
                    if len(k) and s.producing[k[0]]:
                        for key, v in zip(r, (wi, T, h, np.log(s.q[k[0]]), f[0, h - 1], f[1, h - 1], f[2, h - 1])):
                            r[key].append(v)
    return {n: {k: np.array(v) for k, v in r.items()} for n, r in rec.items()}


def conformal_widen(cal: dict, target: float = 0.8) -> np.ndarray:
    """Per-horizon widening Q (log units) so that [lo - Q, hi + Q] covers `target` of calibration points
    (conformalised quantile regression; Q can be negative when the raw band is too wide)."""
    out = np.zeros(HORIZON)
    for h in range(1, HORIZON + 1):
        k = cal["h"] == h
        score = np.maximum(cal["lo"][k] - cal["y"][k], cal["y"][k] - cal["hi"][k])
        n = len(score)
        out[h - 1] = np.quantile(score, min(1.0, np.ceil((n + 1) * target) / n)) if n else 0.0
    return out


def widen(rec: dict, q: np.ndarray) -> dict:
    d = dict(rec)
    d["lo"] = rec["lo"] - q[rec["h"] - 1]
    d["hi"] = rec["hi"] + q[rec["h"] - 1]
    return d


def score(rec: dict) -> dict:
    """Coverage of the P10-P90 band, band width, and the error of the P50 (median absolute percentage error)."""
    inside = (rec["y"] >= rec["lo"]) & (rec["y"] <= rec["hi"])
    by = {f"{a}-{b}": float(inside[(rec["h"] >= a) & (rec["h"] <= b)].mean()) for a, b in [(1, 3), (4, 6), (7, 12)]}
    ape = np.abs(np.exp(rec["p50"] - rec["y"]) - 1.0)
    return {"n": int(len(inside)), "coverage": float(inside.mean()), "coverage_by_horizon": by,
            "median_band_ratio": float(np.median(np.exp(rec["hi"] - rec["lo"]))),
            "median_ape_p50": float(np.median(ape)), "median_bias_p50": float(np.median(np.exp(rec["p50"] - rec["y"]) - 1.0))}


def run_experiment(db: str | Path, n_boot: int = 30, step: int = 6) -> dict:
    """Full study: split by well, fit ML on train, calibrate on calibration wells, score on test wells."""
    series = load_series(db)
    train, cal, test = split_wells(series)
    ml = MLQuantiles().fit(train)
    cal_rec = backtest(cal, ml, step, n_boot)
    test_rec = backtest(test, ml, step, n_boot)
    out = {"wells": {"train": len(train), "calibration": len(cal), "test": len(test)}, "raw": {}, "calibrated": {},
           "widen_log": {}}
    for name in METHODS:
        q = conformal_widen(cal_rec[name])
        out["raw"][name] = score(test_rec[name])
        out["calibrated"][name] = score(widen(test_rec[name], q))
        out["widen_log"][name] = [round(float(x), 3) for x in q]
    return out


def shut_in_effect(wells: list[Series], step: int = 6, min_shut_in: int = 0) -> dict:
    """The planted ENG mistake, measured: Arps fitted through shut-in months vs excluding them, same wells and origins.
    Only origins whose 36-month fit window holds at least `min_shut_in` shut-in months are used.
    Returns the median bias of the P50 (forecast / actual - 1) and the raw P10-P90 coverage for both."""
    res = {}
    for label, excl in (("excluded", True), ("through_shut_ins", False)):
        y, p50, lo, hi = [], [], [], []
        for wi, s in enumerate(wells):
            for T in origins(s, step):
                if (~_window(s, T)[2]).sum() < min_shut_in:
                    continue
                f = forecast_arps(s, T, np.random.default_rng([SEED, wi, T]), 30, exclude_shut_ins=excl)
                if f is None:
                    continue
                for h in range(1, HORIZON + 1):
                    k = np.where(s.month == T + h)[0]
                    if len(k) and s.producing[k[0]]:
                        y.append(np.log(s.q[k[0]]))
                        lo.append(f[0, h - 1]); p50.append(f[1, h - 1]); hi.append(f[2, h - 1])
        y, p50, lo, hi = map(np.array, (y, p50, lo, hi))
        res[label] = {"n": len(y), "median_bias_p50": float(np.median(np.exp(p50 - y) - 1)),
                      "coverage": float(((y >= lo) & (y <= hi)).mean())}
    return res


def fan_demo(db: str | Path, well_id: str, out: str | Path, step: int = 3, n_boot: int = 30) -> dict:
    """Write the JSON behind the lesson's slider: one well's history and, for every origin, the P10/P50/P90 of each
    method over the next 12 months (rate, bbl/d). Bands are the calibrated ones used in the backtest."""
    series = load_series(db)
    train, cal, test = split_wells(series)
    ml = MLQuantiles().fit(train)
    cal_rec = backtest(cal, ml, 6, n_boot)
    widen_q = {n: conformal_widen(cal_rec[n]) for n in METHODS}
    s = next(x for x in series if x.well_id == well_id)
    assert s in test, f"{well_id} is not a held-out test well"
    first, last = int(s.month[0]), int(s.month[-1])
    months = list(range(first, last + 1))
    pos = {int(m): i for i, m in enumerate(s.month)}
    q = [float(s.q[pos[m]]) if m in pos else None for m in months]
    data = {"well_id": well_id, "first_month": f"{first // 12}-{first % 12 + 1:02d}", "months": len(months), "q": q,
            "producing": [bool(s.producing[pos[m]]) if m in pos else None for m in months], "origins": []}
    for T in origins(s, step):
        fc = forecast_all(s, T, ml, 0, n_boot)
        item = {"T": T - first, "methods": {}}
        for name, f in fc.items():
            if f is None:
                continue
            f = f.copy()
            f[0] -= widen_q[name]
            f[2] += widen_q[name]
            item["methods"][name] = {k: [round(float(v), 1) for v in np.exp(f[i])] for i, k in enumerate(("p10", "p50", "p90"))}
        data["origins"].append(item)
    Path(out).write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    return data


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", required=True)
    ap.add_argument("--shut-in-effect", action="store_true", help="also measure the Arps-through-shut-ins mistake")
    args = ap.parse_args(argv)
    res = run_experiment(args.db)
    print("wells", res["wells"])
    for kind in ("raw", "calibrated"):
        print(f"\n{kind} bands on held-out test wells (claim: 80% inside P10-P90)")
        for name in METHODS:
            r = res[kind][name]
            h = r["coverage_by_horizon"]
            print(f"  {name:5s} n={r['n']:5d} coverage={r['coverage']:.3f} (h1-3 {h['1-3']:.2f}, h4-6 {h['4-6']:.2f}, "
                  f"h7-12 {h['7-12']:.2f}) band P90/P10={r['median_band_ratio']:.2f} "
                  f"MdAPE(P50)={r['median_ape_p50']:.3f} bias(P50)={r['median_bias_p50']:+.3f}")
    print("\nconformal widening per horizon (log units):", {k: v for k, v in res["widen_log"].items()})
    if args.shut_in_effect:
        _, _, test = split_wells(load_series(args.db))
        print("\nshut-in effect on test wells, all origins:", json.dumps(shut_in_effect(test)))
        print("shut-in effect, origins with >= 3 shut-in months in the fit window:",
              json.dumps(shut_in_effect(test, min_shut_in=3)))


if __name__ == "__main__":
    main()
