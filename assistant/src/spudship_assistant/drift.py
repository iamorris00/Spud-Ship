"""Drift check: does a new well look like the wells the Assistant's models were built on?

A *domain* is a small JSON file: for every curve of the training wells, its unit, how many
valid samples it has, the decile bin edges and bin fractions (for PSI), and a 501-point
quantile sketch (for KS). `build_domain` makes it, `check_drift` compares one new well to it
and returns a report (a dict, JSON-safe); `to_markdown` renders the same report for people.

Read-only: nothing here writes to a LAS file. Nulls are NaN after ingest and are dropped
before any statistic, never filled.

Curves are matched by mnemonic (case-insensitive). We do not guess that GR_TMG and GR are the
same measurement: a curve with no match is reported as "not_in_domain", and a well where
nothing matched is "unassessed". Unassessed is not "ok": it means the check could not run.

Per-curve statistics (new well against the domain):
  PSI  population stability index over the domain's decile bins (outer bins open-ended).
       sum((p_new - p_ref) * ln(p_new / p_ref)); an empty bin counts as PSI_EPSILON.
  KS   two-sample Kolmogorov-Smirnov distance D = max |F_ref - F_new|, from the quantile
       sketch (resolution 0.2 % of the distribution). No p-value is reported: log samples are
       strongly autocorrelated, so a p-value would claim far more certainty than the data has.
  outside_reference_range  share of new samples outside the domain's central 99 %
       (0.5th to 99.5th percentile). Information only; it does not set the status.

Thresholds are named constants below. PSI 0.10 / 0.25 are the usual credit-scoring rule of
thumb; KS 0.10 / 0.20 are our choice for log curves. Neither is a law: tune them on wells
you know are in and out of domain, and write down what you chose.

Calibration warning (real run, site/scripts/lab5_3_drift_numbers.py): with a 12-well North Sea
domain, three held-out North Sea wells all reach ALERT on most curves (PSI 0.09-3.27, KS
0.08-0.58), because each well has its own lithology mix and log samples are autocorrelated, so
the effective sample is far smaller than the row count. Utah FORGE 16A (granite) is worse
(PSI 2.5-8.1, KS 0.54-0.98) but not separable on every curve. Treat the status as a screen
that asks a person to look, and calibrate thresholds with leave-one-well-out runs on your
own training wells before anyone relies on "ok".

Usage:
    uv run spudship-drift build-domain a.las b.las -o domain.json
    uv run spudship-drift report new.las --domain domain.json [--json] [--fail-on alert]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

from .ingest import WellLog, _norm, read_las

# --- thresholds (change here, in one place) -------------------------------------------------
PSI_WARN = 0.10      # below: no meaningful shift; 0.10-0.25: moderate; above 0.25: major
PSI_ALERT = 0.25
KS_WARN = 0.10       # D = largest vertical gap between the two cumulative distributions
KS_ALERT = 0.20
MIN_SAMPLES = 100    # fewer valid samples (new well or domain) and a statistic is noise
PSI_BINS = 10        # deciles of the domain
PSI_EPSILON = 1e-4   # floor for an empty bin so ln() stays finite
SKETCH_POINTS = 501  # quantile sketch size: 0 %, 0.2 %, ... 100 %
RANGE_PCT = (0.5, 99.5)

STATUS_ORDER = {"ok": 0, "warn": 1, "alert": 2}
SCHEMA = 1


def _clean(values: np.ndarray) -> np.ndarray:
    v = np.asarray(values, dtype=float)
    return v[np.isfinite(v)]


def _bin_edges(ref: np.ndarray) -> np.ndarray:
    """Interior decile edges of the domain sample, duplicates removed (flat curves, ties)."""
    qs = np.linspace(0, 1, PSI_BINS + 1)[1:-1]
    return np.unique(np.quantile(ref, qs))


def _bin_fractions(values: np.ndarray, edges: np.ndarray) -> np.ndarray:
    """Share of samples per bin; bin i is (edge[i-1], edge[i]], outer bins are open."""
    idx = np.searchsorted(edges, values, side="left")
    return np.bincount(idx, minlength=edges.size + 1) / values.size


def psi(p_ref: np.ndarray, p_new: np.ndarray) -> float:
    r = np.maximum(np.asarray(p_ref, dtype=float), PSI_EPSILON)
    n = np.maximum(np.asarray(p_new, dtype=float), PSI_EPSILON)
    return float(np.sum((n - r) * np.log(n / r)))


def ks_distance(quantiles: np.ndarray, new_values: np.ndarray) -> float:
    """KS distance between the domain (given by its quantile sketch) and the new samples.

    The domain CDF is the step function that jumps by 1/(n-1) at each sketch quantile, so it
    is exact to within one sketch step (0.2 %). Both CDFs are right-continuous and compared
    at every sketch point and every new sample.
    """
    q = np.asarray(quantiles, dtype=float)
    new = np.sort(np.asarray(new_values, dtype=float))
    grid = np.unique(np.concatenate([q, new]))
    f_ref = np.clip(np.searchsorted(q, grid, side="right") - 1, 0, q.size - 1) / (q.size - 1)
    f_ref = np.where(grid < q[0], 0.0, f_ref)
    f_new = np.searchsorted(new, grid, side="right") / new.size
    return float(np.max(np.abs(f_ref - f_new)))


def _status(value: float, warn: float, alert: float) -> str:
    return "alert" if value > alert else "warn" if value > warn else "ok"


def _round(x: float | None, nd: int = 4) -> float | None:
    return None if x is None or not math.isfinite(x) else round(float(x), nd)


# --- building a domain ------------------------------------------------------------------------
def build_domain(logs: list[WellLog], name: str = "domain") -> dict:
    """Pool the valid samples of every curve over the given training wells.

    A curve whose unit differs between two training wells is refused: pooling ft/m or
    V/V and % would build a domain nobody can interpret.
    """
    if not logs:
        raise ValueError("a domain needs at least one training well")
    pooled: dict[str, list[np.ndarray]] = {}
    units: dict[str, str | None] = {}
    names: dict[str, str] = {}
    for log in logs:
        for mnem, curve in log.curves.items():
            key = mnem.upper()
            names.setdefault(key, mnem)
            if key in units and _norm(units[key]) != _norm(curve.unit) \
                    and units[key] is not None and curve.unit is not None:
                raise ValueError(f"curve {mnem}: unit {units[key]!r} in one training well and "
                                 f"{curve.unit!r} in another; convert or drop one")
            units[key] = units.get(key) or curve.unit
            pooled.setdefault(key, []).append(_clean(curve.values))

    curves: dict[str, dict] = {}
    for key, parts in sorted(pooled.items()):
        v = np.concatenate(parts)
        if v.size == 0:
            continue
        edges = _bin_edges(v)
        lo, hi = np.percentile(v, RANGE_PCT)
        curves[key] = {
            "mnemonic": names[key],
            "unit": units[key],
            "n": int(v.size),
            "bin_edges": [float(e) for e in edges],
            "bin_fractions": [float(f) for f in _bin_fractions(v, edges)],
            "quantiles": [float(q) for q in np.quantile(v, np.linspace(0, 1, SKETCH_POINTS))],
            "range": [float(lo), float(hi)],
            "median": float(np.median(v)),
        }
    domain = {
        "schema": SCHEMA,
        "name": name,
        "wells": [{"name": _well_name(log), "sha256": log.sha256} for log in logs],
        "curves": curves,
    }
    domain["id"] = domain_id(domain)
    return domain


def domain_id(domain: dict) -> str:
    """Short hash of the domain's content, so a report says exactly what it was compared with."""
    body = {k: v for k, v in domain.items() if k != "id"}
    blob = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()[:12]


