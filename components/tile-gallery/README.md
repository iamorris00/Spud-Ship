# Tile gallery

A query tile next to its most similar tiles, each with its **true** facies name, plus a grouped bar chart of a score per class (for example few-shot IoU next to a trained model). Vanilla TypeScript, HTML and CSS, no runtime dependencies, MIT.
Used by the Frontier AI page on seismic foundation-model features (`site/src/content/docs/frontier/seismic.mdx`).

```ts
import { renderTileGallery, mountTileGallery } from './src/index.ts';
import './src/tile-gallery.css';
const html = renderTileGallery(spec, labels);   // string; build time or browser
root.innerHTML = html;
mountTileGallery(root.querySelector('[data-tg]')); // adds the query picker
```

- **Opens ready:** the first query is shown with its neighbours; the chart is always visible. No click needed to see a result.
- **Query picker:** a tablist, one tab per query (named by its facies). Left/Right/Up/Down move and wrap, Home/End jump. Without the script every panel is visible, stacked.
- **Not colour alone:** each neighbour says `✓ same facies as the query` or `✗ different facies` in words, and has its facies name; the colour chip and the stacked bar (share of the tile's cells per facies) are extra.
- **Chart:** one group per category (a facies, or `all`), one bar per series, value printed at the end. A series with `ref: true` is drawn hatched (the trained model you compare with). `null` shows as a dash.
- **Theme and size:** `--tg-*` variables default to Starlight's palette (light and dark); the layout follows the component's own width (container query), so it works at 375 px.
- Images are drawn as received (pooled cells, not smoothed by the data). Tile images must be PNG data URIs or site paths; anything else is rejected.

## Input contract (`TileSpec`)

```ts
{ id: string,                                  // DOM id prefix
  classes: [{ id, color }],                    // index = id; colour #rrggbb
  queries: [{ id, facies,                      // facies = class index the query stands for
              precision_at_5?, chance?,        // 0..1; shown as a sentence when precision_at_5 is set
              query:      { img, label, mix, inline? },
              neighbours: [{ img, label, mix, inline?, sim? }] }],
  chart?: { categories: [classIndex | 'all'],
            series: [{ id, values: [number | null], ref? }] } }   // one value per category, 0..1
```

`label` is the tile's true dominant facies; `mix` is the share of its cells in each facies (one number per class). The data holds no display text: names and sentences come through the labels. `validateSpec` throws on a bad shape (label or mix out of range, wrong number of chart values, an image that is not a PNG data URI or a site path).

## Labels (`TileLabels`)

`classes` (names in class order), `tabs`, `query`, `neighbours`, `inline` (`"inline {n}"`), `similarity` (`"similarity {s}"`), `same`, `different`, `mixTitle`, `legend`, `precision` (`{p}`, `{c}` in percent), `alt` (`{n}`, `{facies}`), `tileSize`, `chartTitle`, `chartNote`, `all`, `series` (name by series id). The site resolves them from the `tiles` key of `/i18n/*.json`.

Tests: `node --test test/tile-gallery.test.ts` (Node ≥ 22.18, built-in type stripping): spec validation, escaping, same/different marks, first query open, chart bars, tab keys.
