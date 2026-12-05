# Spec: Spud & Ship Digital Well Assistant (v0), model answer

> Lab 1.1 reference. Compare with your own `SPEC.md` only after you have a draft. Yours will differ; what matters is that every capability has a test a stranger can run.

## Acceptance criterion

A drilling engineer or petrophysicist can load the FORGE 16A(78)-32 data, and for every capability below, someone who did not write this spec can run the listed acceptance test and say pass or fail. The Assistant never presents a value without its unit, depth reference and source file, and never reports "no problems" on a file that has known problems.

## Goal

One tool that loads a well's files, checks them, shows them, flags what is odd, answers questions with sources and writes a traceable report, first on FORGE 16A(78)-32.

## User

- Drilling engineer: rig time data and daily reports, at the morning meeting.
- Petrophysicist: logs, before deciding which curves to use.

## Inputs

All CC BY 4.0 except the Kansas sample (KGS terms: free use with citation).

| Id (data/manifest.yaml) | File | Notes |
|---|---|---|
| forge16a-tcom-las | Open-hole combo LAS | 5,000.5-10,947 ft MD, KB, 0.5 ft, no nulls |
| forge16a-mudlog-las | Final mud log LAS | 130-10,987 ft, some curves without unit |
| forge16a-survey-xlsx | Directional survey | ft, about 460 stations |
| forge16a-drilling-10s-csv | Rig time data | no units row in this copy |
| forge16a-daily-reports | Daily reports ZIP | PDF |
| kgs-prouse-l1-35 | Kansas LAS | nulls, GR without unit, depth reference unknown |

## Depth reference

Every depth shown or stored says its reference and MD or TVD. FORGE 16A logs: MD, ft, from KB (KB is 32 ft above ground level). If a file declares none (the Kansas sample), the Assistant shows "unknown" and never fills one in.

## Units

Stored in SI (m, kPa, degC, m3). The source unit is kept in metadata and conversion is explicit. A curve with no unit in its header (Kansas GR; several mud log curves) is shown as "no unit" and is not converted. Rig time data without a units row is not used until the user supplies the units.

## Nulls

The header null of each LAS (here -999.25) becomes a real null on read. Nulls are never plotted, averaged or fed to a model. Empty CSV cells are nulls too.

## Physical limits

GR >= 0 gAPI; resistivity > 0 ohm.m and not above the 1,950 ohm.m instrument ceiling (values at the ceiling are flagged as clipped, not as data); neutron porosity 0-0.5 (as a fraction); bulk density 1.0-3.2 g/cm3 when present. **There is no measured density log on 16A**; the Assistant must say so and must never present a modelled density (RHOB_Gardner, RHOB_model) as measured.

## By-well split

Only capability 5 has a model. Any model is validated by well, never by a random split across wells. Every model records its training domain (rock type, basin, depth range, curves used) and the Assistant warns or refuses when a well is outside it. FORGE 16A is granite in a geothermal field: North Sea sedimentary models do not apply to it.

## Out of scope

Editing source data; writing back to LAS; interpretation that replaces the petrophysicist; real-time rig connections; seismic; any confidential company data.

## Capabilities and acceptance tests

Each test names a file, an action and an expected result. Numbers marked (learner sets) are your choice, and you must justify them in `SPEC.md`.

### 0. The spec and the repo

- **Inputs:** this document, `AGENTS.md`.
- **Constraints:** `AGENTS.md` carries the units, depth, null and split conventions above.
- **Acceptance test:** a stranger clones the repo, opens `SPEC.md`, and lists all eleven capabilities and the test for each in under 10 minutes. `git log` shows the spec committed before any code.
- **Applicability check:** not applicable (no data).

### 1. Ingest LAS, CSV and drilling reports

- **Inputs:** TCOM LAS, mud log LAS, survey XLSX, rig CSV, daily reports ZIP, Kansas LAS.
- **Constraints:** read units, depth reference and null from the header; never guess.
- **Acceptance test:** load the TCOM LAS. The Assistant reports 11,894 samples, depth 5,000.5-10,947 ft MD from KB, and each curve with its unit (GR_TMG gAPI, TBIT10-TBIT90 ohm.m, DTCO_MH us/ft). Load the Kansas LAS: it reports the depth reference as "unknown" and GR as "no unit". Load the Pason ZIP: it warns that the header says "Well Stimulation", county Millard, and asks the user to confirm.
- **Applicability check:** the file's well name and location are compared with the active well; mismatches warn.

