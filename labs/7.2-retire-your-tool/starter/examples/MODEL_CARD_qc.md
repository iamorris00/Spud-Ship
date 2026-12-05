# Model card: Spud & Ship Assistant, LAS QC (`qc.py`)

*Filled example for lab 7.2. Every number below traces to a file, a commit and a command. Commit: `7b3285899efbe52a84c1c046ee621e18a9ef8b60`.*

## 1. What it is

- **Component:** `assistant/src/spudship_assistant/qc.py`, function `run_qc(log) -> list[Finding]`. Assistant version 0.1.0.
- **Type:** rule-based. **There is no trained model and no training data.** Every decision is a threshold in a named constant at the top of `qc.py`, with its reason next to it.
- **Owner:** *(role, not a person: e.g. "petrophysics tools lead")*. **Contact for questions:** *(team channel)*.
- **Read-only:** `run_qc` never changes the log it is given (`test_cli_writes_report_and_leaves_input_unchanged`, and the fixture tests check sha256 before and after).

## 2. Intended use

Flag data problems in a single LAS 2.0 or 3.0 file **before** anyone interprets it: missing or mixed depth units, depth reference or MD/TVD not stated, depth order, step and gaps, null runs, blank curve units, values outside physical bounds, tool saturation, flatlines and spikes.

**Out of scope:** interpretation (lithology, porosity, fluids); correcting or editing data; multi-well consistency; deciding whether a file is "good". A file with no findings has passed these checks only.

## 3. What it was tested on (and nothing else)

Command: `cd assistant && uv run pytest -q tests/test_qc_fixtures.py`. Hand-checked expected findings live next to each file in `assistant/tests/fixtures/`.

| File | Kind | sha256 (first 8) | Expected findings (hand-checked) |
|---|---|---|---|
| `1032645681.las`, Prouse L 1-35, Kansas (KGS) | real, LAS 2.0 | `940b3134` | 6 |
| `A1008700…TB_TCOM.las`, Utah FORGE 16A(78)-32, run 8 | real, LAS 3.0 | `65d81e34` | 16 |
| `synth_a_spikes_gap.las` | synthetic, planted defects | see `SOURCE.md` | 4 |
| `synth_b_units.las` | synthetic, planted defects | see `SOURCE.md` | 4 |
| `synth_c_order_flat.las` | synthetic, planted defects | see `SOURCE.md` | 2 |

That is **2 real wells and 3 synthetic files.** It is not a detection rate: 10 planted defects is too few to quote a recall.

**Not tested on:** FORCE 2020 North Sea wells, Volve, any LAS 1.2 file, any wrapped LAS, any file in a unit system other than ft or m depth, any well outside Kansas and Utah. Run it there only as an unvalidated tool, and read the findings yourself.

## 4. Known limits, with numbers

| Limit | Evidence (file, command) |
|---|---|
| **Small spikes are not reported.** `SPIKE_K = 30` local robust sigmas (textbook Hampel uses 3). One-sample spikes added to Prouse GR at 5 depths: +100 gAPI 0/5 reported, +200 gAPI 2/5, +400 gAPI 4/5, +800 gAPI 5/5. | `starter/examples/spike_probe.py` on `data/samples/kgs/1032645681.las` |
| **Spikes wider than 2 samples are not spikes.** `SPIKE_MAX_WIDTH = 2`: a 3-sample glitch is treated as a bed. | `qc.py`, constant and comment |
| **No bounds check when the unit is blank.** Prouse GR has no unit, so a negative GR there would not be flagged as out of bounds; you get a `missing_unit` warning instead. | `run_qc` finding 3 in `1032645681.report.md` |
| **Flatlines shorter than 10 samples are not reported.** `FLAT_MIN_RUN = 10` (1.5 m at 0.1524 m). | `qc.py`, constant and comment |
| **Nulls are the header NULL value only.** A file that pads with 0 or -9999 without declaring it gets no null findings. | `ingest.py` docstring |
| **Depth reference and MD/TVD are never inferred.** If the header does not say, QC says "not stated"; it does not guess. | `run_qc` findings 1 and 5 on Prouse |

## 5. How to check it yourself

```bash
cd assistant
uv run pytest -q                                                   # all tests
uv run python -m spudship_assistant.report ../data/samples/kgs/1032645681.las --out out
```

The report's provenance block gives the input sha256, the commit, the command and the QC thresholds. If it says the source had uncommitted changes, the commit alone does not reproduce it.

## 6. When to stop using it

- Findings change on a fixture without a matching change to the expected file.
- Someone needs it on a well type listed under "Not tested on" and there is no time to add a hand-checked fixture first.
- The owner role in section 1 is empty. Follow `DECOMMISSION_PLAN.md`.
