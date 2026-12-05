# Starter · Lab 6.3

You review an agent's work; you do not build. The agent added a "QC summary report" to the Digital Well Assistant for Utah FORGE 16A(78)-32 and wrote a confident report. Your job: find, rank and fix every error, write the review, then compare it with an independent reviewer agent.

| File | Use it in |
|---|---|
| `../critique.json` | The transcript you review (turns `t1`-`t9`) |
| `REVIEW_TEMPLATE.md` / `REVIEW_TEMPLATE.es.md` | Your review: one row per finding |
| `check_claims.py` | Check the report's numbers against the logs yourself |
| `REVIEWER_PROMPT.md` | Brief for the reviewer agent (fresh session, no build transcript) |
| `RUBRIC.md` | Score your review and the reviewer's |

## Data

- In git, no download: `data/samples/web/forge-16a78-32/logs.json` (every 3rd sample; GR_TMG, TBIT20, TBIT90, TNPH, DTCO_MH; no TBIT10).
- Full resolution, 0.9 MB: `uv run python data/fetch.py forge16a-hf-logs`, then `uv run python data/fetch.py forge16a-hf-logs --path` for its location. This is the file the agent used.

```bash
uv run python labs/6.3-critique-the-agent/starter/check_claims.py data/samples/web/forge-16a78-32/logs.json
uv run --with pandas --with pyarrow python labs/6.3-critique-the-agent/starter/check_claims.py <path to logs.parquet>
```

The script prints counts, ranges and medians for the intervals the report talks about. It does not tell you which claims are wrong; you decide that.

## Well facts you will need

- Depth: MD from KB, metres. Deviated 65° below about 1,830 m MD.
- Logger casing shoe: 5,110 ft = **1,557.5 m MD**. Above it the tool reads inside 9-5/8 in casing (`cased_hole` column in the parquet).
- TBIT10-TBIT90 saturate at **1950 ohm.m**: a processing ceiling, read it as ">= 1950".
- No bulk density in this run. Open hole is 8.75 in; granite below about 4,700 ft.

Source: Utah FORGE 16A(78)-32 logs, GDR submission 1292, https://doi.org/10.15121/1777912, CC BY 4.0.
