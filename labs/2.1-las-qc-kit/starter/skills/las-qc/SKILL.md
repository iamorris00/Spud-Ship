---
name: las-qc
description: Quality-check LAS well-log files (LAS 2.0) before anyone plots, averages or models them. Use when the user asks to check, QC, validate or "look at" a LAS file, or before any task that reads log curves. Calls the read-only LAS tools (las_header, las_qc, las_curves) instead of writing a new parser, and returns a findings table with depth intervals in metres and the evidence for each finding.
---

# LAS QC

Find what is wrong with a LAS file and show the evidence. Never fix it.

## When to use

- The user asks to QC, check, validate or summarise a LAS file.
- Any task is about to read curves from a LAS file (plotting, petrophysics, training data). Run this first.
- A curve "looks odd": flat, spiky, negative, or with gaps.

Do **not** use it to edit, repair, splice, depth-match or resample a file. Those are separate tasks that need the user's decision.

## Tools

Use the tools. Do not write a LAS parser, and do not re-read the file with ad-hoc code when a tool answers the question.

| Tool | Use it for |
|---|---|
| `las_header(path)` | Well section, curve list with units, `NULL` value, depth unit, depth reference (PDAT, LMF, DMF, EKB...) |
| `las_qc(path)` | The full defect scan: nulls, missing units, depth order and step, depth reference, physical bounds, saturation and flatlines, spikes |
| `las_curves(path, mnemonics, top_m, base_m, max_points)` | Raw values over a short interval, to show the evidence for one finding |

If the tools are not connected, use the command line instead: `uv run spudship qc <file.las> --json` (run from the `assistant/` folder). If neither is available, stop and say so. Do not improvise a parser.

## Steps

1. **Header first.** Call `las_header(path)`. Write down the depth unit, the depth reference and whether depth is MD or TVD, the `NULL` value and every curve with its unit.
2. **Scan.** Call `las_qc(path)`. If the tool reports that the file cannot be parsed, that **is** the finding: report it as `PARSE ERROR` with the tool's message. A file that cannot be read is never "clean".
3. **Check the evidence.** For each finding that names a curve and an interval, call `las_curves` on a short window (`max_points` 50 or less) and quote two or three values. A finding without evidence is a guess.
4. **Report** with the table below. Then one line: how many findings, and which ones block use of the file.
5. **Stop.** Do not offer a "fixed" file. If the user wants a fix, list the options (drop the interval, flag it, ask the logging company) and let them choose.

## Oilfield rules

- **Nulls** (the header `NULL`, often -999.25) are missing data. Report every null run as an interval. Never interpolate, fill, average or plot across a null run. Leading or trailing null runs are not "edge effects": they are missing log.
- **Units.** Report the unit exactly as the header writes it. A curve with no unit is a finding; never guess the unit from the mnemonic.
- **Depth.** State the depth unit and convert intervals to metres explicitly (1 ft = 0.3048 m), keeping the source value in the evidence. Name the reference (KB, RT, DF, GL, MSL) and MD or TVD. If the header does not state it, report "unknown": never assume KB.
- **Depth order.** Depth must increase with a constant step. Repeated or decreasing depths and irregular steps are findings; do not sort or resample them away.
- **Physical bounds** by curve family: GR 0–1000 gAPI; resistivity > 0 ohm.m; bulk density 1.0–3.2 g/cm³; sonic 40–240 us/ft; neutron porosity within the tool's range for its unit (% or v/v). Out-of-range values are findings, not outliers to clip.
- **Saturation and flatlines.** A curve stuck at one value over a long interval (a tool ceiling, a dead sensor) is a finding, with the fraction of samples affected.
- **Read-only.** Never write, rename, overwrite or "clean" the input file. Never save a modified copy unless the user asks for one by name, and then under a new name.

## Output format

| # | Severity | Curve | Interval (m) | Source interval | Finding | Evidence |
|---|---|---|---|---|---|---|
| 1 | blocker | CD | 1036.32–1289.46 m MD, ref unknown | 3400.0–4230.5 ft | Null run (1,662 samples) | `las_qc`: null run; `las_curves` 1036.3–1036.6 m: null, null, null |

- **Severity:** `blocker` (the file or curve cannot be used as is), `warning` (usable with care), `info`.
- **Interval (m):** metres, with MD/TVD and the depth reference, or "whole file" for header findings.
- **Source interval:** the interval in the file's own depth unit.
- **Evidence:** which tool call showed it and the values it returned. Quote; do not paraphrase.

After the table, write: `File unchanged: <how you know>` (for example, the tool is read-only, or the checksum before and after).