### 2. Engineering QC

- **Inputs:** any ingested LAS or CSV.
- **Constraints:** rule-based, no model; every finding names the curve, interval and rule.
- **Acceptance test:** on the TCOM LAS the QC reports (a) TBIT10 at the 1,950 ohm.m ceiling in about 78% of samples, (b) no density curve (no RHOB, RHOZ or PEF), (c) the interval above about 5,110 ft MD as inside casing. On the Kansas LAS it reports 40 null GR samples, 1,662 null CD samples, GR with no unit and unknown depth reference. A QC result of "no findings" on either file is a failure.
- **Applicability check:** findings are tagged with the rock type and tool, so a sedimentary-section rule is not applied to the granite section.

### 3. Visualize well logs and operational data

- **Inputs:** ingested logs and rig time data.
- **Constraints:** depth increases downward; resistivity on a log scale; no null is drawn.
- **Acceptance test:** open the TCOM LAS. Depth increases downward, every track shows its curve unit, the depth label shows "ft MD, KB", TBIT10 to TBIT90 are on a log axis with a marked line at 1,950 ohm.m, and the Kansas LAS shows breaks (not lines) where CD is null.
- **Applicability check:** not applicable (display only).

### 4. Identify anomalies

- **Inputs:** rig time data (10 s CSV with confirmed units), mud log.
- **Constraints:** every flag shows channel, time or depth, the rule and the data behind it; alarm rate must be usable (learner sets, for example at most one alarm per hour of drilling outside connections).
- **Acceptance test:** the user picks a day from the daily reports in which an event is described. The Assistant flags that interval, and on a stretch the reports describe as routine it raises no more than the set alarm rate. A flag on a channel whose units are unknown is refused.
- **Applicability check:** thresholds record the hole section and rock they were set on.

### 5. ML predictions with uncertainty

- **Inputs:** logs from several wells (later labs); never FORGE 16A to train.
- **Constraints:** validation by well; each prediction carries an interval; each model records its training domain.
- **Acceptance test:** ask for bulk density on 16A. The Assistant either refuses because 16A is granite outside the model's training domain, or returns a value labelled "modelled, not measured" with an interval and the domain warning. It never writes a column called RHOB that looks like a measurement.
- **Applicability check:** this capability is the applicability check: it compares the well with the training domain before predicting.

### 6. Grounded question answering

- **Inputs:** daily reports, the drilling summary, logs.
- **Constraints:** every answer cites file and page or depth; if nothing supports it, the answer is "not found".
- **Acceptance test:** ask "At what depth is the 9-5/8 in casing shoe?". The answer gives 5,132 ft (driller) and 5,110 ft (logger) and cites a source for each. Ask "What was the bit's final gauge wear?" when no document says it: the answer is "not found in the sources", not a number.
- **Applicability check:** answers state which well the source belongs to.

### 7. Traceable engineering report

- **Inputs:** results of capabilities 1-6.
- **Constraints:** every number links to a source file and depth or time; units and depth reference printed.
- **Acceptance test:** generate the report for 16A. Pick any five numbers: each one leads to its file and position, and regenerating the report gives the same numbers. The report states that no density log exists.
- **Applicability check:** the report lists the models used and their training domain.

### 8. API and MCP server

- **Inputs:** the same functions as the UI.
- **Constraints:** same results as the UI; clear errors, not empty replies.
- **Acceptance test:** call the QC endpoint on the TCOM LAS: the findings equal those from test 2. Send a file that is not a LAS: the response is an error with a message naming the problem, not an empty list.
- **Applicability check:** responses include the model domain where a model is used.

### 9. Automated validation tests

- **Inputs:** the tests in this section.
- **Constraints:** each acceptance test above exists as an automated test; tests fail when they should.
- **Acceptance test:** run the suite on the repo: green. Change the TCOM header (for example the depth unit to m) on a copy: at least one test turns red. Run it against a QC that returns an empty list: the QC test turns red.
- **Applicability check:** tests include a well outside the training domain.

### 10. Deploy and monitor

- **Inputs:** the deployed Assistant.
- **Constraints:** version and data licence visible; no confidential data.
- **Acceptance test:** after deploy, run tests 1, 2 and 3 against the public URL: same results as local. A health check responds, and a logged failure (for example a bad file) appears in the monitoring view.
- **Applicability check:** monitoring records the share of requests for wells outside the training domain.
