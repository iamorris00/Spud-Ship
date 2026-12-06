# Confusion matrix

One or more confusion matrices side by side, with class names and row-normalised colour (the diagonal is recall). Vanilla TypeScript + an HTML table, no runtime dependencies, MIT.
Used by the Frontier AI petrophysics page (LightGBM vs TabPFN, by well). Usable for any classifier.

```ts
import { createConfusionMatrix } from './src/index.ts';
import './src/confusion-matrix.css';
createConfusionMatrix(el, matricesJson, { labels: { truth: 'Litología real' } });
```

- Rows are the truth, columns the prediction, both named (never class numbers). Each row shows its row count and its recall.
- Cell colour is the share of the row (opacity = square root of the share, so small confusions stay visible); the number in the cell is that share in %. Empty cells are blank, shares under 0.5% show `<1`. The diagonal has a heavier outline.
- Hovering a cell shows the raw count. Each matrix has accuracy and mean recall (macro recall) above it.
- The matrices sit side by side from a 64 rem viewport (two columns, compact cells) and stack below that, e.g. on a phone. Each table scrolls sideways on its own and is keyboard-focusable.
- Light and dark via `--cfm-*` variables (fall back to Starlight's palette). Visible strings come in through `labels` (the site passes them from `/i18n/*.json`, key `confusion`).
- The component never computes a model; it draws counts.

## Input contract

```json
{"matrices": [
  {"title": "LightGBM", "subtitle": "optional", "labels": ["Shale", "Sandstone", "..."], "counts": [[0, 0], [0, 0]]}
]}
```

`counts[truth][predicted]` are non-negative integers; `labels` are the same list for rows and columns (at least two, none empty). A row with no samples stays blank. `validateMatrices` (in `src/core.ts`) checks this shape; invalid data shows `labels.invalid`.

Tests: `node --test test/*.test.ts` (contract, shares, recall, accuracy; and the published petrophysics file) (Node ≥ 22.18, built-in type stripping).
