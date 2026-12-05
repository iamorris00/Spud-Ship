"""Lab 3.3 starter: print one daily drilling report with page and line numbers, then check depths.

Run (from the repo root, after `uv run python data/fetch.py forge16a-daily-reports --yes`):

    uv run --with pypdf python labs/3.3-ddr-events/starter/explore.py [MMDDYYYY]

Default report: 11102020 (10 Nov 2020). The numbers printed on the left are the page and line your events must cite.
"""
from __future__ import annotations

import io
import os
import re
import sys
import zipfile
from pathlib import Path

from pypdf import PdfReader

DATA_DIR = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data"))
ZIP = DATA_DIR / "forge16a-daily-reports" / "16A(78)-32_Daily_Reports.zip"


def load(day: str) -> list[list[str]]:
    """Lines of each page of the report for one day (MMDDYYYY in the file name)."""
    with zipfile.ZipFile(ZIP) as z:
        name = next(n for n in z.namelist()
                    if "/drilling/Utah_Forge_FORGE_16A_(78)-32_Drilling-C_" + day + "_" + day in n)
        return [(p.extract_text() or "").splitlines() for p in PdfReader(io.BytesIO(z.read(name))).pages]


def depth_in_source(value: float, unit: str, line: str) -> bool:
    """True if `line` writes the depth `value` in `unit` ("ft" or "m").

    TODO(human): this is the decision that makes the checker honest. Think before you write it.
      - The report writes 4,885' (comma, apostrophe = feet). Your event says 4885 and "ft".
      - 4,964- has no unit next to it. Does that count as a depth?
      - "ft lbs" is torque and "ft/h" is a rate. Neither is a depth.
      - If the line says 4,885' and the event says 4885 m, the NUMBER is in the source but the
        UNIT is not. Accept or reject?
    Write your rules, then compare with `depths()` in assistant/src/spudship_assistant/ddr.py.
    """
    raise NotImplementedError("TODO(human): write depth_in_source")


if __name__ == "__main__":
    day = sys.argv[1] if len(sys.argv) > 1 else "11102020"
    pages = load(day)
    for page_no, lines in enumerate(pages, start=1):
        for line_no, line in enumerate(lines, start=1):
            print(f"p{page_no} l{line_no:<3} {line}")
    n_rows = sum(bool(re.match(r"\d\d:\d\d \d\d:\d\d [\d.]+", l)) for p in pages for l in p)
    print(f"\n{len(pages)} page(s), {n_rows} time rows")
