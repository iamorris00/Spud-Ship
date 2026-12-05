---
title: "Module 1 · Pre-spud"
description: "The well plan"
sidebar:
  label: "Overview"
  order: 0
---

**Well stage:** Pre-spud: the well plan

**Craft step:** Spec: what to build, constraints, acceptance test

**Discipline:** Geology / geophysics

## Field story

> "I interpret 40 seismic lines a week. Could a model pre-pick the facies so I only correct?"
>
> *Illustrative quote, not a real interview.*

## What you will build

| Lab | What you build | Status |
|---|---|---|
| [1.1 Your well plan is a spec](1-1/) | The spec for the Digital Well Assistant, written from a drilling-program-style brief (goal, inputs, constraints, acceptance criteria). | Ready |
| [1.2 A CNN sees geology](1-2/) | Facies segmentation on 2D seismic tiles, with a browser viewer. | Wave 3 |

## Engineering acceptance criterion

An interpreter corrects fewer picks than they would make from scratch, on lines from an area the model never saw.

*You set the actual numbers in each lab's spec and justify them.*

## Planted mistakes

Each lab's critique step hides these. Find them; each is tagged by kind of correctness (CODE, ENG, STAT, AI).

- **1.1** `AI` No acceptance test, so the agent invents its own success criterion
- **1.2** `STAT` Train and test tiles cut from adjacent inlines (spatial leakage)

## Datasets

| Dataset | Licence | Use |
|---|---|---|
| [Parihaka facies (HF mirror)](https://huggingface.co/datasets/SRaha23/parihaka-taranaki) | CC BY 4.0 (cite the [Mendeley original](https://data.mendeley.com/datasets/gnvyh3msrj)) | Main seismic dataset, 6 facies classes |
| [F3 Netherlands interpretation](https://zenodo.org/record/1471548) | CC BY 4.0 | Small 2D tiles for the CNN |
| [Synthoseis](https://github.com/sede-open/synthoseis) | MIT | Small synthetic volumes on a laptop |

## Visual cards

- **1.1** "Spec vs vibe": the same prompt with and without constraints
- **1.2** Kernels sliding over seismic (CNN Explainer fork)

## Under the hood

Unsupervised attribute clustering (k-means/PCA); probing a seismic foundation model. *Optional, for the data-scientist path.*
