# Starter · Lab 7.1

1. Install: `pip install rank-bm25` (Apache-2.0). With uv: `uv add rank-bm25`.
2. Run `python ask_regs.py co8`. It builds a BM25 index over `corpus/` and prints the three clauses your agent may cite. It leaves a `TODO(human)` for the jurisdiction decision.
3. Give your agent `corpus/SOURCE.md`, `golden_qa.jsonl` and your spec. The agent writes the answers; nothing in this repo calls a paid API.

## What is here

- `corpus/us`, `corpus/no`, `corpus/co`: 123 clauses (34 US, 16 Norway, 73 Colombia). `corpus/br` is **pending**: the official ANP text was not obtained.
- `golden_qa.jsonl`: 25 questions (7 US, 6 NO, 10 CO, 2 BR pending). **Draft: to be validated by practitioners.** Each has `jurisdiction`, `expected_clauses`, `key_quote` and `expected_answer`. Three English questions about Colombia (`co8` to `co10`) also carry `query_corpus_language`, the same question in Spanish.
- Answer format the checker understands: each claim ends with `[clause id]`, and numbers are quoted: `"10.000 libras" [Resolucion 40164 de 2026 articulo 59]`.

## Check it

The reference solution is `assistant/src/spudship_assistant/regs.py`:

```bash
cd assistant
uv run --with rank-bm25 python -m spudship_assistant.regs ../labs/7.1-ask-the-regulations/corpus ../labs/7.1-ask-the-regulations/starter/golden_qa.jsonl --k 3 --answers answers.json
```

`answers.json` is `{"co1": "answer text with [clause id]", ...}`. It prints hit@k per jurisdiction, with and without the jurisdiction filter, and grades every answer: clause exists, right jurisdiction, quote found in the clause.

## Traps, all real

- **Words do not cross languages.** An English question about Colombia shares almost no words with the Spanish text, and the US rule wins.
- **Scanned PDF.** Colombia's text was extracted from a scan; some sentences have words out of order. Check quotes against the official PDF.
- **Brazil.** No text, no answers.

## Source

See `corpus/SOURCE.md` for each source, its terms and its limits. Norwegian text: Havtil, reused with credit to Havtil.
