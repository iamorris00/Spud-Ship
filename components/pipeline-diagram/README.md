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
  edges?: [{ from, to, label? }],   // default: consecutive stages, + last → first for a loop
  defaultStage?: string,            // stage id selected on open (optional)
  verdict?: { status: 'pass' | 'fail' | 'refused', text, badge?, title? } }  // optional footer
```

Only edges the layout can draw are kept: stage *i* → *i*+1, and last → first on a loop. Edge labels show on the drawing (loop: inside the circle next to the arc; line: under the arrow).

### Default stage

`defaultStage` (a stage id) opens the diagram with that stage selected, so the panel starts filled instead of showing the hint. It is not announced in the live region (nothing changed). While only the default is showing, **Play runs the whole pipeline from stage 1**; once the reader selects a stage, Play starts from their stage as before. Esc still clears the selection. An unknown id is ignored (nothing selected). Without `defaultStage` the diagram behaves exactly as before.

### Verdict footer

`verdict` adds one line under the diagram and panel: a small heading (`title`, default label `verdict`), a badge and the status line (`text`, plain text). `status` sets the colour and a glyph, so the status is never carried by colour alone: `pass` ✓ green, `fail` ✕ red, `refused` ⊘ amber (`--pd-pass`, `--pd-fail`, `--pd-refused`, with dark-mode values). The badge text is `badge`, or the `verdictPass` / `verdictFail` / `verdictRefused` label. An unknown status or empty text draws no footer.

```json
"verdict": { "status": "refused", "badge": "Refused", "text": "Utah FORGE 16A: 0 of 13 curve names match the domain, so the drift check returns unassessed." }
```

## Labels

`play`, `pause`, `whatHappens`, `watch`, `example`, `hint` (panel text before any selection), `stageOf` (`"Stage {n} of {total}"`), `stages` (accessible name of the stage group), `verdict`, `verdictPass`, `verdictFail`, `verdictRefused` (verdict footer heading and badge fall-backs).

## Handle

`select(index)`, `play()`, `pause()`, `state()` (`{ mode: 'stopped' | 'playing' | 'paused', index, n }`), `destroy()`.

Tests: `node --test test/contract.test.ts` (keyboard navigation order; play/pause state machine; default stage; verdict) (Node ≥ 22.18, built-in type stripping).
