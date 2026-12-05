# AGENTS.md: standing orders for this project

<!-- Template from Spud & Ship lab 0.2. Copy it to your project root as AGENTS.md,
     replace every ___ and delete what does not apply. Keep it short: the agent
     reads all of it at the start of every session. -->

## What this project is

___ (one or two lines: the tool, who uses it, which well or field).

## Data

| File | What it is | Depth | Unit | Reference |
|---|---|---|---|---|
| `data/logs.json` | Open-hole logs | MD | m | KB |
| `data/survey.parquet` | Directional survey | MD, TVD | US survey ft | RKB |
| ___ | ___ | ___ | ___ | ___ |

## Oilfield conventions

- **Units:** store results in SI (m, kPa, °C, m³). Keep the source unit in metadata. Convert explicitly and write the factor in the code (US survey ft = 0.3048006096 m; international ft = 0.3048 m). Never convert silently.
- **Depth:** every depth column names whether it is MD or TVD and its reference (KB, RKB, GL, MSL). If two inputs use different references, say so and state the offset.
- **Nulls:** null values (`null`, -999.25, -9999) are missing data. Never plot, average, interpolate or train on them.
- **Physical bounds:** ___ (e.g. TVD ≤ MD; GR ≥ 0 gAPI; bulk density 1.0–3.2 g/cm³).

## Input data is read-only

- Never modify, overwrite or delete anything in `data/`. Write results to `out/`.
- If a task seems to need changing an input file, stop and ask.

## How to report

- At the start of every answer that touches depth, state the depth type, unit and reference of each input and of the output.
- Report every check with the command you ran and its output. Do not write "verified", "tested" or ✓ without them.
- If you could not check something, say "not checked".

## Version control

- Before changing code, make sure the working tree is clean (`git status`). If it is not, stop and tell me.
- One change, one commit, with a message that says what changed and why.
- Risky or exploratory work goes on its own branch.
- Never rewrite history (`git push --force`, `git reset --hard` on shared branches) and never change git config.

## Checks before you say "done"

```bash
___   # e.g. python -I scripts/check_tvd.py
```
