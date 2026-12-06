# frontier-fan

Two forecast fans on the **same well, same history, same origin**: a time-series foundation model on top and Arps below. Used by the Frontier AI page "Production" (`site/src/content/docs/frontier/production.mdx`, wrapper `site/src/components/FrontierFan.astro`).

It is a thin layer over the lab 5.1 fan view (`components/sql-playground/src/fan.ts`, `fanView`), so each well in the JSON is a lab 5.1 fan file. Pure and DOM-free; the wrapper draws each panel with `components/timeseries-chart`.

## JSON contract

Written by `site/scripts/frontier_production.py` to `site/public/data/frontier/production/demo.json`:

```json
{"wells": [
  {"well_id", "first_month": "YYYY-MM", "months", "q": [bbl/d | null], "producing": [true | false | null],
   "open_T": month index of the origin the page opens on (optional),
   "origins": [{"T": month index of the last month the models saw,
                "methods": {"chronos_raw" | "chronos_cal" | "arps_raw" | "arps_cal": {"p10": [12], "p50": [12], "p90": [12]}}}]}
]}
```

- `q` null = month not published (never zero); 0 with `producing: false` = shut in.
- `_raw` = the band as the method produces it; `_cal` = after split-conformal widening on lab 5.1's calibration wells.
- P10 is the 10th percentile (the low side), as in lab 5.1.

## API

- `openOrigin(well)`: index of the origin with `T === open_T`, or the middle origin when `open_T` is missing or not an origin. The page never opens on an empty state.
- `compareView(well, originIdx, methods, mode, labels)`: one `{ method, view }` per method, where `view` is lab 5.1's `FanView` for the key `<method>_<mode>` (`mode` is `raw` or `cal`): chart JSON, fan, origin label and how many producing months of the next 12 fell inside P10–P90.

## Wrapper

`<FrontierFan lang="en" src="/data/frontier/production/demo.json" well="7-TQ-141-BA" />` (`well` optional: the well it opens on, default the first): a well picker, a raw / calibrated switch, an origin slider (keyboard: arrow keys), and one chart per method with a status line (`role="status"`) giving the months inside the band. EN/ES strings live in the wrapper, like `SqlPlayground.astro`. Controls reuse the lab 5.1 fan styles (`.sqlp-fan-controls`), so light/dark and phone width behave the same.

Tests: `node --test test/frontier-fan.test.ts` (open origin and fallback, same origin in both panels, raw vs calibrated keys, shut-in months not scored; plus the lesson JSON when present) (Node ≥ 22.18).
