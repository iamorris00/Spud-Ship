"""Frontier AI, drilling: the step-by-step trace of a tool-using agent over the FORGE daily reports.

No language model is called. The narration between tool calls is written for the course (it says so on the page);
every tool call is executed here, on the cached Utah FORGE 16A(78)-32 daily reports (manifest id
forge16a-daily-reports, CC BY 4.0), with the functions of assistant/src/spudship_assistant/ddr.py. The results in
the trace are the real return values, shortened only by leaving out rows that are not on the question's date.

Usage (from the repository root, after `uv run python data/fetch.py forge16a-daily-reports --yes`):

    uv run -q --project assistant --with pypdf python -I site/scripts/frontier_agent_trace.py

The two PDFs for 10 Nov 2020 are copied out of the ZIP into a new folder in the cache
($SPUDSHIP_DATA_DIR/frontier-agent-trace/), because ddr.pdf_pages reads a file path. No randomness, so no seed.

The question: "What caused the NPT on 10 Nov 2020?" The two places an agent typically goes wrong are planted in its
drafts and caught by real checks:
  - a cause cited to a line that does not say it   -> ddr.verify_events rejects it;
  - NPT hours summed across two copies of the same daily report -> the TOTAL HRS balance check of lab 3.3
    (event hours per report date must equal the report's TOTAL HRS) fails.
Writes site/public/data/frontier/drilling/agent_trace.{en,es}.json.
"""
from __future__ import annotations

import json
import os
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "assistant" / "src"))
from spudship_assistant import ddr  # noqa: E402

DATA = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data"))
ZIP = DATA / "forge16a-daily-reports" / "16A(78)-32_Daily_Reports.zip"
WORK = DATA / "frontier-agent-trace"
OUT = ROOT / "site" / "public" / "data" / "frontier" / "drilling"
DATE = "11102020"   # MMDDYYYY, as in the report file names


# ---- the agent's tools: thin wrappers, each one really runs ----------------------------------------------

def find_reports(date: str) -> list[str]:
    """Drilling reports in the ZIP whose file name carries the date (macOS metadata entries skipped)."""
    with zipfile.ZipFile(ZIP) as z:
        return sorted(Path(n).name for n in z.namelist()
                      if "/drilling/" in n and not n.startswith("__MACOSX") and date in n and n.endswith(".pdf"))


def read_reports(files: list[str]) -> dict[str, list[list[str]]]:
    """ddr.pdf_pages on each file, then ddr.build_index: {file: [[line, ...] per page]}."""
    WORK.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP) as z:
        by_name = {Path(n).name: n for n in z.namelist() if not n.startswith("__MACOSX")}
        for f in files:
            (WORK / f).write_bytes(z.read(by_name[f]))
    return ddr.build_index({f: ddr.pdf_pages(WORK / f) for f in files})


def total_hours_check(events: list[dict], index: dict) -> list[dict]:
    """Lab 3.3's balance check, per report date: the hours of the events must equal the TOTAL HRS the report prints."""
    by_date = defaultdict(list)
    for e in events:
        by_date[e["date"]].append(e)
    out = []
    for date, evs in sorted(by_date.items()):
        files = sorted({e["report"] for e in evs})
        total = next((float(m.group(1)) for line in index[files[0]][0]
                      if (m := re.match(r"TOTAL HRS\s+([\d.]+)", line))), None)
        hours = sum(e["hours"] for e in evs)
        out.append({"date": date, "reports": len(files), "event_hours": hours, "total_hrs": total,
                    "ok": total is not None and abs(hours - total) < 1e-6})
    return out


# ---- formatting the real results for the page -----------------------------------------------------------

def short(f: str) -> str:
    return f.replace("Utah_Forge_FORGE_16A_", "")


def ev_line(e: dict) -> str:
    npt = e["npt"] or "-"
    return (f"{e['start']}-{e['end']} {e['hours']:4.1f} h | {e['code'] or '?':<11s} | NPT: {npt:<17s} | "
            f"p.{e['source']['page']} l.{e['source']['line']}")


