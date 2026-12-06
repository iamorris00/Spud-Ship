"""Lab 6.2 reference solution: read a cement bond log against the ultrasonic map, with the evidence for every call.

Data: Utah FORGE 16B(78)-32, 11.75 in intermediate casing (GDR 1531, CC BY 4.0), extracted by
site/scripts/lab6_2_cement_extract.py into site/public/data/cement-bond/ (depths in m MD from KB).

Rule of the module: no interval is called "bonded", "free pipe", "microannulus" or "channel" unless
the CBL and the ultrasonic map both support it, and every call carries the numbers behind it.

  bond_index          CBL amplitude -> bond index, against STATED free-pipe and 100%-bond amplitudes
  find_collars        CCL peaks -> collar depths; collar_mask() blanks the CBL around them, because
                      the low CBL reading at a collar is the collar, not cement
  solid_fraction      per depth, the share of ultrasonic azimuth bins above the cement threshold
  liquid_sector_deg   per depth, the widest contiguous sector below the threshold (tool frame)
  classify_intervals  free pipe / bonded / possible microannulus / possible channel / unknown, each with
                      its reason; merged into intervals
  top_of_cement       the pick and its uncertainty band, from the ultrasonic solid fraction

What this data cannot say, and the module never claims:
- the AIBK map carries no orientation reference, so a channel has a width in degrees, never a side;
- no pressure pass is recorded, so a microannulus is a hypothesis, never a finding;
- the well has no interval of good CBL bond, so the 100%-bond amplitude is an assumption.

Units: depth in m, CBL in mV, acoustic impedance in Mrayl, angles in degrees.
Run on the lab data:  uv run python -m spudship_assistant.cement ../site/public/data/cement-bond
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

FT = 0.3048
# --- references and thresholds, each with its source or reason -----------------------------------
FREE_PIPE_MV = 47.0        # CBRA on the vendor print: CBL amplitude in unbonded 11.75 in casing in water
BOND_100_MV = 1.0          # ASSUMED: this log has no well-bonded interval to calibrate on. The bond index
                           # is insensitive to it near free pipe (40 mV: BI 0.04 with 1 mV, 0.06 with 3 mV)
ZTCM_MRAYL = 2.6           # vendor cement threshold (DLIS parameter ZTCM): solid above, liquid below
COLLAR_CCL = 3.0           # |CCLU| above this is a collar; between collars |CCLU| stays below 0.45 (P5-P95)
COLLAR_MERGE_M = 6 * FT    # peaks closer than 6 ft belong to one collar (the CCL swings both ways)
COLLAR_HALF_M = 3 * FT     # the CBL dip spans about 2 ft each side of the CCL peak; blank 3 ft
WINDOW_M = 100 * FT        # one call per 100 ft: two and a half casing joints (about 41 ft each)
MIN_VALID = 0.5            # a window with fewer than half its samples valid is "unknown"
BI_BONDED = 0.6            # bond index at or above this: the CBL says cement is coupled to the pipe
SOLID_BONDED = 0.7         # 70 % of the map above ZTCM: the ultrasonic log says solid behind casing
SOLID_LIQUID = 0.3         # below 30 %: the ultrasonic log says liquid (or gas) behind casing
CHANNEL_DEG = 60.0         # a contiguous liquid sector this wide inside partial cement is a possible channel
TOC_FIRST, TOC_PICK, TOC_FULL = 0.1, 0.5, 0.7   # solid fraction: first solid, pick, solid all round
TOC_SMOOTH_M = 100 * FT    # running median before the TOC pick, so one bright row does not set it

CALLS = ("free pipe", "bonded", "possible microannulus", "possible channel", "unknown")


def bond_index(cbl_mv, free_pipe_mv: float = FREE_PIPE_MV, bond_100_mv: float = BOND_100_MV) -> np.ndarray:
    """BI = log(A_free / A) / log(A_free / A_100), clipped to [0, 1]. NaN where the CBL is missing or <= 0."""
    a = np.asarray(cbl_mv, dtype=float)
    out = np.full(a.shape, np.nan)
    ok = np.isfinite(a) & (a > 0)
    out[ok] = np.clip(np.log(free_pipe_mv / a[ok]) / np.log(free_pipe_mv / bond_100_mv), 0.0, 1.0)
    return out


def find_collars(depth_m, ccl, threshold: float = COLLAR_CCL, merge_m: float = COLLAR_MERGE_M) -> np.ndarray:
    """Depths of casing collars: local peaks of |CCL| above threshold, one per merge_m."""
    z = np.asarray(depth_m, dtype=float)
    c = np.abs(np.asarray(ccl, dtype=float))
    c = np.where(np.isfinite(c), c, 0.0)
    peaks = [i for i in range(len(c)) if c[i] > threshold
             and (i == 0 or c[i] >= c[i - 1]) and (i == len(c) - 1 or c[i] >= c[i + 1])]
    out: list[int] = []
    for i in peaks:
        if out and z[i] - z[out[-1]] < merge_m:
            if c[i] > c[out[-1]]:
                out[-1] = i
            continue
        out.append(i)
    return z[out]


def collar_mask(depth_m, collars_m, half_m: float = COLLAR_HALF_M) -> np.ndarray:
    """True where a sample is within half_m of a collar."""
    z = np.asarray(depth_m, dtype=float)
    near = np.zeros(z.shape, dtype=bool)
    for c in np.asarray(collars_m, dtype=float):
        near |= np.abs(z - c) <= half_m
    return near


def solid_fraction(ai_rows, threshold: float = ZTCM_MRAYL) -> np.ndarray:
    """Per depth row, the share of valid azimuth bins with acoustic impedance >= threshold (NaN if none valid)."""
    a = np.asarray(ai_rows, dtype=float)
    valid = np.isfinite(a)
    n = valid.sum(axis=1)
    solid = (np.where(valid, a, -np.inf) >= threshold).sum(axis=1)
    return np.where(n > 0, solid / np.maximum(n, 1), np.nan)


def liquid_sector_deg(ai_rows, threshold: float = ZTCM_MRAYL) -> np.ndarray:
    """Per depth row, the widest contiguous run of bins below threshold, wrapping round 360 deg.

    The angle is in the tool frame: without an orientation reference it gives a width, not a direction.
    Missing bins break a run. NaN if the row has no valid bin."""
    a = np.asarray(ai_rows, dtype=float)
    bin_deg = 360.0 / a.shape[1]
    out = np.full(a.shape[0], np.nan)
    for k, row in enumerate(a):
        if not np.isfinite(row).any():
            continue
        liquid = np.isfinite(row) & (row < threshold)
        if liquid.all():
            out[k] = 360.0
            continue
        start = int(np.argmin(liquid))           # begin at a non-liquid bin so a run never wraps
        best = cur = 0
        for v in np.roll(liquid, -start):
            cur = cur + 1 if v else 0
            best = max(best, cur)
        out[k] = best * bin_deg
    return out


@dataclass(frozen=True)
class Interval:
    top_m: float
    base_m: float
    call: str
    reason: str
    cbl_mv: tuple[float, float]           # range of the window medians, collars removed
    bond_index: tuple[float, float]
    solid_fraction: tuple[float, float]
    liquid_sector_deg: tuple[float, float]

    def describe(self) -> str:
        return (f"{self.top_m:7.1f}-{self.base_m:7.1f} m ({self.top_m / FT:5.0f}-{self.base_m / FT:5.0f} ft) "
                f"{self.call}: {self.reason}")


def _call(bi: float, solid: float, sector: float) -> tuple[str, str]:
    """One window's call from its medians, and for "unknown" the reason. The order of the checks is the logic."""
    if not (np.isfinite(bi) and np.isfinite(solid)):
        return "unknown", "too few valid samples in the window"
    if solid >= SOLID_BONDED:
        return ("bonded", "") if bi >= BI_BONDED else ("possible microannulus", "")
    if solid < SOLID_LIQUID:
        if bi < BI_BONDED:
            return "free pipe", ""
        return "unknown", "low CBL with almost no solid on the ultrasonic map: the logs contradict each other"
    if bi >= BI_BONDED:
        return "unknown", "low CBL with only partial solid on the ultrasonic map: borderline"
    if sector >= CHANNEL_DEG:
        return "possible channel", ""
    return "unknown", f"partial solid, but no contiguous liquid sector of {CHANNEL_DEG:.0f} deg: borderline"


