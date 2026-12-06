# Lab 7.2 example track plots

Byte-for-byte copies of the plots the Assistant's report generator wrote for lab 7.2. They are not
regenerated here: the originals, their reports and their provenance tables (input sha256, git
commit, command, UTC time, QC thresholds) live in `labs/7.2-retire-your-tool/starter/examples/`.

| File here | Original | Made by (run from `assistant/`) |
|---|---|---|
| `kgs-prouse-l1-35.tracks.png` | `1032645681.tracks.png` | `python -m spudship_assistant.report ../data/samples/kgs/1032645681.las --out ../labs/7.2-retire-your-tool/starter/examples --html` (commit 7b32858) |
| `forge-16a78-32-r08.tracks.png` | `A1008700.01_University_of_Utah_Forge_R08_L001Up_TB_TCOM.tracks.png` | `python -m spudship_assistant.report tests/fixtures/A1008700.01_University_of_Utah_Forge_R08_L001Up_TB_TCOM.las --out ../labs/7.2-retire-your-tool/starter/examples` |

The report generator is deterministic for a given input file and commit (matplotlib, no random
state), so rerunning the command on the same commit reproduces the plot.

Data:

- Prouse 'L' 1-35 (API 15-077-21395), Kansas Geological Survey LAS file, free use and redistribution with
  citation (https://www.kgs.ku.edu/General/copyright.html). "The source of this material is the Kansas
  Geological Survey website at http://www.kgs.ku.edu/. All Rights Reserved." Details in `data/samples/kgs/SOURCE.md`.
- Utah FORGE 16A(78)-32, run 8 (CC BY 4.0): Gilmour et al. 2021, https://doi.org/10.15121/1777912.
