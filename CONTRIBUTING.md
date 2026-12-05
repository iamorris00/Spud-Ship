# Contributing to Spud & Ship

Thank you for helping. Español: [CONTRIBUTING.es.md](CONTRIBUTING.es.md).

New to the course? Start at the [Start here](https://iamorris00.github.io/Spud-Ship/start/) page.

## Report a problem with a lesson

The fastest way: on any lesson page, click **Feedback on this page** under the title. It opens a GitHub issue with the page URL, your learner path and the language already filled in. You need a free GitHub account.

You can also open the [lesson feedback form](https://github.com/iamorris00/Spud-Ship/issues/new?template=lesson-feedback.yml) directly. Tell us:

- the page, and the step number (1–10) or the sentence;
- what was confusing or wrong, and what you expected;
- the kind of problem, using the course's four kinds of correctness: **CODE**, **ENG**, **STAT**, **AI** (see [PROGRAM.md §2](PROGRAM.md)), or *other* for unclear text, typos, broken links and layout.

Never paste confidential company data into an issue.

## Contribute a real agent mistake (Critique Gallery)

Every lab ships an agent session with planted mistakes for learners to find, and the [Critique Gallery](https://iamorris00.github.io/Spud-Ship/critiques/) collects them (PROGRAM.md §4). A real mistake an agent made on oilfield work is the most useful contribution you can make.

1. Open the [agent mistake form](https://github.com/iamorris00/Spud-Ship/issues/new?template=agent-mistake.yml).
2. **Anonymize.** Remove company, field, well, client and person names, coordinates and anything confidential.
3. **Tag it** with one kind: CODE, ENG, STAT or AI.
4. **Give the evidence**: what you ran or looked at that shows it is wrong (a command and its output, a plot, a reference, a field rule). A claim without evidence is itself an AI-kind mistake.
5. **Do not name the agent product.** Mistakes are about the domain and the method, not one product's quirks, so they stay valid when agents change.

Maintainers turn accepted reports into a `critique.json` entry (schema in [labs/README.md](labs/README.md)). If you prefer to open a pull request yourself, follow that schema and set `provenance` to `recorded`.

## Author or edit a lab

Read these first:

- [AGENTS.md](AGENTS.md): oilfield conventions (units, depth reference, nulls, physical bounds, by-well splits), the disk budget and the checks to run.
- [PROGRAM.md §1](PROGRAM.md): the 10-step lesson anatomy every lab follows.
- [labs/README.md](labs/README.md): the files in each lab folder and the lesson page rule.
- [templates/](templates/): the oilfield spec template.

Rules in short:

- Never name a coding-agent product in a lesson. Product-specific steps go in [`agents/`](agents/README.md).
- Every planted mistake is tagged CODE, ENG, STAT or AI.
- Write English first, then keep the Spanish mirror (`site/src/content/docs/es/`) in step.
- Visuals carry no baked-in text: strings go in `i18n/en.json` and `i18n/es.json`.
- Before you say "done", run and report:

  ```bash
  python scripts/check_labs.py
  cd site && npm test && npm run build
  node scripts/check_links.mjs
  ```

## Licences

- **Code**: MIT ([LICENSE](LICENSE)).
- **Lesson content** (text, visual-card designs, quizzes, critique transcripts): CC BY 4.0 ([LICENSE-CONTENT.md](LICENSE-CONTENT.md)).
- **Data** keeps its own licence ([DATA_LICENSES.md](DATA_LICENSES.md)). Only CC BY, CC0, NLOD or MIT data (plus cited Kansas Geological Survey LAS files) may be committed; never commit data under non-commercial terms.

By contributing you agree that your contribution is published under these same licences.
