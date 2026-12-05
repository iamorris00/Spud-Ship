---
title: "Module 3 · Drilling"
description: "Build it step by step"
sidebar:
  label: "Overview"
  order: 0
---

**Well stage:** Drilling

**Craft step:** Build: small steps, a check at every "casing point"

**Discipline:** Drilling engineering

## Field story

> "ROP dropped and nobody noticed for six hours. Could the data have told us?"
>
> *Illustrative quote, not a real interview.*

## What you will build

| Lab | What you build | Status |
|---|---|---|
| [3.1 Predict ROP](3-1/) | Feature engineering and a gradient boosting ROP model, split by well. | Wave 2 |
| [3.2 Kick and stuck-pipe early warning](3-2/) | A layered anomaly detector: threshold → statistical → ML. | Wave 2 |
| [3.3 Daily drilling reports talk](3-3/) | Parse daily drilling report PDFs, extract and summarize events (NLP/LLM). | Wave 3 |

## Engineering acceptance criterion

The kick alarm stays under a false-alarm limit per tour that a driller would tolerate, at the detection lead time the well-control procedure needs. Accuracy is reported only after that.

*You set the actual numbers in each lab's spec and justify them.*

## Planted mistakes

Each lab's critique step hides these. Find them; each is tagged by kind of correctness (CODE, ENG, STAT, AI).

- **3.1** `STAT` Random split across wells
- **3.2** `ENG` Flowback at connections flagged as kicks
- **3.2** `STAT` Threshold tuned on the test event
- **3.3** `AI` An event and a depth that are not in the report

## Datasets

| Dataset | Licence | Use |
|---|---|---|
| FORGE 16A(78)-32 drilling data ([GDR 1283](https://gdr.openei.org/submissions/1283), [GDR 1296](https://gdr.openei.org/submissions/1296)) | CC BY 4.0 | 1 s / 10 s CSV, surveys, daily reports. The old data.gov link is dead; use GDR |
| Our Hugging Face mirror: [spud-ship-forge16a](https://huggingface.co/datasets/KoopaK/spud-ship-forge16a) | CC BY 4.0 (source units kept, stated per column) | Logs, 10 s drilling data and survey, streamed on demand |
| [DataDRILL](https://zenodo.org/records/12759014) | CC BY 4.0 | Kick detection (probably simulated) |
| [Volve ROP benchmark (UiS)](https://hdl.handle.net/11250/2731307) | Equinor Open Data Licence: commercial use allowed with attribution to Equinor; the data may never be sold | ROP baseline |
| [Time-series stuck pipe (TSPP)](https://github.com/promiseeee/Time-series-stuck-pipe-prediction) | Volve-derived with its own non-commercial terms | Reference, link only |

## Visual cards

- **3.1** "Random split vs by-well split": watch the score collapse
- **3.2** Anomaly band on pit volume / hookload
- **3.3** "From PDF to structured events" pipeline, clickable

## Under the hood

An agent driving the [OpenLab Drilling](https://openlab.app) simulator (free web account; client not redistributable). *Optional, for the data-scientist path.*
