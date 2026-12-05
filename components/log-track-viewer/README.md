# Log track viewer

Multi-track, depth-indexed well log viewer. Vanilla TypeScript + SVG, no runtime dependencies, MIT.
Used by lab cards 0.1, 2.1, 4.1, 4.2 and by the Digital Well Assistant.

```ts
import { createLogTrackViewer } from './src/index.ts';
import './src/log-track-viewer.css';
const viewer = createLogTrackViewer(el, logsJson, { height: 640, labels: { depth: 'Profundidad' } });
```

- Depth increases downward; the depth header shows type (MD/TVD), unit and reference (KB, RT, GL, MSL).
- Each curve has its own unit and scale (`linear` or `log`); `left > right` gives a reversed scale (NPHI).
- Default layout: GR | RT (log 0.2–2000) | RHOB + NPHI overlay. Pass `tracks` to override.
- Nulls are gaps: `null`, `null_value` (e.g. -999.25), NaN and, on log tracks, values ≤ 0 are never drawn or bridged.
- Hover (or focus + ↑/↓, Shift, PageUp/PageDown, Home/End, Esc) shows a depth + value readout.
- Visible strings come in through `labels` (the site passes them from `/i18n/*.json`).

## Input contract (`logs.json`)

```json
{"well": {"id", "name", "source_url", "licence", "attribution"},
 "depth": {"reference": "KB", "type": "MD", "unit": "m", "values": [...]},
 "null_value": -999.25,
 "curves": [{"mnemonic", "unit", "description", "values": [..., null, ...]}]}
```

Test: `node --test test/nulls.test.ts` (Node ≥ 22.18, built-in type stripping).
