# Starter · Lab 3.3

1. Install and fetch (the ZIP is 13.3 MB):

   ```bash
   pip install pypdf
   uv run python data/fetch.py forge16a-daily-reports --yes
   ```

2. Run `python explore.py` (add a day as `MMDDYYYY` to pick another report, for example `12052020`). It prints the report with the page and line number of every line. Those numbers are what an event must cite.

3. `gold_events.jsonl` has 17 hand-checked events from three reports (1 Nov, 10 Nov and 5 Dec 2020). Each has the exact quoted line. Use it to score your agent's extraction.

4. Give your agent the schema below, the report text **with page and line numbers**, and your spec. Ask it for JSON. Then run your checker on what it returns.

## Event schema

```json
{"report": "<file>", "date": "2020-11-10", "start": "20:00", "end": "22:30", "hours": 2.5,
 "phase": "Intermediate Drilling", "code": "Trips", "npt": null,
 "description": "Trip in to 4,885 ft", "depth_md": 4885, "depth_unit": "ft",
 "source": {"file": "<file>", "page": 1, "line": 76}, "quote": "Trip in hole to 4,885'"}
```

## What is in the data

Utah FORGE 16A(78)-32 daily drilling reports from WellEz: one page each, a header, tables (casing, mud, bits, pumps, survey) and a TIME BREAKDOWN table with one row per operation. Known traps, all real:

- **Duplicates.** The `drilling/` folder has 163 PDFs for 74 days (the same day under two or three names). Use the 74 files named `Utah_Forge_FORGE_16A_(78)-32_Drilling-C_MMDDYYYY_MMDDYYYY_*.pdf`.
- **Wrapped rows.** In 245 of the 605 time rows, the text extractor puts phase, code and operations on the next line. A regex that expects everything on one line loses them.
- **Units.** Depths are in feet, written `4,885'`. A typo writes `1.629'` for 1,629 ft. `ft lbs` is torque and `FPH` is a rate.
- **Midnight.** A row can run `22:30 06:00`; hours come from the HRS column, not from subtracting times.
- **No code.** 11 rows have no recognizable CODE column value (for example "Temperature build up survey for log"). Leave `code` null.

The reference solution is `assistant/src/spudship_assistant/ddr.py` (`extract_events`, `verify_events`, `score`). Try your own checker first.

## Source

McLennan, J., Nash, G., Moore, J., Skowron, G., & Woolsey, S. (2021). Utah FORGE: Well 16A(78)-32 Drilling Data [Data set]. Geothermal Data Repository. Energy and Geoscience Institute at the University of Utah. https://doi.org/10.15121/1776602. Licensed CC BY 4.0. `gold_events.jsonl` quotes lines of those reports and adds hand labels (CC BY 4.0). Manifest id: `forge16a-daily-reports`.
