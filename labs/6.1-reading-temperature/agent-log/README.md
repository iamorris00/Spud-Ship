# Agent Log · Lab 6.1

Step 8: how this lab was built with the reference agent.

| File | Contents | Status |
|---|---|---|
| `spec.md` | The spec the agent was given | to record |
| `prompts.md` | Every prompt, in order | to record |
| `transcript.md` | The session, with tool calls and outputs | to record |
| `diffs/` | The changes the agent made | to record |

Recorded with one reference agent and labelled as such. The lab can be completed with any agent that reads `AGENTS.md`.

Every number in the lesson, the critique and the quiz comes from two scripts, run on 5 Dec 2026:

- `site/scripts/lab6_1_fetch_forge16b_dts.py`: reads the first 79.3 h of FORGE 16B(78)-32 DTS by HTTP range (126.5 MB of a 5.17 GB archive).
- `site/scripts/lab6_1_build_waterfalls.py`: builds both waterfalls and prints the baselines, gradients and zones, using the reference solution `assistant/src/spudship_assistant/dts.py`.

The critique's code (`flow_zones.py` in `critique.json`) was run unchanged on SW-1 (seed 42); its output is pasted as recorded.
