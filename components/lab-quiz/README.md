# Lab quiz and checklist

Renderers for two lab steps (PROGRAM.md §1): step 5, the oilfield checklist ("Is this right?" in four rows: CODE, ENG, STAT, AI), and step 9, the post-quiz. Vanilla TypeScript, no runtime dependencies, MIT.

```ts
import { createLabChecklist, createLabQuiz, localizeChecklist, localizeQuiz } from './src/index.ts';
import './src/lab-quiz.css';
createLabQuiz(el, localizeQuiz(parsedQuizYaml, 'en'), { mode: 'one', labels });
createLabChecklist(el2, localizeChecklist(parsedChecklistYaml, 'en'), { lab: '0.1-first-tool', tags, labels });
```

The data is the lab's own YAML (schemas in `labs/README.md`): `quiz.yaml` is a list of `{id, q, options, answer, why}` with `answer` a 0-based index; `checklist.yaml` has exactly the keys `CODE`, `ENG`, `STAT`, `AI`, each a list of `{es, en}` questions. `localizeQuiz` / `localizeChecklist` check the shape and pick a language; they throw a message naming the file and question, so a broken YAML fails the site build instead of showing a broken quiz.

**Quiz.** One question at a time (default) or all at once, switchable. Options are buttons, so arrow keys never commit an answer by accident. Choosing one locks the question and shows right or wrong, the correct answer and the `why`, in a live region. Marks are text ("your answer", "correct answer") as well as colour. The score appears when every question is answered; Retry clears it.

**Checklist.** One group per tag with the homepage's tag chip (code, name, question). Ticks are saved per lab under `spud-ship:checklist:<lab>` in `localStorage`. Every access is wrapped: if storage is missing, blocked or full, ticks still work for the visit and a note says they are not being saved.

Visible strings come in through `labels` (the site passes them from `/i18n/*.json`, key `quiz`; tag names from `tags`). Light and dark through `--lq-*` CSS variables.

Site wrappers: `site/src/components/LabQuiz.astro` and `LabChecklist.astro` (`<LabQuiz lang="en" lab="0.1" />`; `lab` is the folder name or the id). Both read the YAML at build time and include a no-JavaScript fallback.

Tests: `node --test test/quiz.test.ts` (scoring by 0-based index; checklist state survives missing, blocked or full storage) (Node ≥ 22.18).
