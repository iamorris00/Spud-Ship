# Agent Log · Lab 5.2

Step 8: how this lab was built with the reference agent.

| File | Contents | Status |
|---|---|---|
| `spec.md` | The spec the agent was given | to record |
| `prompts.md` | Every prompt, in order | to record |
| `transcript.md` | The session, with tool calls and outputs | to record |
| `diffs/` | The changes the agent made | to record |

Recorded with one reference agent and labelled as such. The lab can be completed with any agent that reads `AGENTS.md`.

Every number in the lesson, `critique.json` and `quiz.yaml` comes from `site/scripts/lab5_2_prepare.py` run on the 651 real 3W instances of classes 0, 1, 2, 5, 6 and 8 (`uv run --with pandas --with pyarrow --with huggingface_hub python -I site/scripts/lab5_2_prepare.py`). The reference solution is `assistant/src/spudship_assistant/events.py` with `assistant/tests/test_events.py`.
