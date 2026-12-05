# Critique viewer

The course's side-by-side transcript component (PROGRAM.md §6), built as a "find the mistakes" exercise for step 6 of every lab.
Vanilla TypeScript, no runtime dependencies, MIT.

```ts
import { createCritiqueViewer } from './src/index.ts';
import './src/critique-viewer.css';
const viewer = createCritiqueViewer(el, critiqueJson, { lang: 'es', labels: strings.critique.viewer });
```

Build-time rendering (what the site does): `renderCritique(critique, options)` returns the full markup as a string, with answers
present but `hidden`; in the browser `mountCritiqueViewer(root, critique, options)` attaches the behaviour to it.

- **Layout.** Transcript turns in a column: user, agent, code (filename, language, line numbers) and tool (command and output) turns
  each look different. Beside it, the "Your findings" panel: mistakes to find, found / remaining, and one card per mistake.
  Two columns when the viewer itself is at least 42rem wide (container query), otherwise the panel stacks below. Code scrolls
  inside its own box, never the page.
- **Find the mistakes.** Every code line, and every text or tool turn, is a `<button>` (Tab to it, Enter or Space flags it).
  A flag finds a mistake when it is in the mistake's `turn` and, if the mistake lists `lines`, on one of them; a mistake with
  no `lines` covers the whole turn. A found mistake reveals its tag chip, title, answer, why it matters and fix, and its lines
  turn green. Anything else shows "not this one" and changes nothing: no penalty.
- **Hint ladder.** Each unfound mistake has one button that walks Hint 1, Hint 2, … (its `hints`, in order) and then
  "Show answer". Shown answers are marked as such, in the accent colour.
- `provenance: "authored"` prints the "reconstructed session" notice. `discussion` opens once every mistake is found or shown.
- Light and dark through Starlight's palette (`--sl-color-*`), with fallbacks; theme with the `--cv-*` variables.
  `prefers-reduced-motion` turns off transitions.
- Every visible string comes in through `labels` (the site passes `critique.viewer` from `/i18n/*.json`).
- The gallery's tag filter (`mountGalleryFilter`) is in `src/gallery.ts`: no tag selected shows every card; otherwise a card
  stays when it has any selected tag.

## Input contract (`critique.json`, see labs/README.md)

```json
{"lab": "0.1", "provenance": "authored", "title": {"en", "es"}, "mistake_count": 2,
 "turns": [{"id": "t3", "role": "agent", "kind": "code", "file": "viewer.py", "code": {"lang", "content"}},
           {"id": "t5", "role": "agent", "kind": "tool", "command", "output"},
           {"id": "t1", "role": "user", "text": {"en", "es"}}],
 "mistakes": [{"id", "tag": "ENG", "turn": "t3", "lines": [14, 15], "title", "hints": [{"en", "es"}],
               "answer", "why_it_matters", "fix"}],
 "discussion": {"en", "es"}}
```

Tests: `node --test test/critique.test.ts` (a flag inside m1's turn + lines finds m1, outside does not; gallery tag filter)
(Node ≥ 22.18, built-in type stripping).
