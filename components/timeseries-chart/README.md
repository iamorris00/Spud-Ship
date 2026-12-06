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
- **Interaction:** hover for a crosshair and readout across all lanes; drag to brush-zoom; double-click, `0` or Reset to go back. Keyboard: focus, ← → (Shift: 30 samples, stated in the data unit by the hint), PageUp/PageDown, Home/End, + − zoom, Esc. Zoom eases over 180 ms unless `prefers-reduced-motion: reduce`.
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

## Windows, thresholds, excluded spans and flag lanes (additive options)

None of these change a chart that does not use them.

```ts
createTimeSeriesChart(el, json, {
  lanes: [
    { channels: ['rop'], min: 0, max: 80, thresholds: [{ value: 'rop_mean_on_bottom_ft_h', label: 'Mean ROP, on bottom only', color: 'accent' }] },
    { channels: ['alarm_naive', 'alarm_ml'], kind: 'flags', size: 2 },
  ],
  bands: [{ from: 'kick_onset', to: 'kick_shut_in', label: 'Kick: onset to shut-in', color: 'c6' }],
  excluded: { offBottom: true, label: 'Bit off bottom: left out of the on-bottom mean' },
});
```

- **Labelled windows:** `bands` entries are `{ t0?, t1?, from?, to?, label?, color? }`. `from`/`to` are event kinds in `events` (t1 = first `to` event at or after t0; without `to`, the `from` event's `duration`). Specs that cannot be resolved are dropped, never guessed. A band with a `label` is tinted (default `accent`), gets a legend key, its name inside the band in the first lane when it fits, and is named in the readout while the cursor is inside. Unlabelled bands keep the grey off-bottom look.
- **Thresholds:** `lanes[].thresholds: [{ value, label?, color?, showValue? }]` draws a dashed horizontal line with the value tagged at the right edge, and a key in the lane header (`label: value unit`). `value` is a number or a dotted path into the file's `stats` (e.g. `"thresholds.threshold"`); a missing stat draws nothing. Thresholds widen an automatic lane scale so the line stays visible.
- **Excluded spans:** `excluded: { spans?, offBottom?, label? }` greys out and hatches the data underneath (rows left out of an average). `offBottom: true` uses the off-bottom runs and replaces the default off-bottom bands. Legend text: `label`, else `labels.excluded`.
- **Flag lanes:** `kind: 'flags'` draws each 0/1 channel as one row (name above, a bar wherever the value is not 0; nulls are not raised). The readout says `labels.flagOn` / `labels.flagOff`.
- **Keyboard hint:** `{shift}` in `labels.hint` becomes the Shift + arrow jump (30 samples) in the data's unit: "5 min" for 10 s data, "30 min" for 1-minute data, "30 months" (with `labels.months`) for monthly data. A hint without `{shift}` is shown as given.
- **Site wrapper:** `TimeSeriesChart.astro` takes `lanes`, `bands` and `excluded`; a `label` that is a key of i18n `timeseries.marks` is translated.

`start_local` is a naive clock time; ticks show clock time (start + elapsed), labelled as rig clock. The FORGE sample is built by `site/scripts/build_drilling_sample.py`.

Tests: `node --test test/contract.test.ts` (NaN gaps are never bridged, series and fan; on-bottom mask and bands) (Node ≥ 22.18, built-in type stripping).