def _span(v: list[float], fmt: str) -> str:
    lo, hi = min(v), max(v)
    return fmt.format(lo) if fmt.format(lo) == fmt.format(hi) else f"{fmt.format(lo)}-{fmt.format(hi)}"


def _reason(call: str, why: str, cbl: list, bi: list, solid: list, sector: list) -> str:
    c = f"CBL {_span(cbl, '{:.0f}')} mV (free pipe {FREE_PIPE_MV:.0f} mV, BI {_span(bi, '{:.2f}')})" if cbl else ""
    s = f"{_span([100 * x for x in solid], '{:.0f}')} % of the ultrasonic map >= {ZTCM_MRAYL} Mrayl" if solid else ""
    if call == "bonded":
        return f"{c}; {s}: both logs say cement is in contact with the pipe"
    if call == "free pipe":
        return f"{c}; only {s}: both logs say liquid behind casing"
    if call == "possible microannulus":
        return (f"{c}, as if unbonded, but {s}: solid behind casing that the CBL does not feel. "
                "A microannulus does this; no pressure pass is recorded, so it is a hypothesis")
    if call == "possible channel":
        return (f"{c}; {s}, with a contiguous liquid sector of {_span(sector, '{:.0f}')} deg: possible channel. "
                "Width only: the map is not oriented, so its side of the hole is unknown")
    return f"{'; '.join(x for x in (c, s) if x) or 'no data'}: {why}, no call"