def load_domain(path: str | Path) -> dict:
    domain = json.loads(Path(path).read_text(encoding="utf-8"))
    if domain.get("schema") != SCHEMA or "curves" not in domain:
        raise ValueError(f"{path}: not a drift domain file (schema {SCHEMA})")
    if domain.get("id") != domain_id(domain):
        raise ValueError(f"{path}: domain id does not match its content (file edited?)")
    return domain


def _well_name(log: WellLog) -> str:
    return log.well.get("WELL") or Path(log.source_path).stem


# --- comparing a new well ---------------------------------------------------------------------
def _compare_curve(ref: dict, unit: str | None, values: np.ndarray) -> dict:
    row: dict = {"curve": ref["mnemonic"], "unit_domain": ref["unit"], "unit_new": unit,
                 "n_domain": ref["n"], "n_new": int(values.size), "psi": None, "ks": None,
                 "outside_reference_range": None, "median_domain": _round(ref["median"], 6),
                 "median_new": _round(float(np.median(values)), 6) if values.size else None}
    reasons: list[str] = []
    ru, nu = _norm(ref["unit"]), _norm(unit)
    if ref["unit"] is not None and unit is not None and ru != nu:
        row["status"] = "alert"
        row["reasons"] = [f"unit mismatch: domain {ref['unit']}, new well {unit}; not compared"]
        return row
    if values.size < MIN_SAMPLES or ref["n"] < MIN_SAMPLES:
        row["status"] = "insufficient_data"
        row["reasons"] = [f"fewer than {MIN_SAMPLES} valid samples "
                          f"(domain {ref['n']}, new well {values.size}); not compared"]
        return row

    edges = np.asarray(ref["bin_edges"])
    p_new = _bin_fractions(values, edges)
    row["psi"] = _round(psi(np.asarray(ref["bin_fractions"]), p_new))
    row["ks"] = _round(ks_distance(np.asarray(ref["quantiles"]), values))
    lo, hi = ref["range"]
    row["outside_reference_range"] = _round(float(np.mean((values < lo) | (values > hi))))

    worst = "ok"
    for label, value, warn, alert in (("PSI", row["psi"], PSI_WARN, PSI_ALERT),
                                      ("KS", row["ks"], KS_WARN, KS_ALERT)):
        s = _status(value, warn, alert)
        if s != "ok":
            reasons.append(f"{label} {value:.3f} above the {s} threshold "
                           f"({warn if s == 'warn' else alert})")
        if STATUS_ORDER[s] > STATUS_ORDER[worst]:
            worst = s
    if (ref["unit"] is None) != (unit is None):
        reasons.append("unit missing on one side: compared as if equal")
        worst = max(worst, "warn", key=STATUS_ORDER.get)
    row["status"] = worst
    row["reasons"] = reasons
    return row


