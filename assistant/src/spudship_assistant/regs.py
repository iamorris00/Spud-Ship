"""Ask the regulations (Lab 7.1): chunk, retrieve and check citations over P&A rules.

No generation here: the learner's own agent writes the answer. This module does everything around it:
chunks that keep their jurisdiction and clause id, BM25 retrieval with a jurisdiction filter, a citation
checker, and an evaluation harness over a golden Q&A set.

Answer format the checker understands: every claim ends with the clause it rests on in square brackets,
and quotes, when there are any, sit in double quotes before it (after any earlier citation):
    Each plug must be tested with "not less than 15,000 pounds" [30 CFR 250.1715].
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

from rank_bm25 import BM25Okapi

JURISDICTION_WORDS = {
    "CO": ("colombia", "colombian", "colombiano", "colombiana", "anh", "minenergia", "40164"),
    "NO": ("norway", "norwegian", "noruega", "havtil", "ptil", "ncs", "norsok"),
    "US": ("bsee", "ocs", "cfr", "gulf of america", "gulf of mexico", "united states", "us"),
    "BR": ("brazil", "brasil", "anp", "sgip"),
}
STOP = set(
    "the a an of to in and or for on by be is are shall must with what which when how does do i my "
    "that this it as at from any each if not under after before than other all may can there their "
    "el la los las de del en y o para por con que se es un una al lo su sus debe deberá cuál cuáles "
    "cuándo cómo qué".split()
)


def norm(s: str) -> str:
    """Casefold, strip accents, unify quotes and collapse whitespace (for quote matching)."""
    s = unicodedata.normalize("NFKD", s.casefold())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.replace("’", "'").replace("“", '"').replace("”", '"')
    return " ".join(s.split())


def tokens(s: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+(?:[.,][0-9]+)*", norm(s)) if t not in STOP and len(t) > 1]


def load_corpus(root: str | Path) -> list[dict]:
    """Every clause from <root>/<jurisdiction>/clauses.jsonl, in a stable order."""
    rows = []
    for f in sorted(Path(root).glob("*/clauses.jsonl")):
        rows += [json.loads(line) for line in f.read_text(encoding="utf8").splitlines() if line.strip()]
    return rows


def chunk(clauses: list[dict], max_chars: int = 1200) -> list[dict]:
    """Split clauses into chunks at paragraph (or, for one-paragraph text, sentence) boundaries.

    A chunk never spans two clauses, so it always carries one jurisdiction and one clause id.
    """
    out = []
    for c in clauses:
        parts = c["text"].split("\n") if "\n" in c["text"] else re.split(r"(?<=[.;:])\s+(?=[A-ZÁÉÍÓÚÑ0-9(])", c["text"])
        pieces, cur = [], ""
        for p in parts:
            if cur and len(cur) + len(p) + 1 > max_chars:
                pieces.append(cur)
                cur = p
            else:
                cur = f"{cur}\n{p}" if cur else p
        pieces.append(cur)
        for i, text in enumerate(pieces, start=1):
            out.append({
                "chunk_id": f"{c['clause_id']}#{i}",
                "clause_id": c["clause_id"],
                "jurisdiction": c["jurisdiction"],
                "instrument": c["instrument"],
                "title": c["title"],
                "text": text,
                "source_url": c["source_url"],
            })
    return out


def detect_jurisdiction(question: str) -> str | None:
    """The jurisdiction a question names, or None when it names none (or more than one)."""
    q = f" {norm(question)} "
    hits = {j for j, words in JURISDICTION_WORDS.items() if any(re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", q) for w in words)}
    return hits.pop() if len(hits) == 1 else None


class Index:
    """BM25 over chunk title + text. `search(..., jurisdiction=X)` only returns chunks from X."""

    def __init__(self, chunks: list[dict]):
        self.chunks = chunks
        self.bm25 = BM25Okapi([tokens(f"{c['title']} {c['text']}") for c in chunks])

    def search(self, question: str, k: int = 5, jurisdiction: str | None = None) -> list[tuple[dict, float]]:
        scores = self.bm25.get_scores(tokens(question))
        ranked = sorted(range(len(self.chunks)), key=lambda i: (-scores[i], i))
        hits = [(self.chunks[i], float(scores[i])) for i in ranked
                if jurisdiction is None or self.chunks[i]["jurisdiction"] == jurisdiction]
        return hits[:k]


CITE = re.compile(r"\[([^\[\]]+)\]")
QUOTE = re.compile(r"[\"“]([^\"“”]+)[\"”]")


def check_citations(answer: str, clauses: list[dict], jurisdiction: str | None = None) -> dict:
    """Check every citation in `answer` against the corpus.

    For each [clause id]: does the clause exist, is it from the question's jurisdiction (when given),
    and does every quote between the previous citation and this one appear in that clause (accents,
    case and spacing ignored)?
    `ok` is True only when there is at least one citation and every check passes.
    """
    by_id = {c["clause_id"]: c for c in clauses}
    found, prev = [], 0
    for m in CITE.finditer(answer):
        cid = m.group(1).strip()
        c = by_id.get(cid)
        quotes = QUOTE.findall(answer[prev:m.start()])  # every quote since the previous citation
        prev = m.end()
        missing = [q for q in quotes if c is not None and norm(q) not in norm(c["text"])]
        found.append({
            "clause_id": cid,
            "exists": c is not None,
            "jurisdiction": c["jurisdiction"] if c else None,
            "right_jurisdiction": None if jurisdiction is None or c is None else c["jurisdiction"] == jurisdiction,
            "quotes": quotes,
            "quote_found": None if not quotes or c is None else not missing,
            "quotes_not_in_clause": missing,
        })
    ok = bool(found) and all(
        f["exists"] and f["right_jurisdiction"] is not False and f["quote_found"] is not False for f in found
    )
    return {"ok": ok, "citations": found}


def load_golden(path: str | Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf8").splitlines() if line.strip()]


def eval_retrieval(index: Index, golden: list[dict], k: int = 5, use_filter: bool = True, field: str = "question") -> dict:
    """hit@k per jurisdiction: share of questions whose top k chunks include an expected clause.

    With `use_filter`, retrieval is restricted to the question's jurisdiction as `detect_jurisdiction`
    reads it from the question text (no peeking at the golden label). Questions without expected
    clauses (status "pending") are skipped. Also counts questions whose top hit is from another
    jurisdiction.
    """
    res = defaultdict(lambda: {"n": 0, "hit": 0, "top1_wrong_jurisdiction": 0})
    for g in golden:
        if not g.get("expected_clauses"):
            continue
        q = g.get(field) or g["question"]
        j = detect_jurisdiction(g["question"]) if use_filter else None
        hits = index.search(q, k=k, jurisdiction=j)
        r = res[g["jurisdiction"]]
        r["n"] += 1
        r["hit"] += any(h["clause_id"] in g["expected_clauses"] for h, _ in hits)
        r["top1_wrong_jurisdiction"] += bool(hits) and hits[0][0]["jurisdiction"] != g["jurisdiction"]
    return dict(sorted(res.items()))


def eval_answers(answers: dict[str, str], golden: list[dict], clauses: list[dict]) -> list[dict]:
    """Grade the agent's answers ({question id: answer text}) against the golden set."""
    rows = []
    for g in golden:
        if not g.get("expected_clauses"):
            continue
        a = answers.get(g["id"], "")
        chk = check_citations(a, clauses, jurisdiction=g["jurisdiction"])
        cited = {c["clause_id"] for c in chk["citations"]}
        rows.append({
            "id": g["id"],
            "answered": bool(a.strip()),
            "citations_ok": chk["ok"],
            "cites_expected": bool(cited & set(g["expected_clauses"])),
            "wrong_jurisdiction": any(c["right_jurisdiction"] is False for c in chk["citations"]),
            "problems": [c for c in chk["citations"] if not c["exists"] or c["right_jurisdiction"] is False or c["quote_found"] is False],
        })
    return rows


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Lab 7.1: retrieval hit@k and answer checks over the golden set")
    p.add_argument("corpus")
    p.add_argument("golden")
    p.add_argument("--k", type=int, default=5)
    p.add_argument("--field", default="question", help="golden field to use as the query (e.g. query_corpus_language)")
    p.add_argument("--answers", help="JSON file {question id: answer text} to grade")
    a = p.parse_args(argv)
    clauses = load_corpus(a.corpus)
    index = Index(chunk(clauses))
    golden = load_golden(a.golden)
    print(f"{len(clauses)} clauses, {len(index.chunks)} chunks, k={a.k}, query field={a.field}")
    for use_filter in (False, True):
        for j, r in eval_retrieval(index, golden, a.k, use_filter, a.field).items():
            print(f"filter={'on ' if use_filter else 'off'} {j}: hit@{a.k} {r['hit']}/{r['n']}"
                  f"  top-1 from another jurisdiction {r['top1_wrong_jurisdiction']}/{r['n']}")
    if a.answers:
        rows = eval_answers(json.loads(Path(a.answers).read_text(encoding="utf8")), golden, clauses)
        for r in rows:
            print(json.dumps(r, ensure_ascii=False))
        print(f"citations ok {sum(r['citations_ok'] for r in rows)}/{len(rows)}, "
              f"wrong jurisdiction {sum(r['wrong_jurisdiction'] for r in rows)}/{len(rows)}")


if __name__ == "__main__":
    main()
