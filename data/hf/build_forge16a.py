#!/usr/bin/env python3
"""Build the Utah FORGE 16A(78)-32 Hugging Face dataset (CC BY 4.0) for the course.

Output (NOT in git): $SPUDSHIP_DATA_DIR/hf/forge16a/
    logs.parquet          full-resolution open-hole logs (ThruBit combo, run 8)
    drilling_10s.parquet  rig time data at 10 s intervals
    survey.parquet        directional survey
    README.md             Hugging Face dataset card

Run:  uv run --extra hf python -I data/hf/build_forge16a.py
Needs the `hf` extra (pyarrow, openpyxl). Sources are fetched with data/fetch.py and
verified against their sha256. Source files are read as data only.

What changes from the source (also written into README.md):
- LAS/CSV null sentinels (-999.25) and non-finite values become real nulls.
- Columns are typed (float64; 0/1 flags and integer codes as int16/int32).
- Depth in metres is added next to the original feet; no other unit is converted.
- Drilling columns get snake_case names; the original name is kept in field metadata.
- Every field carries metadata: unit, source_unit, unit_basis, source_name, description.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent
if str(DATA) not in sys.path:  # our own module; needed when run with python -I
    sys.path.insert(0, str(DATA))

import fetch  # noqa: E402

try:
    import numpy as np
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.csv as pacsv
    import pyarrow.parquet as pq
except ImportError:  # pragma: no cover - depends on the environment
    raise SystemExit("missing the 'hf' extra. Run: uv run --extra hf python -I data/hf/build_forge16a.py")

NULL = -999.25
FT_TO_M = 0.3048            # international foot (logs, rig data)
USFT_TO_M = 1200.0 / 3937.0  # US survey foot (the survey report states usft)
CASING_SHOE_FT = 5110.0      # logger casing shoe, TCOM LAS header CBLO

LOGS_ID = "forge16a-tcom-las"
DRILL_ID = "forge16a-drilling-10s-csv"
SURVEY_ID = "forge16a-survey-xlsx"
REPO_PLACEHOLDER = "<namespace>/<repo>"


def out_dir() -> Path:
    d = fetch.data_dir() / "hf" / "forge16a"
    root = fetch.data_dir().resolve()
    if root not in d.resolve().parents:
        raise SystemExit(f"refusing: {d} is outside {root}")
    return d


# --------------------------------------------------------------------------- helpers

def field(name, typ, unit, description, source_name=None, source_unit=None, unit_basis="source header"):
    md = {
        "unit": unit or "",
        "source_unit": source_unit if source_unit is not None else (unit or ""),
        "unit_basis": unit_basis,
        "source_name": source_name or name,
        "description": description,
    }
    return pa.field(name, typ, metadata={k: str(v) for k, v in md.items()})


def null_mask(values: np.ndarray, sentinels=(NULL,)) -> np.ndarray:
    """True where a value is a null: NaN, +/-inf or equal (to 1e-6) to a sentinel."""
    v = np.asarray(values, dtype="float64")
    mask = ~np.isfinite(v)
    for s in sentinels:
        mask |= np.abs(v - s) < 1e-6
    return mask


def clean_float(values, sentinels=(NULL,)) -> tuple[pa.Array, int]:
    v = np.asarray(values, dtype="float64")
    mask = null_mask(v, sentinels)
    return pa.array(v, type=pa.float64(), mask=mask), int(mask.sum() - (~np.isfinite(v)).sum())


def maybe_int(arr: pa.Array, typ=pa.int16()) -> pa.Array:
    """Cast a float column to an integer type only if every non-null value is integral and fits."""
    if arr.null_count == len(arr):
        return arr
    v = arr.to_numpy(zero_copy_only=False)
    ok = v[~np.isnan(v)]
    info = np.iinfo(typ.to_pandas_dtype())
    if np.all(ok == np.round(ok)) and ok.min() >= info.min and ok.max() <= info.max:
        return pc.cast(arr, typ)
    return arr


def snake(name: str) -> str:
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", name)  # RigEventCode -> Rig_Event_Code
    s = re.sub(r"[^0-9a-zA-Z]+", "_", s).strip("_").lower()
    return re.sub(r"_+", "_", s)


def write(table: pa.Table, path: Path, meta: dict) -> int:
    md = dict(table.schema.metadata or {})
    md.update({k.encode(): str(v).encode() for k, v in meta.items()})
    pq.write_table(table.replace_schema_metadata(md), path, compression="zstd")
    return path.stat().st_size


# --------------------------------------------------------------------------- logs

LAS_UNITS = {"GAPI": "gAPI", "OHMM": "ohm.m", "US/F": "us/ft", "MM/M": "mmho/m", "%": "%", "F": "ft"}


def build_logs(las_path: Path) -> tuple[pa.Table, dict]:
    import lasio

    las = lasio.read(str(las_path), null_policy="none", encoding="latin-1", engine="normal")
    if las.curves[0].unit.upper() not in ("F", "FT"):
        raise ValueError(f"expected depth in ft, got {las.curves[0].unit!r}")
    header_null = float(las.well["NULL"].value)
    depth_ft = np.asarray(las.index, dtype="float64")
    if null_mask(depth_ft).any():
        raise ValueError("depth index has nulls")
    cols, fields, nulled = [], [], {}
    cols.append(pa.array(depth_ft * FT_TO_M))
    fields.append(field("depth_m", pa.float64(), "m", "Measured depth from KB, converted from ft x 0.3048.",
                        source_name="DEPT", source_unit="ft", unit_basis="converted"))
    cols.append(pa.array(depth_ft))
    fields.append(field("depth_ft", pa.float64(), "ft", "Measured depth from KB as in the LAS (DEPT).",
                        source_name="DEPT", source_unit="F"))
    cols.append(pa.array(depth_ft < CASING_SHOE_FT))
    fields.append(field("cased_hole", pa.bool_(), "", f"Derived: True above the logger casing shoe "
                        f"({CASING_SHOE_FT:.0f} ft MD), where readings are inside 9-5/8 in casing.",
                        source_name="(derived from CBLO)", source_unit="", unit_basis="derived"))
    for c in las.curves[1:]:
        arr, n = clean_float(las[c.mnemonic], sentinels=(header_null, NULL))
        nulled[c.mnemonic] = n
        desc = re.sub(r"\s*\{[^}]*\}\s*$", "", c.descr or "").strip()
        unit = LAS_UNITS.get(c.unit.upper(), c.unit)
        if c.mnemonic.startswith("TBIT"):
            desc += ". Saturates at 1950 ohm.m (processing ceiling): treat 1950 as '>= 1950', not a measurement"
        cols.append(arr)
        fields.append(field(c.mnemonic, pa.float64(), unit, desc, source_name=c.mnemonic, source_unit=c.unit))
    table = pa.Table.from_arrays(cols, schema=pa.schema(fields))
    info = {
        "rows": table.num_rows, "nulled": nulled,
        "depth_ft": (float(depth_ft.min()), float(depth_ft.max())),
        "step_ft": las.well["STEP"].value,
        "date": las.well["DATE"].value if "DATE" in las.well else "",
        "tbit10_ceiling_pct": round(100 * float(np.mean(np.asarray(las["TBIT10"]) >= 1949.99)), 1),
    }
    return table, info


# --------------------------------------------------------------------------- drilling

# unit, basis. "Standard copy" = GDR 1283's "Drilling Data Standard" CSV, which carries a units row for
# the matching channel. "column name" = the unit is in the source column name.
STD = "GDR 'Drilling Data Standard' copy (matching channel)"
DRILL_UNITS = {
    "Block Position": ("ft", STD),
    "Weight on Bit": ("klbf", STD),
    "Hookload": ("klbf", STD),
    "Slips Set": ("", "flag 0/1"),
    "ROP Depth/Hour": ("ft/h", STD),
    "MWD Gamma (API)": ("gAPI", "column name"),
    "On Bottom": ("", "flag 0/1"),
    "Top Drive RPM": ("rpm", "column name"),
    "Top Drive Torque (ft-lbs)": ("ft.lbf", "column name (the Standard copy says kft-lbs; values up to ~31,000 fit ft-lbs)"),
    "Flow In": ("gal/min", STD),
    "Pump Pressure": ("psi", STD),
    "SPM Total": ("1/min", STD + "; strokes per minute"),
    "Pit Volume Active": ("", "not stated (bbl likely)"),
    "Pit G/L Active": ("", "not stated (bbl likely)"),
    "Gas Total - units": ("gas units", "column name"),
    "Trip Volume Active": ("", "not stated (bbl likely)"),
    "Trip G/L": ("", "not stated (bbl likely)"),
    "Return Flow": ("%", STD + "; flow percent"),
    "RigMode": ("", "code (not documented in the source)"),
    "ROCKIT - On/Off": ("", "flag 0/1"),
    "RES PS 2MHZ 18IN": ("", "not stated (ohm.m likely)"),
    "RES PS 400KHZ 18IN": ("", "not stated (ohm.m likely)"),
    "MWD Inclination": ("deg", STD),
    "MWD Azimuth": ("deg", STD),
    "MUD TEMP": ("degF", STD),
    "H2S 01": ("ppm", STD),
    "RSS Azimuth": ("deg", "not stated (deg likely)"),
    "RigEventCode": ("", "code (not documented in the source)"),
    "Total Depth": ("ft", "inferred: all depth channels in the Standard copy are ft"),
    "Bit Diameter": ("in", STD),
    "Bit RPM": ("rpm", STD),
    "Depth Hole TVD": ("ft", STD),
    "Differential Pressure": ("psi", STD),
    "Downhole Torque": ("", "conflict: Standard copy says kft-lbs, values up to ~220,000 do not fit"),
    "Drill Mode": ("", "code (not documented in the source)"),
}
INT_COLS = {"Slips Set", "On Bottom", "ROCKIT - On/Off", "Drill Mode", "RigMode", "RigEventCode"}
TIME_FORMAT = "%m/%d/%y %H:%M"


def build_drilling(csv_path: Path) -> tuple[pa.Table, dict]:
    ropts = pacsv.ReadOptions(encoding="latin1")
    with open(csv_path, encoding="latin1", newline="") as f:
        header = next(csv.reader(f))
    if header[0] != "Time":
        raise ValueError(f"expected first column 'Time', got {header[0]!r}")
    unknown = [h for h in header[1:] if h not in DRILL_UNITS]
    if unknown:
        raise ValueError(f"columns without a unit decision: {unknown}")
    types = {h: pa.float64() for h in header[1:]} | {"Time": pa.string()}
    raw = pacsv.read_csv(csv_path, read_options=ropts,
                         convert_options=pacsv.ConvertOptions(column_types=types, null_values=[""],
                                                              strings_can_be_null=True))
    times = pc.strptime(raw["Time"], format=TIME_FORMAT, unit="s").combine_chunks()
    if times.null_count:
        raise ValueError(f"{times.null_count} unparseable timestamps")
    ts = times.cast(pa.int64()).to_numpy()
    back = np.nonzero(np.diff(ts) < 0)[0]
    backsteps = [(str(times[i].as_py()), str(times[i + 1].as_py())) for i in back]

    cols = [pa.array(np.arange(raw.num_rows, dtype="int32")), times]
    fields = [
        field("row", pa.int32(), "", "Row number in the source CSV (0-based). Row order is the true time order.",
              source_name="(row order)", unit_basis="derived"),
        field("time_local", pa.timestamp("s"), "", "Rig clock time, parsed from 'M/D/YY HH:MM'. Naive: the source "
              "states no time zone. Resolution is 1 minute; there are up to 6 rows (10 s apart) per minute.",
              source_name="Time", source_unit="", unit_basis="no time zone stated"),
    ]
    nulled = {}
    for h in header[1:]:
        arr, n = clean_float(raw[h].combine_chunks().to_numpy(zero_copy_only=False))
        nulled[h] = n
        typ = pa.float64()
        if h in INT_COLS:
            arr = maybe_int(arr, pa.int32() if h == "RigEventCode" else pa.int16())
            typ = arr.type
        unit, basis = DRILL_UNITS[h]
        cols.append(arr)
        fields.append(field(snake(h), typ, unit, f"Source column '{h}'.", source_name=h,
                            source_unit="" if basis != "column name" else unit, unit_basis=basis))
    names = [f.name for f in fields]
    if len(set(names)) != len(names):
        raise ValueError("duplicate snake_case names")
    table = pa.Table.from_arrays(cols, schema=pa.schema(fields))
    info = {"rows": table.num_rows, "nulled": nulled, "backsteps": backsteps,
            "time_range": (str(times[0].as_py()), str(times[-1].as_py()))}
    return table, info


# --------------------------------------------------------------------------- survey

SURVEY_COLS = [  # (name, unit, description, sheet header), in sheet order after the leading blank column
    ("station", "", "Survey station number", "Seq #"),
    ("md_usft", "usft", "Measured depth from RKB", "Measured depth"),
    ("inc_deg", "deg", "Inclination", "Incl angle"),
    ("azi_deg", "deg", "Azimuth. North reference not stated in the sheet (header lists magnetic declination 11.29 deg)", "Azimuth"),
    ("course_length_usft", "usft", "Course length", "Course length"),
    ("tvd_usft", "usft", "True vertical depth from RKB", "TVD"),
    ("vs_usft", "usft", "Vertical section", "Vertical section"),
    ("ns_usft", "usft", "North (+) / South (-) offset from the wellhead", "+N/S-"),
    ("ew_usft", "usft", "East (+) / West (-) offset from the wellhead", "+E/W-"),
    ("total_displ_usft", "usft", "Total horizontal displacement", "Total displ"),
    ("displ_azi_deg", "deg", "Azimuth of the total displacement", "At Azim"),
    ("dls_deg_per_100usft", "deg/100usft", "Dog-leg severity (Mason & Taylor)", "DLS"),
    ("tool_type", "", "Survey tool type", "Srvy tool type"),
    ("tool_qual", "", "Survey tool quality code", "Tool qual"),
]


def build_survey(xlsx_path: Path) -> tuple[pa.Table, dict]:
    import openpyxl

    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    ws = wb.active
    rows = []
    for r in ws.iter_rows(values_only=True):
        r = list(r) + [None] * 16
        if (isinstance(r[1], int) and isinstance(r[2], (int, float)) and isinstance(r[13], str)
                and all(isinstance(r[k], (int, float)) for k in range(2, 13))):
            rows.append(r[1:15])
    wb.close()
    if not rows:
        raise ValueError("no survey stations found")
    stations = [r[0] for r in rows]
    if stations != sorted(stations) or len(set(stations)) != len(stations):
        raise ValueError("station numbers are not strictly increasing")
    fields, cols = [], []
    for k, (name, unit, desc, src_name) in enumerate(SURVEY_COLS):
        vals = [r[k] for r in rows]
        if name == "tool_type":
            typ, arr = pa.string(), pa.array([str(v) for v in vals])
        elif name in ("station", "tool_qual"):
            typ, arr = pa.int32(), pa.array([None if v is None else int(v) for v in vals], type=pa.int32())
        else:
            typ, arr = pa.float64(), pa.array([float(v) for v in vals])
        cols.append(arr)
        fields.append(field(name, typ, unit, desc, source_name=src_name,
                            source_unit=unit.replace("usft", "ft (usft per report header)")))
    for src, name, desc in (("md_usft", "md_m", "Measured depth from RKB"), ("tvd_usft", "tvd_m", "TVD from RKB"),
                            ("ns_usft", "ns_m", "North/South offset"), ("ew_usft", "ew_m", "East/West offset")):
        i = [f.name for f in fields].index(src)
        cols.append(pc.multiply(cols[i], USFT_TO_M))
        fields.append(field(name, pa.float64(), "m", f"{desc}, converted from US survey ft x 1200/3937.",
                            source_name=src, source_unit="usft", unit_basis="converted"))
    table = pa.Table.from_arrays(cols, schema=pa.schema(fields))
    md = table["md_usft"].to_numpy()
    return table, {"rows": table.num_rows, "md_usft": (float(md.min()), float(md.max()))}


# --------------------------------------------------------------------------- dataset card

def _col_table(table: pa.Table) -> str:
    lines = ["| Column | Type | Unit | Unit basis | Source name | Description |", "|---|---|---|---|---|---|"]
    for f in table.schema:
        m = {k.decode(): v.decode() for k, v in (f.metadata or {}).items()}
        cells = [f"`{f.name}`", str(f.type), m.get("unit") or "-", m.get("unit_basis", ""),
                 f"`{m.get('source_name', '')}`", m.get("description", "")]
        lines.append("| " + " | ".join(c.replace("|", "/") for c in cells) + " |")
    return "\n".join(lines)


def card(entries: dict, tables: dict, infos: dict, sizes: dict) -> str:
    logs, drill, surv = entries[LOGS_ID], entries[DRILL_ID], entries[SURVEY_ID]
    li, di, si = infos["logs"], infos["drilling_10s"], infos["survey"]
    nulled_drill = sum(di["nulled"].values())
    backs = "; ".join(f"{a} -> {b}" for a, b in di["backsteps"]) or "none"
    yaml = f"""---