def classify_intervals(depth_m, cbl_mv, near_collar, ai_depth_m, ai_rows, top_m: float | None = None,
                       base_m: float | None = None, window_m: float = WINDOW_M) -> list[Interval]:
    """Call each window_m window from the CBL (collars removed) and the ultrasonic map, then merge equal calls."""
    z = np.asarray(depth_m, dtype=float)
    cbl = np.where(np.asarray(near_collar, dtype=bool), np.nan, np.asarray(cbl_mv, dtype=float))
    az = np.asarray(ai_depth_m, dtype=float)
    frac, sect = solid_fraction(ai_rows), liquid_sector_deg(ai_rows)
    top = float(z.min() if top_m is None else top_m)
    base = float(z.max() if base_m is None else base_m)
    edges = list(np.arange(top, base, window_m)) + [base]
    rows = []
    for a, b in zip(edges[:-1], edges[1:]):
        m = (z >= a) & (z < b) if b < base else (z >= a) & (z <= b)
        ma = (az >= a) & (az < b) if b < base else (az >= a) & (az <= b)
        free = m & ~np.asarray(near_collar, dtype=bool)       # collar samples are not "missing"
        enough = free.sum() > 0 and np.isfinite(cbl[free]).mean() >= MIN_VALID and np.isfinite(frac[ma]).any()
        c = float(np.nanmedian(cbl[free])) if enough else np.nan
        bi = float(bond_index([c])[0]) if enough else np.nan
        s = float(np.nanmedian(frac[ma])) if enough else np.nan
        sec = float(np.nanmedian(sect[ma])) if enough else np.nan
        rows.append((a, b, _call(bi, s, sec), c, bi, s, sec))
    out: list[Interval] = []
    i = 0
    while i < len(rows):
        j = i
        while j + 1 < len(rows) and rows[j + 1][2] == rows[i][2]:
            j += 1
        grp = rows[i:j + 1]
        vals = [[r[k] for r in grp if np.isfinite(r[k])] for k in (3, 4, 5, 6)]
        rng = [(round(min(v), 2), round(max(v), 2)) if v else (None, None) for v in vals]
        call, why = grp[0][2]
        out.append(Interval(round(float(grp[0][0]), 2), round(float(grp[-1][1]), 2), call,
                            _reason(call, why, *vals), *rng))
        i = j + 1
    return out


@dataclass(frozen=True)
class TopOfCement:
    pick_m: float        # smoothed solid fraction first reaches TOC_PICK
    shallowest_m: float  # first solid seen (TOC_FIRST): cement could start this high
    deepest_m: float     # solid nearly all round (TOC_FULL): cement is certainly present below this
    reason: str

    def describe(self) -> str:
        return (f"top of cement {self.pick_m:.0f} m ({self.pick_m / FT:.0f} ft), between {self.shallowest_m:.0f} and "
                f"{self.deepest_m:.0f} m ({self.shallowest_m / FT:.0f}-{self.deepest_m / FT:.0f} ft): {self.reason}")


def _running_median(z: np.ndarray, v: np.ndarray, width_m: float) -> np.ndarray:
    return np.array([np.nanmedian(v[np.abs(z - zi) <= width_m / 2]) if np.isfinite(v[np.abs(z - zi) <= width_m / 2]).any()
                     else np.nan for zi in z])


