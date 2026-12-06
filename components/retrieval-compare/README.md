# Retrieval comparison

One question, four retrievers, side by side: for each retriever the top 5 results as rank, clause id, country and score, with the right clause highlighted (a green row and a "right clause" tag, not colour alone) and a wrong-country result flagged. Under the lists, a hit@3 / hit@5 table by country for the chosen language and filter setting. Vanilla TypeScript, DOM only, no runtime dependencies, MIT.
Used by the Frontier AI page on regulations (`site/src/content/docs/frontier/regulations.mdx`).

**Nothing runs a model in the browser.** Every ranked list and every hit count is read from a JSON file written by `site/scripts/frontier_regs.py`.

```ts
import { createRetrievalCompare } from './src/index.ts';
import './src/retrieval-compare.css';
const view = createRetrievalCompare(el, json, { initial: { query: 'co8', lang: 'en', filter: false }, labels: { filter: 'Solo el país de la pregunta' } });
view.set({ lang: 'es' }); // switch the question language; also { query, filter }
```

- **Picker.** A select of the questions grouped by country, a language switch (the same question in English or Spanish) and a checkbox for the jurisdiction filter. It opens on `options.initial` (default: the first question, English, filter off), never empty.
- **Right clause.** A result row is right when its clause id is in the question's `expected` list. The card's heading line says at which rank the first right clause appears, or that it is not in the top 5.
- **Wrong country.** A row from another country than the question's is marked "wrong country".
- **Scores are not comparable across cards.** BM25 score, cosine, rank-fusion score and reranker logit have different scales; each card names its own.
- **Hit table.** Read from `hit[lang][filter]`, not recomputed from the lists (the lists only hold the top 5).
- **Keyboard and themes.** Native select, radio buttons and checkbox. Light and dark through `--rc-*` CSS variables (fall back to Starlight's palette). The four cards stack to two columns under 1100 px and one under 560 px; the hit table scrolls sideways.
- **Labels.** Visible strings come in through `labels` (the site passes them from `/i18n/*.json`, key `retrieval_compare`).

## Input contract

```json
{
  "retrievers": ["bm25", "dense", "hybrid", "rerank"],
  "queries": [{
    "id": "co8", "jurisdiction": "CO", "expected": ["Resolucion 40164 de 2026 articulo 59"],
    "en": "In Colombia, what pipe weight must be set down on a cement plug to test it?",
    "es": "En Colombia, ¿qué peso de tubería hay que asentar sobre un tapón de cemento para probarlo?",
    "translated": {"en": false, "es": true},
    "results": {"en": {"off": {"bm25": [["<chunk id>", "<clause id>", "CO", 12.3]], "dense": []},
                       "on":  {"bm25": []}},
                "es": {"off": {}, "on": {}}}
  }],
  "hit": {"en": {"off": {"bm25": {"CO": {"n": 10, "hit3": 6, "hit5": 7, "top1_wrong_country": 3}}}, "on": {}}, "es": {}}
}
```

- `results[lang][filter][retriever]` is a list of `[chunk id, clause id, country, score]`, best first. Every retriever in `retrievers` needs a list (it may be empty) for every language and for both `off` and `on`. `off`: all countries compete. `on`: only the country the question names.
- `hit[lang][filter][retriever][country]` holds counts over the graded questions: `n`, `hit3`, `hit5`, optional `top1_wrong_country`.
- Extra keys (timings, model ids, provenance) are ignored by the component; the site wrapper prints `provenance.note` and `provenance.licence` under the figure.
- A file that breaks the contract shows an error instead of a wrong picture; `validateRetrievalCompare` returns the codes.

Data: `site/scripts/frontier_regs.py` → `site/public/data/frontier/regulations/retrieval_compare.json` (real corpus and golden set of lab 7.1, seeded).

Tests: `node --test test/core.test.ts` (Node ≥ 22.18): validation, rows by language and filter, right-clause rule, hit-table totals.
