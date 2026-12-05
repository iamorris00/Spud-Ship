"""Daily drilling reports (DDR) to structured events, every event checked against the source.

Built on the Utah FORGE 16A(78)-32 WellEz reports (one page each). The pieces:

- `pdf_pages(path)`: PDF to one text string per page (pypdf, imported only when called).
- `build_index({file: pages})`: the source index, `{file: [[line1, line2, ...], ...]}`.
  Pages and lines are 1-based everywhere they are cited.
- `extract_events(file, index)`: a rule-based baseline. One event per row of the
  TIME BREAKDOWN table, in the event schema below.
- `verify_events(events, index)`: the key AI-correctness tool. It rejects any event whose
  quote, time span or depth is not in the source text. Use it on every event a model writes.
- `score(pred, gold)`: precision and recall against a hand-checked gold set.

Event schema (one JSON object per event):
    {"report": file, "date": "YYYY-MM-DD", "start": "HH:MM", "end": "HH:MM", "hours": float,
     "phase": str | None, "code": str | None, "npt": str | None,
     "description": str,                  # may be a summary; any depth in it is checked too
     "depth_md": float | None, "depth_unit": "ft" | "m" | None,
     "source": {"file": str, "page": int, "line": int},
     "quote": str}                        # exact text of the cited line (spaces may differ)

What verify_events proves: the quote is on the cited line, the line sits under the time row
the event claims, and every depth the event states is written on that line (depth_md) or in
that row (description) with the same unit. What it cannot prove: that the event means what
the source means. A model can still pick the right number for the wrong operation.
"""
from __future__ import annotations

import re
from pathlib import Path

# One row of the TIME BREAKDOWN table: FROM TO HRS, then (maybe on the next line) PHASE CODE
# NPT OPERATIONS. In 536 of the 1,334 rows in the drilling set, pypdf puts everything after
# HRS on the following lines, so a row can be the three numbers alone.
ROW_RE = re.compile(r"^(\d\d:\d\d) (\d\d:\d\d) (\d+(?:\.\d+)?)\s*(.*)$")
SECTION_START = "TIME BREAKDOWN"
SECTION_END = "TOTAL HRS"

# Values seen in the PHASE, CODE and NPT columns of the 163 drilling reports.
# Longest first, so "Cut off Drill Line" wins over a shorter prefix.
PHASES = ("Intermediate Drilling", "Intermediate Casing", "Production Drilling",
          "Production Casing", "Surface Drilling", "Surface Casing", "Rig Move In")
CODES = tuple(sorted((
    "Cond Mud & Circ", "Coring", "Cut off Drill Line", "Dir Work", "Drilling", "Fishing",
    "Lubricate Rig", "Nipple Up B.O.P.", "Other", "Reaming", "Repair Rig",
    "Rig Service", "Rig Up & Tear Down", "Run Csg & Cement", "Test B.O.P.", "Trips",
    "Wait on Cement", "Wire Line Logs"), key=len, reverse=True))
NPT_VALUES = ("Equipment Failure",)

# A depth is a number followed by a unit, in the source and in the event.
# "1,629'" and "1629 ft" are 1629 ft. "ft lbs" (torque) and "ft/h" (ROP) are not depths.
# Decision: a dot followed by exactly three digits and a unit ("1.629'", "9.524'") is read as
# a thousands separator. The reports use it as a typo for a comma (1,629 ft is the surface
# casing shoe); a 1.629 ft depth means nothing on a rig. A bare number ("4,964-") is not a
# depth: with no unit next to it the checker cannot tell feet from metres, so it is rejected.
_NUM = r"\d{1,3}(?:[,.]\d{3})+(?!\d)|\d+(?:\.\d+)?"
DEPTH_RE = re.compile(
    rf"(?<![\d.,])({_NUM})\s*('|ft\b(?!\s*-?\s*lbs?|/)|feet\b|m\b|meters?\b|metres?\b)",
    re.IGNORECASE,
)
FEET_MARKS = ("'", "ft", "feet")


