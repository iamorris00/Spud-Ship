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

- Held-out AUC, the layout and hydrophone probes and the band importance: `uv run --with scipy --with scikit-learn python -m spudship_assistant.leak_classifier Hydrophone.zip` (run from `assistant/`). Relative band features, logistic regression: random windows 0.93; layout held out BR 0.57, LO 0.92; hydrophone held out H1 0.72, H2 0.73. Absolute band levels: random 0.94; BR 0.58, LO 0.83; H1 0.64, H2 0.52. Probes: layout 95.7%, hydrophone 96.3%.
- The critique's 98.3% and "[280, 172, 711] Hz": the code in `critique.json` turn t3, run on the unzipped `Hydrophone/` folder. Training the same features on one layout and testing on the other: 0.800 (BR held out, baseline 0.800) and 0.731 (LO held out, baseline 0.800).
- The spectrograms on the lesson page: `site/scripts/leak_spectrograms.py`.

A caution about these numbers: the reference features (band shares, 4–200 Hz) were chosen after trying about a dozen feature sets on the held-out layouts and hydrophones. Choosing on the held-out groups makes those AUCs optimistic. A clean test needs recordings from a third site.