def check_drift(log: WellLog, domain: dict) -> dict:
    """Compare every curve of `log` with `domain` and return the report (JSON-safe dict)."""
    rows: list[dict] = []
    not_in_domain: list[str] = []
    by_key = domain["curves"]
    for mnem, curve in log.curves.items():
        ref = by_key.get(mnem.upper())
        if ref is None:
            not_in_domain.append(mnem)
            continue
        rows.append(_compare_curve(ref, curve.unit, _clean(curve.values)))

    compared = [r for r in rows if r["status"] in STATUS_ORDER]
    if not compared:
        status = "unassessed"
    else:
        status = max((r["status"] for r in compared), key=STATUS_ORDER.get)
    counts = {s: sum(r["status"] == s for r in rows)
              for s in ("ok", "warn", "alert", "insufficient_data")}
    return {
        "schema": SCHEMA,
        "status": status,
        "domain": {"id": domain["id"], "name": domain.get("name"),
                   "wells": domain.get("wells", [])},
        "well": {"name": _well_name(log), "sha256": log.sha256},
        "thresholds": {"psi_warn": PSI_WARN, "psi_alert": PSI_ALERT, "ks_warn": KS_WARN,
                       "ks_alert": KS_ALERT, "min_samples": MIN_SAMPLES,
                       "psi_bins": PSI_BINS, "range_percentiles": list(RANGE_PCT)},
        "summary": {**counts, "not_in_domain": not_in_domain,
                    "domain_curves_missing_in_new_well": sorted(
                        c["mnemonic"] for k, c in by_key.items()
                        if k not in {m.upper() for m in log.curves})},
        "curves": rows,
    }


