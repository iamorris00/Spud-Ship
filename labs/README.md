# Labs

One folder per lab: `labs/<id>-<slug>/`. The lesson pages themselves live in the site (`site/src/content/docs/`); this folder holds what learners download and what the site and gallery read as data.

| File | Step | Contents |
|---|---|---|
| `lab.yaml` | all | Metadata: id, module, wave, bilingual title, acceptance criterion, datasets (ids in `data/manifest.yaml`), visual card, lesson page paths |
| `spec.md` | 3 | The lab's filled oilfield spec, acceptance criterion first |
| `starter/` | 4 | Prompts, data pointers and code learners start from |
| `checklist.yaml` | 5 | Four keys: CODE, ENG, STAT, AI. Each a list of `{es, en}` questions |
| `critique.json` | 6 | Transcript (`turns`) and planted `mistakes`, each with `tag`, `turn`, `lines`, `hints`, `answer`, `why_it_matters`, `fix` |
| `agent-log/` | 8 | Spec, prompts, transcript and diffs from how the lab was built |
| `quiz.yaml` | 9 | Questions with `options`, `answer` (0-based index) and `why` |

## Lesson page rule

Each lesson page (ES and EN) has exactly ten step headings, written `## <n> · <title>` for n = 1…10, in order. `scripts/check_labs.py` checks this, plus everything in the table above.

## critique.json

- `provenance`: `recorded` (a real agent session) or `authored` (written to reproduce a known failure; must be replaced or confirmed before release).
- `mistake_count` equals `len(mistakes)`.
- `tag` is one of CODE, ENG, STAT, AI.
- `turn` points to a turn id; `lines` are 1-based line numbers inside that turn's `code.content`. A mistake in a message turn (no code, e.g. an unsupported AI claim) omits `lines` and points at the whole turn.
