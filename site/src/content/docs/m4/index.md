---
title: "Module 4 · Completion & formation evaluation"
description: "Test and validate"
sidebar:
  label: "Overview"
  order: 0
---

**Well stage:** Completion & formation evaluation

**Craft step:** Test & validate: is what we built right?

**Discipline:** Petrophysics / geology

## Field story

> "The agent built a lithology predictor with 95% accuracy. Should I trust it?"
>
> *Illustrative quote, not a real interview.*

## What you will build

| Lab | What you build | Status |
|---|---|---|
| [4.1 Lithology from logs, and why it said shale](4-1/) | Trees → random forest → gradient boosting on FORCE 2020, with SHAP per depth. | Wave 2 |
| [4.2 Predict a missing log](4-2/) | Regression for sonic/density with honest validation, error bars and an applicability check. | Wave 2 |
| [4.3 Test the agent's tool](4-3/) | Tests for physical bounds, by-well splits and units, run in CI; then a reviewer agent that did not see the build. | Ready |

## Engineering acceptance criterion

On wells the model never saw, the error is smaller than the difference that would change the petrophysical decision, and no prediction leaves physical bounds.

*You set the actual numbers in each lab's spec and justify them.*

## Planted mistakes

Each lab's critique step hides these. Find them; each is tagged by kind of correctness (CODE, ENG, STAT, AI).

- **4.1** `STAT` 95% accuracy on a shale-dominated set; depth is the top feature
- **4.2** `ENG` Sonic values outside physical bounds
- **4.2** `STAT` Validated on the training well
- **4.3** `CODE` Tests that assert the code's own output

## Datasets

| Dataset | Licence | Use |
|---|---|---|
| [FORCE 2020 lithology](https://zenodo.org/records/4351156) | CC BY 4.0 | Main petrophysics dataset (118 wells) |
| FORGE 16A(78)-32 logs ([GDR 1292](https://gdr.openei.org/submissions/1292); mirror [spud-ship-forge16a](https://huggingface.co/datasets/KoopaK/spud-ship-forge16a)) | CC BY 4.0 | The Assistant's well: used to practise the applicability check (a granite well is outside the North Sea training domain) |
| [Core image lithology (Mendeley)](https://data.mendeley.com/datasets/b6rj29mrss) | CC BY 4.0 | Core-photo CNN (under the hood only) |

## Visual cards

- **4.1** Tree splitting on GR as sliders move; SHAP bars beside the log tracks
- **4.2** Predicted vs actual track overlay with an uncertainty band
- **4.3** "Tests as acceptance criteria" checklist lighting up

## Under the hood

Bayesian porosity/saturation with P10/P50/P90 (PyMC); CNN on core photos. *Optional, for the data-scientist path.*