def top_of_cement(ai_depth_m, ai_rows, smooth_m: float = TOC_SMOOTH_M) -> TopOfCement | None:
    """TOC from the ultrasonic solid fraction (not the CBL, which reads near free pipe everywhere here).

    Returns None if the smoothed solid fraction never reaches TOC_PICK."""
    z = np.asarray(ai_depth_m, dtype=float)
    f = _running_median(z, solid_fraction(ai_rows), smooth_m)

    hit = np.nonzero(f >= TOC_PICK)[0]
    if not hit.size:
        return None
    k = int(hit[0])
    up = k                                   # walk up while solid is still seen: the shallowest cement could reach
    while up > 0 and np.isfinite(f[up - 1]) and f[up - 1] >= TOC_FIRST:
        up -= 1
    down = k                                 # walk down until solid is seen nearly all round
    while down < len(f) - 1 and not f[down] >= TOC_FULL:
        down += 1
    pick, shallow, deep = float(z[k]), float(z[up]), float(z[down])
    reason = (f"ultrasonic solid fraction (>= {ZTCM_MRAYL} Mrayl, running median over {smooth_m / FT:.0f} ft) first reaches "
              f"{TOC_PICK:.0%} at {pick:.0f} m; it stays above {TOC_FIRST:.0%} up to {shallow:.0f} m and reaches "
              f"{TOC_FULL:.0%} at {deep:.0f} m. The CBL cannot place it: it reads near free pipe above and below")
    return TopOfCement(round(pick, 1), round(shallow, 1), round(deep, 1), reason)


# --- the lab data ---------------------------------------------------------------------------------
def _nan(values) -> np.ndarray:
    return np.array([np.nan if v is None else v for v in values], dtype=float)


def load(folder: str | Path) -> dict:
    """Read cbl_tracks.json and usit_ai.json (site/public/data/cement-bond) into arrays, nulls as NaN."""
    folder = Path(folder)
    t = json.loads((folder / "cbl_tracks.json").read_text(encoding="utf-8"))
    u = json.loads((folder / "usit_ai.json").read_text(encoding="utf-8"))
    curves = {c["mnemonic"]: _nan(c["values"]) for c in t["curves"]}
    return {"depth_m": np.array(t["depth"]["values"], dtype=float), **curves,
            "ai_depth_m": np.array(u["y"]["values"], dtype=float),
            "ai": np.array([_nan(r) for r in u["z"]["values"]], dtype=float)}


def evaluate(folder: str | Path) -> dict:
    d = load(folder)
    collars = find_collars(d["depth_m"], d["CCLU"])
    near = collar_mask(d["depth_m"], collars)
    intervals = classify_intervals(d["depth_m"], d["CBL"], near, d["ai_depth_m"], d["ai"])
    return {"data": d, "collars_m": collars, "near_collar": near, "intervals": intervals,
            "toc": top_of_cement(d["ai_depth_m"], d["ai"])}


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    r = evaluate(argv[0] if argv else Path(__file__).resolve().parents[3] / "site/public/data/cement-bond")
    d, collars, near = r["data"], r["collars_m"], r["near_collar"]
    cbl = d["CBL"]
    print(f"references: free pipe {FREE_PIPE_MV} mV (vendor CBRA), 100% bond {BOND_100_MV} mV (ASSUMED), "
          f"cement threshold {ZTCM_MRAYL} Mrayl (vendor ZTCM)")
    sp = np.diff(collars) / FT
    print(f"collars: {len(collars)}, spacing median {np.median(sp):.1f} ft (P5-P95 {np.percentile(sp, 5):.1f}-"
          f"{np.percentile(sp, 95):.1f} ft)")
    low = np.isfinite(cbl) & (cbl < 10)
    print(f"CBL < 10 mV: {low.sum()} samples; {np.sum(low & near)} within {COLLAR_HALF_M / FT:.0f} ft of a collar, "
          f"{np.sum(low & ~near & (d['depth_m'] < 25 * FT))} in the top 25 ft, "
          f"{np.sum(low & ~near & (d['depth_m'] >= 25 * FT))} elsewhere")
    free = np.isfinite(cbl) & ~near & (d["depth_m"] >= 25 * FT)
    print(f"CBL away from collars, below 25 ft: median {np.median(cbl[free]):.1f} mV, P10-P90 "
          f"{np.percentile(cbl[free], 10):.1f}-{np.percentile(cbl[free], 90):.1f} mV, BI median "
          f"{np.nanmedian(bond_index(cbl[free])):.2f}")
    print("intervals:")
    for iv in r["intervals"]:
        print("  " + iv.describe())
    counts = {c: round(sum(iv.base_m - iv.top_m for iv in r["intervals"] if iv.call == c), 1) for c in CALLS}
    print("metres per call:", counts)
    print(r["toc"].describe() if r["toc"] else "top of cement: no pick (solid fraction never reaches the pick level)")


if __name__ == "__main__":
    main()