def main() -> None:
    steps = []   # each: kind, key (narration text key), call, result lines, status

    def tool(call: str, result: list[str], status: str = "ok") -> None:
        steps.append({"kind": "tool", "call": call, "result": result, "status": status})
        print(f"> {call}\n  " + "\n  ".join(result) + f"\n  [{status}]")

    def say(key: str, kind: str = "narration") -> None:
        steps.append({"kind": kind, "key": key})

    say("question", "question")
    say("plan")
    files = find_reports(DATE)
    tool(f'find_reports("{DATE}")', [short(f) for f in files] + [f"{len(files)} files"])
    assert len(files) == 2, files

    index = read_reports(files)
    same = index[files[0]] == index[files[1]]
    tool("read_reports(files)  # ddr.pdf_pages + ddr.build_index",
         [f"{short(f)}: {len(p)} page(s), {sum(len(x) for x in p)} lines" for f, p in index.items()]
         + [f"identical text: {same}"])

    events = {f: ddr.extract_events(f, index) for f in files}
    say("extract")
    for f in files:
        tool(f'extract_events("{short(f)}")',
             [ev_line(e) for e in events[f]] + [f"{len(events[f])} events, "
                                                 f"NPT hours {sum(e['hours'] for e in events[f] if e['npt']):.1f}"])

    # Mistake 1: sum NPT hours over everything the search returned.
    both = [e for f in files for e in events[f]]
    npt_sum = sum(e["hours"] for e in both if e["npt"])
    say("draft_sum", "draft")
    chk = total_hours_check(both, index)
    tool("total_hours_check(events_from_both_files)",
         [f"{c['date']}: {c['reports']} reports, event hours {c['event_hours']:.1f}, TOTAL HRS {c['total_hrs']:.1f}"
          f" -> {'OK' if c['ok'] else 'FAIL'}" for c in chk], "caught" if not all(c["ok"] for c in chk) else "ok")
    say("fix_sum")
    canon = next(f for f in files if "(78)" in f)
    chk1 = total_hours_check(events[canon], index)
    npt_rows = [e for e in events[canon] if e["npt"]]
    npt_hours = sum(e["hours"] for e in npt_rows)
    tool(f'total_hours_check(extract_events("{short(canon)}"))',
         [f"{c['date']}: {c['reports']} report, event hours {c['event_hours']:.1f}, TOTAL HRS {c['total_hrs']:.1f}"
          f" -> {'OK' if c['ok'] else 'FAIL'}" for c in chk1] + [f"NPT rows: {len(npt_rows)}, NPT hours {npt_hours:.1f}"])

    # Mistake 2: the cause, cited to a line in the NPT row that does not say it.
    lines = index[canon][0]
    cause_line = next(i for i, l in enumerate(lines, 1) if "bolt for main bearing" in l and "broke" in l)
    repair_line = next(i for i, l in enumerate(lines, 1) if "repairing bolt for main bearing" in l)
    row = npt_rows[0]
    wrong = {**row, "description": "Mud pump 1 main bearing bolt broke", "depth_md": None, "depth_unit": None,
             "quote": "the bolt for main bearing broke",
             "source": {"file": canon, "page": 1, "line": repair_line}}
    say("draft_cite", "draft")
    ok, bad = ddr.verify_events([wrong], index)
    tool(f'verify_events([{{"start": "{wrong["start"]}", "end": "{wrong["end"]}", '
         f'"quote": "{wrong["quote"]}", "line": {repair_line}}}])',
         [f"line {repair_line} reads: {ddr._norm(lines[repair_line - 1])}"]
         + [f"REJECTED: {r}" for b in bad for r in b["reasons"]] + [f"accepted {len(ok)}, rejected {len(bad)}"],
         "caught" if bad else "ok")
    assert bad, "the planted citation mistake must be rejected"

    say("fix_cite")
    cause_row = max((e for e in events[canon] if e["source"]["line"] <= cause_line), key=lambda e: e["source"]["line"])
    right = {**cause_row, "description": "Mud pump 1 main bearing bolt broke", "depth_md": None, "depth_unit": None,
             "quote": ddr._norm(lines[cause_line - 1]).split(", ")[-1],
             "source": {"file": canon, "page": 1, "line": cause_line}}
    ok2, bad2 = ddr.verify_events([right] + npt_rows, index)
    tool(f'verify_events([cause l.{cause_line} {right["start"]}-{right["end"]}] + {len(npt_rows)} NPT rows)',
         [f"line {cause_line} reads: {ddr._norm(lines[cause_line - 1])}"]
         + [f"accepted: {e['start']}-{e['end']} l.{e['source']['line']} \"{e['quote']}\"" for e in ok2]
         + [f"REJECTED: {r}" for b in bad2 for r in b["reasons"]]
         + [f"accepted {len(ok2)}, rejected {len(bad2)}"], "ok" if not bad2 else "caught")
    assert not bad2

    nptline = next(i for i, l in enumerate(lines, 1) if l.strip() == "Frontier Rig on NPT")
    say("answer", "answer")
    facts = {"hours": f"{npt_hours:.1f}", "rows": ", ".join(f"{e['start']}-{e['end']}" for e in npt_rows),
             "cause_line": cause_line, "npt_line": nptline, "code": npt_rows[0]["code"], "npt": npt_rows[0]["npt"],
             "sum": f"{npt_sum:.1f}", "repair_line": repair_line,
             "ready_line": next(i for i, l in enumerate(lines, 1) if "Pump 2 ready for duty" in l)}
    print("facts:", facts)

    TEXT = {
        "en": {
            "title": "An agent answers: what caused the NPT on 10 Nov 2020?",
            "question": "What caused the NPT on 10 Nov 2020?",
            "plan": "Find the daily report for that date before saying anything. The answer must come from the report, with a line to point at.",
            "extract": "Turn each report's TIME BREAKDOWN table into events with the lab 3.3 extractor, so the hours and NPT codes are read, not guessed.",
            "draft_sum": "Draft: \"The rig lost {sum} h to NPT on 10 Nov.\" (adds the NPT hours of every event the search returned)",
            "fix_sum": "The search returned the same report twice under two file names. Keep one report per date and check again.",
            "draft_cite": "Draft cause: \"Mud pump 1 main bearing bolt broke\", cited to line {repair_line}, in the repair row, because that row carries the NPT code.",
            "fix_cite": "Cite the line that says it, inside the row it belongs to (the 06:00-10:00 trip row), and verify the NPT rows themselves.",
            "answer": "{hours} h of NPT, coded {code} / {npt}, in two rows ({rows}). Cause: while starting circulation after the trip in, mud pump 1 went down; \"the bolt for main bearing broke\" (p.1 l.{cause_line}). The crew replaced a module on pump 2 and worked on pump 1; pump 2 was ready for duty at 20:00 (l.{ready_line}). Open point for the engineer: line {npt_line} of the 06:00-10:00 row says \"Frontier Rig on NPT\", but that row is coded Trips with no NPT code, so it is not in the {hours} h.",
        },
        "es": {
            "title": "Un agente responde: ¿qué causó el NPT del 10 nov 2020?",
            "question": "¿Qué causó el NPT del 10 nov 2020?",
            "plan": "Buscar el reporte diario de esa fecha antes de afirmar nada. La respuesta tiene que salir del reporte, con una línea que la respalde.",
            "extract": "Convertir la tabla TIME BREAKDOWN de cada reporte en eventos con el extractor del lab 3.3, para que las horas y los códigos de NPT se lean y no se adivinen.",
            "draft_sum": "Borrador: \"El equipo perdió {sum} h por NPT el 10 nov.\" (suma las horas de NPT de todos los eventos que devolvió la búsqueda)",
            "fix_sum": "La búsqueda devolvió el mismo reporte dos veces con dos nombres de archivo. Quedarse con un reporte por fecha y volver a revisar.",
            "draft_cite": "Borrador de la causa: \"Se rompió el perno del cojinete principal de la bomba de lodo 1\", citado a la línea {repair_line}, en la fila de reparación, porque esa fila lleva el código de NPT.",
            "fix_cite": "Citar la línea que lo dice, dentro de la fila a la que pertenece (la fila de viaje de 06:00-10:00), y verificar también las filas de NPT.",
            "answer": "{hours} h de NPT, con código {code} / {npt}, en dos filas ({rows}). Causa: al iniciar la circulación después de bajar la sarta, la bomba de lodo 1 falló; \"the bolt for main bearing broke\" (p.1 l.{cause_line}). La cuadrilla cambió un módulo de la bomba 2 y trabajó en la bomba 1; la bomba 2 quedó lista para operar a las 20:00 (l.{ready_line}). Punto abierto para el ingeniero: la línea {npt_line} de la fila de 06:00-10:00 dice \"Frontier Rig on NPT\", pero esa fila tiene código Trips y ningún código de NPT, así que no entra en las {hours} h.",
        },
    }
    OUT.mkdir(parents=True, exist_ok=True)
    for lang, T in TEXT.items():
        doc = {
            "title": T["title"],
            "source": {"name": "Utah FORGE 16A(78)-32 daily drilling reports (WellEz)", "licence": "CC BY 4.0",
                       "url": "https://gdr.openei.org/submissions/1283",
                       "attribution": "McLennan, J. et al. (2021). Utah FORGE: Well 16A(78)-32 Drilling Data. Geothermal Data Repository, https://doi.org/10.15121/1776602"},
            "steps": [
                {k: v for k, v in s.items() if k != "key"}
                | ({"text": T[s["key"]].format(**facts)}
                   if "key" in s else {})
                for s in steps
            ],
        }
        path = OUT / f"agent_trace.{lang}.json"
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size / 1024:.1f} KB, {len(doc['steps'])} steps)")


if __name__ == "__main__":
    main()