license: cc-by-4.0
pretty_name: "Utah FORGE 16A(78)-32: open-hole logs, 10 s drilling data and directional survey"
language:
- en
tags:
- geothermal
- drilling
- well-logs
- petrophysics
- utah-forge
- las
size_categories:
- 100K<n<1M
configs:
- config_name: logs
  data_files:
  - split: train
    path: logs.parquet
- config_name: drilling_10s
  data_files:
  - split: train
    path: drilling_10s.parquet
- config_name: survey
  data_files:
  - split: train
    path: survey.parquet
---
"""
    body = f"""
# Utah FORGE 16A(78)-32: logs, drilling data and survey

Curated Parquet copy of three public files from the U.S. DOE Utah FORGE geothermal project, well 16A(78)-32
(Beaver County, Utah; highly deviated, 65 deg below about 6,000 ft MD; TD 10,987 ft MD / 8,559 ft TVD; granite below
about 4,700 ft). Prepared for the Spud & Ship course, where it is streamed by the drilling and well-log labs.

| Config | File | Rows | Columns | Size (bytes) | Source file |
|---|---|---:|---:|---:|---|
| `logs` | logs.parquet | {tables['logs'].num_rows:,} | {tables['logs'].num_columns} | {sizes['logs']:,} | {logs['filename']} (member of `16A(78)-32 Schlumberger.zip`) |
| `drilling_10s` | drilling_10s.parquet | {tables['drilling_10s'].num_rows:,} | {tables['drilling_10s'].num_columns} | {sizes['drilling_10s']:,} | {drill['filename']} |
| `survey` | survey.parquet | {tables['survey'].num_rows:,} | {tables['survey'].num_columns} | {sizes['survey']:,} | {surv['filename']} |

