"""Lab 7.1: build the P&A regulation corpus (JSONL, one clause per line) from locally saved source files.

Usage: python -I site/scripts/lab7_1_build_corpus.py RAW_DIR [OUT_DIR]
  RAW_DIR needs: q.xml (eCFR Subpart Q XML), act.html (Havtil Activities Regulations, all chapters),
  t_the-facilities-regulations3.html (Havtil Facilities Regulations), co/res40164_pm.txt (text of the
  Res. 40164 de 2026 PDF). Fetch commands are in labs/7.1-ask-the-regulations/starter/README.md.
Deterministic: the same inputs give byte-identical output. Never commit RAW_DIR.
"""
import html
import json
import re
import sys
from pathlib import Path

CFR_LIC = "US federal regulation, public domain (17 U.S.C. 105)"
HAV = "https://www.havtil.no"
HAV_LIC = "Havtil, reused free of charge with credit to Havtil (https://www.havtil.no/en/copyright/, page dated 2025-03-19)"
CO_URL = "https://normativame.minenergia.gov.co/normatividad/7660/norma/"
CO_LIC = "Official act of the Ministerio de Minas y Energia de Colombia (public law); text machine-extracted from the PDF"


def clean(s):
    s = html.unescape(s).replace("�", "§").replace("\xa0", " ").replace("\xad", "")
    return re.sub(r"[ \t]+", " ", re.sub(r"<[^>]+>", "", s)).strip()


def us():
    x = Path(sys.argv[1], "q.xml").read_text(encoding="utf8")
    for m in re.finditer(r'<DIV8 N="(250\.\d+)" TYPE="SECTION".*?>\s*<HEAD>(.*?)</HEAD>(.*?)</DIV8>', x, re.S):
        n, head, body = m.groups()
        title = re.sub(r"^§\s*250\.\d+\s*", "", clean(head))
        body = re.sub(r"<CITA.*?</CITA>", "", body, flags=re.S)  # amendment history, not rule text
        body = re.sub(r"</TD>|</TH>", " | ", re.sub(r"</TR>|</P>|<br/>|</CAPTION>", "\n", body))
        paras = [clean(p).strip(" |") for p in body.split("\n")]
        yield dict(jurisdiction="US", instrument="30 CFR Part 250 Subpart Q (BSEE)", clause_id=f"30 CFR {n}",
                   title=title, text="\n".join(p for p in paras if p),
                   source_url=f"https://www.ecfr.gov/current/title-30/section-{n}", licence=CFR_LIC, language="en")


def no(fname, name, chapter, lo, hi):
    t = Path(sys.argv[1], fname).read_text(encoding="utf8")
    ms = list(re.finditer(r'data-pargraphname="([^"]*)"\s+data-paragraf="([^"]*)"', t))
    for i, m in enumerate(ms):
        sec = re.match(r".*?(\d+)\s+(.*)", m.group(1), re.S)
        if not sec:
            continue
        n = int(sec.group(1))
        if f"/{chapter}/" not in m.group(2) or not lo <= n <= hi:
            continue
        end = ms[i + 1].start() if i + 1 < len(ms) else len(t)
        block = t[m.end():end]
        paras = [clean(re.sub(r"<li>", "\n- ", p)) for p in
                 re.findall(r'<div class="ptil-regelverk-ledd">(.*?)</div>(?=\s*(?:<div class="ptil-regelverk-ledd"|<time|$))', block, re.S)]
        yield dict(jurisdiction="NO", instrument=f"{name} (Havtil)", clause_id=f"{name} section {n}",
                   title=clean(sec.group(2)), text="\n".join(paras), source_url=HAV + m.group(2),
                   licence=HAV_LIC, language="en")


def co():
    t = Path(sys.argv[1], "co", "res40164_pm.txt").read_text(encoding="utf8")
    keep = []
    for ln in t.splitlines():
        if re.match(r"^\s*(Página \d+ de 33|Continuación de la Resolución|D\.O\.)", ln) or not ln.strip():
            continue
        keep.append(ln.strip())
    t = "\n".join(keep)
    ms = list(re.finditer(r"(?m)^Art[ií]culo (\d+)[.,]\s*", t))
    seen = set()
    for i, m in enumerate(ms):
        n = int(m.group(1))
        end = ms[i + 1].start() if i + 1 < len(ms) else len(t)
        body = re.split(r"\n(?:T[IÍ]TULO|CAP[IÍ]TULO) [IVXL]+\b", t[m.end():end])[0]
        if n in seen or not 1 <= n <= 73:
            continue
        seen.add(n)
        flat = " ".join(body.split())
        mt = re.match(r"([^.]{3,120})\.\s*", flat)
        title = mt.group(1).strip() if mt else flat[:80]
        yield dict(jurisdiction="CO", instrument="Resolucion 40164 de 2026 (MinEnergia)",
                   clause_id=f"Resolucion 40164 de 2026 articulo {n}", title=title, text=flat,
                   source_url=CO_URL, licence=CO_LIC, language="es")


def main():
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "labs/7.1-ask-the-regulations/corpus")
    sets = {
        "us": list(us()),
        "no": list(no("act.html", "Activities Regulations", "XV", 81, 89))
              + list(no("t_the-facilities-regulations3.html", "Facilities Regulations", "VIII", 48, 54)),
        "co": list(co()),
    }
    for k, rows in sets.items():
        d = out / k
        d.mkdir(parents=True, exist_ok=True)
        with open(d / "clauses.jsonl", "w", encoding="utf8", newline="\n") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(k, len(rows), sum(len(r["text"]) for r in rows), "chars")


main()
