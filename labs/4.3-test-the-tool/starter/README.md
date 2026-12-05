# Starter · Lab 4.3

You test the Assistant you already have: `read_las` and `run_qc` from lab 2.1.

1. In your Assistant repository, copy:
   - `plant_defect.py` to the repository root
   - `tests/` to `tests/`
   - the sample LAS file to `tests/fixtures/well.las`: from this repo `data/samples/kgs/1032645681.las`, or `uv run python data/fetch.py kgs-prouse-l1-35`
   - `ci/qc-tests.yml` to `.github/workflows/qc-tests.yml`
2. Fix the import line at the top of each test file so it points at your modules.
3. `uv add --dev pytest`, then `uv run pytest -q`. Every test with `TODO(human)` fails on purpose: an unwritten test is red, not green.
4. Write each assertion. For each test, plant the defect named in its docstring and confirm it goes red:
   - data defects: `uv run python plant_defect.py tests/fixtures/well.las negative-gr scratch.las` (also `flipped-depth`, `unit-removed`). The tests call it for you through the `planted` fixture.
   - code defects: break one line on a scratch branch, run the tests, then `git checkout .` to undo.
5. Push. The workflow runs the suite on every push.
6. Start a fresh agent session with `REVIEW_PROMPT.md` and compare its report with what your tests caught.

The read/QC names used in the templates (`log.curves[name].values`, `.unit`, `Finding.check`, `.curve`, `.count`, `.top_m`, `.base_m`) follow the reference Assistant. If yours differ, change the tests, not the spec.

The fixture is a real Kansas well (Prouse 'L' 1-35, 3400–4720 ft). GR has **no unit** in the header and reads up to 302: a real reading, not a defect. PDAT is `UNK`, so the depth reference is unknown.

Source: Kansas Geological Survey. "The source of this material is the Kansas Geological Survey website at http://www.kgs.ku.edu/. All Rights Reserved." Free use and redistribution with citation (https://www.kgs.ku.edu/General/copyright.html).
