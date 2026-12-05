# Split simulator

Shows the score collapse when a random split across wells is replaced by a by-well split. Vanilla TypeScript + SVG, no runtime dependencies, MIT.
Used by lab cards 3.1, 4.1 and 4.3.

```ts
import { createSplitSimulator } from './src/index.ts';
import './src/split-simulator.css';
const sim = createSplitSimulator(el, resultsJson, { labels: { random: 'División aleatoria' } });
```

- Wells are columns of coloured rows (one row per depth block, shallow at the top, colour = lithology). The mark to the right of each row is hollow for train, filled for test.
- **Random ↔ By-well** (two buttons with `aria-pressed`) re-assigns rows. Random: each row is test with probability 0.2 (seeded, same on every load). By-well: whole wells of one GroupKFold fold are test.
- Bars show the mean accuracy, macro-F1 and always-the-majority-class baseline of the chosen scenario. A callout explains the gap; a polite live region reads the scores out.
- **Add depth as a feature** (checkbox) switches to the depth scenarios: the leak with a random split, and the same model by well.
- Rows animate with a stagger; with `prefers-reduced-motion: reduce` they change instantly.
- Light and dark via `--spl-*` variables (fall back to Starlight's palette). Works at 375 px.
- Visible strings come in through `labels` (the site passes them from `/i18n/*.json`, key `split`).
- The scores are precomputed by `site/scripts/split_experiment.py` on real FORCE 2020 wells; the component never trains anything.

## Input contract (`split_results.json`)

```json
{"schema": 1,
 "dataset": {"title", "source_url", "licence", "licence_url", "attribution", "changes"},
 "settings": {"model", "model_params", "seed", "features", "n_wells", "n_rows", ...},
 "classes": [{"id", "code", "name", "share"}],
 "wells": [{"name", "n_rows", "shale_share", "strip": [classId, ...], "by_well": {"accuracy", "macro_f1", "baseline"}}],
 "by_well_folds": [["wellName", ...], ...],
 "scenarios": {"random" | "by_well" | "random_depth" | "by_well_depth": {"folds": [Score, ...], "mean": Score}}}
```

Optional `"label_overrides": {"en": {"baselineHint": "...", "calloutRandom": "..."}, "es": {...}}` replaces those captions for results that are not about lithology (lab 3.1 uses ROP bands). The language is the page's `<html lang>`; keys are `SimulatorLabels` names; files without it are unchanged.

All scores are fractions in 0..1. `validateResults` (in `src/core.ts`) checks this shape.

Tests: `node --test test/*.test.ts` (results JSON contract; toggle state and whole-well hold-out) (Node ≥ 22.18, built-in type stripping).
