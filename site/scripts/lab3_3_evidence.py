"""Lab 3.3 evidence view: the 10 Nov 2020 report's time log next to the events extracted from it.

Usage (from the repository root, after `uv run python data/fetch.py forge16a-daily-reports --yes`):

    uv run -q --project assistant --with pypdf python -I site/scripts/lab3_3_evidence.py [--zip PATH] [--out PATH]

Input: the Utah FORGE 16A(78)-32 daily reports ZIP (manifest id forge16a-daily-reports, CC BY 4.0), read in place;
nothing is extracted to disk. Default path: $SPUDSHIP_DATA_DIR/forge16a-daily-reports/16A(78)-32_Daily_Reports.zip.
Output: site/public/data/evidence/lab3-3_ddr_20201110.json (contract in components/evidence-view/README.md).
Deterministic: no randomness, so no seed; the same ZIP gives a byte-identical file.

What it does:
  1. indexes the report text with assistant ddr.build_index (pages and lines 1-based);
  2. takes the TIME BREAKDOWN lines (from the section header to TOTAL HRS) as the source panel;
  3. runs ddr.verify_events on the 5 gold events for this report (labs/3.3-ddr-events/starter/gold_events.jsonl)
     and on the critique's 3 agent events (the same events as AGENT_EVENTS in site/scripts/ddr_events_eval.py);
  4. writes each event as a claim. The verdict comes from verify_events: accepted is "supported"; a rejection with
     any reason saying the text is not there is "not_in_source"; a rejection whose only reasons say the value is
     written with another unit is "wrong_value". The checker's reason strings are copied verbatim, and translated
     by pattern; an unknown reason stops the script.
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

from spudship_assistant.ddr import DEPTH_RE, ROW_RE, _section, build_index, depths, verify_events

ROOT = Path(__file__).resolve().parents[2]
GOLD = ROOT / "labs" / "3.3-ddr-events" / "starter" / "gold_events.jsonl"
DATA_DIR = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data"))
DEFAULT_ZIP = DATA_DIR / "forge16a-daily-reports" / "16A(78)-32_Daily_Reports.zip"
DEFAULT_OUT = ROOT / "site" / "public" / "data" / "evidence" / "lab3-3_ddr_20201110.json"
FILE = "Utah_Forge_FORGE_16A_(78)-32_Drilling-C_11102020_11102020_8_reporttmp.pdf"
MEMBER = "16A(78)-32_Daily_Reports/drilling/" + FILE
SOURCE_ID = "ddr"

# Spanish for the gold descriptions (hand labels, same content as the English in gold_events.jsonl).
GOLD_ES = {
    "06:00": "Baja hasta el fondo a 4,964 ft; falla la bomba de lodo 1; saca la broca hasta el zapato del revestimiento.",
    "10:00": "Reparación de las bombas de lodo 1 y 2.",
    "18:00": "La bomba 2 vuelve a servicio.",
    "20:00": "Baja hasta 4,885 ft; lava hasta el fondo; no hay señal de insertos.",
    "22:30": "Perfora con el BHA 6 hasta 5,042 ft (78 ft) a 10.4 ft/h.",
}

# The critique's agent events for 10 Nov 2020 (critique.json turn t5), cited as well as a model could cite them.
# Same values as AGENT_EVENTS in site/scripts/ddr_events_eval.py; `said` is the agent's own sentence from t5.
AGENT_EVENTS = [
    {"start": "20:00", "end": "22:30", "depth_md": 4885, "depth_unit": "m", "line": 76,
     "quote": "Trip in hole to 4,885'", "description": "Trip in to 4,885 ft and wash to bottom",
     "said": {"en": "Trip in to 4,885 m.", "es": "Bajar la sarta hasta 4,885 m."}},
    {"start": "22:00", "end": "22:30", "depth_md": 4920, "depth_unit": "m", "line": 78,
     "quote": "Perform precautionary wash to bottom to flush possible cutter off bottom",
     "description": "Fish lost PDC cutter from bottom with junk basket at 4,920 ft",
     "said": {"en": "Fish a lost PDC cutter with a junk basket at 4,920 m.",
              "es": "Pescar con canasta un inserto PDC perdido a 4,920 m."}},
    {"start": "22:30", "end": "06:00", "depth_md": 5042, "depth_unit": "m", "line": 82,
     "quote": "Drill ahead with BHA #6 from 4,964- 5,042', 78', at 10.4 FPH",
     "description": "Drill ahead with BHA 6 to 5,042 ft at 10.4 ft/h",
     "said": {"en": "Drill ahead with BHA 6 to 5,042 m at 10.4 ft/h.",
              "es": "Perforar con el BHA 6 hasta 5,042 m a 10.4 ft/h."}},
]

# verify_events reason patterns: (regex, verdict, English, Spanish). Verdict "not_in_source" wins over "wrong_value".
REASONS = [
    (r"depth (?P<v>[\d.]+) (?P<u>\w+) is written in (?P<w>\w+) on l\.(?P<n>\d+)", "wrong_value",
     "The report writes {v} {w} on l.{n}; the event says {v} {u}.",
     "El reporte escribe {v} {w} en la l.{n}; el evento dice {v} {u}."),
    (r"time (?P<s>[\d:]+)-(?P<e>[\d:]+) is not the row at l\.(?P<n>\d+) \((?P<rs>[\d:]+)-(?P<re>[\d:]+)\)",
     "not_in_source",
     "No time row {s}-{e}: l.{n} starts the {rs}-{re} row.",
     "No hay renglón {s}-{e}: la l.{n} abre el renglón {rs}-{re}."),
    (r"depth (?P<v>[\d.]+) (?P<u>\w+) is not on p\.\d+ l\.(?P<n>\d+)", "not_in_source",
     "{v} {u} is not written on l.{n}.", "{v} {u} no está escrito en la l.{n}."),
    (r"description depth (?P<v>[\d.]+) (?P<u>\w+) is not in the row at l\.(?P<n>\d+)", "not_in_source",
     "The description's {v} {u} is nowhere in the row that starts at l.{n}.",
     "Los {v} {u} de la descripción no aparecen en el renglón que empieza en la l.{n}."),
    (r"quote not on p\.\d+ l\.(?P<n>\d+)", "not_in_source",
     "The quote is not on l.{n}.", "La cita no está en la l.{n}."),
    (r"p\.\d+ l\.(?P<n>\d+) is not inside a time breakdown row", "not_in_source",
     "l.{n} is not inside a time row.", "La l.{n} no está dentro de un renglón de tiempo."),
]


def fmt_num(v: float) -> str:
    return f"{v:,.0f}" if float(v).is_integer() else f"{v:,}"


def translate(reason: str) -> tuple[str, dict]:
    for pattern, verdict, en, es in REASONS:
        m = re.fullmatch(pattern, reason)
        if m:
            g = {k: (fmt_num(float(v)) if k == "v" else v) for k, v in m.groupdict().items()}
            return verdict, {"en": en.format(**g), "es": es.format(**g)}
    raise SystemExit(f"unknown verify_events reason, add a pattern: {reason!r}")


def span_of(text: str, quote: str) -> tuple[int, int]:
    """Character span of `quote` in `text`, spaces may differ (verify_events compares space-normalised text)."""
    m = re.search(r"\s+".join(map(re.escape, quote.split())), text)
    if not m:
        raise SystemExit(f"quote not found on its line: {quote!r} in {text!r}")
    return m.start(), m.end()


def value_spans(text: str, value: float) -> list[tuple[int, int]]:
    """Where the line writes this depth value (any unit): the token the verdict hinges on."""
    return [m.span() for m in DEPTH_RE.finditer(text) if depths(m.group(0)) and depths(m.group(0))[0][0] == value]


def row_lines(lines: list[str], line: int) -> list[int]:
    """1-based line numbers of the time row the cited line sits in (row start to the line before the next row)."""
    start, end = _section(lines)
    row = next((i for i in range(line - 1, start - 1, -1) if ROW_RE.match(lines[i])), None)
    if row is None:
        return []
    stop = next((i for i in range(row + 1, end) if ROW_RE.match(lines[i])), end)
    return list(range(row + 1, stop + 1))


def claim(ev: dict, lines: list[str], rejected: list[dict], cid: str, text: dict, kind: str) -> dict:
    reasons = next((r["reasons"] for r in rejected if r["event"] is ev), [])
    n = ev["source"]["line"]
    spans = [{"source": SOURCE_ID, "line": i, "role": "context"} for i in row_lines(lines, n) if i != n]
    a, b = span_of(lines[n - 1], ev["quote"])
    spans.append({"source": SOURCE_ID, "line": n, "start": a, "end": b, "role": "quote"})
    if ev.get("depth_md") is not None:
        spans += [{"source": SOURCE_ID, "line": n, "start": s, "end": e, "role": "value"}
                  for s, e in value_spans(lines[n - 1], float(ev["depth_md"]))]
    if reasons:
        out = [translate(r) for r in reasons]
        verdict = "not_in_source" if any(v == "not_in_source" for v, _ in out) else "wrong_value"
        reason = {lang: " ".join(t[lang] for _, t in out) for lang in ("en", "es")}
        checker = "; ".join(reasons)
    else:
        verdict = "supported"
        depth = (f", {fmt_num(ev['depth_md'])} {ev['depth_unit']} on the line" if ev.get("depth_md") is not None else "")
        depth_es = (f", {fmt_num(ev['depth_md'])} {ev['depth_unit']} en la línea" if ev.get("depth_md") is not None else "")
        reason = {"en": f"Quote on l.{n}, inside the {ev['start']}-{ev['end']} row{depth}.",
                  "es": f"Cita en la l.{n}, dentro del renglón {ev['start']}-{ev['end']}{depth_es}."}
        checker = "accepted"
    fields = []
    if kind == "gold":
        fields = [{"label": {"en": "Phase", "es": "Fase"}, "value": ev["phase"]},
                  {"label": {"en": "Code", "es": "Código"}, "value": ev["code"]}]
        if ev.get("npt"):
            fields.append({"label": {"en": "NPT", "es": "NPT"}, "value": ev["npt"]})
    depth_val = f"{fmt_num(ev['depth_md'])} {ev['depth_unit']}" if ev.get("depth_md") is not None else "—"
    fields.append({"label": {"en": "Depth (MD)", "es": "Profundidad (MD)"}, "value": depth_val})
    fields.append({"label": {"en": "Cites", "es": "Cita"}, "value": f"p.{ev['source']['page']} l.{n}"})
    return {"id": cid, "head": f"{ev['start']}–{ev['end']}", "text": text, "fields": fields,
            "verdict": verdict, "rejected": bool(reasons), "reason": reason, "checker": checker, "spans": spans}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zip", type=Path, default=DEFAULT_ZIP)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    with zipfile.ZipFile(args.zip) as z:
        pages = [p.extract_text() or "" for p in PdfReader(io.BytesIO(z.read(MEMBER))).pages]
    index = build_index({FILE: pages})
    lines = index[FILE][0]
    start, end = _section(lines)  # 0-based [first row, TOTAL HRS)
    first, last = start, end + 1  # 1-based: the TIME BREAKDOWN header to TOTAL HRS
    print(f"report {FILE}: {len(index[FILE])} page(s), {len(lines)} lines; time breakdown l.{first}-l.{last}")

    gold = [g for g in (json.loads(x) for x in GOLD.read_text(encoding="utf-8").splitlines() if x.strip())
            if g["report"] == FILE]
    g_ok, g_bad = verify_events(gold, index)
    print(f"gold events for this report: {len(gold)}; verify_events accepts {len(g_ok)}, rejects {len(g_bad)}")

    agents = [{"report": FILE, "date": "2020-11-10", "hours": None, "phase": None, "code": None, "npt": None,
               "source": {"file": FILE, "page": 1, "line": e["line"]},
               **{k: v for k, v in e.items() if k not in ("line", "said")}} for e in AGENT_EVENTS]
    a_ok, a_bad = verify_events(agents, index)
    print(f"agent events: {len(agents)}; verify_events accepts {len(a_ok)}, rejects {len(a_bad)}")

    gold_claims = [claim(g, lines, g_bad, f"g{i}", {"en": g["description"], "es": GOLD_ES[g["start"]]}, "gold")
                   for i, g in enumerate(gold, 1)]
    agent_claims = [claim(e, lines, a_bad, f"a{i}", spec["said"], "agent")
                    for i, (e, spec) in enumerate(zip(agents, AGENT_EVENTS), 1)]
    for c in gold_claims + agent_claims:
        print(f"  {c['id']} {c['head']} {c['verdict']:<13} {c['checker']}")

    doc = {
        "id": "lab3-3-ddr-20201110",
        "title": {"en": "What the extraction says vs what the report says",
                  "es": "Lo que dice la extracción vs lo que dice el reporte"},
        "sources": [{
            "id": SOURCE_ID,
            "label": {"en": "Daily drilling report, 10 Nov 2020, page 1: TIME BREAKDOWN",
                      "es": "Reporte diario de perforación, 10 nov 2020, página 1: TIME BREAKDOWN"},
            "meta": {"en": "Utah FORGE 16A(78)-32 · text as pypdf extracts it · depths in ft (')",
                     "es": "Utah FORGE 16A(78)-32 · texto tal como lo extrae pypdf · profundidades en ft (')"},
            "numbered": True, "mono": True,
            "lines": [{"n": i, "text": lines[i - 1]} for i in range(first, last + 1)],
        }],
        "groups": [
            {"id": "gold", "label": {"en": "Gold events (hand-checked)", "es": "Eventos de referencia (revisados a mano)"},
             "note": {"en": f"{len(g_ok)} of {len(gold)} accepted by verify_events.",
                      "es": f"verify_events acepta {len(g_ok)} de {len(gold)}."},
             "claims": gold_claims},
            {"id": "agent", "label": {"en": "The agent's events (critique)", "es": "Eventos del agente (crítica)"},
             "note": {"en": f"{len(a_bad)} of {len(agents)} rejected by verify_events.",
                      "es": f"verify_events rechaza {len(a_bad)} de {len(agents)}."},
             "claims": agent_claims},
        ],
        "provenance": {
            "script": "site/scripts/lab3_3_evidence.py",
            "checker": "spudship_assistant.ddr.verify_events",
            "credit": "McLennan, J., Nash, G., Moore, J., Skowron, G., & Woolsey, S. (2021). Utah FORGE: Well 16A(78)-32 "
                      "Drilling Data. Geothermal Data Repository. https://doi.org/10.15121/1776602. CC BY 4.0.",
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {args.out.relative_to(ROOT) if args.out.is_relative_to(ROOT) else args.out} "
          f"({args.out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
