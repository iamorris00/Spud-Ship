"""Frontier AI page "Regulations": dense retrieval and reranking over lab 7.1's real corpus and golden set.

Compares four retrievers on the 23 graded golden questions (US 7, NO 6, CO 10; Brazil is pending and skipped),
each asked in English and in Spanish, with and without the jurisdiction filter:
  bm25          lab 7.1's retriever (assistant/src/spudship_assistant/regs.py, unchanged)
  dense         intfloat/multilingual-e5-small (MIT), cosine on "query: ..." vs "passage: title text"
  hybrid        reciprocal rank fusion (k=60) of the full bm25 and dense rankings
  dense+rerank  dense top 20, re-scored by cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 (Apache-2.0)
Chunks and the "hit" rule are lab 7.1's: a question is a hit@k when one of the top k chunks belongs to an expected
clause. With the filter on, candidates are limited to the jurisdiction that regs.detect_jurisdiction reads from the
query text (no peeking at the golden label); with it off, all 225 chunks compete.

Query sets. The golden file is mixed: US and NO questions are English, CO co1-co7 are Spanish, co8-co10 are English.
To compare languages fairly, every question exists in both languages here. Original wording is kept where it exists;
the other side is a translation written for this page (EN_TRANSLATED / ES_TRANSLATED below, flagged in the output).
For co8-co10 the golden file also has `query_corpus_language`, the Spanish keyword query lab 7.1 needed for BM25;
it is reported as the extra row "bm25_keywords".

Run from the repo root (downloads ~0.9 GB of weights once, into SPUDSHIP_DATA_DIR/hf-regs, then CPU only, ~1 min):
  uv run --with sentence-transformers --with rank_bm25 --with numpy python site/scripts/frontier_regs.py
Writes site/public/data/frontier/regulations/retrieval_compare.json. Seeded (seed 7); inference is deterministic.
"""
import json
import os
import pickle
import sys
import time
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "assistant" / "src" / "spudship_assistant"))
DATA_DIR = Path(os.environ.get("SPUDSHIP_DATA_DIR", Path.home() / ".spudship" / "data"))
os.environ.setdefault("HF_HOME", str(DATA_DIR / "hf-regs"))

import numpy as np  # noqa: E402
import regs  # noqa: E402

SEED = 7
THREADS = 4
CORPUS = REPO / "labs" / "7.1-ask-the-regulations" / "corpus"
GOLDEN = REPO / "labs" / "7.1-ask-the-regulations" / "starter" / "golden_qa.jsonl"
OUT = REPO / "site" / "public" / "data" / "frontier" / "regulations" / "retrieval_compare.json"
EMBED = {"id": "intfloat/multilingual-e5-small", "rev": "614241f622f53c4eeff9890bdc4f31cfecc418b3", "licence": "MIT"}
RERANK = {"id": "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1", "rev": "1427fd652930e4ba29e8149678df786c240d8825", "licence": "Apache-2.0"}
RETRIEVERS = ["bm25", "dense", "hybrid", "rerank"]
TOP = 5
POOL = 20  # candidates the reranker sees
RRF_K = 60

