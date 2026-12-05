#!/usr/bin/env python3
"""Build data/samples/web/<well-id>/logs.json, the log sample the course site draws.

Well: Utah FORGE 16A(78)-32, Schlumberger ThruBit combo run 8 (26 Dec 2020), the only
open-hole log file in the FORGE 16A package with GR, resistivity, neutron and sonic
together (see data/INVENTORY.md). Source LAS is fetched with data/fetch.py.

Run:  uv run python -I data/build_web_sample.py

Output contract (consumed by the site):
  {"well": {"id", "name", "source_url", "licence", "attribution"},
   "depth": {"reference": "KB|RT|GL|MSL|unknown", "type": "MD|TVD", "unit": "m",
             "description", "values": [...]},
   "null_value": -999.25,
   "curves": [{"mnemonic", "unit", "description", "values": [... null for nulls ...]}]}

Rules applied: depth converted ft -> m (exact 0.3048), LAS nulls and non-finite values
become JSON null (never -999.25), at most 4000 depth samples (every k-th sample kept),
file under 2 MB. The LAS file is read as data only.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:  # our own module; needed when run with python -I
    sys.path.insert(0, str(HERE))

import fetch  # noqa: E402

FT_TO_M = 0.3048
NULL_VALUE = -999.25
MAX_SAMPLES = 4000
MAX_BYTES = 2 * 1024 * 1024
REFERENCES = {"KB", "RT", "GL", "MSL"}
FEET = {"F", "FT", "FEET", "FOOT"}
METRES = {"M", "METER", "METERS", "METRE", "METRES"}

SOURCE_ID = "forge16a-tcom-las"
SAMPLE_ID = "forge16a-web-logs"
WELL_ID = "forge-16a78-32"
RES_NOTE = ("Values of 1950 ohm.m are the tool processing ceiling (saturation), not a measurement. "
            "Above the casing shoe (1557.5 m) the reading is not formation resistivity.")
CURVES = [
    {"mnemonic": "GR_TMG", "unit": "gAPI", "las_unit": "GAPI",
     "description": "Gamma ray, ThruBit TMG. LAS unit GAPI."},
    {"mnemonic": "TBIT20", "unit": "ohm.m", "las_unit": "OHMM",
     "description": "Array induction resistivity, 20 in depth of investigation, 2 ft resolution. LAS unit OHMM. " + RES_NOTE},
    {"mnemonic": "TBIT90", "unit": "ohm.m", "las_unit": "OHMM",
     "description": "Array induction resistivity, 90 in depth of investigation (deep), 2 ft resolution. LAS unit OHMM. " + RES_NOTE},
    {"mnemonic": "TNPH", "unit": "%", "las_unit": "%",
     "description": "Thermal neutron porosity, limestone matrix, in percent (not v/v). LAS unit %."},
    {"mnemonic": "DTCO_MH", "unit": "us/ft", "las_unit": "US/F",
     "description": "Compressional slowness, monopole high frequency. LAS unit US/F."},
]


def clean_values(values, null_value: float = NULL_VALUE, ndigits: int = 4) -> list:
    """Return a JSON-ready list: LAS nulls, NaN and +/-inf become None, others are rounded floats.

    A value counts as null when it equals the header NULL value or the standard -999.25
    (to 1e-6), so a file whose header declares another sentinel is still caught on both.
    """
    sentinels = {float(null_value), NULL_VALUE}
    out = []
    for v in values:
        if v is None:
            out.append(None)
            continue
        f = float(v)
        if not math.isfinite(f) or any(abs(f - s) < 1e-6 for s in sentinels):
            out.append(None)
        else:
            out.append(round(f, ndigits))
    return out


def norm_unit(unit) -> str:
    """Unit for comparison: upper case, without spaces, dots, dashes or underscores (ohm.m == OHMM)."""
    return "".join(ch for ch in str(unit or "").upper() if ch not in " .-_")


def decimation_step(n: int, max_samples: int = MAX_SAMPLES) -> int:
    return max(1, math.ceil(n / max_samples))


def _header(las, key):
    for section in (las.well, las.params):
        if key in section:
            v = section[key].value
            return str(v).strip() if v is not None else ""
    return ""


def build(las_path: Path, well: dict, curves: list[dict], max_samples: int = MAX_SAMPLES,
          depth_type: str = "MD", extra_depth_note: str = "") -> dict:
    """Read one LAS (as data, no nulls substituted by the reader) and return the contract dict."""
    import lasio

    las = lasio.read(str(las_path), null_policy="none", encoding="latin-1", engine="normal")
    header_null = _header(las, "NULL")
    null_value = float(header_null) if header_null else NULL_VALUE

    depth_unit = (las.curves[0].unit or las.well["STRT"].unit or "").strip().upper()
    raw_depth = [float(x) for x in las.index]
    if any(d is None for d in clean_values(raw_depth, null_value=null_value)):
        raise ValueError("depth index contains nulls; refusing to build")
    if depth_unit in FEET:
        factor, converted = FT_TO_M, f"converted from ft (LAS unit {las.curves[0].unit}) x 0.3048"
    elif depth_unit in METRES:
        factor, converted = 1.0, "source unit m"
    else:
        raise ValueError(f"unknown depth unit {depth_unit!r} in {las_path.name}; refusing to guess")

    ref = (_header(las, "LMF") or _header(las, "DMF")).upper()
    reference = ref if ref in REFERENCES else "unknown"

    step = decimation_step(len(raw_depth), max_samples)
    idx = list(range(0, len(raw_depth), step))
    depth_m = clean_values([raw_depth[i] * factor for i in idx], null_value=float("nan"))
    if not all(b > a for a, b in zip(depth_m, depth_m[1:])):
        raise ValueError("depth index is not strictly increasing; refusing to build")

    note = (f"{depth_type} from {reference if reference != 'unknown' else 'an unstated reference'}; "
            f"{converted}; every {step} sample(s) kept from {len(raw_depth)} "
            f"(source step {las.well['STEP'].value} {las.curves[0].unit}).")
    if extra_depth_note:
        note += " " + extra_depth_note

    out_curves = []
    for c in curves:
        las_unit = las.curves[c["mnemonic"]].unit
        if norm_unit(las_unit) != norm_unit(c["las_unit"]):
            raise ValueError(f"curve {c['mnemonic']}: LAS unit {las_unit!r} does not match "
                             f"expected unit {c['las_unit']!r}; refusing to build")
        data = las[c["mnemonic"]]
        out_curves.append({
            "mnemonic": c["mnemonic"],
            "unit": c["unit"],
            "description": c["description"],
            "values": clean_values([data[i] for i in idx], null_value=null_value),
        })

    return {
        "well": well,
        "depth": {"reference": reference, "type": depth_type, "unit": "m",
                  "description": note, "values": depth_m},
        "null_value": NULL_VALUE,
        "curves": out_curves,
    }


def write_json(doc: dict, path: Path) -> int:
    text = json.dumps(doc, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    if len(text.encode()) > MAX_BYTES:
        raise ValueError(f"logs.json would be {len(text)} bytes, over the {MAX_BYTES} limit")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n", encoding="ascii", newline="\n")
    return path.stat().st_size


def main() -> int:
    entries = fetch.load_manifest()
    src = fetch.get_entry(entries, SOURCE_ID)
    sample = fetch.get_entry(entries, SAMPLE_ID)
    las_path = fetch.fetch(src)
    well = {
        "id": WELL_ID,
        "name": "Utah FORGE 16A(78)-32",
        "source_url": src["source_page"],
        "licence": sample["licence"],
        "attribution": sample["attribution"],
    }
    doc = build(
        las_path, well, CURVES,
        extra_depth_note=("Highly deviated well (65 deg below about 1830 m MD), so MD is not TVD. "
                          "KB is 32 ft (9.75 m) above ground level; ground level 5403.5 ft (1647.0 m) above MSL. "
                          "Logger casing shoe at 5110 ft (1557.5 m) MD: readings above it are inside 9-5/8 in casing."),
    )
    out = fetch.repo_path(sample)  # rejects absolute paths and anything outside the repo
    size = write_json(doc, out)
    print(f"wrote {out} ({size} bytes, {len(doc['depth']['values'])} depth samples, "
          f"curves {[c['mnemonic'] for c in doc['curves']]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
