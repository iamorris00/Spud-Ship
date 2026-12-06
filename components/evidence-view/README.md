# Evidence view

Source text on the left, the claims extracted from it on the right. Selecting a claim highlights the exact span of
source text it rests on, and every claim carries the checker's verdict (supported, not in source, wrong value) and a
short reason. Built for the before/after of a checked extraction: what the agent said next to what the source says.
Vanilla TypeScript, no runtime dependencies, MIT.

```ts
import { createEvidenceView } from './src/index.ts';
import './src/evidence-view.css';
const view = createEvidenceView(el, evidenceJson, { lang: 'es', labels: strings.evidence });
```

Build-time rendering (what the site does, `site/src/components/EvidenceView.astro`): `renderEvidence(doc, options)`
returns the full markup as a string with the first claim already selected and its spans marked; in the browser
`mountEvidenceView(root, doc, options)` attaches the behaviour. So the view opens in a useful state, even without
JavaScript.

- **Layout.** Two columns (source | claims) when the view itself is at least 40rem wide (container query). Narrower,
  the source stacks on top. The source panel is sticky under the site header and scrolls inside its own box, so
  the highlighted span stays in sight while the claims scroll; selecting a claim scrolls that box, never the page.
- **Highlight.** Three span roles: `quote` (the text the claim cites, yellow), `value` (what the source actually
  writes, the token the verdict hinges on, bold with a blue underline) and `context` (a whole block such as a time
  row, faint band). A line with an inline span gets an accent tint and its number in the accent colour. Claim cards have a full 1px border and a light background in their verdict tint (no one-sided accent borders). The legend
  only lists roles the data uses, and counts each verdict.
- **Interaction.** Every claim is a `<button aria-pressed>`. Click, Enter or Space selects; ArrowUp/ArrowDown
  (and Left/Right), Home and End move the selection and focus. Hover or keyboard focus previews a claim's spans;
  leaving restores the selected one. A polite live region says which claim is shown and where it rests
  ("Highlighted in the source: l.76"). The source panel is focusable so it can be scrolled from the keyboard.
- **Verdicts.** Colour, icon and word together (✓ Supported, ✗ Not in source, ≠ Wrong value), plus a "Rejected"
  chip when the checker rejected the claim. The checker's own output, verbatim, shows in the selected claim.
- **Folds.** A source with `fold: true` collapses runs of 3 or more lines that no claim touches (keeping one line
  of context either side) behind a "Show n more lines" button. Touched lines are never folded.
- Light and dark through Starlight's palette (`--sl-color-*`) with fallbacks; theme with the `--ev-*` variables.
  `prefers-reduced-motion` turns off transitions and smooth scrolling.
- Every visible UI string comes in through `labels` (the site passes `evidence` from `/i18n/*.json`). Data text
  (source labels, claims, reasons) is in the JSON, as a plain string or `{"en", "es"}`.

## Input contract (`site/public/data/evidence/*.json`)

```json
{"id": "lab3-3-ddr-20201110",
 "title": {"en": "...", "es": "..."},
 "prompt": {"label": {"en", "es"}, "text": "the question, as asked"},          // optional
 "sources": [{"id": "ddr", "label": {"en", "es"}, "meta": {"en", "es"},
              "numbered": true, "mono": true, "fold": false,
              "lines": [{"n": 76, "text": "Trip in hole to 4,885'"}]}],
 "groups": [{"id": "agent", "label": {"en", "es"}, "note": {"en", "es"},
             "claims": [{"id": "a1", "head": "20:00–22:30",
                         "text": {"en": "Trip in to 4,885 m.", "es": "..."},
                         "fields": [{"label": {"en": "Depth (MD)", "es": "..."}, "value": "4,885 m"}],
                         "verdict": "supported | not_in_source | wrong_value",
                         "rejected": true,
                         "reason": {"en": "The report writes 4,885 ft on l.76; the event says 4,885 m.", "es": "..."},
                         "checker": "depth 4885 m is written in ft on l.76",
                         "spans": [{"source": "ddr", "line": 76, "start": 0, "end": 22, "role": "quote"},
                                   {"source": "ddr", "line": 76, "start": 16, "end": 22, "role": "value"},
                                   {"source": "ddr", "line": 74, "role": "context"}]}]}],
 "provenance": {"script": "site/scripts/...", "checker": "module.function", "credit": "source and licence"}}
```

- `line` in a span is the line's `n`. `start`/`end` are character offsets in that line's `text` (end exclusive);
  omit both to mark the whole line. `validate(doc)` lists every span outside its line, unknown verdict or role, and
  duplicate claim id; the Astro wrapper fails the build on any.
- Verdicts are data: the view never decides them. Each file is written by a script that runs the real checker.

| File | Script | Checker |
|---|---|---|
| `lab3-3_ddr_20201110.json` | `site/scripts/lab3_3_evidence.py` | `spudship_assistant.ddr.verify_events` |
| `lab7-1_co8.json` | `site/scripts/lab7_1_evidence.py` | `spudship_assistant.regs.check_citations` |

Tests: `node --test test/evidence.test.ts` (span segmentation, first claim selected and marked at render, folds,
arrow-key steps, and the two shipped JSON files: valid, with the verdicts their scripts printed)
(Node ≥ 22.18, built-in type stripping).
