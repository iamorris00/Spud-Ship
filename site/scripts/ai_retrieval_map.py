"""2-D map of illustrative P&A rule chunks for the retrieval explainer (How the AI works, page 4).

Method (simple and fully reproducible, NOT a neural embedding):
  1. Tokenize each chunk: lowercase, strip accents (Unicode NFD, drop U+0300-U+036F), split on anything
     that is not a-z or 0-9, drop stopwords and words shorter than 3 letters (numbers are kept),
     strip a plural ending (EN: final "s" but not "ss", word longer than 3; ES: final "es" if longer
     than 5, else final "s" if longer than 4).
  2. TF-IDF: term count x idf, idf = ln((1 + N) / (1 + df)) + 1, then each vector scaled to length 1.
  3. PCA: centre the vectors and keep the first two directions of their SVD; these are the map's x, y.
A question goes through the same steps in the browser (components/ai-explainers/retrieval-map/src/core.ts
re-implements the tokenizer; its test checks both agree). Nearness is cosine similarity on the full
TF-IDF vectors, not distance on the 2-D map.

The chunk texts and preset questions live in i18n/<lang>.json under ai.retrieval (written for the course,
illustrative, not real regulations). One model per language.

Run from the repo root:  uv run --with numpy python site/scripts/ai_retrieval_map.py
Writes site/public/data/ai/retrieval_en.json and retrieval_es.json.
"""

import json
import math
import re
import unicodedata
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
OUT_DIR = REPO / "site" / "public" / "data" / "ai"
HOME = "NS"
TOP_K = 3

STOPWORDS = {
    "en": set(
        "a an the and or of to in on at by for with from as is are be been was were it its this that these those "
        "any each every all shall must may can do does did i my me how what when where which who whom if so not no "
        "than then there their they them we you your more less both only own other such into out up has have had "
        "will would should could".split()
    ),
    "es": set(
        "el la los las un una unos unas de del al a en y e o u que por para con sin se su sus es son ser fue sea "
        "debe deben debera puede pueden como cuando donde cual cuales quien este esta estos estas ese esa esos esas "
        "lo le les mi mis tu tus si no ni mas muy todo toda todos todas cada cualquier otro otra otros otras ya hay "
        "ha han solo yo me nos".split()
    ),
}


def fold(text: str) -> str:
    return re.sub("[̀-ͯ]", "", unicodedata.normalize("NFD", text.lower()))


def stem(word: str, lang: str) -> str:
    if lang == "es":
        if len(word) > 5 and word.endswith("es"):
            return word[:-2]
        if len(word) > 4 and word.endswith("s"):
            return word[:-1]
        return word
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def tokenize(text: str, lang: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", fold(text)):
        if w in STOPWORDS[lang]:
            continue
        if not w.isdigit() and len(w) < 3:
            continue
        out.append(w if w.isdigit() else stem(w, lang))
    return out


def build(lang: str) -> dict:
    strings = json.loads((REPO / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))["ai"]["retrieval"]
    ids = list(strings["chunks"])
    docs = [tokenize(strings["chunks"][i], lang) for i in ids]
    vocab = sorted({t for d in docs for t in d})
    index = {t: k for k, t in enumerate(vocab)}
    n = len(docs)
    df = np.zeros(len(vocab))
    for d in docs:
        for t in set(d):
            df[index[t]] += 1
    idf = np.log((1 + n) / (1 + df)) + 1

    def vec(tokens: list[str]) -> np.ndarray:
        v = np.zeros(len(vocab))
        for t in tokens:
            if t in index:
                v[index[t]] += 1
        v *= idf
        norm = np.linalg.norm(v)
        return v / norm if norm else v

    X = np.array([vec(d) for d in docs])
    mean = X.mean(axis=0)
    _, _, vt = np.linalg.svd(X - mean, full_matrices=False)
    comps = vt[:2]
    # fix the sign so the map does not flip between numpy versions: largest loading positive
    for r in range(2):
        if comps[r][np.argmax(np.abs(comps[r]))] < 0:
            comps[r] = -comps[r]
    xy = (X - mean) @ comps.T

    print(f"[{lang}] {n} chunks, {len(vocab)} terms")
    for qid, q in strings["questions"].items():
        sims = X @ vec(tokenize(q, lang))
        top = [ids[i] for i in np.argsort(-sims, kind="stable")[:TOP_K]]
        wrong = [t for t in top if not t.startswith(HOME)]
        print(f"  {qid}: {top}  wrong jurisdiction: {wrong}")

    r4 = lambda v: round(float(v), 4)
    return {
        "schema": 1,
        "lang": lang,
        "method": "TF-IDF (count x smoothed idf, L2-normalised) + PCA to 2-D; cosine similarity on the full vectors. Not a neural embedding. Built by site/scripts/ai_retrieval_map.py.",
        "home": HOME,
        "top_k": TOP_K,
        "vocab": vocab,
        "idf": [r4(v) for v in idf],
        "mean": [r4(v) for v in mean],
        "components": [[r4(v) for v in c] for c in comps],
        "chunks": [
            {
                "id": cid,
                "jurisdiction": cid.split("-")[0],
                "x": r4(xy[k][0]),
                "y": r4(xy[k][1]),
                "v": [[int(j), r4(X[k][j])] for j in np.flatnonzero(X[k])],
            }
            for k, cid in enumerate(ids)
        ],
        "questions": list(strings["questions"]),
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for lang in ("en", "es"):
        out = OUT_DIR / f"retrieval_{lang}.json"
        out.write_text(json.dumps(build(lang), separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
        print(f"wrote {out} ({out.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
