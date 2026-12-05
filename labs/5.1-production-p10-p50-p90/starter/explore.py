"""Lab 5.1 starter: look at the monthly production table before you fit anything.

Run:  python explore.py   (from this folder; standard library only)
"""
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parents[3] / "site" / "public" / "data" / "anp-production" / "production.sqlite"
con = sqlite3.connect(DB)

for table in ("wells", "contracts", "monthly"):
    print(table, con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], "rows")

rows = con.execute("SELECT well_id, period, oil_bpd, hours, days FROM monthly ORDER BY well_id, period").fetchall()


def is_shut_in(oil_bpd, hours, days):
    """A shut-in month has oil = 0, or under half the calendar hours on production.
    hours is None where unknown (before 2015-07): unknown is not shut in."""
    # TODO(human): write the shut-in rule, then count shut-in months per well.
    raise NotImplementedError


print(len(rows), "well-months loaded; write is_shut_in() before you fit a decline curve")
