# Starter · Lab 0.2

1. Make a working folder with a `data/` subfolder and turn it into a Git repository: `git init`.
2. Copy the two inputs into `data/`:
   - `data/logs.json`: from this repo, `data/samples/web/forge-16a78-32/logs.json`
   - `data/survey.parquet`: from the Hugging Face dataset [KoopaK/spud-ship-forge16a](https://huggingface.co/datasets/KoopaK/spud-ship-forge16a), config `survey`
3. Commit them before the agent touches anything: `git add data && git commit -m "Input data"`. This commit is your undo point.
4. Copy `AGENTS.template.md` (or `AGENTS.template.es.md`) to your folder as `AGENTS.md`, fill in the blanks, and commit it.
5. Keep `GIT_CHEATSHEET.md` open while you work.

## What is in the data

Both files describe the same real well, Utah FORGE 16A(78)-32, but they do not agree on units or datum:

| File | Depth | Unit | Reference |
|---|---|---|---|
| `logs.json` | MD (`depth.values`) | **m** (`depth.unit`) | **KB** (`depth.reference`) |
| `survey.parquet` | MD (`md_usft`), TVD (`tvd_usft`) | **US survey ft** | **RKB** |

The survey also has metre columns (`md_m`, `tvd_m`); the lab uses the feet columns on purpose. The well kicks off near 1,830 m MD and holds about 65° in the lower section, so TVD ends up hundreds of metres shallower than MD. Logs run from 1,524 m to 3,336.5 m MD.

US survey foot = 0.3048006096 m (international foot = 0.3048 m; over 3 km the difference is about 7 mm).

## Sources

- Logs: derived from Gilmour, B., Wooden, J., Pulka, F., Rose, B., Barker, C., & Borchardt, E. (2021). Utah FORGE: Well 16A(78)-32 Logs [Data set]. Geothermal Data Repository. https://doi.org/10.15121/1777912. CC BY 4.0.
- Survey: derived from McLennan, J., Nash, G., Moore, J., Skowron, G., & Woolsey, S. (2021). Utah FORGE: Well 16A(78)-32 Drilling Data [Data set]. Geothermal Data Repository. https://doi.org/10.15121/1776602. CC BY 4.0.
