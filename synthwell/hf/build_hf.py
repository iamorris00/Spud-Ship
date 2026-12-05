#!/usr/bin/env python3
"""Build the SW-field Hugging Face dataset (CC BY 4.0): six synthetic wells as Parquet configs + a dataset card.

SYNTHETIC DATA. NOT REAL. Nothing here comes from a real well, field or company.

Output (NOT in git): $SPUDSHIP_DATA_DIR/hf/synthwell-field/   (default ~/.spudship/data/hf/synthwell-field/)
    logs.parquet                open-hole logs, 7 curves every 0.2 m, + tvd_m
    survey.parquet              directional surveys
    drilling_10s.parquet        10 s drilling time series, 8 1/2 in section
    production_monthly.parquet  monthly gas/water (the dry hole has no rows)
    dts.parquet                 distributed temperature sensing, long format
    tops.parquet                formation tops (and the gas-water contact) per well: MD, TVD, TVDSS
    wells.parquet               one row per well: location, KB, TD, trajectory type, status
    README.md                   dataset card (configs, units, planted defects, generator version and seed)

Run (from synthwell/):
    uv run python hf/build_hf.py                 # generates the field (seed 2026) first if needed
    uv run python hf/build_hf.py --src <dir>     # use an existing `synthwell field` output

Every column carries Parquet field metadata `unit` and `description`; every file carries the banner and licence.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import sys
from pathlib import Path

try:
    import pyarrow as pa
    import pyarrow.parquet as pq
    import yaml
except ImportError:  # pragma: no cover
    raise SystemExit("missing pyarrow/pyyaml: run this with `uv run python hf/build_hf.py` inside synthwell/")

from synthwell import __version__
from synthwell.common import BANNER, CURVES, LICENCE
from synthwell.field import FIELD_GWC_TVDSS_M, generate_field
from synthwell.fieldcard import TOPS_COLUMNS, WELL_COLUMNS

SEED = 2026
N_WELLS = 6
MAX_TOTAL_BYTES = 150 * 1024 * 1024
REPO_PLACEHOLDER = "<namespace>/<repo>"
CARD_BANNER = "SYNTHETIC — not real data"
CONFIGS = ["logs", "survey", "drilling_10s", "production_monthly", "dts", "tops", "wells"]


def data_dir() -> Path:
    return Path(os.environ.get("SPUDSHIP_DATA_DIR") or Path.home() / ".spudship" / "data").expanduser()


def out_dir() -> Path:
    d = data_dir() / "hf" / "synthwell-field"
    if data_dir().resolve() not in d.resolve().parents:
        raise SystemExit(f"refusing: {d} is outside {data_dir()}")
    return d


def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"


def field_meta(schema: pa.Schema) -> dict:
    return {f.name: (f.metadata or {}) for f in schema}


def stack(files: list[tuple[str, Path]], extra: dict | None = None, drop: tuple = ()) -> pa.Table:
    """Concatenate per-well Parquet files into one table with a leading well_id column."""
    tables, ref = [], None
    for well, p in files:
        t = pq.read_table(p)
        t = t.drop_columns([c for c in drop if c in t.column_names])
        if "well_id" in t.column_names:
            t = t.drop_columns(["well_id"])
        if ref is None and t.num_rows:
            ref = t.schema
        tables.append((well, t))
    ref = ref or tables[0][1].schema
    out = []
    for well, t in tables:
        t = t.select(ref.names).cast(pa.schema([pa.field(f.name, f.type) for f in ref]))
        out.append(t.add_column(0, "well_id", pa.array([well] * t.num_rows, type=pa.string())))
    return pa.concat_tables(out), pq.read_schema(files[0][1])


def with_metadata(table: pa.Table, units: dict, descs: dict, note: str) -> pa.Table:
    fields = [pa.field(f.name, f.type, metadata={"unit": units[f.name], "description": descs[f.name]}) for f in table.schema]
    meta = {"synthwell.banner": BANNER, "synthwell.licence": LICENCE, "synthwell.version": __version__,
            "synthwell.note": note}
    return pa.Table.from_arrays(table.columns, schema=pa.schema(fields, metadata=meta))


def build_csv_table(path: Path, columns: list[tuple[str, str, str]], types: dict) -> pa.Table:
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    arrays = []
    for name, _, _ in columns:
        vals = [r[name] for r in rows]
        typ = types.get(name, "str")
        if typ == "float":
            arrays.append(pa.array([float(v) for v in vals], type=pa.float64()))
        elif typ == "bool":
            arrays.append(pa.array([v == "True" for v in vals], type=pa.bool_()))
        elif typ == "ts":
            arrays.append(pa.array([v for v in vals], type=pa.string()).cast(pa.timestamp("s")))
        else:
            arrays.append(pa.array(vals, type=pa.string()))
    return pa.Table.from_arrays(arrays, names=[c[0] for c in columns])


def build_tables(src: Path, seed: int) -> tuple[dict, dict]:
    wells = [r["well_id"] for r in csv.DictReader(open(src / "wells.csv", encoding="utf-8"))]
    pf = lambda suffix: [(w, src / w / f"{w}_{suffix}.parquet") for w in wells]  # noqa: E731
    tables, notes = {}, {}

    t, sch = stack(pf("openhole"))
    tv = {}
    for w, p in pf("openhole_truth"):                       # TVD from KB along the same path, no answer-key columns
        tt = pq.read_table(p, columns=["md_m", "tvd_m"])
        tv[w] = tt
    tvd = pa.concat_tables(tv.values()).column("tvd_m")
    t = t.add_column(2, "tvd_m", tvd)
    md_ok = pa.concat_tables(tv.values()).column("md_m").equals(t.column("md_m"))
    assert md_ok, "md mismatch between logs and truth"
    fm = field_meta(sch)
    units = {"well_id": "1", "tvd_m": "m", **{k: v[b"unit"].decode() for k, v in fm.items() if b"unit" in v}}
    descs = {"well_id": "Well identifier (SW-1 ... SW-6)", "tvd_m": "True vertical depth from KB (same path as the survey)",
             **{k: v[b"description"].decode() for k, v in fm.items() if b"description" in v}}
    tables["logs"] = with_metadata(t, units, descs, "Open-hole logs. MD and TVD from KB. Planted QC defects present; see the card.")

    for cfg, suffix, note in (("survey", "survey", "Directional survey, minimum curvature. MD and TVD from KB."),
                              ("drilling_10s", "drilling_10s", "10 s rig data, 8 1/2 in section. Depths are MD from KB."),
                              ("production_monthly", "production_monthly", "Monthly gas and water. SW-5 (dry hole) has no rows."),
                              ("dts", "dts", "DTS, long format: one row per (time, depth). MD along the fibre and TVD from KB.")):
        t, sch = stack(pf(suffix), drop=("well_id",) if cfg == "production_monthly" else ())
        fm = field_meta(sch)
        units = {"well_id": "1", **{k: v[b"unit"].decode() for k, v in fm.items()}}
        descs = {"well_id": "Well identifier (SW-1 ... SW-6)", **{k: v[b"description"].decode() for k, v in fm.items()}}
        tables[cfg] = with_metadata(t, units, descs, note)

    tt = build_csv_table(src / "tops.csv", TOPS_COLUMNS, {"md_m": "float", "tvd_m": "float", "tvdss_m": "float", "x_m": "float",
                                                           "y_m": "float", "in_logged_interval": "bool"})
    tables["tops"] = with_metadata(tt, {c[0]: c[1] for c in TOPS_COLUMNS}, {c[0]: c[2] for c in TOPS_COLUMNS},
                                   "Formation tops and gas-water contact per well. MD and TVD from KB; TVDSS below mean sea level.")
    wt = build_csv_table(src / "wells.csv", WELL_COLUMNS,
                         {**{k: "float" for k in ("x_m", "y_m", "kb_elev_m", "gl_elev_m", "shoe_md_m", "td_md_m", "td_tvd_m", "td_x_m",
                                                  "td_y_m", "max_inc_deg", "hold_azimuth_deg", "gas_column_tvt_m", "gwc_tvdss_m")},
                          "drill_start_utc": "ts"})
    tables["wells"] = with_metadata(wt, {c[0]: c[1] for c in WELL_COLUMNS}, {c[0]: c[2] for c in WELL_COLUMNS},
                                    "One row per well. Local synthetic grid; not a real location.")
    return tables, notes


def column_table(t: pa.Table) -> str:
    rows = ["| Column | Type | Unit | Description |", "|---|---|---|---|"]
    for f in t.schema:
        rows.append(f"| `{f.name}` | {f.type} | {f.metadata[b'unit'].decode()} | {f.metadata[b'description'].decode()} |")
    return "\n".join(rows)


def md_table(rows: list[dict], cols: list[str], heads: list[str]) -> str:
    return "\n".join(["| " + " | ".join(heads) + " |", "|" + "---|" * len(heads)] +
                     ["| " + " | ".join(str(r[c]).replace("|", "/") for c in cols) + " |" for r in rows])


def card(src: Path, seed: int, tables: dict, sizes: dict, sums: dict) -> str:
    wells = list(csv.DictReader(open(src / "wells.csv", encoding="utf-8")))
    planted = yaml.safe_load((src / "planted_defects.yaml").read_text(encoding="utf-8"))
    model = yaml.safe_load((src / "field_model.yaml").read_text(encoding="utf-8"))
    st = model["structure"]
    total = sum(sizes.values())
    cfg_rows = "\n".join(f"| `{c}` | {c}.parquet | {tables[c].num_rows:,} | {tables[c].num_columns} | {sizes[c]:,} |" for c in CONFIGS)
    yml_cfg = "\n".join(f"- config_name: {c}\n  data_files:\n  - split: train\n    path: {c}.parquet" for c in CONFIGS)
    defect_sections = []
    for w in planted["wells"]:
        info = planted["wells"][w]
        defect_sections.append(f"### {w}: {info['role']}\n\n" + md_table(info["events"], ["id", "kind", "what", "where"], ["ID", "Kind", "What", "Where"]))
    col_sections = "\n\n".join(f"### `{c}`\n\n{column_table(tables[c])}" for c in CONFIGS)
    wtab = md_table(wells, ["well_id", "x_m", "y_m", "kb_elev_m", "td_md_m", "td_tvd_m", "trajectory_type", "max_inc_deg", "status",
                            "gas_column_tvt_m", "gwc_tvdss_m"],
                    ["Well", "x (m)", "y (m)", "KB (m)", "TD MD (m)", "TD TVD (m)", "Trajectory", "Max inc (deg)", "Status", "Gas TVT (m)",
                     "GWC TVDSS (m)"])
    sha = "\n".join(f"| `{c}.parquet` | `{sums[c]}` |" for c in CONFIGS)
    return f"""---
