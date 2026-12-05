"""Build the lab 5.1 SQLite database: a seeded subset of Brazilian onshore wells from ANP open data.

Usage (from the repository root):

    uv run python data/fetch.py anp-well-month-hf --yes
    uv run --with pandas --with pyarrow python -I site/scripts/lab51_build_sqlite.py [--src PARQUET] [--out SQLITE]

Input: `well_month.parquet` of lorenamelos/anp-oil-production v2026.09 (ANP open data, harmonised; manifest id
`anp-well-month-hf`). Default path: $SPUDSHIP_DATA_DIR/anp-well-month-hf/well_month.parquet.
Output: site/public/data/anp-production/production.sqlite (under 3 MB), three tables:

    wells(well_id PK, field, basin, state, operator, first_month, last_month)       one row per well
    contracts(well_id, contract_id, first_month, last_month)                         one row per well x contract
    monthly(well_id, period 'YYYY-MM', oil_bpd, oil_bbl, gas_km3, water_bbl, hours, days)   one row per well-month

`contracts` has the grain of well x contract. A well that changed contract appears twice there, so joining it to
`monthly` on well_id alone doubles that well's volumes (planted mistake of lab 5.1).

Rules (all from the dataset card, see its Units and Main rules sections):
  - onshore only (`environment == 'terra'`), duplicates flagged `dq_duplicate_key` dropped;
  - the card gives rates as daily averages over the month (bbl/d; gas in thousand m3/d), so the monthly volume is
    rate x days in the month (oil_bbl, gas_km3, water_bbl);
  - months ANP did not publish are absent (never zero). A published 0 stays 0: that is a shut-in month;
  - `hours` is NULL before 2015-07 (the card says production hours are unreliable then), never 0;
  - several rows for one well-month (two contracts) are summed.

Well selection (seed 51): at least 100 months with oil > 0, mean oil >= 5 bbl/d, still reporting in 2025 or later,
one field, at least 3 published shut-in months, and contracts that do not overlap in time. 100 wells, 10 of them with
two contracts. Wells are picked at random inside the pool, per basin quota, so no field is over-represented.
"""
from __future__ import annotations

import argparse
import calendar
import os
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 51
N_WELLS = 100
N_TWO_CONTRACTS = 10
QUOTA = {"Potiguar": 40, "Recôncavo": 30, "Sergipe": 30}  # wells per basin
ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data"))
COLS = ["period", "environment", "state", "basin", "field", "well_id", "contract_id", "operator", "petroleum_bpd",
        "gas_total_mm3d", "water_bpd", "production_hours", "production_hours_reliable", "dq_duplicate_key"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(DATA_DIR / "anp-well-month-hf" / "well_month.parquet"))
    ap.add_argument("--out", default=str(ROOT / "site" / "public" / "data" / "anp-production" / "production.sqlite"))
    args = ap.parse_args()

    df = pd.read_parquet(args.src, columns=COLS)
    df = df[(df.environment == "terra") & ~df.dq_duplicate_key & df.petroleum_bpd.notna()].copy()
    df["contract_id"] = df.contract_id.astype(str)

    g = df.groupby("well_id")
    s = g.agg(nprod=("petroleum_bpd", lambda x: int((x > 0).sum())), nzero=("petroleum_bpd", lambda x: int((x == 0).sum())),
              mean=("petroleum_bpd", "mean"), nf=("field", "nunique"), nc=("contract_id", "nunique"),
              last=("period", "max"), basin=("basin", "first"))
    pool = s[(s.nprod >= 100) & (s["mean"] >= 5) & (s["last"] >= "2025-01-01") & (s.nf == 1) & (s.nzero >= 3)
             & s.nc.isin([1, 2]) & s.basin.isin(QUOTA)]

    # two-contract wells must not overlap in time, so a period belongs to exactly one contract
    def no_overlap(w: str) -> bool:
        c = df[df.well_id == w].groupby("contract_id").period.agg(["min", "max"]).sort_values("min")
        return bool((c["min"].iloc[1:].values > c["max"].iloc[:-1].values).all())

    rng = np.random.default_rng(SEED)
    chosen: list[str] = []
    two = [w for w in pool[pool.nc == 2].index if no_overlap(w)]
    two = sorted(rng.permutation(two)[:N_TWO_CONTRACTS].tolist())
    chosen += two
    one = pool[pool.nc == 1]
    for basin, n in QUOTA.items():
        have = int((pool.loc[two].basin == basin).sum())
        ids = sorted(one[one.basin == basin].index)
        chosen += sorted(rng.permutation(ids)[: n - have].tolist())
    assert len(chosen) == N_WELLS, len(chosen)

    d = df[df.well_id.isin(chosen)].copy()
    d["month"] = d.period.dt.strftime("%Y-%m")
    d["days"] = [calendar.monthrange(p.year, p.month)[1] for p in d.period]
    hours = d.production_hours.astype("float").where(d.production_hours_reliable)
    d["hours"] = hours

    wells = (d.sort_values("period").groupby("well_id")
             .agg(field=("field", "last"), basin=("basin", "last"), state=("state", "last"), operator=("operator", "last"),
                  first_month=("month", "min"), last_month=("month", "max")).reset_index())
    contracts = (d.groupby(["well_id", "contract_id"]).month.agg(first_month="min", last_month="max").reset_index())

    d["oil_bbl"] = d.petroleum_bpd * d.days
    d["gas_km3"] = d.gas_total_mm3d.fillna(0) * d.days
    d["water_bbl"] = d.water_bpd.fillna(0) * d.days
    monthly = (d.groupby(["well_id", "month"])
               .agg(oil_bpd=("petroleum_bpd", "sum"), oil_bbl=("oil_bbl", "sum"), gas_km3=("gas_km3", "sum"),
                    water_bbl=("water_bbl", "sum"), hours=("hours", lambda x: x.sum(min_count=1)), days=("days", "first"))
               .reset_index().rename(columns={"month": "period"}))
    for c in ["oil_bpd", "oil_bbl", "gas_km3", "water_bbl"]:
        monthly[c] = monthly[c].round(2)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    con = sqlite3.connect(out)
    con.executescript("""
        CREATE TABLE wells (well_id TEXT PRIMARY KEY, field TEXT, basin TEXT, state TEXT, operator TEXT,
                            first_month TEXT, last_month TEXT);
        CREATE TABLE contracts (well_id TEXT, contract_id TEXT, first_month TEXT, last_month TEXT,
                                PRIMARY KEY (well_id, contract_id));
        CREATE TABLE monthly (well_id TEXT, period TEXT, oil_bpd REAL, oil_bbl REAL, gas_km3 REAL, water_bbl REAL,
                              hours INTEGER, days INTEGER, PRIMARY KEY (well_id, period));
    """)
    con.executemany("INSERT INTO wells VALUES (?,?,?,?,?,?,?)", wells.itertuples(index=False, name=None))
    con.executemany("INSERT INTO contracts VALUES (?,?,?,?)", contracts.itertuples(index=False, name=None))
    rows = [(r.well_id, r.period, r.oil_bpd, r.oil_bbl, r.gas_km3, r.water_bbl,
             None if pd.isna(r.hours) else int(r.hours), int(r.days)) for r in monthly.itertuples()]
    con.executemany("INSERT INTO monthly VALUES (?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.execute("VACUUM")
    con.close()
    print(f"wells {len(wells)}, contracts {len(contracts)}, monthly rows {len(rows)}, {out.stat().st_size:,} bytes -> {out}")


if __name__ == "__main__":
    main()
