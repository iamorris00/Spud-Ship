from pathlib import Path

import pytest

from spudship_assistant.regs import (
    Index, check_citations, chunk, detect_jurisdiction, eval_answers, eval_retrieval, load_corpus, load_golden, norm,
)

LAB = Path(__file__).resolve().parents[2] / "labs" / "7.1-ask-the-regulations"

# Tiny fixture: two jurisdictions with the same question and different numbers (excerpts of the real clauses).
CLAUSES = [
    {"jurisdiction": "US", "instrument": "30 CFR 250 Subpart Q", "clause_id": "30 CFR 250.1715", "title": "How must I permanently plug a well?",
     "text": "(b) You must test the first plug below the surface plug.\n(1) A pipe weight of at least 15,000 pounds on the plug; or\n"
             "(2) A pump pressure of at least 1,000 pounds per square inch.", "source_url": "https://www.ecfr.gov/current/title-30/section-250.1715"},
    {"jurisdiction": "US", "instrument": "30 CFR 250 Subpart Q", "clause_id": "30 CFR 250.1716", "title": "To what depth must I remove wellheads and casings?",
     "text": "(a) You must remove all wellheads and casings to at least 15 feet below the mud line.", "source_url": "https://www.ecfr.gov/current/title-30/section-250.1716"},
    {"jurisdiction": "CO", "instrument": "Resolucion 40164 de 2026", "clause_id": "Resolucion 40164 de 2026 articulo 59", "title": "Prueba con peso",
     "text": "Prueba con peso. El Operador deberá probar con peso cada uno de los tapones que se instalen por debajo del tapón de superficie, "
             "la prueba con peso de la tubería no debe ser inferior a 10.000 libras (4.536 Kilogramos) sobre el tapón a evaluar.",
     "source_url": "https://normativame.minenergia.gov.co/normatividad/7660/norma/"},
]
US, CO = "30 CFR 250.1715", "Resolucion 40164 de 2026 articulo 59"


def test_chunks_keep_jurisdiction_and_clause():
    chunks = chunk(CLAUSES, max_chars=80)
    assert len(chunks) > len(CLAUSES)                       # long clauses were split
    for c in chunks:
        src = next(x for x in CLAUSES if x["clause_id"] == c["clause_id"])
        assert c["jurisdiction"] == src["jurisdiction"]
        assert c["chunk_id"].startswith(c["clause_id"] + "#")
        assert norm(c["text"]) in norm(src["text"])         # a chunk never spans two clauses


def test_detect_jurisdiction():
    assert detect_jurisdiction("In Colombia, what pipe weight tests a plug?") == "CO"
    assert detect_jurisdiction("¿Qué dice la norma colombiana?") == "CO"
    assert detect_jurisdiction("BSEE: plug test weight?") == "US"
    assert detect_jurisdiction("Havtil: barrier status at handover?") == "NO"
    assert detect_jurisdiction("What pipe weight tests a plug?") is None
    assert detect_jurisdiction("Colombia vs the US OCS?") is None   # two named: no silent pick


def test_filter_stops_the_wrong_jurisdiction():
    ix = Index(chunk(CLAUSES))
    q = "In Colombia, what pipe weight must be set on a plug to test it?"
    assert ix.search(q, k=1)[0][0]["jurisdiction"] == "US"          # English words match the US rule
    hits = ix.search(q, k=3, jurisdiction="CO")
    assert hits and all(h["jurisdiction"] == "CO" for h, _ in hits)
    assert ix.search("prueba con peso de la tubería tapón", k=1)[0][0]["clause_id"] == CO


def test_check_citations():
    good = 'Each plug below the surface plug is tested with "no debe ser inferior a 10.000 libras" [Resolucion 40164 de 2026 articulo 59].'
    r = check_citations(good, CLAUSES, jurisdiction="CO")
    assert r["ok"] and r["citations"][0]["quote_found"] is True

    two = 'Notify "within five days" of the test and use "10.000 libras" on each plug [Resolucion 40164 de 2026 articulo 59].'
    r = check_citations(two, CLAUSES, jurisdiction="CO")         # every quote before the citation is checked
    assert not r["ok"] and r["citations"][0]["quotes_not_in_clause"] == ["within five days"]

    wrong_quote = 'Test with "no debe ser inferior a 15.000 libras" [Resolucion 40164 de 2026 articulo 59].'
    r = check_citations(wrong_quote, CLAUSES, jurisdiction="CO")
    assert not r["ok"] and r["citations"][0]["quote_found"] is False   # cited clause does not say that

    wrong_place = 'Use "a pipe weight of at least 15,000 pounds" [30 CFR 250.1715].'
    r = check_citations(wrong_place, CLAUSES, jurisdiction="CO")
    assert r["citations"][0]["quote_found"] is True                   # true quote ...
    assert r["citations"][0]["right_jurisdiction"] is False and not r["ok"]   # ... from the wrong country

    assert check_citations("Use 10,000 lb [Resolucion 40164 articulo 99].", CLAUSES)["citations"][0]["exists"] is False
    assert check_citations("Use 10,000 lb.", CLAUSES)["ok"] is False   # no citation, no pass
    assert check_citations("Remove to 15 ft [30 CFR 250.1716].", CLAUSES, jurisdiction="US")["ok"]


def test_eval_on_fixture():
    golden = [
        {"id": "a", "jurisdiction": "CO", "question": "Colombia: prueba con peso de la tubería, ¿cuántas libras?", "expected_clauses": [CO]},
        {"id": "b", "jurisdiction": "US", "question": "BSEE: pipe weight on the plug?", "expected_clauses": [US]},
        {"id": "p", "jurisdiction": "BR", "question": "pending", "expected_clauses": []},
    ]
    ix = Index(chunk(CLAUSES))
    res = eval_retrieval(ix, golden, k=1)
    assert res == {"CO": {"n": 1, "hit": 1, "top1_wrong_jurisdiction": 0}, "US": {"n": 1, "hit": 1, "top1_wrong_jurisdiction": 0}}
    rows = eval_answers({"a": 'At least "15,000 pounds" [30 CFR 250.1715].', "b": ""}, golden, CLAUSES)
    assert [r["id"] for r in rows] == ["a", "b"]                       # pending question skipped
    assert rows[0]["wrong_jurisdiction"] and not rows[0]["citations_ok"]
    assert not rows[1]["answered"] and not rows[1]["citations_ok"]


@pytest.mark.skipif(not LAB.exists(), reason="lab folder not present")
def test_golden_key_quotes_are_in_the_corpus():
    by_id = {c["clause_id"]: c for c in load_corpus(LAB / "corpus")}
    golden = load_golden(LAB / "starter" / "golden_qa.jsonl")
    assert 15 <= len(golden) <= 25
    for g in golden:
        if not g["expected_clauses"]:
            assert g["status"].startswith("pending")
            continue
        assert detect_jurisdiction(g["question"]) == g["jurisdiction"], g["id"]
        texts = [by_id[c]["text"] for c in g["expected_clauses"]]       # KeyError = clause id not in corpus
        assert any(norm(g["key_quote"]) in norm(t) for t in texts), g["id"]
        assert all(by_id[c]["jurisdiction"] == g["jurisdiction"] for c in g["expected_clauses"])
