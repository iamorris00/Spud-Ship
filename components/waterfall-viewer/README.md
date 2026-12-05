# Waterfall / image viewer

One value painted over two axes: depth × time (DTS, DAS), a spectrogram (frequency × time) or a seismic tile. Vanilla TypeScript, canvas image at device resolution + SVG axes, no runtime dependencies, MIT.
Used by lab cards 1.2, 6.1 and 6.2 (PROGRAM.md §6).

```ts
import { createWaterfallViewer } from './src/index.ts';
import './src/waterfall-viewer.css';
const viewer = createWaterfallViewer(el, waterfallJson, { height: 420, initial: { x: 72, y: 1851 }, labels: { gap: 'hueco (sin datos)' } });
viewer.select(24, 1500); // show the profiles at x = 24, y = 1500 (nearest cell)
```

- **Axes.** `y.direction: "down"` puts the lowest y at the top, so depth increases downward (well data). `"up"` puts it at the bottom (frequency, elevation). x always grows to the right. Axis values must be strictly monotonic (either order) and may be unevenly spaced: each cell spans half-way to its neighbours.
- **Colour.** `thermal` (inferno, dark = low), `diverging` (blue–white–red, centred on 0: the range is ±max |z|, for signed values such as strain rate or ΔT) and `gray`. The colour bar above the image shows the label, unit and ticks; colours come from the same map.
- **Gaps.** `null` (and NaN or ±Infinity that slipped through) is a gap: transparent over a hatched background, listed in the legend, `gap` in the readout. When several cells share one screen pixel, the pixel shows their mean, and if any of them is a gap the pixel is a gap, so a gap never disappears at small sizes. Profiles break at gaps instead of bridging them.
- **Readout.** Hover, or focus the image and use the arrow keys (Shift: 10 cells, Home/End: first/last x, PageUp/PageDown: top/bottom), for x, y and z with units.
- **Profiles.** Click (or Enter/Space) to slice: the vertical profile (z along y at that x) is drawn right of the image on the same y axis; the horizontal profile (z along x at that y) is drawn under it on the same x axis. Each is scaled to its own slice (min and max of its real values, printed at its ends) so its shape is readable; read absolute values from the readout. Escape or the Clear button removes them.
- **Provenance.** `provenance.synthetic: true` adds a "Synthetic" badge next to the title. The site wrapper prints the note and licence under the figure.
- **Translated labels.** `text: {title, x, y, z}` replaces the file's title and axis labels on screen (units are never replaced); the site wrapper exposes them as `title`, `xLabel`, `yLabel`, `zLabel` (and `note` for the caption).
- Light and dark themes through `--wfv-*` CSS variables (fall back to Starlight's palette). Narrow screens (375 px) shrink the axis and profile columns. Visible strings come in through `labels` (the site passes them from `/i18n/*.json`, key `waterfall`).

## Input contract

```json
{"title": "SYNTHETIC DTS warmback after cold-water injection",
 "x": {"label": "Time since shut-in", "unit": "h", "values": [0, 1.5, ...]},
 "y": {"label": "Depth MD from GL", "unit": "m", "values": [0, 3, ...], "direction": "down"},
 "z": {"label": "Temperature", "unit": "°C", "values": [[22.1, 22.4, ...], ...]},
 "colormap": "thermal",
 "provenance": {"synthetic": true, "note": "...", "licence": "CC0-1.0"}}
```

`z.values` is row-major: one row per y value, one column per x value, so `z.values[i][j]` is the value at `y.values[i]`, `x.values[j]`. `null` = gap. A file that breaks the contract (wrong row or column count, non-monotonic axis, all gaps) shows an error instead of a wrong picture; `validateWaterfall` returns the codes.

Demo data: `site/scripts/make_dts_demo.py` → `site/public/data/demo/dts_warmback.json` (synthetic, seeded, formula in the script's docstring).

Tests: `node --test test/gaps.test.ts` (null cells are gaps in the image, the colour range, downsampling and the profiles) (Node ≥ 22.18, built-in type stripping).
