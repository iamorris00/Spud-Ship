# AGENTS.md: Spud & Ship repository

Standing orders for any coding agent working in this repo. The course program is in `PROGRAM.md`; read it before changing lessons.

## What this repo is

A free, bilingual (EN first, ES mirror), visual course for petroleum engineers who build oilfield tools with AI coding agents. MIT code, CC BY 4.0 lesson content.

| Folder | Contents |
|---|---|
| `site/` | Astro + Starlight course website. `src/content/docs/` holds lessons (English at the root, Spanish under `es/`) |
| `components/` | The six visual components (see PROGRAM.md §6). Shared by the site and the Digital Well Assistant |
| `i18n/` | `es.json`, `en.json`: every string a visual shows. Visuals carry no baked-in text |
| `labs/<id>-<slug>/` | One folder per lab: `lab.yaml`, `spec.md`, `starter/`, `checklist.yaml`, `critique.json`, `quiz.yaml`, `agent-log/` |
| `critiques/` | Critique Gallery index (built from each lab's `critique.json`) |
| `assistant/` | Reference Digital Well Assistant (public solution) |
| `agents/` | One setup page per coding agent, plus `AGENT_OPTIONS.md` |
| `data/` | `manifest.yaml` (every dataset: URL, licence, size, tier), `fetch.py`, small `samples/` |

## Oilfield conventions (apply to all code and data)

- **Units:** SI in storage (m, kPa, °C, m³). Keep the source unit in metadata; convert explicitly, never silently. Exception: published raw-data mirrors (the Hugging Face datasets) keep source units, stated per column, because the QC labs teach the conversion.
- **Depth:** every depth column names its reference (KB, RT, GL, MSL) and whether it is MD or TVD.
- **Nulls:** LAS null values (-999.25, -9999, etc.) become real nulls on read. Never plot, average or train on them.
- **Physical bounds:** check values against physical limits before any modelling (e.g. GR ≥ 0, porosity 0–0.5, bulk density 1.0–3.2 g/cm³).
- **Splits:** model validation is always by well (or by area for seismic), never a random split across wells.

## Lessons

- Never name a coding-agent product in a lesson body. Product-specific steps go in `agents/`.
- Every lab follows the 10-step anatomy in PROGRAM.md §1. `scripts/check_labs.py` enforces it.
- Every planted mistake is tagged CODE, ENG, STAT or AI.
- Write English first; keep the Spanish mirror in step.

## Data and disk budget

Learners often have little free disk. Keep the course light:

- Files in git: each sample ≤ 5 MB, all samples together ≤ 25 MB. Only CC BY / CC0 / NLOD / MIT data may be committed, plus Kansas Geological Survey LAS files (free use and redistribution with citation; keep the required citation in the sample's `SOURCE.md`).
- Larger data lives on Hugging Face as Parquet and is streamed or fetched on demand by `data/fetch.py`.
- Volve data (Equinor Open Data Licence) may be used, including commercially, and re-hosted with attribution to Equinor; it may never be sold. Brazil ANP open data may be used with citation. Data under non-commercial terms is never committed or re-hosted: link it and fetch at runtime.
- Official regulation texts may be committed as small excerpts with the source URL and terms in a `SOURCE.md`: US federal regulations (public domain, 17 U.S.C. 105), Havtil regulations (reuse allowed with credit to Havtil), and Colombian official acts (free reproduction of laws and administrative acts, Ley 23 de 1982 art. 41). Check the terms before adding another jurisdiction.
- The download cache goes in `SPUDSHIP_DATA_DIR` (default `~/.spudship/data`) so learners can put it on another drive.
- Wave-1 target: a learner's full setup (checkout + Python env + data) fits in 1.5 GB.

## Checks before you say "done"

```bash
python scripts/check_labs.py        # lab anatomy, i18n keys, licences
cd site && npm run build            # site builds in both languages
```

Report what you ran and its output. Do not claim something is verified without the command that verified it.