license: cc-by-4.0
pretty_name: "SW-field: a synthetic six-well gas field (logs, survey, 10 s drilling, production, DTS, tops)"
language:
- en
tags:
- synthetic
- oil-and-gas
- well-logs
- drilling
- petrophysics
- production
- dts
- teaching
size_categories:
- 1M<n<10M
configs:
{yml_cfg}
---

# SW-field: a synthetic six-well gas field

> **{CARD_BANNER}.** Every number in this dataset is generated. No real well, field, operator, service company, tool or measurement
> is represented. Prepared for the Spud & Ship course so labs can split **by well**. Do not use it to calibrate real interpretation parameters.

Six wells (SW-1 to SW-6) of one small gas field, built by the open-source `synthwell` generator: planar dipping geology shared by all wells
(tops shift coherently with dip, thickness and trajectory), porosity and water saturation that vary between wells, one dry hole, one well in a
separate compartment with a deeper gas-water contact, and different trajectories (vertical, J-shaped, S-shaped, high-angle). Planted defects are
listed per well below, so a QC lab can be graded against a known answer.

- Generator: `synthwell` {__version__} (`synthwell field --seed {seed} --wells {N_WELLS}`), seed **{seed}**. Same seed, same files (on the same Python and library versions).
- Licence: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); credit "Spud & Ship synthwell".
- Total size: {human(total)} ({total:,} bytes).

