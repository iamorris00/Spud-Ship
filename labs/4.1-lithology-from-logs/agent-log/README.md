# Agent Log · Lab 4.1

Step 8: how this lab was built with the reference agent.

| File | Contents | Status |
|---|---|---|
| `spec.md` | The spec the agent was given | to record |
| `prompts.md` | Every prompt, in order | to record |
| `transcript.md` | The session, with tool calls and outputs | to record |
| `diffs/` | The changes the agent made | to record |

Recorded with one reference agent and labelled as such. The lab can be completed with any agent that reads `AGENTS.md`.

Every number in the lesson, critique and quiz comes from `site/scripts/lithology_experiment.py` (30 FORCE 2020 wells, seed 42, every 5th sample, GroupKFold by well, 5 folds), which calls the reference solution `assistant/src/spudship_assistant/lithology.py`. The results are in `site/public/data/force2020-lithology/results.json`. Run:

```bash
uv run python data/fetch.py force2020-las --yes
N_WELLS=30 uv run --with pandas --with scikit-learn --with shap --with lightgbm --with lasio --with numpy python site/scripts/lithology_experiment.py
```
