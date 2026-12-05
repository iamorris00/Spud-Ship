# Time-series chart

Stacked channel lanes on one shared time axis (time runs left to right). Vanilla TypeScript, canvas lanes, no runtime dependencies, MIT.
Used by lab cards 2.2, 3.2, 5.1, 5.2 and by the Digital Well Assistant.

```ts
import { createTimeSeriesChart } from './src/index.ts';
import './src/timeseries-chart.css';
const chart = createTimeSeriesChart(el, drillingWindowJson, {
  lanes: [{ channels: ['hole_depth', 'bit_depth'], invert: true, size: 1.6 }, { channels: ['rop'] }],
  labels: { reset: 'Restablecer zoom' }, eventLabels: { slips_set: 'Cuñas puestas' }, locale: 'es',
});
chart.setRange(3600, 7200); chart.reset(); chart.setForecast({ channel, t, p10, p50, p90 });
```

- **Lanes:** one per channel by default; `lanes` groups channels on one scale (`min`/`max` fix it, `invert` for depth, `size` for a taller lane, `colors` from tokens `c1`–`c8`, `ink`, `accent`, `muted`). Each lane header shows the channel label, the unit (or `labels.unitNotStated` when the unit is `null`; never guessed), the scale range and the cursor value.
- **Scales** follow the visible window. If a few spikes dominate a lane (beyond 3x the P0.5–P99.5 span) the lane uses the percentile range, the spikes run off the edge and the readout says "off scale". Spikes are never removed.
- **Nulls are gaps:** `null`, `NaN` and `±Infinity` end a line; nothing is bridged. The same applies to the forecast fan.
- **Off-bottom bands:** off-bottom runs of `on_bottom.values` (1 on, 0 off, null unknown and not shaded), or `options.onBottom: { bit, hole, threshold }` to derive them with `onBottomMask` (bit ≥ hole − 0.5 ft), or explicit `options.bands`.
- **Events:** dashed lines in every lane plus a marker on the axis; text comes from `eventLabels[kind]`.
- **Forecast fan (lab 5.1):** `forecast: { channel, t, p10, p50, p90 }` draws a P10–P90 band and a dashed P50 in that channel's lane and extends the time axis. Only shown with synthetic, labelled data in tests; not drawn on the real FORGE demo.
- **Interaction:** hover for a crosshair and readout across all lanes; drag to brush-zoom; double-click, `0` or Reset to go back. Keyboard: focus, ← → (Shift: 30 samples), PageUp/PageDown, Home/End, + − zoom, Esc. Zoom eases over 180 ms unless `prefers-reduced-motion: reduce`.
- **Theme:** `--tsc-*` CSS tokens, light and dark (Starlight `data-theme` or `prefers-color-scheme`). Below 30 rem lanes are 70 % height; the chart never forces sideways page scroll.
- Visible strings come in through `labels` (the site passes them from `/i18n/*.json`, key `timeseries`).

## Input contract (`drilling_window.json`)

```json
{"well": {"id", "name", "source_url", "licence", "attribution"},
 "time": {"label", "unit": "s" | "min" | "h" | "mo", "values": [strictly increasing], "start_local"?: "2020-11-24T13:00:00", ...},
 "channels": [{"id", "label", "unit": "klbf" | null, "description"?, "values": [..., null, ...]}],
 "on_bottom"?: {"values": [1 | 0 | null], "rule"?, ...},
 "events"?: [{"t", "kind", "duration"?}],
 "stats"?: {...}}
```

Monthly data (lab 5.1) uses `"unit": "mo"`: values count calendar months, `start_local` is the month of `values[0]` as `"YYYY-MM"`, ticks fall on calendar months (steps of 1, 3, 6, 12, 24, 60, 120) labelled `YYYY-MM`, and the readout gives months since the start with `labels.months` (i18n key `timeseries.months`). The other units are unchanged.

`start_local` is a naive clock time; ticks show clock time (start + elapsed), labelled as rig clock. The FORGE sample is built by `site/scripts/build_drilling_sample.py`.

Tests: `node --test test/contract.test.ts` (NaN gaps are never bridged, series and fan; on-bottom mask and bands) (Node ≥ 22.18, built-in type stripping).
