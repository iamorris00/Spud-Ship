---
title: "Module 2 · Spud"
description: "Tool up and make first hole"
sidebar:
  label: "Overview"
  order: 0
---

**Well stage:** Spud

**Craft step:** Tool up: skills, MCP, first build on real data

**Discipline:** Petrophysics, drilling

## Field story

> "Every time I ask the agent to read a LAS file it writes a new parser, and each one is wrong in a different way."
>
> *Illustrative quote, not a real interview.*

## What you will build

| Lab | What you build | Status |
|---|---|---|
| [2.1 Skills and tools: the LAS QC kit](2-1/) | Connect a LAS-reading MCP server and write a "LAS QC" skill; the tool flags spikes, nulls and depth shifts. | Ready |
| [2.2 Read the rig's heartbeat](2-2/) | Load 1-second drilling data into a multi-channel drilling dashboard. | Wave 2 |

## Engineering acceptance criterion

The QC tool reproduces a hand-checked list of defects on five files and never modifies the data it reads.

*You set the actual numbers in each lab's spec and justify them.*

## Planted mistakes

Each lab's critique step hides these. Find them; each is tagged by kind of correctness (CODE, ENG, STAT, AI).

- **2.1** `CODE` Parse errors swallowed and the file reported clean
- **2.1** `ENG` A depth-shift "fix" that interpolates across gaps
- **2.2** `ENG` ROP averaged while the bit is off bottom

## Datasets

| Dataset | Licence | Use |
|---|---|---|
| [KGS LAS archive](https://www.kgs.ku.edu/PRS/Scans/Log_Summary/) | Free use and redistribution with citation | Large LAS corpus; single files are read out of the yearly ZIPs (per-file URLs are dead) |
| FORGE 16A(78)-32 drilling data ([GDR 1283](https://gdr.openei.org/submissions/1283), [GDR 1296](https://gdr.openei.org/submissions/1296)) | CC BY 4.0 | 1 s / 10 s CSV, surveys, daily reports. The old data.gov link is dead; use GDR |
| FORGE 16A(78)-32 logs ([GDR 1292](https://gdr.openei.org/submissions/1292)) | CC BY 4.0 | Open-hole and cased-hole LAS/DLIS |
| Our Hugging Face mirror: [spud-ship-forge16a](https://huggingface.co/datasets/KoopaK/spud-ship-forge16a) | CC BY 4.0 (source units kept, stated per column) | Logs, 10 s drilling data and survey, streamed on demand |

## Visual cards

- **2.1** Clickable "agent + tools" diagram beside a multi-track log viewer
- **2.2** Streaming chart: WOB, RPM, torque, ROP moving together

## Under the hood

None scheduled for this module. *Optional, for the data-scientist path.*
