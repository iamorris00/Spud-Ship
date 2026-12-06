---
title: "Module 6 · Intervention & integrity"
description: "Debug and critique"
sidebar:
  label: "Overview"
  order: 0
---

**Well stage:** Intervention & integrity

**Craft step:** Debug & critique the agent: diagnose failures in the agent's logic

**Discipline:** Production logging, well integrity, diagnostics

## Field story

> "There's a temperature anomaly at 2,300 m. Is it a leak, crossflow, or a bad tool? The agent says leak. Is it right?"
>
> *Illustrative quote, not a real interview.*

## What you will build

| Lab | What you build | Status |
|---|---|---|
| [6.1 Reading temperature, listening to the well](6-1/) | DTS warmback / flow-zone detection and DAS event detection. | Ready |
| [6.2 Read the cement bond](6-2/) | A cement log interpreter (CBL, CCL, ultrasonic map) that gives the evidence for every interval and the top of cement. | Ready |
| [6.3 Critique the agent (core lab)](6-3/) | A full review of an agent-built diagnostic across all four kinds of correctness: find, rank and fix every error, write the review, then compare it with a reviewer agent's. | Ready |

## Engineering acceptance criterion

Every diagnosis states its evidence, its depth interval and the observation that would prove it wrong.

*You set the actual numbers in each lab's spec and justify them.*

## Planted mistakes

Each lab's critique step hides these. Find them; each is tagged by kind of correctness (CODE, ENG, STAT, AI).

- **6.1** `ENG` Wrong geothermal baseline
- **6.1** `CODE` Depth and time axes swapped in one step
- **6.2** `ENG` Collar dips read as good bond
- **6.2** `ENG` High CBL called "no cement" where the ultrasonic map says solid
- **6.2** `AI` A top of cement and an isolation sign-off nothing supports
- **6.3** `CODE` Planted in the diagnostic's code
- **6.3** `ENG` Planted in the diagnostic's physics
- **6.3** `STAT` Planted in the diagnostic's validation
- **6.3** `AI` Planted in the agent's claims

## Datasets

| Dataset | Licence | Use |
|---|---|---|
| [Utah FORGE 16B(78)-32 DTS](https://gdr.openei.org/submissions/1617) | CC BY 4.0 | Temperature interpretation |
| [Utah FORGE DAS series](https://data.openei.org/submissions/7503) | CC BY 4.0 (verify per item) | DAS waterfalls and events (planned; lab 6.1 uses synthetic DAS for now) |
| [Utah FORGE 16B(78)-32 cement evaluation](https://gdr.openei.org/submissions/1531) (11.75 in casing: CBL, VDL, ultrasonic map) | CC BY 4.0 | Cement bond interpretation |

## Visual cards

- **6.1** Depth x time waterfall (temperature and DAS)
- **6.2** CBL, VDL and ultrasonic map aligned on depth, then the interpretation
- **6.3** Annotated transcript with hidden errors

## Under the hood

Bond index and microannulus testing in more depth; causal uplift of a workover (synthetic control, DoWhy). *Optional, for the data-scientist path.*
