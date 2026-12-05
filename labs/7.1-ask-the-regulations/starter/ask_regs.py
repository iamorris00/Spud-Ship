"""Lab 7.1 starter: retrieve clauses for a golden question and print what your agent will be allowed to cite.

Install once:  pip install rank-bm25
Run:           python ask_regs.py co8
Your agent writes the answer. This script only decides which clauses it may read.
"""
import json
import sys
from pathlib import Path

from rank_bm25 import BM25Okapi

LAB = Path(__file__).resolve().parent.parent
rows = [json.loads(l) for f in sorted((LAB / "corpus").glob("*/clauses.jsonl")) for l in f.open(encoding="utf8")]
golden = {g["id"]: g for g in map(json.loads, (LAB / "starter" / "golden_qa.jsonl").open(encoding="utf8"))}
bm25 = BM25Okapi([f"{r['title']} {r['text']}".lower().split() for r in rows])


def jurisdiction_of(question):
    """TODO(human): which jurisdiction does the question name (US, NO, CO), or None?

    Decide what happens when it names none, or two. Guessing is the mistake this lab is about.
    """
    return None


def retrieve(query, k=3, jurisdiction=None):
    scores = bm25.get_scores(query.lower().split())
    ranked = sorted(range(len(rows)), key=lambda i: -scores[i])
    return [rows[i] for i in ranked if jurisdiction in (None, rows[i]["jurisdiction"])][:k]


g = golden[sys.argv[1]]
print(g["question"])
for r in retrieve(g["question"], jurisdiction=jurisdiction_of(g["question"])):
    print(f"  [{r['clause_id']}]  {r['title']}")
