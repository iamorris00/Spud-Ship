# "How the AI works" explainers

Five small interactive explainers for petroleum engineers with no ML background: oilfield language, no equations, 3–5 minutes each. Vanilla TypeScript, HTML and SVG, no runtime dependencies, MIT. Pages: `site/src/content/docs/how-ai-works/` (English) and `es/how-ai-works/` (Spanish); wrappers: `site/src/components/AiExplainer*.astro`.

Every visible string comes in through `labels` (the site passes `ai.*` from `/i18n/<lang>.json`). Each folder has a pure `src/core.ts` (tested in Node) and a DOM `src/index.ts` with one `create…(root, …)` function. Shared helpers and the base look (`--aix-*` variables over Starlight's palette, light and dark, reduced motion) are in `shared/`.

| Folder | Explainer | Data |
|---|---|---|
| `context-pit/` | Tokens and the context window as a mud pit: add items, watch the pit fill, see what is summarized, cut or dropped | Real example strings; a synthetic 2,000-line LAS file generated in `core.ts` (seeded) |
| `tool-call/` | One MCP tool call (`las_qc(path)`) step by step: what the agent sees vs what you see; a failed tool reported as clean | Strings only (illustrative session in the course MCP server's format) |
| `gr-tree/` | A one-split tree on GR (purity, the tree's pick), the same cut-off on a new well, and a forest of stumps voting | `site/public/data/ai/gr_tree.json`: 340 real FORCE 2020 rows (CC BY 4.0), from `site/scripts/ai_gr_tree.py` |
| `retrieval-map/` | 60 illustrative P&A rule chunks on a 2-D map; questions light up their nearest chunks; jurisdiction toggle and filter | `site/public/data/ai/retrieval_<lang>.json`, from `site/scripts/ai_retrieval_map.py` |
| `grounding-check/` | Claims from an agent's summary vs a daily drilling report: link each claim to its sentence; unsupported claims turn red (AI) | Strings only (illustrative report) |

## Notes per explainer

- **Context pit.** Token counts are approximate and labelled so: about 4 characters per token for English prose, about 3 for Spanish prose and for number-heavy text (LAS data, JSON). The pit holds 16,000 tokens on purpose so one log file overflows it. Policy (`fitContext`): pinned items (your message, AGENTS.md) always stay; older chat is summarized to 10%; the newest file is cut in the middle (head and tail kept); then the oldest unpinned items are dropped; a cut file takes back any room freed.
- **Tool call.** Seven steps (ask, decide, call, run, result, think, answer), each tagged with its agent-loop stage so the page can sit next to `<PipelineDiagram card="agent-loop">`. Back/Next/Play; the packet travels between lanes (instant with reduced motion). "Make the tool fail" swaps the result for an error and the answer for a false "clean" report, flagged with the AI tag.
- **GR tree.** Cut-offs live on a 0–150 API grid in 0.5 API steps (the slider's grid). The tree's pick minimizes weighted Gini over that grid, as a real tree does. The forest grows up to 100 stumps on seeded bootstrap resamples; the band shows the share of trees saying shale at each GR reading. Drag the line on the plot or use the slider (arrow keys).
- **Retrieval map.** TF-IDF (count × smoothed idf, length 1) + PCA to 2-D, computed offline; the browser re-implements the tokenizer so typed questions land in the same space (the test checks both agree). Nearness is cosine similarity on the full vectors, not distance on the map. Not a neural embedding, and the page says so. Jurisdictions use colour and shape.
- **Grounding check.** Structure (which sentence supports which claim) is in `core.ts`; the texts are in i18n. Pick a claim, press its sentence, or press "No sentence supports this".

## Tests

`node --test test/all.test.ts` (or `cd site && npm test`), Node ≥ 22.18 (built-in type stripping): token estimates and the overflow policy; tool-call steps and the flagged failed run; the GR data contract (size, attribution, held-out well), purity, the tree's pick and the seeded forest; the retrieval tokenizer against the offline vectors, and the wrong-jurisdiction trap for every preset question; the grounding state machine and i18n completeness.

## Regenerate the data

```bash
uv run python data/fetch.py force2020-las --yes
uv run --with pandas --with lasio --with numpy python site/scripts/ai_gr_tree.py
uv run --with numpy python site/scripts/ai_retrieval_map.py   # after editing ai.retrieval in i18n
```