# English wording for the questions the golden file asks in Spanish (co1-co7)
EN_TRANSLATED = {
    "co1": "In Colombia, what minimum pipe weight is used to test abandonment plugs?",
    "co2": "Colombia: what minimum test pressure does Resolution 40164 require for plugs in cased hole, and how much pressure drop is allowed?",
    "co3": "Within how many working days must an approved permanent abandonment programme be carried out in Colombia?",
    "co4": "In Colombia, if a plug has no integrity, within what time must the operator notify the inspection authority?",
    "co5": "How is the integrity of a plug in open hole verified under the Colombian rule?",
    "co6": "How often must permanently abandoned wells be reported in Colombia?",
    "co7": "How long may an onshore well stay inactive in Colombia?",
}
# Spanish wording for the questions the golden file asks in English (us*, no*, co8-co10)
ES_TRANSLATED = {
    "us1": "Según las reglas de BSEE, ¿qué prueba verifica la integridad de un tapón de abandono permanente en la OCS?",
    "us2": "En la OCS de EE. UU., ¿qué longitud debe tener el tapón superficial de cemento y a qué distancia bajo la línea de lodo puede estar su tope?",
    "us3": "BSEE: ¿hasta qué profundidad bajo la línea de lodo debo retirar los cabezales y las tuberías de revestimiento?",
    "us4": "En un arrendamiento de la OCS de EE. UU., ¿cuánto tiempo después de que termina el arrendamiento deben taponarse permanentemente todos los pozos?",
    "us5": "BSEE: ¿qué debo presentar, y quién debe certificar el diseño, antes de taponar permanentemente un pozo?",
    "us6": "Para un abandono temporal en la OCS, ¿a qué profundidad bajo la línea de lodo puede estar el tope del tapón en la tubería de revestimiento más interna?",
    "us7": "Según 30 CFR 250, ¿qué deben lograr todos los tapones de pozo?",
    "no1": "Según la regulación noruega, ¿por cuánto tiempo puede estar un pozo exploratorio en abandono temporal?",
    "no2": "Noruega: ¿cuántas barreras se necesitan cuando un pozo productor se abandona temporalmente sin sarta de completación?",
    "no3": "Havtil: ¿qué debe pasar con el estado de las barreras cuando se entrega un pozo?",
    "no4": "En Noruega, ¿cuándo debe monitorearse la integridad de un pozo abandonado con completación submarina?",
    "no5": "Reglas noruegas: ¿qué debe poder entregar la unidad de cementación según su diseño?",
    "no6": "Havtil: ¿con cuántos pozos de alivio debe ser posible recuperar el control del pozo?",
    "co8": "En Colombia, ¿qué peso de tubería hay que asentar sobre un tapón de cemento para probarlo?",
    "co9": "¿Qué presión de bombeo exige Colombia para probar tapones de cemento en hueco revestido?",
    "co10": "¿Qué longitud debe tener el tapón de superficie al abandonar definitivamente un pozo continental en Colombia?",
}


def rank_bm25_all(index, query):
    scores = index.bm25.get_scores(regs.tokens(query))
    order = sorted(range(len(index.chunks)), key=lambda i: (-scores[i], i))
    return order, scores


