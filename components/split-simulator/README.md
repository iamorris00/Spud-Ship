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
- The scores are precomputed by `site/scripts/split_experiment.py` on real FORCE 2020 wells (and by `site/scripts/lab3_1_split_experiment.py` on Utah FORGE wells for lab 3.1, which also publishes predicted strips and per-well errors); the component never trains anything.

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

### Optional: well names, true vs predicted, per-well error

All of these are optional. A file without them renders exactly as before (numbered columns, CSS palette, no chart).

```json
{"well_labels": "name",
 "classes": [{"id": 0, "name": "Slow", "share": 0.33, "color": "#d55e00"}, ...],
 "wells": [{"name": "16A(78)-32", "label": "16A",
            "strip": [2, 2, 1, ...],
            "predicted": {"random": [2, 2, 1, ...], "by_well": [0, 1, 1, ...], "random_depth": [...], "by_well_depth": [...]},
            "error": {"random": 11.4, "by_well": 139.6, "random_depth": 6.3, "by_well_depth": 182.6}, ...}],
 "error_figure": {"unit": "%", "threshold": 30, "decimals": 0}}
```

- `well_labels`: `"name"` writes each well's `label` (or `name`) under its column instead of its number. Default `"index"`.
- `classes[].color`: a CSS colour for that class, replacing the palette entry `--spl-c<id>`.
- `wells[].predicted`: predicted class per block, same length as `strip`, one array per scenario (out-of-fold predictions; for `by_well` the well was held out). When **every** well has `random` and `by_well`, the simulator switches to a panel per well, headed by the well's name: the true column with its train/test mark, then the random-split and by-well predictions side by side. Blocks where the prediction differs from the truth are hatched, and each column shows the number of blocks it gets right. The toggle frames the column of the chosen split; with **Add depth** ticked the `*_depth` strips are shown (falling back to the plain ones). In this layout the by-well marks show every well as test, because each well's prediction was made with that well held out.
- `wells[].error` + `error_figure`: a bar chart under the wells, two bars per well (random split and by-well split, the chosen one underlined), values with `unit` and `decimals`, and an optional dashed `threshold` line (the acceptance limit). Errors are non-negative numbers in any unit.

`classNames` (option, not a label): a map from a file's `classes[].name` to the text shown on the class chips, e.g. `{"Slow": "Lento"}`. Names missing from the map keep the file's name; the site passes it from `/i18n/*.json`, key `split.classNames`.

New labels (in `/i18n/*.json`, key `split`; overridable through `label_overrides`): `trueStrip`, `predRandom`, `predByWell`, `mismatch`, `matchLabel`, `wellAgree` (`{well} {r} {w} {n}`, read out per panel), `predNote`, `errorTitle`, `errorLimit` (`{v}`).

Tests: `node --test test/*.test.ts` (results JSON contract; toggle state and whole-well hold-out; the optional predicted, error and name options) (Node ≥ 22.18, built-in type stripping).
