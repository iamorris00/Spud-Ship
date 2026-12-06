"""Lab 7.1 evidence view: golden question co8, a grounded and an ungrounded answer, next to the clauses they cite.

Usage (from the repository root):

    uv run -q --project assistant python -I site/scripts/lab7_1_evidence.py [--out PATH]

Input: the lab corpus (labs/7.1-ask-the-regulations/corpus) and golden set (starter/golden_qa.jsonl), both in git.
Output: site/public/data/evidence/lab7-1_co8.json (contract in components/evidence-view/README.md).
Deterministic: BM25 has no randomness and ties break by corpus order, so no seed; the same corpus gives a
byte-identical file.

co8 is an English question about Colombia, whose rule is in Spanish. The script:
  1. runs regs retrieval three ways (question as written with no filter, question as written with the Colombia
     filter, the golden set's Spanish query with the filter) and prints the top 3 chunks;
  2. checks two answers with regs.check_citations(answer, clauses, jurisdiction="CO"):
     the grounded one quotes article 59; the ungrounded one is the agent's co8 answer from the lab's critique
     (critique.json turn t5), which quotes 30 CFR 250.1715;
  3. writes one claim per citation. The verdict comes from check_citations: a citation that passes every check is
     "supported"; a missing clause or a quote not in the clause is "not_in_source"; a real quote from the wrong
     jurisdiction's clause is "wrong_value" (the number is not the one this country's rule sets).
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from spudship_assistant.regs import Index, check_citations, chunk, detect_jurisdiction, load_corpus, load_golden, norm

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "labs" / "7.1-ask-the-regulations"
DEFAULT_OUT = ROOT / "site" / "public" / "data" / "evidence" / "lab7-1_co8.json"
QID = "co8"
JUR = {"CO": {"en": "Colombian", "es": "colombiana"}, "US": {"en": "US", "es": "de EE. UU."},
       "NO": {"en": "Norwegian", "es": "noruega"}}

# The grounded answer: one claim per citation, every number quoted from article 59.
GROUNDED = [
    {"en": 'Set down at least 10,000 lb (4,536 kg) of pipe weight on each plug below the surface plug: '
           '"la prueba con peso de la tubería no debe ser inferior a 10.000 libras (4.536 Kilogramos) sobre el tapón a '
           'evaluar" [Resolucion 40164 de 2026 articulo 59].',
     "es": 'Asentar como mínimo 10,000 lb (4,536 kg) de peso de tubería sobre cada tapón por debajo del tapón de '
           'superficie: "la prueba con peso de la tubería no debe ser inferior a 10.000 libras (4.536 Kilogramos) '
           'sobre el tapón a evaluar" [Resolucion 40164 de 2026 articulo 59].'},
    {"en": 'Less weight only with the regulator\'s prior approval and a technical justification: '
           '"previa autorización del Ente de Fiscalización" [Resolucion 40164 de 2026 articulo 59].',
     "es": 'Menos peso solo con autorización previa del regulador y una justificación técnica: '
           '"previa autorización del Ente de Fiscalización" [Resolucion 40164 de 2026 articulo 59].'},
]
# The ungrounded answer: the agent's co8 answer, word for word from critique.json turn t5.
UNGROUNDED = [
    {"en": 'Each plug is tested with "a pipe weight of at least 15,000 pounds on the plug" or 1,000 psi of pump '
           'pressure [30 CFR 250.1715].',
     "es": 'Cada tapón se prueba con "a pipe weight of at least 15,000 pounds on the plug" o con 1,000 psi de presión '
           'de bomba [30 CFR 250.1715].'},
]


def short(cid: str) -> str:
    m = re.fullmatch(r"Resolucion 40164 de 2026 articulo (\d+)", cid)
    return f"Res. 40164/2026 art. {m.group(1)}" if m else cid


def locate(lines: list[str], phrase: str) -> tuple[int, int, int]:
    """(1-based line, start, end) of `phrase` in the clause, matched the way check_citations matches quotes:
    case, accents and spacing ignored. Offsets are in the original text."""
    want = norm(phrase)
    for n, line in enumerate(lines, 1):
        # map every character of the normalised line back to its index in the original line
        chars, where = [], []
        for i, c in enumerate(line):
            for d in norm(c) if not c.isspace() else " ":
                chars.append(d)
                where.append(i)
        flat = "".join(chars)
        collapsed, cmap = [], []
        for d, i in zip(flat, where):
            if d == " " and (not collapsed or collapsed[-1] == " "):
                continue
            collapsed.append(d)
            cmap.append(i)
        k = "".join(collapsed).find(want)
        if k >= 0:
            return n, cmap[k], cmap[k + len(want) - 1] + 1
    raise SystemExit(f"phrase not in clause: {phrase!r}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    clauses = load_corpus(LAB / "corpus")
    by_id = {c["clause_id"]: c for c in clauses}
    g = next(x for x in load_golden(LAB / "starter" / "golden_qa.jsonl") if x["id"] == QID)
    index = Index(chunk(clauses))
    print(f"{len(clauses)} clauses, {len(index.chunks)} chunks")
    print(f"{QID}: {g['question']}  (jurisdiction {g['jurisdiction']}, asked in {g['language']})")
    print(f"detect_jurisdiction: {detect_jurisdiction(g['question'])}")

    runs = {}
    for name, query, jur in (("english_nofilter", g["question"], None), ("english_filter", g["question"], "CO"),
                             ("spanish_filter", g["query_corpus_language"], "CO")):
        hits = index.search(query, k=3, jurisdiction=jur)
        runs[name] = hits
        print(f"  {name:<17} " + ", ".join(f"{h['chunk_id']} ({s:.2f})" for h, s in hits))

    # Source panel: every clause either answer cites, the expected clause first.
    cited = []
    for text in [a["en"] for a in GROUNDED + UNGROUNDED]:
        for m in re.finditer(r"\[([^\[\]]+)\]", text):
            if m.group(1) not in cited:
                cited.append(m.group(1))
    sources = []
    for cid in cited:
        c = by_id[cid]
        sources.append({
            "id": cid,
            "label": {"en": f"{short(cid)} · {c['title']}", "es": f"{short(cid)} · {c['title']}"},
            "meta": {"en": f"{c['instrument']} · {JUR[c['jurisdiction']]['en']} rule · {c['source_url']}",
                     "es": f"{c['instrument']} · norma {JUR[c['jurisdiction']]['es']} · {c['source_url']}"},
            "numbered": False, "mono": False, "fold": True,  # long clauses: lines no claim touches fold away
            "lines": [{"n": i, "text": t} for i, t in enumerate(c["text"].split("\n"), 1)],
        })
    lines_of = {s["id"]: [ln["text"] for ln in s["lines"]] for s in sources}
    n, a, b = locate(lines_of[g["expected_clauses"][0]], g["key_quote"])
    truth = {"source": g["expected_clauses"][0], "line": n, "start": a, "end": b, "role": "value"}

    def claims(answers: list[dict], prefix: str) -> list[dict]:
        out = []
        for i, ans in enumerate(answers, 1):
            chk = check_citations(ans["en"], clauses, jurisdiction=g["jurisdiction"])
            chk_es = check_citations(ans["es"], clauses, jurisdiction=g["jurisdiction"])
            assert len(chk["citations"]) == 1 and chk["ok"] == chk_es["ok"], (ans, chk, chk_es)
            c = chk["citations"][0]
            spans = []
            for q in c["quotes"]:
                if c["exists"] and c["quote_found"]:
                    ln, s, e = locate(lines_of[c["clause_id"]], q)
                    spans.append({"source": c["clause_id"], "line": ln, "start": s, "end": e, "role": "quote"})
            if not c["exists"]:
                verdict = "not_in_source"
                reason = {"en": f"{c['clause_id']} is not in the corpus.", "es": f"{c['clause_id']} no está en el corpus."}
            elif c["quote_found"] is False:
                verdict = "not_in_source"
                reason = {"en": f"The quoted words are not in {short(c['clause_id'])}.",
                          "es": f"Las palabras citadas no están en {short(c['clause_id'])}."}
            elif c["right_jurisdiction"] is False:
                verdict = "wrong_value"
                j = c["jurisdiction"]
                reason = {"en": f"The quote is in {short(c['clause_id'])}, word for word, but that is the {JUR[j]['en']} "
                                f"rule; the question is about Colombia.",
                          "es": f"La cita está en {short(c['clause_id'])}, palabra por palabra, pero es la norma "
                                f"{JUR[j]['es']}; la pregunta es sobre Colombia."}
                spans.append(truth)
            else:
                verdict = "supported"
                reason = {"en": f"{short(c['clause_id'])} exists, is Colombian, and contains the quoted words.",
                          "es": f"{short(c['clause_id'])} existe, es colombiana y contiene las palabras citadas."}
            checker = json.dumps({k: c[k] for k in ("clause_id", "exists", "jurisdiction", "right_jurisdiction",
                                                    "quote_found")}, ensure_ascii=False)
            print(f"  {prefix}{i} ok={chk['ok']} {verdict:<13} {checker}")
            out.append({"id": f"{prefix}{i}", "head": short(c["clause_id"]), "text": {"en": ans["en"], "es": ans["es"]},
                        "verdict": verdict, "rejected": not chk["ok"], "reason": reason, "checker": checker,
                        "spans": spans})
        return out

    grounded = claims(GROUNDED, "g")
    ungrounded = claims(UNGROUNDED, "u")

    def top(name: str) -> tuple[str, str]:
        h, s = runs[name][0]
        return short(h["clause_id"]), f"{s:.2f}"

    t_nf, t_f, t_es = top("english_nofilter"), top("english_filter"), top("spanish_filter")
    doc = {
        "id": "lab7-1-co8",
        "title": {"en": "What the answer says vs what the clause says",
                  "es": "Lo que dice la respuesta vs lo que dice la cláusula"},
        "prompt": {"label": {"en": f"Golden question {QID}, asked in English",
                             "es": f"Pregunta de referencia {QID}, hecha en inglés"},
                   "text": g["question"]},
        "sources": sources,
        "groups": [
            {"id": "grounded", "label": {"en": "Grounded answer", "es": "Respuesta fundamentada"},
             "note": {"en": f"Retrieved with the golden set's Spanish query and the Colombia filter: top hit "
                            f"{t_es[0]} (BM25 {t_es[1]}).",
                      "es": f"Recuperada con la consulta en español del conjunto de referencia y el filtro Colombia: "
                            f"primer resultado {t_es[0]} (BM25 {t_es[1]})."},
             "claims": grounded},
            {"id": "ungrounded", "label": {"en": "Ungrounded answer (the agent's, from the critique)",
                                           "es": "Respuesta sin fundamento (la del agente, de la crítica)"},
             "note": {"en": f"The English question with no filter retrieves {t_nf[0]} first (BM25 {t_nf[1]}). "
                            f"With the Colombia filter but the English words, the top hit is {t_f[0]} "
                            f"(BM25 {t_f[1]}): still not article 59.",
                      "es": f"La pregunta en inglés sin filtro trae primero {t_nf[0]} (BM25 {t_nf[1]}). "
                            f"Con el filtro Colombia pero las palabras en inglés, el primer resultado es {t_f[0]} "
                            f"(BM25 {t_f[1]}): sigue sin ser el artículo 59."},
             "claims": ungrounded},
        ],
        "provenance": {
            "script": "site/scripts/lab7_1_evidence.py",
            "checker": "spudship_assistant.regs.check_citations",
            "credit": "Resolución 40164 de 2026, MinEnergía (official act, text machine-extracted from the PDF); "
                      "30 CFR 250.1715, eCFR (US public domain). Teaching copy: check the official source.",
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {args.out.relative_to(ROOT) if args.out.is_relative_to(ROOT) else args.out} "
          f"({args.out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