def pdf_pages(path: str | Path) -> list[str]:
    """Text of each page of a PDF, in order (pypdf layout-free extraction)."""
    from pypdf import PdfReader

    return [page.extract_text() or "" for page in PdfReader(str(path)).pages]


def build_index(reports: dict[str, list[str]]) -> dict[str, list[list[str]]]:
    """{file: [page text, ...]} to the source index {file: [[line, ...], ...]}."""
    return {file: [text.splitlines() for text in pages] for file, pages in reports.items()}


def _norm(text: str) -> str:
    return " ".join(text.split())


def depths(text: str) -> list[tuple[float, str]]:
    """Every (value, unit) depth written in the text, unit "ft" or "m"."""
    out = []
    for num, mark in DEPTH_RE.findall(text):
        value = float(num.replace(",", "")) if "," in num else float(
            num.replace(".", "") if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", num) else num)
        out.append((value, "ft" if mark.lower() in FEET_MARKS else "m"))
    return out


def _split_columns(rest: str) -> tuple[str | None, str | None, str | None, str]:
    """'Production Drilling Trips Pick up BHA' -> (phase, code, npt, description)."""
    phase = code = npt = None
    for p in PHASES:
        if rest.startswith(p):
            phase, rest = p, rest[len(p):].strip()
            break
    if phase:
        for c in CODES:
            if rest.startswith(c):
                code, rest = c, rest[len(c):].strip()
                break
    for n in NPT_VALUES:
        if rest.startswith(n):
            npt, rest = n, rest[len(n):].strip()
            break
    return phase, code, npt, rest


def _section(lines: list[str]) -> tuple[int, int] | None:
    """0-based [start, end) of the time breakdown rows on a page, or None."""
    start = next((i for i, l in enumerate(lines) if l.strip().startswith(SECTION_START)), None)
    if start is None:
        return None
    end = next((i for i in range(start, len(lines)) if lines[i].startswith(SECTION_END)),
               len(lines))
    return start + 1, end


def _report_date(pages: list[list[str]]) -> str | None:
    for lines in pages:
        for line in lines:
            m = re.match(r"RPT DATE:\s*(\d\d)/(\d\d)/(\d{4})", line)
            if m:
                return f"{m.group(3)}-{m.group(1)}-{m.group(2)}"
    return None


def extract_events(file: str, index: dict[str, list[list[str]]]) -> list[dict]:
    """Rule-based baseline: one event per TIME BREAKDOWN row of one report."""
    pages = index[file]
    date = _report_date(pages)
    events = []
    for page_no, lines in enumerate(pages, start=1):
        sec = _section(lines)
        if sec is None:
            continue
        rows = [i for i in range(*sec) if ROW_RE.match(lines[i])]
        for k, i in enumerate(rows):
            stop = rows[k + 1] if k + 1 < len(rows) else sec[1]
            start, end, hours, rest = ROW_RE.match(lines[i]).groups()
            body = list(range(i + 1, stop))
            rest_at = i
            if not rest.strip() and body:           # wrapped row: columns on the next line
                rest_at = body.pop(0)
                rest = lines[rest_at]
            phase, code, npt, first = _split_columns(_norm(rest))
            # (line number, text) of each piece of the OPERATIONS column
            ops = ([(rest_at, first)] if first else []) + [(j, _norm(lines[j])) for j in body
                                                           if lines[j].strip()]
            if not ops:
                ops = [(i, _norm(lines[i]))]
            cited = next((o for o in ops if depths(o[1])), ops[0])
            found = [v for v, u in depths(cited[1]) if u == "ft"]
            events.append({
                "report": file, "date": date, "start": start, "end": end,
                "hours": float(hours), "phase": phase, "code": code, "npt": npt,
                "description": " ".join(text for _, text in ops),
                "depth_md": max(found) if found else None,
                "depth_unit": "ft" if found else None,
                "source": {"file": file, "page": page_no, "line": cited[0] + 1},
                "quote": cited[1],
            })
    return events


def verify_events(events: list[dict], index: dict[str, list[list[str]]]
                  ) -> tuple[list[dict], list[dict]]:
    """Split events into (accepted, rejected). Each rejected item is
    {"event": event, "reasons": [str, ...]}. An event is accepted only if every check passes."""
    accepted, rejected = [], []
    for ev in events:
        reasons = _check(ev, index)
        if reasons:
            rejected.append({"event": ev, "reasons": reasons})
        else:
            accepted.append(ev)
    return accepted, rejected


def _check(ev: dict, index: dict[str, list[list[str]]]) -> list[str]:
    src = ev.get("source") or {}
    file, page, line = src.get("file"), src.get("page"), src.get("line")
    pages = index.get(file)
    if (pages is None or not isinstance(page, int) or not 1 <= page <= len(pages)
            or not isinstance(line, int) or not 1 <= line <= len(pages[page - 1])):
        return [f"no such source line: {file} p.{page} l.{line}"]
    lines = pages[page - 1]
    text = lines[line - 1]
    reasons = []

    quote = _norm(ev.get("quote") or "")
    if not quote or quote not in _norm(text):
        reasons.append(f"quote not on p.{page} l.{line}")

    # The cited line must sit under the time row the event claims.
    sec = _section(lines)
    row = None
    if sec and sec[0] <= line - 1 < sec[1]:
        row = next((i for i in range(line - 1, sec[0] - 1, -1) if ROW_RE.match(lines[i])), None)
    if row is None:
        reasons.append(f"p.{page} l.{line} is not inside a time breakdown row")
    else:
        start, end = ROW_RE.match(lines[row]).groups()[:2]
        if (ev.get("start"), ev.get("end")) != (start, end):
            reasons.append(f"time {ev.get('start')}-{ev.get('end')} is not the row at "
                           f"l.{row + 1} ({start}-{end})")

    # depth_md must be written on the cited line, with the same unit.
    if ev.get("depth_md") is not None:
        stated = depths(text)
        want = (float(ev["depth_md"]), ev.get("depth_unit"))
        if want not in stated:
            same_value = [u for v, u in stated if v == want[0]]
            reasons.append(
                f"depth {ev['depth_md']} {ev.get('depth_unit')} is written in "
                f"{same_value[0]} on l.{line}" if same_value else
                f"depth {ev['depth_md']} {ev.get('depth_unit')} is not on p.{page} l.{line}")

    # Any depth in the description must be written somewhere in the same row.
    if row is not None:
        stop = next((i for i in range(row + 1, sec[1]) if ROW_RE.match(lines[i])), sec[1])
        in_row = {d for i in range(row, stop) for d in depths(lines[i])}
        for value, unit in depths(ev.get("description") or ""):
            if (value, unit) not in in_row:
                reasons.append(f"description depth {value:g} {unit} is not in the row at "
                               f"l.{row + 1}")
    return reasons


def score(pred: list[dict], gold: list[dict]) -> dict:
    """Precision and recall of events (matched on report, start, end) and the share of
    matched events whose phase, code, npt and depth agree with the gold set."""
    key = lambda e: (e["report"], e["start"], e["end"])  # noqa: E731
    gold_by = {key(g): g for g in gold}
    reports = {g["report"] for g in gold}
    pred = [p for p in pred if p["report"] in reports]
    matched = [(p, gold_by[key(p)]) for p in pred if key(p) in gold_by]
    out = {
        "gold": len(gold), "predicted": len(pred), "matched": len(matched),
        "precision": len(matched) / len(pred) if pred else 0.0,
        "recall": len(matched) / len(gold) if gold else 0.0,
    }
    for field in ("phase", "code", "npt", "depth_md"):
        out[f"{field}_agree"] = sum(p[field] == g[field] for p, g in matched)
    return out
