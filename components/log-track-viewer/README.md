# Log track viewer

Multi-track, depth-indexed well log viewer. Vanilla TypeScript, canvas tracks (1 device-pixel lines at devicePixelRatio) + SVG depth axis, no runtime dependencies, MIT.
Used by lab cards 0.1, 2.1, 4.1, 4.2 and by the Digital Well Assistant.

```ts
import { createLogTrackViewer } from './src/index.ts';
import './src/log-track-viewer.css';
const viewer = createLogTrackViewer(el, logsJson, { height: 640, labels: { depth: 'Profundidad' } });
```

- Depth increases downward; the depth header shows type (MD/TVD), unit and reference (KB, RT, GL, MSL).
- One track per curve by default, in field order. The unit decides first: any resistivity unit (ohm.m, ohmm, ohm-m, OHMM, case-insensitive) is log 0.2–2000; then GR 0–150 (stretched to the data's P99), density 1.95–2.95, neutron 0.45→-0.15 (45→-15 for %), sonic 140→40 us/ft. Others: linear on their data range. Pass `tracks` to override.
- Colours are CSS tokens with light and dark values: `--ltv-gr` green, `--ltv-res` red-orange, `--ltv-den` red, `--ltv-neu` blue, `--ltv-son` purple, `--ltv-other` neutral.
- Headers put mnemonic and unit on separate lines; the mnemonic may truncate (tooltip has the full name), the unit never does. A missing unit shows `labels.noUnit`.
- Nulls are gaps: `null`, `null_value` (e.g. -999.25), NaN and, on log tracks, values ≤ 0 are never drawn or bridged.
- Hover (or focus + ↑/↓, Shift, PageUp/PageDown, Home/End, Esc) shows a depth + value readout.
- Visible strings come in through `labels` (the site passes them from `/i18n/*.json`).

`descriptions` (option): a map from a curve's mnemonic to the text shown in its tooltip instead of the file's `description` (e.g. a translation). Mnemonics not in the map keep the file's text. The site passes it from `/i18n/*.json`, `logViewer.curveDescriptions.<key>`, through the `descriptions="<key>"` prop.

## Input contract (`logs.json`)

```json
{"well": {"id", "name", "source_url", "licence", "attribution"},
 "depth": {"reference": "KB", "type": "MD", "unit": "m", "values": [...]},
 "null_value": -999.25,
 "curves": [{"mnemonic", "unit", "description", "values": [..., null, ...]}]}
```

Tests: `node --test test/nulls.test.ts` (nulls are gaps; resistivity units → log; empty unit → no-unit label) (Node ≥ 22.18, built-in type stripping).
