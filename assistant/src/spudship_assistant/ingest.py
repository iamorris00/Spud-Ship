"""Read a LAS file into a WellLog without guessing anything the header does not say.

Rules:
- Depth is converted to metres only when the depth unit is known (ft or m). If it is not,
  `depth_m` holds the raw numbers, `depth_unit_source` is None and QC reports an error.
- Nulls are the header NULL value only (no "common null" guessing). They become NaN.
- A blank curve unit stays None. Depth reference and depth type come from the header or
  are "unknown".
- Every array is returned read-only, so later steps cannot change the data by accident.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

import lasio
import numpy as np

# Depth units we can convert, normalised to upper case without spaces or dots.
FEET = {"F", "FT", "FEET", "FOOT", "USFT"}  # all feet (QC treats them alike)
US_SURVEY_FEET = {"USFT", "USSURVEYFOOT", "USSURVEYFEET"}
METRES = {"M", "METER", "METERS", "METRE", "METRES"}
FT_TO_M = 0.3048                 # international foot, exact
USFT_TO_M = 1200 / 3937          # US survey foot = 0.3048006096 m

# Header mnemonics that state where depth is measured from, in order of preference.
# DREF: LAS 2/3 depth reference; LMF: "logging measured from"; DMF: "drilling measured from".
# PDAT (permanent datum) is deliberately NOT used: it is the datum the elevations refer to,
# not the zero of the depth scale.
DEPTH_REFERENCE_KEYS = ("DREF", "LMF", "DMF")
DEPTH_REFERENCE_NAMES = {
    "KB": "KB", "KELLYBUSHING": "KB", "RKB": "KB",
    "RT": "RT", "ROTARYTABLE": "RT",
    "DF": "DF", "DERRICKFLOOR": "DF",
    "GL": "GL", "GROUNDLEVEL": "GL",
    "MSL": "MSL", "MEANSEALEVEL": "MSL",
}


@dataclass(frozen=True)
class Curve:
    mnemonic: str
    unit: str | None          # None when the header unit is blank: never guessed
    description: str
    values: np.ndarray        # float64, NaN where the file had the header NULL value


@dataclass(frozen=True)
class WellLog:
    source_path: str
    sha256: str
    las_version: str
    depth_mnemonic: str
    depth_m: np.ndarray               # metres if depth_unit_source is known, else raw numbers
    depth_unit_source: str | None     # unit as written in the file (e.g. "FT"), None if unknown
    depth_unit_header: dict[str, str | None]  # units of STRT/STOP/STEP and the depth curve
    depth_reference: str              # KB / RT / GL / MSL / "unknown"
    depth_reference_raw: str | None   # header text it came from, e.g. "LMF=KB"
    depth_type: str                   # MD / TVD / "unknown"
    step_header_m: float | None       # STEP from the header, converted like depth
    null_value: float | None
    well: dict[str, str] = field(default_factory=dict)    # ~Well section, as text
    params: dict[str, str] = field(default_factory=dict)  # ~Parameter section, as text
    curves: dict[str, Curve] = field(default_factory=dict)


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _norm(unit: str | None) -> str:
    return re.sub(r"[\s.]", "", (unit or "")).upper()


def _blank_to_none(unit: str | None) -> str | None:
    return unit.strip() if unit and unit.strip() else None


def _depth_factor(unit: str | None) -> float | None:
    u = _norm(unit)
    if u in US_SURVEY_FEET:
        return USFT_TO_M
    if u in FEET:
        return FT_TO_M
    if u in METRES:
        return 1.0
    return None


def _depth_reference(las: lasio.LASFile) -> tuple[str, str | None]:
    for section in (las.well, las.params):
        for key in DEPTH_REFERENCE_KEYS:
            if key in section:
                raw = str(section[key].value).strip()
                name = DEPTH_REFERENCE_NAMES.get(re.sub(r"\s", "", raw).upper(), "unknown")
                return name, f"{key}={raw}"
    return "unknown", None


def _depth_type(mnemonic: str, description: str) -> str:
    text = f"{mnemonic} {description}".upper()
    if "TVD" in text or "TRUE VERTICAL" in text:
        return "TVD"
    if re.search(r"\bMD\b", text) or "MEASURED" in text or "BOREHOLE" in text:
        return "MD"
    return "unknown"


def _float_or_none(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _readonly(a: np.ndarray) -> np.ndarray:
    a = np.array(a, dtype=float)  # own copy
    a.flags.writeable = False
    return a


def read_las(path: str | Path) -> WellLog:
    """Read one LAS file. The file is opened read-only and never written."""
    path = Path(path)
    las = lasio.read(str(path), null_policy="none", engine="normal")
    if len(las.curves) == 0:
        raise ValueError(f"{path}: no curves found")

    null_value = _float_or_none(las.well["NULL"].value) if "NULL" in las.well else None

    def clean(data) -> np.ndarray:
        a = np.array(data, dtype=float)
        if null_value is not None:
            a[np.isclose(a, null_value, rtol=0.0, atol=1e-6)] = np.nan
        a[~np.isfinite(a)] = np.nan
        return a

    depth_curve = las.curves[0]
    unit_header = {
        key: _blank_to_none(las.well[key].unit) if key in las.well else None
        for key in ("STRT", "STOP", "STEP")
    }
    unit_header[depth_curve.mnemonic] = _blank_to_none(depth_curve.unit)
    depth_unit = unit_header[depth_curve.mnemonic] or unit_header["STRT"]
    factor = _depth_factor(depth_unit)
    raw_depth = clean(depth_curve.data)
    depth_m = raw_depth * factor if factor else raw_depth

    step_header_m = None
    if "STEP" in las.well:
        step = _float_or_none(las.well["STEP"].value)
        step_factor = _depth_factor(unit_header["STEP"] or depth_unit)
        if step is not None and step_factor:
            step_header_m = step * step_factor

    reference, reference_raw = _depth_reference(las)
    curves = {
        c.mnemonic: Curve(c.mnemonic, _blank_to_none(c.unit), str(c.descr or "").strip(),
                          _readonly(clean(c.data)))
        for c in las.curves[1:]
    }
    return WellLog(
        source_path=str(path.resolve()),
        sha256=sha256_file(path),
        las_version=str(las.version["VERS"].value) if "VERS" in las.version else "unknown",
        depth_mnemonic=depth_curve.mnemonic,
        depth_m=_readonly(depth_m),
        depth_unit_source=depth_unit if factor else None,
        depth_unit_header=unit_header,
        depth_reference=reference,
        depth_reference_raw=reference_raw,
        depth_type=_depth_type(depth_curve.mnemonic, str(depth_curve.descr or "")),
        step_header_m=step_header_m,
        null_value=null_value,
        well={i.mnemonic: str(i.value).strip() for i in las.well},
        params={i.mnemonic: str(i.value).strip() for i in las.params},
        curves=curves,
    )
