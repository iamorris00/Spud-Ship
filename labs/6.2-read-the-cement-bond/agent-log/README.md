# Agent Log · Lab 6.2

Step 8: how this lab was built with the reference agent.

| File | Contents | Status |
|---|---|---|
| `spec.md` | The spec the agent was given | to record |
| `prompts.md` | Every prompt, in order | to record |
| `transcript.md` | The session, with tool calls and outputs | to record |
| `diffs/` | The changes the agent made | to record |

Recorded with one reference agent and labelled as such. The lab can be completed with any agent that reads `AGENTS.md`.

Where the numbers come from:

- The extracts and the 250 ft medians in the starter notes: `uv run --no-project --with dlisio --with numpy python -I site/scripts/lab6_2_cement_extract.py` on the 720 MB DLIS (findings in `data/notes/cement_bond_findings.md`).
- Collars, interval calls and the top of cement: `uv run --frozen python -m spudship_assistant.cement ../site/public/data/cement-bond` (run from `assistant/`). 117 collars, median spacing 41.5 ft (P5–P95 39.5–43.0 ft). CBL < 10 mV: 107 samples; 58 within 3 ft of a collar, 47 in the top 25 ft, 2 elsewhere (3,679 ft). Metres per call: free pipe 243.8, bonded 0, possible microannulus 701.0, possible channel 365.8, unknown 164.3. Top of cement 235 m (770 ft), between 163 and 291 m (534–954 ft).
- The interpretation track on the lesson page: `uv run --frozen python ../site/scripts/lab6_2_cement_interpret.py` (from `assistant/`).
- The critique's output (t4) is the code in turn t3 run on `cbl_tracks.json`: 55 samples under 10 mV below 25 ft, every 500 ft block "no cement". Of those 55, 53 are within 3 ft of a collar.

A caution about these calls: the thresholds (70 % and 30 % solid, BI 0.6, a 60° liquid sector, 100 ft windows) are engineering choices written in `cement.py`, not values fitted to a known answer. This well has no core, no pressure pass and no hydraulic test to check them against. Changing the window to 50 ft splits the same evidence into 36 intervals instead of 19.