def to_markdown(report: dict) -> str:
    """The same report for a human: status first, then one row per compared curve."""
    s = report["summary"]
    dom, well, th = report["domain"], report["well"], report["thresholds"]
    out = [f"# Drift report: {well['name']}", "",
           f"**Status: {report['status'].upper()}**", "",
           f"- Well sha256: `{well['sha256'][:16]}`",
           f"- Domain: `{dom['name']}` (id `{dom['id']}`, "
           f"{len(dom['wells'])} training well(s))",
           f"- Thresholds: PSI warn {th['psi_warn']} / alert {th['psi_alert']}; "
           f"KS warn {th['ks_warn']} / alert {th['ks_alert']}; "
           f"at least {th['min_samples']} valid samples", ""]
    if report["status"] == "unassessed":
        out += ["> **No curve of this well matches a curve in the domain, so nothing was "
                "compared.** This is not a pass: do not run domain-specific models on this "
                "well until someone has decided whether it belongs to the domain.", ""]
    if report["curves"]:
        out += ["| Curve | Status | PSI | KS | Outside domain range | Median domain | "
                "Median new | Unit domain / new | Why |",
                "|---|---|---|---|---|---|---|---|---|"]
        for r in report["curves"]:
            def f(x):
                return "-" if x is None else f"{x:g}"
            out.append(f"| {r['curve']} | {r['status']} | {f(r['psi'])} | {f(r['ks'])} | "
                       f"{f(r['outside_reference_range'])} | {f(r['median_domain'])} | "
                       f"{f(r['median_new'])} | {r['unit_domain'] or 'not stated'} / "
                       f"{r['unit_new'] or 'not stated'} | {'; '.join(r['reasons']) or '-'} |")
        out.append("")
    if s["not_in_domain"]:
        out += [f"Curves not in the domain (not compared): {', '.join(s['not_in_domain'])}.", ""]
    if s["domain_curves_missing_in_new_well"]:
        out += ["Domain curves absent from this well: "
                f"{', '.join(s['domain_curves_missing_in_new_well'])}.", ""]
    return "\n".join(out)


# --- command line -----------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="spudship-drift", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build-domain", help="write a domain JSON from training wells")
    b.add_argument("las", nargs="+")
    b.add_argument("-o", "--out", required=True)
    b.add_argument("--name", default="domain")
    r = sub.add_parser("report", help="drift report of one new well against a domain")
    r.add_argument("las")
    r.add_argument("--domain", required=True)
    r.add_argument("--json", action="store_true", help="JSON instead of markdown")
    r.add_argument("--fail-on", choices=["warn", "alert", "unassessed"],
                   help="exit 1 when the status is at least this bad (for CI)")
    args = ap.parse_args(argv)

    if args.cmd == "build-domain":
        domain = build_domain([read_las(p) for p in args.las], name=args.name)
        Path(args.out).write_text(json.dumps(domain, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {args.out}: id {domain['id']}, {len(domain['curves'])} curves "
              f"from {len(args.las)} well(s)")
        return 0

    report = check_drift(read_las(args.las), load_domain(args.domain))
    print(json.dumps(report, indent=1) if args.json else to_markdown(report))
    # "unassessed" is not ok: a well the domain cannot judge must fail any gate.
    bad = {"warn": ("warn", "alert", "unassessed"), "alert": ("alert", "unassessed"),
           "unassessed": ("unassessed",)}
    return 1 if args.fail_on and report["status"] in bad[args.fail_on] else 0


if __name__ == "__main__":
    sys.exit(main())