```python
from datasets import load_dataset
logs = load_dataset("{REPO_PLACEHOLDER}", "logs", split="train")
drill = load_dataset("{REPO_PLACEHOLDER}", "drilling_10s", split="train", streaming=True)
```

Units live in each Parquet field's metadata (`unit`, `source_unit`, `unit_basis`, `source_name`, `description`):
`pyarrow.parquet.read_schema(path).field("GR_TMG").metadata`.

## Sources and licence

Licence: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), same as the sources. If you use this dataset,
cite the original data sets:

- **Logs** (GDR submission 1292, {logs['source_page']}, DOI https://doi.org/10.15121/1777912):
  {logs['attribution']}
- **Drilling data and survey** (GDR submission 1283, {drill['source_page']}, DOI https://doi.org/10.15121/1776602):
  {drill['attribution']}

Source files and their sha256 (verified at build time):

| Source | URL | sha256 |
|---|---|---|
| {logs['filename']} | {logs['url']} (ZIP member) | `{logs['sha256']}` |
| {drill['filename']} | {drill['url']} | `{drill['sha256']}` |
| {surv['filename']} | {surv['url']} | `{surv['sha256']}` |

## Changes made

- **Nulls:** `-999.25` (and NaN/inf) became real nulls. Nothing else was removed, clipped or despiked: outliers are
  kept exactly as published. Values set to null: logs {sum(li['nulled'].values()):,}; drilling {nulled_drill:,}
  ({', '.join(f'{k}: {v:,}' for k, v in di['nulled'].items() if v)}).
- **Types:** numbers are float64; 0/1 flags and integer codes are int16/int32 (nullable).
- **Depth:** metres added next to the source feet (`depth_m` = `depth_ft` x 0.3048 for logs; survey `*_m` = US survey
  ft x 1200/3937). No other unit was converted: values keep their source units, stated per column.
- **Names:** drilling columns are snake_case; the original header is in `source_name`. Log curves keep their LAS mnemonics.
- **Added columns:** logs `cased_hole` (depth above the 5,110 ft logger casing shoe); drilling `row` (source row order).
- **Time:** `time_local` is parsed from `M/D/YY HH:MM` and left **naive** because the source states no time zone.

## Columns

### logs ({li['depth_ft'][0]:,.1f}-{li['depth_ft'][1]:,.1f} ft MD from KB, step {li['step_ft']} ft; logged {li['date']})

Schlumberger ThruBit combo, run 8. Depth reference **KB** (KB 5,435.5 ft and GL 5,403.5 ft above MSL per the LAS header),
**MD**. Source LAS: `{logs['filename']}`.

{_col_table(tables['logs'])}

### drilling_10s ({di['time_range'][0]} to {di['time_range'][1]}, rig clock)

{_col_table(tables['drilling_10s'])}

### survey ({si['rows']} stations, {si['md_usft'][0]:,.0f}-{si['md_usft'][1]:,.0f} usft MD)

Depth reference **RKB** per the survey report header: GL 5,414 usft and KB 5,444 usft above MSL (RKB 30 ft above GL).
Minimum curvature; DLS by Mason & Taylor.

{_col_table(tables['survey'])}

## Known caveats

- **No measured bulk density.** No LAS in the FORGE 16A package has RHOB/RHOZ or PEF. Processed Schlumberger files
  carry only density porosity (DPHI) and sonic-modelled densities (RHOB_Gardner, RHOB_model), which are not in this
  dataset. Raw density may exist in DLIS files that were not inspected.
- **Resistivity ceiling.** The array induction curves saturate at **1950 ohm.m**: TBIT10 is at the ceiling in
  {li['tbit10_ceiling_pct']}% of samples, TBIT20-90 in roughly 1-2.5%. Treat 1950 as "at least 1950", never as a value.
- **Casing.** Log readings above 5,110 ft MD (`cased_hole = True`) are inside 9-5/8 in casing, not formation.
- **Domain.** Granite and metamorphic rock in a geothermal well. Models trained on sedimentary basins do not apply.
- **Different datums.** The logs (KB 5,435.5 ft, 32 ft above GL 5,403.5 ft) and the survey (RKB 5,444 usft, 30 ft above
  GL 5,414 usft) quote different elevations. Check before tying logs to the survey or converting to TVDSS.
- **Drilling time.** `time_local` has 1-minute resolution (up to six 10 s rows share one timestamp), no stated time zone,
  and is not strictly increasing. Backward steps: {backs}. A one-hour step back on 1 Nov 2020 would match the end of US
  daylight saving time, which suggests local time (America/Denver), but this is not confirmed. Use `row` for ordering.
- **Drilling values.** Published as recorded, with obvious spikes kept, e.g. `total_depth` and `depth_hole_tvd` reach
  735,423, ROP and Bit RPM have spikes far beyond physical limits, and `mwd_gamma_api`, `res_ps_*` and `rss_azimuth`
  are 0 wherever present. `rig_mode` and `rig_event_code` include 999 and are undocumented. Clean before modelling.
- **Units.** Several drilling units are not stated by the source (`unit_basis` says so). `downhole_torque` has a unit
  conflict between the two published copies and is left without a unit.

## Build

Built with `data/hf/build_forge16a.py` from the Spud & Ship repository (`uv run --extra hf python -I data/hf/build_forge16a.py`).
"""
    return yaml + body


# --------------------------------------------------------------------------- main

def main() -> int:
    entries = {e["id"]: e for e in fetch.load_manifest()}
    paths = {i: fetch.fetch(entries[i]) for i in (LOGS_ID, DRILL_ID, SURVEY_ID)}
    out = out_dir()
    out.mkdir(parents=True, exist_ok=True)
    common = {"license": "CC-BY-4.0", "well": "Utah FORGE 16A(78)-32",
              "built_by": "spudship data/hf/build_forge16a.py"}
    builders = {
        "logs": (build_logs, LOGS_ID),
        "drilling_10s": (build_drilling, DRILL_ID),
        "survey": (build_survey, SURVEY_ID),
    }
    tables, infos, sizes = {}, {}, {}
    for name, (fn, src) in builders.items():
        table, info = fn(paths[src])
        e = entries[src]
        meta = dict(common, source_url=e["url"], source_page=e["source_page"], source_sha256=e.get("sha256", ""),
                    attribution=e["attribution"])
        path = out / f"{name}.parquet"
        sizes[name] = write(table, path, meta)
        tables[name], infos[name] = table, info
        print(f"{path.name}: {table.num_rows:,} rows, {table.num_columns} columns, {sizes[name]:,} bytes")
        print("  columns:", ", ".join(table.schema.names))
        nulled = {k: v for k, v in info.get("nulled", {}).items() if v}
        if nulled:
            print("  -999.25 -> null:", nulled)
    readme = out / "README.md"
    readme.write_text(card(entries, tables, infos, sizes), encoding="utf-8", newline="\n")
    print(f"README.md: {readme.stat().st_size:,} bytes")
    print(f"backward time steps in drilling_10s: {infos['drilling_10s']['backsteps']}")
    print(f"built in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
