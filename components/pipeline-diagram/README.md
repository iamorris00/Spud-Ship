# Pipeline diagram

Clickable pipeline diagram: stages on a loop or a line that light up when clicked, reached with the keyboard, or played in order. Vanilla TypeScript, HTML stage buttons over SVG arrows, no runtime dependencies, MIT.
Used by lab cards 0.1, 2.1, 3.3, 5.3, 7.1 and 7.2 (PROGRAM.md §6).

```ts
import { createPipelineDiagram } from './src/index.ts';
import './src/pipeline-diagram.css';
const diagram = createPipelineDiagram(el, spec, { title: 'The agent loop', labels: { play: 'Reproducir' } });
```

- **`loop`** puts the stages clockwise on a circle, first at the top; the last → first edge is the dashed return arrow. Square drawing (max 26rem); beside its panel when the component is at least 34rem wide, above it otherwise.
- **`linear`** runs left → right, and top → bottom when the component is under 36rem wide (container queries, so it also works in narrow columns).
- **Select** a stage (click, Enter or Space): it lights up, the others dim, the arrow into it turns accent, and the panel shows `body` (What happens), `watch` (What to watch) and `example` (monospace; newlines and spacing kept; long lines wrap inside the box and never widen the page).
- **Keyboard:** one stage is in the Tab order (roving tabindex). Right/Down = next, Left/Up = previous, Home/End = first/last; a loop wraps, a line stops at its ends. Esc clears the selection.
- **Play** steps through the stages once (3.8 s each, `dwellMs`) and stops on the last one; Pause holds the stage and keeps the remaining time; selecting a stage stops playback. Changes are announced in a polite live region.
- **Reduced motion:** no transitions and no progress bar; stages still change, instantly.
- **Theme:** `--pd-*` variables default to Starlight's palette (light and dark); stand-alone pages fall back to `prefers-color-scheme`.
- Visible strings come in through the spec and `labels` (the site resolves them from `/i18n/*.json`).

## Input contract

```ts
{ id: string,                       // DOM id prefix
  layout: 'loop' | 'linear',
  stages: [{ id, title, body, watch?, example? }],
  edges?: [{ from, to, label? }] }  // default: consecutive stages, + last → first for a loop
```

Only edges the layout can draw are kept: stage *i* → *i*+1, and last → first on a loop. Edge labels show on the drawing (loop: inside the circle next to the arc; line: under the arrow).

## Labels

`play`, `pause`, `whatHappens`, `watch`, `example`, `hint` (panel text before any selection), `stageOf` (`"Stage {n} of {total}"`), `stages` (accessible name of the stage group).

## Handle

`select(index)`, `play()`, `pause()`, `state()` (`{ mode: 'stopped' | 'playing' | 'paused', index, n }`), `destroy()`.

Tests: `node --test test/contract.test.ts` (keyboard navigation order; play/pause state machine) (Node ≥ 22.18, built-in type stripping).
