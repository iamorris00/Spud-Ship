# SQL playground

SQL in the browser on a small SQLite file: an editor, Run, preset queries, a results table, the row count and the database's own error message. Vanilla TypeScript; the only dependency is [sql.js](https://github.com/sql-js/sql.js) (MIT, SQLite compiled to WebAssembly), loaded from the site's npm package, never from a CDN. MIT.
Used by lab 5.1 (`site/src/components/SqlPlayground.astro`, `kind="sql"`). The same folder holds the forecast-fan slider data logic for lab 5.1 (`kind="fan"`).

```ts
import initSqlJs from 'sql.js/dist/sql-wasm-browser.js';
import wasmUrl from 'sql.js/dist/sql-wasm-browser.wasm?url'; // the bundler adds the base path
import { createSqlPlayground } from './src/playground.ts';
import './src/sql-playground.css';
const pg = createSqlPlayground(el, { initSqlJs, wasmUrl, dbUrl: '/Spud-Ship/data/anp-production/production.sqlite',
  presets: [{ id: 'total', label: 'Total oil', sql: 'SELECT SUM(oil_bbl) FROM monthly;' }], labels: { run: 'Ejecutar' } });
pg.run('SELECT COUNT(*) FROM wells;');
```

- **Results:** with several statements, the last result is shown. At most `maxRows` (200) rows are drawn; the status line gives the full count and says when rows were cut. NULL is shown as *NULL*, never as 0. Numbers keep at most 3 decimals and are right-aligned.
- **Errors:** the SQLite message is shown as is (`no such table: x`), in an `role="alert"` box.
- **Keyboard:** Ctrl+Enter (Cmd+Enter) runs. Choosing a preset puts it in the editor and runs it.
- **Safety:** the database is an in-memory copy in the browser. Writes are allowed and disappear on reload.
- **Labels:** every visible string comes in through `labels` (`SqlPlaygroundLabels`); English defaults. The site passes EN/ES from the Astro wrapper.
- **Theme:** `--sqlp-*` tokens with Starlight fallbacks, light and dark. The results box scrolls; the page never scrolls sideways.

## Forecast fan (`src/fan.ts`)

`fanView(data, originIdx, method, labels)` turns the backtest JSON of one held-out well (`site/public/data/anp-production/fan_demo.json`, written by `assistant/src/spudship_assistant/forecast.py`, function `fan_demo`) into the time-series chart's contract: a `history` channel up to the origin, a `held_out` channel after it, the P10/P50/P90 fan of the chosen method, and how many producing months of the next 12 fell inside the band. Time is in calendar months (chart unit `mo`).

```json
{"well_id", "first_month": "YYYY-MM", "months", "q": [bbl/d | null], "producing": [true | false | null],
 "origins": [{"T": month index of the last month the model saw, "methods": {"arps" | "stat" | "ml": {"p10": [12], "p50": [12], "p90": [12]}}}]}
```

Here P10 is the 10th percentile (the low side). In SPE-PRMS reserves language that low value is called P90 (90 % chance of being exceeded); the lesson says so.

Tests: `node --test test/playground.test.ts` (row cap and count, errors, NULL is never 0, fan view and coverage counting; plus the lesson's join queries on the real database with real sql.js when `site/node_modules` and the SQLite are present) (Node ≥ 22.18, built-in type stripping).
