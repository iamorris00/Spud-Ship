# Test fixtures

Five LAS files, each with a hand-checked defect list in `<name>.expected_findings.yaml`.
The LAS files are kept byte-for-byte (see `../../.gitattributes`); tests check their sha256.

## 1032645681.las (real, Kansas Geological Survey)

Copy of `data/samples/kgs/1032645681.las` (sha256 `940b31346a219bd37b7e3d03ecfa10d5868ca50f714137db206829ef6a385737`).
Prouse 'L' 1-35, Harper County, Kansas, API 15-077-21395. Details in `data/samples/kgs/SOURCE.md`.

Terms: https://www.kgs.ku.edu/General/copyright.html (free use and redistribution with citation).
Required citation: "The source of this material is the Kansas Geological Survey website at http://www.kgs.ku.edu/. All Rights Reserved."

## A1008700.01_University_of_Utah_Forge_R08_L001Up_TB_TCOM.las (real, Utah FORGE)

Utah FORGE 16A(78)-32 open-hole ThruBit combo LAS, run 8, 26 Dec 2020 (2.1 MB,
sha256 `65d81e34ebaf02570e270cbf9f664c928fc72e054bb0294445360445eecfc25e`), unmodified.
Fetched with `uv run python data/fetch.py forge16a-tcom-las` (manifest id `forge16a-tcom-las`).

Attribution: Gilmour, B., Wooden, J., Pulka, F., Rose, B., Barker, C., & Borchardt, E. (2021).
Utah FORGE: Well 16A(78)-32 Logs [Data set]. Geothermal Data Repository. Energy and Geoscience
Institute at the University of Utah. https://doi.org/10.15121/1777912.
Licensed CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).

## synth_*.las (synthetic, MIT)

Written by `make_synthetic.py` (seeded, deterministic). The planted defects are listed in
its docstring and, independently of the QC code, in each `expected_findings.yaml`.
