---
title: "Module 0 · Induction"
description: "Set up your AI crew"
sidebar:
  label: "Overview"
  order: 0
---

**Well stage:** Induction

**Craft step:** Setup: agent, AGENTS.md, Git, first tool

**Discipline:** All

## Field story

> "I installed the AI tool and it rewrote my whole notebook. How do I make it work *with* me?"
>
> *Illustrative quote, not a real interview.*

## What you will build

| Lab | What you build | Status |
|---|---|---|
| [0.1 First tool in 30 minutes](0-1/) | Set up one agent, then vibe code a LAS viewer web page. | Ready |
| [0.2 Standing orders and the daily log](0-2/) | An AGENTS.md with oilfield conventions (units, depth reference, nulls); commit, branch, revert what the agent broke. | Ready |

## Engineering acceptance criterion

Every curve is shown with its unit and depth reference, and nulls are never drawn.

*You set the actual numbers in each lab's spec and justify them.*

## Planted mistakes

Each lab's critique step hides these. Find them; each is tagged by kind of correctness (CODE, ENG, STAT, AI).

- **0.1** `ENG` Null value -999.25 plotted as real data
- **0.2** `ENG` Feet and metres mixed across two curves
- **0.2** `AI` The agent reports "units verified" with no check in the transcript

## Datasets

| Dataset | Licence | Use |
|---|---|---|
| [KGS LAS archive](https://www.kgs.ku.edu/PRS/Scans/Log_Summary/) | Free use and redistribution with citation | Large LAS corpus; single files are read out of the yearly ZIPs (per-file URLs are dead) |

## Visual cards

- **0.1** "Agent loop": read, plan, act, check, over a simulated IDE
- **0.2** Before/after: the same task with and without AGENTS.md

## Under the hood

Hooks, subagents and orchestration (the advanced layer; v2 backlog). *Optional, for the data-scientist path.*
