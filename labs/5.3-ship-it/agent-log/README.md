# Agent Log · Lab 5.3

Step 8: how this lab was built with the reference agent.

| File | Contents | Status |
|---|---|---|
| `spec.md` | The spec the agent was given | to record |
| `prompts.md` | Every prompt, in order | to record |
| `transcript.md` | The session, with tool calls and outputs | to record |
| `diffs/` | The changes the agent made | to record |

Recorded with one reference agent and labelled as such. The lab can be completed with any agent that reads `AGENTS.md`.

Where the numbers come from:

- Drift numbers (FORCE 2020 domain, held-out wells, FORGE 16A): `uv run --project assistant python site/scripts/lab5_3_drift_numbers.py` (seed 42, 12 training wells, 3 held out).
- Image size (332 MB), non-root user (uid 1000), `healthy` status, 413 on a 22 MB upload, 415 on a non-LAS file: `docker build` and `docker run` of `assistant/Dockerfile` with Docker 29.1.3 on 5 Dec 2026.
- The leaked-token image in `critique.json`: the Dockerfile of turn t3 built in a scratch folder with an invented token, then `docker run --rm IMAGE env`, `docker history --no-trunc IMAGE` and `ls -a /app`; `audit_image.py` failed it on the env variable, the history line, `/app/.env`, the root user and the missing HEALTHCHECK.
- Tests: `cd assistant && uv run --frozen pytest -q` (68 passed).