| Config | File | Rows | Columns | Size (bytes) |
|---|---|---:|---:|---:|
{cfg_rows}

```python
from datasets import load_dataset
logs = load_dataset("{REPO_PLACEHOLDER}", "logs", split="train")
tops = load_dataset("{REPO_PLACEHOLDER}", "tops", split="train")
# split by well, never at random across rows:
train = logs.filter(lambda r: r["well_id"] in ("SW-1", "SW-2", "SW-3", "SW-4"))
test = logs.filter(lambda r: r["well_id"] in ("SW-5", "SW-6"))
```

Units live in each Parquet field's metadata (`unit`, `description`): `pyarrow.parquet.read_schema(path).field("RHOB").metadata`.

## Datum, grid and units

- Depths are metres **from KB** of each well; every depth column says MD (along the hole) or TVD (vertical). `tvdss_m` is TVD minus KB elevation,
  the common reference across wells. KB is 6 m above ground level; elevations are above mean sea level.
- `x_m`, `y_m` are metres on a **local synthetic grid** (x east, y north), origin at the SW-1 wellhead. It is not a real projection or place.
- SI-based units: m, kPa, kN, kN.m, m3, m3/min, m/h, degC, kg/m3, us/m, v/v, ohm.m. gAPI is the API unit; rpm and degrees are accepted non-SI units.
- Nulls are real Parquet nulls (never -999.25). Do not average, plot or train on them blindly.