def main():
    import torch
    from sentence_transformers import CrossEncoder, SentenceTransformer

    np.random.seed(SEED)
    torch.manual_seed(SEED)
    torch.set_num_threads(THREADS)

    clauses = regs.load_corpus(CORPUS)
    chunks = regs.chunk(clauses)
    index = regs.Index(chunks)
    golden = [g for g in regs.load_golden(GOLDEN) if g.get("expected_clauses")]
    jur = [c["jurisdiction"] for c in chunks]

    t0 = time.perf_counter()
    embedder = SentenceTransformer(EMBED["id"], revision=EMBED["rev"], device="cpu")
    reranker = CrossEncoder(RERANK["id"], revision=RERANK["rev"], device="cpu", max_length=512)
    load_s = time.perf_counter() - t0

    # index build: embed every chunk once
    wall, cpu = time.perf_counter(), time.process_time()
    emb = embedder.encode([f"passage: {c['title']}. {c['text']}" for c in chunks], batch_size=16,
                          normalize_embeddings=True, convert_to_numpy=True).astype(np.float32)
    embed_wall, embed_cpu = time.perf_counter() - wall, time.process_time() - cpu

    queries = []
    for g in golden:
        native = g["language"]
        q = {"id": g["id"], "jurisdiction": g["jurisdiction"], "expected": g["expected_clauses"], "native": native}
        q["en"] = g["question"] if native == "en" else EN_TRANSLATED[g["id"]]
        q["es"] = g["question"] if native == "es" else ES_TRANSLATED[g["id"]]
        q["translated"] = {"en": native != "en", "es": native != "es"}
        if g.get("query_corpus_language"):
            q["keywords"] = g["query_corpus_language"]
        queries.append(q)

    timing = defaultdict(lambda: {"wall": [], "cpu": [], "n": 0})

    def timed(name, fn):
        w, c = time.perf_counter(), time.process_time()
        out = fn()
        timing[name]["wall"].append(time.perf_counter() - w)
        timing[name]["cpu"].append(time.process_time() - c)
        timing[name]["n"] += 1
        return out

    def run(query, filt):
        """-> {retriever: [(chunk index, score)] top TOP}; filt is a jurisdiction or None."""
        ok = [i for i in range(len(chunks)) if filt is None or jur[i] == filt]
        b_order, b_scores = timed("bm25", lambda: rank_bm25_all(index, query))
        qv = timed("dense_query", lambda: embedder.encode(f"query: {query}", normalize_embeddings=True, convert_to_numpy=True))
        d_scores = emb @ qv
        d_order = sorted(range(len(chunks)), key=lambda i: (-d_scores[i], i))
        allowed = set(ok)
        b_rank = [i for i in b_order if i in allowed]
        d_rank = [i for i in d_order if i in allowed]
        rrf = defaultdict(float)
        for ranking in (b_rank, d_rank):
            for r, i in enumerate(ranking, start=1):
                rrf[i] += 1.0 / (RRF_K + r)
        h_rank = sorted(rrf, key=lambda i: (-rrf[i], i))
        pool = d_rank[:POOL]
        rr = timed("rerank_20", lambda: reranker.predict([(query, f"{chunks[i]['title']}. {chunks[i]['text']}") for i in pool],
                                                            show_progress_bar=False))
        r_rank = [pool[j] for j in sorted(range(len(pool)), key=lambda j: (-float(rr[j]), j))]
        r_score = {pool[j]: float(rr[j]) for j in range(len(pool))}
        return {
            "bm25": [(i, float(b_scores[i])) for i in b_rank[:TOP]],
            "dense": [(i, float(d_scores[i])) for i in d_rank[:TOP]],
            "hybrid": [(i, float(rrf[i])) for i in h_rank[:TOP]],
            "rerank": [(i, r_score[i]) for i in r_rank[:TOP]],
        }

    def rows(hits):
        return [[chunks[i]["chunk_id"], chunks[i]["clause_id"], chunks[i]["jurisdiction"], round(s, 4)] for i, s in hits]

    hit = {lang: {f: {r: defaultdict(lambda: {"n": 0, "hit3": 0, "hit5": 0, "top1_wrong_country": 0, "top1_wrong_clause": 0})
                      for r in RETRIEVERS} for f in ("off", "on")} for lang in ("en", "es")}
    for q in queries:
        q["results"] = {}
        for lang in ("en", "es"):
            q["results"][lang] = {}
            for f in ("off", "on"):
                filt = regs.detect_jurisdiction(q[lang]) if f == "on" else None
                res = run(q[lang], filt)
                q["results"][lang][f] = {r: rows(res[r]) for r in RETRIEVERS}
                for r in RETRIEVERS:
                    ids = [row[1] for row in q["results"][lang][f][r]]
                    cell = hit[lang][f][r][q["jurisdiction"]]
                    cell["n"] += 1
                    cell["hit3"] += any(c in q["expected"] for c in ids[:3])
                    cell["hit5"] += any(c in q["expected"] for c in ids[:5])
                    cell["top1_wrong_country"] += q["results"][lang][f][r][0][2] != q["jurisdiction"]
                    cell["top1_wrong_clause"] += ids[0] not in q["expected"]
        if "keywords" in q:
            kw = index.search(q["keywords"], k=5)
            q["results"]["keywords"] = {"bm25": [[c["chunk_id"], c["clause_id"], c["jurisdiction"], round(s, 4)] for c, s in kw]}
    # lab 7.1's own setting: each question in the golden file's wording (US, NO English; co1-co7 Spanish; co8-co10 English)
    hit_native = {f: {r: defaultdict(lambda: {"n": 0, "hit3": 0, "hit5": 0}) for r in RETRIEVERS} for f in ("off", "on")}
    for q in queries:
        for f in ("off", "on"):
            res = q["results"][q["native"]][f]
            for r in RETRIEVERS:
                ids = [row[1] for row in res[r]]
                cell = hit_native[f][r][q["jurisdiction"]]
                cell["n"] += 1
                cell["hit3"] += any(c in q["expected"] for c in ids[:3])
                cell["hit5"] += any(c in q["expected"] for c in ids[:5])
    # the three Colombian questions the golden file asks in English (co8-co10), English wording, per retriever
    co_en = {f: {r: {"n": 0, "hit3": 0, "hit5": 0} for r in RETRIEVERS} for f in ("off", "on")}
    for q in queries:
        if q["jurisdiction"] == "CO" and q["native"] == "en":
            for f in ("off", "on"):
                for r in RETRIEVERS:
                    ids = [row[1] for row in q["results"]["en"][f][r]]
                    co_en[f][r]["n"] += 1
                    co_en[f][r]["hit3"] += any(c in q["expected"] for c in ids[:3])
                    co_en[f][r]["hit5"] += any(c in q["expected"] for c in ids[:5])
    keywords = {"n": 0, "hit3": 0, "hit5": 0}
    for q in queries:
        if "keywords" in q:
            ids = [row[1] for row in q["results"]["keywords"]["bm25"]]
            keywords["n"] += 1
            keywords["hit3"] += any(c in q["expected"] for c in ids[:3])
            keywords["hit5"] += any(c in q["expected"] for c in ids[:5])

    # per-call timing, median over 2 filters x 2 languages x 23 questions = 92 calls (the median shrugs off other jobs on the machine)
    n_calls = timing["bm25"]["n"]
    ms = lambda k, field: round(1000 * float(np.median(timing[k][field])), 2)
    cost = {
        "threads": THREADS,
        "calls": n_calls,
        "bm25_ms_wall": ms("bm25", "wall"),
        "dense_query_ms_wall": ms("dense_query", "wall"),
        "dense_query_ms_cpu": ms("dense_query", "cpu"),
        "rerank_20_ms_wall": ms("rerank_20", "wall"),
        "rerank_20_ms_cpu": ms("rerank_20", "cpu"),
        "model_load_s": round(load_s, 1),
        "embed_index_s_wall": round(embed_wall, 2),
        "embed_index_s_cpu": round(embed_cpu, 2),
        "dense_index_bytes": int(emb.nbytes),
        "dense_dim": int(emb.shape[1]),
        "bm25_index_bytes": len(pickle.dumps(index.bm25)),
        "chunks": len(chunks),
        "model_bytes": {"embed": 470641600, "rerank": 470592698},
    }

    # dense confidence: is the cosine of a wrong top-1 distinguishable from a right one? (filter off, both languages)
    right, wrong = [], []
    for q in queries:
        for lang in ("en", "es"):
            top = q["results"][lang]["off"]["dense"][0]
            (right if top[1] in q["expected"] else wrong).append(top[3])
    conf = {
        "right_n": len(right), "wrong_n": len(wrong),
        "right_mean": round(float(np.mean(right)), 3), "wrong_mean": round(float(np.mean(wrong)), 3) if wrong else None,
        "right_min": round(min(right), 3), "wrong_max": round(max(wrong), 3) if wrong else None,
    }

    # failures to show. A near miss: the dense top-1 of an English question (filter on, so the country is right) is another
    # clause of the same country, the one with the highest cosine; blind spot: the same kind of miss in either language whose
    # citation still passes the checker. A wrong-country top-1 (filter off): highest cosine too.
    by_id = {g["id"]: g for g in golden}
    near, wrongc = [], []
    for q in queries:
        for lang in ("en", "es"):
            top = q["results"][lang]["on"]["dense"][0]
            if top[1] not in q["expected"] and top[2] == q["jurisdiction"]:
                near.append((q, lang, top))
            top0 = q["results"][lang]["off"]["dense"][0]
            if top0[2] != q["jurisdiction"]:
                wrongc.append((q, lang, top0))

    def demo(q, lang, f, top):
        quote = by_id[q["id"]]["key_quote"]
        answer = f'The rule says "{quote}" [{top[1]}].'
        chk = regs.check_citations(answer, clauses, jurisdiction=q["jurisdiction"])
        return {"id": q["id"], "lang": lang, "filter": f, "question": q[lang], "expected": q["expected"], "cited": top[1],
                "cited_chunk": top[0], "cited_jurisdiction": top[2], "score": top[3],
                "expected_score_in_top5": next((row[3] for row in q["results"][lang][f]["dense"] if row[1] in q["expected"]), None),
                "answer": answer, "check": chk}

    near_en = [d for d in near if d[1] == "en"]
    near_miss = demo(*max(near_en, key=lambda d: d[2][3])[:2], "on", max(near_en, key=lambda d: d[2][3])[2]) if near_en else None
    passing = [demo(q, lang, "on", top) for q, lang, top in near]
    passing = [d for d in passing if d["check"]["ok"]]
    blind_spot = max(passing, key=lambda d: d["score"]) if passing else None
    wrong_country = demo(*max(wrongc, key=lambda d: d[2][3])[:2], "off", max(wrongc, key=lambda d: d[2][3])[2]) if wrongc else None
    n_wrongc = {"en": sum(1 for d in wrongc if d[1] == "en"), "es": sum(1 for d in wrongc if d[1] == "es"), "of": len(queries)}

    out = {
        "provenance": {
            "synthetic": False,
            "note": "Lab 7.1 corpus (US 30 CFR 250 Subpart Q, Norway Havtil, Colombia Res. 40164 de 2026) and golden set (23 graded questions, draft status). Run with site/scripts/frontier_regs.py, seed 7.",
            "licence": "Corpus: see labs/7.1-ask-the-regulations/corpus/SOURCE.md. Models: MIT and Apache-2.0.",
        },
        "models": {"embed": EMBED, "rerank": RERANK},
        "k": [3, 5], "pool": POOL, "rrf_k": RRF_K,
        "corpus": {"clauses": len(clauses), "chunks": len(chunks)},
        "retrievers": RETRIEVERS,
        "queries": queries,
        "hit": {lang: {f: {r: dict(sorted(hit[lang][f][r].items())) for r in RETRIEVERS} for f in ("off", "on")} for lang in hit},
        "hit_native": {f: {r: dict(sorted(hit_native[f][r].items())) for r in RETRIEVERS} for f in ("off", "on")},
        "co_english_original": co_en,
        "keywords_bm25": keywords,
        "cost": cost,
        "dense_confidence": conf,
        "near_miss": near_miss,
        "check_blind_spot": blind_spot,
        "wrong_country": wrong_country,
        "dense_top1_wrong_country_filter_off": n_wrongc,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    print(f"wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")
    for lang in ("en", "es"):
        for f in ("off", "on"):
            print(f"-- {lang} filter {f}")
            for r in RETRIEVERS:
                print(f"{r:7}", "  ".join(f"{j}: {c['hit3']}/{c['n']} {c['hit5']}/{c['n']} wc{c['top1_wrong_country']}" for j, c in hit[lang][f][r].items()))
    print("keywords bm25 (co8-10)", keywords)
    print("cost", json.dumps(cost))
    print("confidence", json.dumps(conf))
    for f in ("off", "on"):
        print("native", f, {r: {j: f"{c['hit3']}/{c['n']} {c['hit5']}/{c['n']}" for j, c in hit_native[f][r].items()} for r in RETRIEVERS})
    print("co english original", json.dumps(co_en))
    print("near miss", json.dumps(near_miss, ensure_ascii=False))
    print("blind spot", json.dumps(blind_spot, ensure_ascii=False))
    print("wrong country", json.dumps(wrong_country, ensure_ascii=False))
    print("dense wrong-country top1", n_wrongc)


if __name__ == "__main__":
    main()
