"""Lab 3.3: every number quoted in the lesson, critique and quiz comes from this script.

Usage (from the repository root, after `uv run python data/fetch.py forge16a-daily-reports --yes`):

    uv run -q --project assistant --with pypdf python -I site/scripts/ddr_events_eval.py [--zip PATH]

Input: the Utah FORGE 16A(78)-32 daily reports ZIP (manifest id forge16a-daily-reports, CC BY 4.0), read in place;
nothing is extracted or written. Default path: $SPUDSHIP_DATA_DIR/forge16a-daily-reports/16A(78)-32_Daily_Reports.zip
(SPUDSHIP_DATA_DIR defaults to ~/.spudship/data). No randomness, so no seed.

The ZIP holds 163 drilling PDFs, but many days appear two or three times under different file names. The canonical
set is the 74 files named `Utah_Forge_FORGE_16A_(78)-32_Drilling-C_MMDDYYYY_MMDDYYYY_*.pdf` (one per day, 22 Oct 2020
to 3 Jan 2021); `__MACOSX/` entries are macOS metadata, not PDFs.

It prints:
  1. the gold set (labs/3.3-ddr-events/starter/gold_events.jsonl) checked by verify_events: every gold event must pass;
  2. precision / recall of the rule-based baseline (assistant ddr.extract_events) on the gold reports;
  3. how many gold rows the critique's one-line regex finds (planted CODE mistake);
  4. the critique's agent events (planted AI and ENG mistakes), cited as well as they can be, through verify_events;
  5. the baseline over all 74 canonical reports: events, events passing verify_events, reports whose event hours add
     up to the report's TOTAL HRS.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import zipfile
from pathlib import Path

from pypdf import PdfReader

from spudship_assistant.ddr import build_index, extract_events, score, verify_events

ROOT = Path(__file__).resolve().parents[2]
GOLD = ROOT / "labs" / "3.3-ddr-events" / "starter" / "gold_events.jsonl"
DATA_DIR = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data"))
DEFAULT_ZIP = DATA_DIR / "forge16a-daily-reports" / "16A(78)-32_Daily_Reports.zip"
CANONICAL = re.compile(r"^16A\(78\)-32_Daily_Reports/drilling/(Utah_Forge_FORGE_16A_\(78\)-32_Drilling-C_\d{8}_\d{8}_.*\.pdf)$")

# The critique's regex (labs/3.3-ddr-events/critique.json, turn t3, line 8).
CRITIQUE_ROW = re.compile(r"^(\d\d:\d\d) (\d\d:\d\d) ([\d.]+) (\w+ \w+) (\w+) (.+)$")

# The critique's agent events for 10 Nov 2020 (turn t5), given the best source line a model could cite.
F1110 = "Utah_Forge_FORGE_16A_(78)-32_Drilling-C_11102020_11102020_8_reporttmp.pdf"
AGENT_EVENTS = [
    {"start": "20:00", "end": "22:30", "depth_md": 4885, "depth_unit": "m", "line": 76,
     "quote": "Trip in hole to 4,885'", "description": "Trip in to 4,885 ft and wash to bottom"},
    {"start": "22:00", "end": "22:30", "depth_md": 4920, "depth_unit": "m", "line": 78,
     "quote": "Perform precautionary wash to bottom to flush possible cutter off bottom",
     "description": "Fish lost PDC cutter from bottom with junk basket at 4,920 ft"},
    {"start": "22:30", "end": "06:00", "depth_md": 5042, "depth_unit": "m", "line": 82,
     "quote": "Drill ahead with BHA #6 from 4,964- 5,042', 78', at 10.4 FPH",
     "description": "Drill ahead with BHA 6 to 5,042 ft at 10.4 ft/h"},
]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zip", type=Path, default=DEFAULT_ZIP)
    args = ap.parse_args()

    with zipfile.ZipFile(args.zip) as z:
        names = {m.group(1): n for n in z.namelist() if (m := CANONICAL.match(n))}
        reports = {f: [p.extract_text() or "" for p in PdfReader(io.BytesIO(z.read(n))).pages]
                   for f, n in sorted(names.items())}
    index = build_index(reports)
    pdfs = sum(1 for f in reports)
    print(f"canonical drilling reports: {pdfs}, pages: {sum(len(p) for p in reports.values())}")

    gold = [json.loads(line) for line in GOLD.read_text(encoding="utf-8").splitlines() if line.strip()]
    gold_reports = sorted({g["report"] for g in gold})
    ok, bad = verify_events(gold, index)
    print(f"\n1. gold: {len(gold)} events from {len(gold_reports)} reports; verify_events accepts {len(ok)}")
    for b in bad:
        print("   REJECTED", b["event"]["report"][-30:], b["event"]["start"], b["reasons"])

    pred = [e for f in gold_reports for e in extract_events(f, index)]
    s = score(pred, gold)
    print(f"\n2. baseline on the gold reports: {s}")
    p_ok, p_bad = verify_events(pred, index)
    print(f"   baseline events passing verify_events: {len(p_ok)} of {len(pred)}")
    for p in pred:
        g = next((g for g in gold if (g["report"], g["start"], g["end"]) == (p["report"], p["start"], p["end"])), None)
        if g and any(p[k] != g[k] for k in ("phase", "code", "npt", "depth_md")):
            print("   differs:", p["date"], p["start"], {k: (p[k], g[k]) for k in ("phase", "code", "npt", "depth_md")
                                                         if p[k] != g[k]})

    print("\n3. critique regex (one line per row, phase = two words, code = one word):")
    for f in gold_reports:
        lines = index[f][0]
        hits = [CRITIQUE_ROW.match(line).groups() for line in lines if CRITIQUE_ROW.match(line)]
        n_gold = sum(g["report"] == f for g in gold)
        print(f"   {f[40:48]}: {len(hits)} of {n_gold} rows; codes read: {[h[4] for h in hits]}")

    print("\n4. critique agent events through verify_events:")
    evs = [{"report": F1110, "date": "2020-11-10", "hours": None, "phase": None, "code": None, "npt": None,
            "source": {"file": F1110, "page": 1, "line": e["line"]},
            **{k: v for k, v in e.items() if k != "line"}} for e in AGENT_EVENTS]
    _, rej = verify_events(evs, index)
    for e in evs:
        r = next((r["reasons"] for r in rej if r["event"] is e), [])
        print(f"   {e['start']}-{e['end']} depth {e['depth_md']} {e['depth_unit']}: {'REJECTED ' + str(r) if r else 'accepted'}")

    print("\n5. baseline on all canonical reports:")
    all_ev = {f: extract_events(f, index) for f in reports}
    n = sum(len(v) for v in all_ev.values())
    a_ok, a_bad = verify_events([e for v in all_ev.values() for e in v], index)
    balanced = 0
    for f, evs in all_ev.items():
        total = next((float(m.group(1)) for line in index[f][0] if (m := re.match(r"TOTAL HRS\s+([\d.]+)", line))), None)
        balanced += total is not None and abs(sum(e["hours"] for e in evs) - total) < 1e-6
    no_code = sum(e["code"] is None for v in all_ev.values() for e in v)
    with_depth = sum(e["depth_md"] is not None for v in all_ev.values() for e in v)
    print(f"   events: {n}; pass verify_events: {len(a_ok)}; no code read: {no_code}; with a depth: {with_depth}")
    print(f"   reports whose event hours add up to TOTAL HRS: {balanced} of {len(all_ev)}")
    for b in a_bad[:5]:
        print("   REJECTED", b["event"]["date"], b["event"]["start"], b["reasons"])


if __name__ == "__main__":
    main()
