---
title: "Module 5 · Production"
description: "Deploy and monitor"
sidebar:
  label: "Overview"
  order: 0
---

**Well stage:** Production

**Craft step:** Deploy & monitor: run it for real, watch for drift

**Discipline:** Reservoir / production engineering

## Field story

> "Every quarter we argue about the P50. Could the forecast come with its uncertainty and update itself?"
>
> *Illustrative quote, not a real interview.*

## What you will build

| Lab | What you build | Status |
|---|---|---|
| [5.1 From the production database to P10/P50/P90](5-1/) | SQL on a public production database in the browser; Arps, statistical and ML forecasts, backtested, with intervals. | Wave 2 |
| [5.2 Catch the well event](5-2/) | Multivariate anomaly detection on the 3W dataset. | Wave 3 |
| [5.3 Ship it: the Digital Well Assistant](5-3/) | Assemble the pieces into one application: API and MCP server, Docker, CI, experiment tracking and drift monitoring, deployed on a cloud free tier. | Wave 2 |

## Engineering acceptance criterion

In the backtest, actual production falls inside the P10-P90 band about as often as the band claims, on wells held out of fitting.

*You set the actual numbers in each lab's spec and justify them.*

## Planted mistakes

Each lab's critique step hides these. Find them; each is tagged by kind of correctness (CODE, ENG, STAT, AI).

- **5.1** `CODE` A join that double-counts monthly volumes
- **5.1** `ENG` Arps fitted through shut-in months
- **5.2** `STAT` Features normalized with statistics from the future
- **5.3** `CODE` A secret baked into the Docker image; no drift check

## Datasets

| Dataset | Licence | Use |
|---|---|---|
| [Sodir FactPages](https://factpages.sodir.no) | NLOD 2.0 | Production by field/well; SQL + forecasting |
| [BCER data centre (British Columbia)](https://www.bc-er.ca/data-reports/data-centre) | BCER Open Data Licence | SQL and decline analysis at scale |
| [Brazil ANP production data](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/fase-de-desenvolvimento-e-producao) (unofficial harmonised copy: [lorenamelos/anp-oil-production](https://huggingface.co/datasets/lorenamelos/anp-oil-production)) | ANP open data: usable with citation | Well-level SQL and decline fits; watch the unit traps in the card |
| [Petrobras 3W](https://github.com/petrobras/3W) | CC BY 4.0 | Well-event anomaly detection |

## Visual cards

- **5.1** Forecast fan updating as the history slider moves
- **5.2** Sensor traces with events lighting up
- **5.3** Pipeline diagram lighting up stage by stage

## Under the hood

Bayesian Arps and conformal intervals; AWS and Azure deployment variants. *Optional, for the data-scientist path.*
