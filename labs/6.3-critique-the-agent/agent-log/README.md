# Agent Log · Lab 6.3

Step 8: how this lab was built with the reference agent.

| File | Contents | Status |
|---|---|---|
| `spec.md` | The spec the agent was given | to record |
| `prompts.md` | Every prompt, in order | to record |
| `transcript.md` | The session, with tool calls and outputs | to record |
| `diffs/` | The changes the agent made | to record |
| `reviewer.md` | The reviewer agent's review, from a fresh session that did not see the build | to record |

`../critique.json` is **authored**. Turn t7 is the real output of the `report.py` shown in t3, run on `logs.parquet` (dataset `forge16a-hf-logs`); the spike labels file and the tuning output in t5 are invented. The numbers in the mistakes' answers come from `starter/check_claims.py` on both `logs.json` and `logs.parquet`.

Recorded with one reference agent and labelled as such. The lab can be completed with any agent that reads `AGENTS.md`.
