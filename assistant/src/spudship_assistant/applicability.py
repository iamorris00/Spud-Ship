"""Applicability check: does this well look like the wells a model was trained on?

PROGRAM.md section 3: the Assistant records the training domain of every model and warns or
refuses when a well falls outside it. A model that is accurate on wells like its training wells
says nothing about a granite geothermal well. This module is numpy only and never imports a
model: the domain record is plain data (to_dict / from_dict) that travels with the model.

check_applicability(domain, curves, units) returns an Applicability with status
  ok      nothing to report
  warn    run it if you must, but read the reasons
  refuse  do not predict; the reasons say why

Every threshold is a named constant with its reason beside it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Sequence

import numpy as np

# Domain edges are the 0.5th and 99.5th percentiles of the training samples, not min/max, so
# one bad reading in one training well cannot stretch the domain.
EDGE_PCT = (0.5, 99.5)
# Share of a well's samples outside the training edges of one curve (or of any curve).
# 10 % is more than the 1 % that sits outside by construction on a well like the training
# wells, so it warns; above half the well, the model would be extrapolating most of the time.
OUT_FRAC_WARN = 0.10
OUT_FRAC_REFUSE = 0.50
# Fewer valid samples than this and the edges and shares above mean nothing.
MIN_SAMPLES = 200
# Resistivity tools stop reporting at their limit; a value stuck there is a ceiling, not a rock.
SATURATION = {"RDEP": 1950.0}
SATURATION_WARN = 0.005
SATURATION_TOL = 0.999  # >= ceiling * this counts as at the ceiling
LOG10 = frozenset({"RDEP"})  # resistivity spans decades; the model sees log10

_UNIT_FAMILY = {
    "GR": {"gapi": "api", "api": "api"},
    "RHOB": {"g/cm3": "g/cm3", "g/cc": "g/cm3", "gm/cc": "g/cm3"},
    "NPHI": {"m3/m3": "v/v", "v/v": "v/v", "frac": "v/v", "dec": "v/v", "%": "percent", "pu": "percent", "percent": "percent"},
    "RDEP": {"ohm.m": "ohm.m", "ohmm": "ohm.m", "ohm-m": "ohm.m", "ohm.m.": "ohm.m"},
    "DTC": {"us/ft": "us/ft", "usec/ft": "us/ft", "us/f": "us/ft", "us/ft": "us/ft"},
}


def canonical_unit(curve: str, unit: str | None) -> str | None:
    """Unit family of a curve ("m3/m3" and "v/v" are the same), None if blank, the raw text if unknown."""
    if unit is None or not str(unit).strip():
        return None
    u = str(unit).strip().lower()
    return _UNIT_FAMILY.get(curve, {}).get(u, u)


# Common LAS null markers; real nulls must never be fitted or predicted on.
LAS_NULLS = (-999.25, -9999.0, -999.0, -9999.25)


def to_model_space(curve: str, values) -> np.ndarray:
    """float array with NaN for nulls, and log10 for the curves in LOG10 (values <= 0 become NaN)."""
    v = np.asarray(values, dtype=float).copy()
    v[np.isin(v, LAS_NULLS)] = np.nan
    if curve in LOG10:
        v[~(v > 0)] = np.nan
        v = np.log10(v)
    v[~np.isfinite(v)] = np.nan
    return v


@dataclass(frozen=True)
class FeatureDomain:
    name: str
    unit: str | None   # canonical unit the model was trained in
    lo: float          # P0.5 of the training samples, model space
    hi: float          # P99.5
    minimum: float
    maximum: float
    log10: bool


@dataclass(frozen=True)
class TrainingDomain:
    model_id: str
    target: str
    description: str   # what the training wells are, in words
    n_wells: int
    n_samples: int
    features: dict[str, FeatureDomain] = field(default_factory=dict)

    @classmethod
    def from_training(cls, model_id: str, target: str, description: str, n_wells: int,
                      features: Mapping[str, np.ndarray], units: Mapping[str, str | None]) -> "TrainingDomain":
        """features: raw curve values pooled over every training well (not log10 yet)."""
        feats = {}
        n = 0
        for name, raw in features.items():
            v = to_model_space(name, raw)
            v = v[~np.isnan(v)]
            lo, hi = np.percentile(v, EDGE_PCT)
            feats[name] = FeatureDomain(name, canonical_unit(name, units.get(name)), float(lo), float(hi),
                                        float(v.min()), float(v.max()), name in LOG10)
            n = max(n, len(v))
        return cls(model_id, target, description, n_wells, n, feats)

    def to_dict(self) -> dict:
        return {"model_id": self.model_id, "target": self.target, "description": self.description,
                "n_wells": self.n_wells, "n_samples": self.n_samples,
                "features": {k: vars(f) for k, f in self.features.items()}}

    @classmethod
    def from_dict(cls, d: Mapping) -> "TrainingDomain":
        return cls(d["model_id"], d["target"], d["description"], d["n_wells"], d["n_samples"],
                   {k: FeatureDomain(**f) for k, f in d["features"].items()})


@dataclass(frozen=True)
class Reason:
    code: str        # missing_curve | unit_mismatch | unit_not_stated | too_few_samples |
                     # outside_range | outside_range_any | saturated
    severity: str    # warn | refuse
    curve: str | None
    message: str


@dataclass(frozen=True)
class Applicability:
    status: str                 # ok | warn | refuse
    reasons: tuple[Reason, ...]
    outside_fraction: dict[str, float]   # per curve, share of valid samples outside the edges
    any_outside_fraction: float

    def text(self) -> str:
        return "\n".join([self.status.upper()] + [f"  [{r.severity}] {r.code}: {r.message}" for r in self.reasons])


def check_applicability(domain: TrainingDomain, curves: Mapping[str, Sequence[float]],
                        units: Mapping[str, str | None] | None = None) -> Applicability:
    """Compare a well's input curves (raw units, nulls as NaN/None) with the training domain."""
    units = units or {}
    reasons: list[Reason] = []
    model_space: dict[str, np.ndarray] = {}
    outside: dict[str, float] = {}

    for name, fd in domain.features.items():
        if name not in curves:
            reasons.append(Reason("missing_curve", "refuse", name, f"{name} is an input of the model and the well has no {name} curve"))
            continue
        got = canonical_unit(name, units.get(name))
        if got is None:
            reasons.append(Reason("unit_not_stated", "warn", name, f"{name} has no unit; the model was trained in {fd.unit}. The unit is not guessed"))
        elif got != fd.unit:
            reasons.append(Reason("unit_mismatch", "refuse", name, f"{name} is in {units.get(name)!r}, the model was trained in {fd.unit!r}; no automatic conversion"))
        model_space[name] = to_model_space(name, curves[name])

    for name, v in model_space.items():
        fd = domain.features[name]
        valid = v[~np.isnan(v)]
        if len(valid) < MIN_SAMPLES:
            reasons.append(Reason("too_few_samples", "refuse", name, f"{name} has {len(valid)} valid samples, fewer than {MIN_SAMPLES}"))
            continue
        frac = float(np.mean((valid < fd.lo) | (valid > fd.hi)))
        outside[name] = frac
        if frac > OUT_FRAC_WARN:
            sev = "refuse" if frac > OUT_FRAC_REFUSE else "warn"
            shown = lambda x: 10 ** x if fd.log10 else x  # noqa: E731  (report in the curve's own units)
            reasons.append(Reason("outside_range", sev, name,
                                  f"{frac:.0%} of {name} samples are outside the training range {shown(fd.lo):.3g} to {shown(fd.hi):.3g}"
                                  f" (well median {shown(float(np.median(valid))):.3g})"))
        ceiling = SATURATION.get(name)
        if ceiling is not None:
            raw = np.asarray(curves[name], dtype=float)
            raw = raw[np.isfinite(raw)]
            sat = float(np.mean(raw >= ceiling * SATURATION_TOL)) if len(raw) else 0.0
            if sat > SATURATION_WARN:
                reasons.append(Reason("saturated", "warn", name, f"{sat:.1%} of {name} samples sit at the {ceiling:g} tool ceiling; the true value is higher"))

    any_out = 0.0
    names = [n for n in model_space if n in outside]
    if names:
        n_rows = min(len(model_space[n]) for n in names)
        stack = np.vstack([model_space[n][:n_rows] for n in names])
        ok_rows = ~np.isnan(stack).any(axis=0)
        if ok_rows.sum() >= MIN_SAMPLES:
            lo = np.array([domain.features[n].lo for n in names])[:, None]
            hi = np.array([domain.features[n].hi for n in names])[:, None]
            any_out = float(np.mean(((stack < lo) | (stack > hi)).any(axis=0)[ok_rows]))
            if any_out > OUT_FRAC_REFUSE:
                reasons.append(Reason("outside_range_any", "refuse", None,
                                      f"{any_out:.0%} of the samples have at least one input outside the training range"))

    status = "refuse" if any(r.severity == "refuse" for r in reasons) else "warn" if reasons else "ok"
    return Applicability(status, tuple(reasons), outside, any_out)