## The field

Planar layer-cake of twelve beds (B01..B12): regional dip {st['dip_deg']} deg down toward azimuth {st['dip_azimuth_deg']:.0f} deg, bed thicknesses
changing linearly across the field. Gas is in sand B06 above a flat gas-water contact at {FIELD_GWC_TVDSS_M:.0f} m TVDSS; B08 is a wet sand.
SW-1 and SW-2 are gas to the base of B06; SW-3 and SW-6 cross the field contact inside B06; SW-4 sits in a separate compartment whose contact is
22 m deeper; SW-5 lies down-dip with B06 entirely below the contact (dry hole, no production rows).

{wtab}

Rock physics: Archie (a=1, m=2, n=2, Rw=0.06 ohm.m), Sxo = Sw^0.25, volumetric density and neutron, Wyllie sonic, linear Vsh gamma ray.
`tops` gives, for each well, the MD, TVD and TVDSS where the wellbore crosses each top and the grid x, y of that crossing point.

## Columns

{col_sections}

## Planted defects and events, per well

Normal behaviour that is **not** a defect, in every well: connection flowback (pumps off, flow out above flow in for about two minutes) and mud additions
(pit +3 m3, no imbalance) in `drilling_10s`. A production month with `days_on = 0` is zero, not missing. The washout (E1) is real hole damage, not a tool defect.

{(chr(10) * 2).join(defect_sections)}

## Reproduce and verify

`cd synthwell && uv run synthwell field --seed {seed} --wells {N_WELLS} --out <dir> && uv run python hf/build_hf.py --src <dir>`.

| File | sha256 |
|---|---|
{sha}

## Limitations

Planar horizons with one constant dip; no faults (SW-4's separate contact is declared, not modelled); one gas sand. Archie is exact in clean beds by
construction. The rig model is a state machine, not hydraulics; the DTS model is a simple Ramey exchange; production is one decline family per well
with no interference. A teaching model: plausible, internally consistent, deliberately imperfect where a lab needs a defect to find.
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build the SW-field Hugging Face dataset folder (Parquet configs + README.md).")
    ap.add_argument("--seed", type=int, default=SEED, help="field seed (default 2026); ignored with --src")
    ap.add_argument("--src", default=None, help="an existing `synthwell field` output directory")
    ap.add_argument("--out", default=None, help="output folder (default: <data dir>/hf/synthwell-field)")
    a = ap.parse_args(argv)

    src = Path(a.src) if a.src else data_dir() / "synthwell" / f"field-{a.seed}"
    if not (src / "wells.csv").is_file():
        print(f"generating the field (seed {a.seed}) into {src} ...")
        generate_field(a.seed, src, N_WELLS)
    seed = yaml.safe_load((src / "planted_defects.yaml").read_text(encoding="utf-8"))["seed"]
    out = Path(a.out) if a.out else out_dir()
    out.mkdir(parents=True, exist_ok=True)

    tables, _ = build_tables(src, seed)
    sizes, sums = {}, {}
    for c in CONFIGS:
        p = out / f"{c}.parquet"
        pq.write_table(tables[c], p, compression="zstd", compression_level=9, version="2.6", row_group_size=500_000)
        sizes[c] = p.stat().st_size
        sums[c] = hashlib.sha256(p.read_bytes()).hexdigest()
    total = sum(sizes.values())
    if total > MAX_TOTAL_BYTES:
        raise SystemExit(f"total {human(total)} exceeds the 150 MB budget")
    (out / "README.md").write_text(card(src, seed, tables, sizes, sums), encoding="utf-8", newline="\n")

    print(f"synthwell {__version__}, field seed {seed}; {BANNER}")
    print(f"{'config':20} {'rows':>12} {'cols':>5} {'bytes':>12}")
    for c in CONFIGS:
        print(f"{c:20} {tables[c].num_rows:>12,} {tables[c].num_columns:>5} {sizes[c]:>12,}  ({human(sizes[c])})")
    readme = out / "README.md"
    print(f"{'README.md':20} {'':>12} {'':>5} {readme.stat().st_size:>12,}")
    print(f"total parquet: {total:,} bytes ({human(total)}); folder: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
