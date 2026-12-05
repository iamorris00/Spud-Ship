# Hand-checked defects · Lab 2.1 worksheet

> **ES:** Esta hoja es la "respuesta esperada" del criterio de aceptación: la herramienta de QC debe reproducir estos defectos en los cinco archivos, y ningún archivo puede cambiar. Las profundidades van en la unidad del archivo y en metros (1 ft = 0.3048 m). Marca cada fila con lo que reportó tu herramienta.

The acceptance criterion: **the QC tool reproduces this hand-checked list of defects on five files and never modifies the data it reads.**

Every row below was checked by hand with `lasio` on 5 Dec 2026 (header read, null runs counted, depth steps diffed, values at the limits counted). Depths are given in the file's own unit and in metres. Fill in the last column with what your tool reported, then answer the questions at the end.

## The five files

| # | File | Get it | Size |
|---|---|---|---|
| 1 | `1032645681.las` (KGS Prouse 'L' 1-35, Kansas) | in this repo: `data/samples/kgs/1032645681.las` | 175 KB |
| 2 | `1032645681_truncated.las` (file 1, cut off mid-row) | made by the command below | about 100 KB |
| 3 | `A1008700.01_University_of_Utah_Forge_R08_L001Up_TB_TCOM.las` (FORGE 16A open hole) | `uv run python data/fetch.py forge16a-tcom-las` | 2.2 MB |
| 4 | `16A(78)-32 Final mud log.las` (FORGE 16A mud log) | `uv run python data/fetch.py forge16a-mudlog-las` | 0.6 MB |
| 5 | `UnivUtah_Forge-16A-78-32_Spectral.las` (FORGE 16A spectral GR) | `uv run python data/fetch.py forge16a-spectral-las` | 5.3 MB |

Put all five in one folder, `qc5/`, from the repo root. `uv run python data/fetch.py --path <id>` prints where each download went; copy it from there. Make file 2 like this (it keeps the first 1,600 lines and half of line 1,601, like an interrupted copy):

```bash
mkdir -p qc5
cp data/samples/kgs/1032645681.las qc5/
uv run python -c "L = open('data/samples/kgs/1032645681.las').readlines(); open('qc5/1032645681_truncated.las', 'w').write(''.join(L[:1600]) + L[1600][:30])"
```

Before you run any QC, record a checksum of every file. Run the same line again at the end: nothing may change.

```bash
uv run python -c "import hashlib, pathlib; [print(hashlib.sha256(p.read_bytes()).hexdigest()[:16], p.name) for p in sorted(pathlib.Path('qc5').glob('*.las'))]"
```

## Expected defects

### File 1 · `1032645681.las` (3400–4720 ft = 1036.32–1438.66 m, 0.5 ft step)

| Defect | Curve | Interval (ft) | Interval (m) | Evidence | Your tool |
|---|---|---|---|---|---|
| Null run (1,662 samples), at the top of the log | CD | 3400.0–4230.5 | 1036.32–1289.46 | `-999.25` in every row; header `NULL. -999.2500` | |
| Null run (40 samples), at the bottom | GR | 4700.5–4720.0 | 1432.71–1438.66 | `-999.25` in every row | |
| Missing unit | GR | whole file | whole file | `GR  .   : Gamma Ray` (nothing after the dot) | |
| Unknown depth reference | DEPT | whole file | whole file | `PDAT. UNK`, `EPD.FT 0.0000`; no LMF/DMF | |
| Flatline (10 samples), the last 10 rows | CN | 4715.5–4720.0 | 1437.28–1438.66 | value `29.7156` repeated in every row; often a tool pulled off bottom or padded data | |

### File 2 · `1032645681_truncated.las`

| Defect | Curve | Interval (ft) | Interval (m) | Evidence | Your tool |
|---|---|---|---|---|---|
| File cannot be parsed: the data section ends mid-row | all | after 4160.5 | after 1268.12 | `lasio`: `ValueError: Cannot reshape ~A data size (6086,) into 4 columns` | |

The expected answer is an error, not a findings table. A tool that reports this file "clean" fails the lab.

### File 3 · FORGE 16A TCOM (5000.5–10947 ft = 1524.15–3336.65 m MD from KB, 0.5 ft step)

| Defect | Curve | Interval (ft) | Interval (m) | Evidence | Your tool |
|---|---|---|---|---|---|
| Saturated at the tool ceiling | TBIT10 | 78.1% of samples | 78.1% of samples | 9,286 of 11,894 values are exactly `1950` OHMM | |
| Touches the same ceiling | TBIT20, TBIT30, TBIT60, TBIT90 | 1.2–2.4% of samples | 1.2–2.4% of samples | max = `1950` OHMM in each | |
| Cased hole, not formation (context: not detectable from the file alone) | all | 5000.5–5110 | 1524.15–1557.53 | logger casing shoe at 5110 ft (`data/INVENTORY.md`) | |

No nulls in this file. Depth reference is stated: `LMF. KB`, `EKB 5435.5 F`. A tool that reports nulls or an unknown reference here is wrong.

### File 4 · FORGE 16A mud log (130–10987 ft = 39.62–3348.84 m, 1 ft step)

| Defect | Curve | Interval (ft) | Interval (m) | Evidence | Your tool |
|---|---|---|---|---|---|
| Missing unit | MUDL_CO2, MUDL_TEMPIN, MUDL_TEMPOUT | whole file | whole file | empty unit in `~Curve` | |
| Unknown depth reference | DEPTH | whole file | whole file | `DMF` empty, `EKB` empty | |
| Impossible value (spike) | MUDL_WOB | 587 | 178.92 | `-1368` (1000 lbm); neighbours are near 0 | |
| Negative weight on bit | MUDL_WOB | 176–202 (and single samples at 273, 368–369, 389, 9121) | 53.64–61.57 | 21 negative samples, mostly `-11` | |

### File 5 · FORGE 16A spectral GR (-52 to 10796.5 ft = -15.85 to 3290.77 m MD from KB, 0.5 ft step)

| Defect | Curve | Interval (ft) | Interval (m) | Evidence | Your tool |
|---|---|---|---|---|---|
| Depth not increasing: repeated depths | DEPT | -27, -13.5, -6.5, -3.0 | -8.23, -4.11, -1.98, -0.91 | each depth appears twice; 4 steps of 0 ft | |
| Irregular step | DEPT | -29 to -3.0 | -8.84 to -0.91 | 4 steps of 1.0 ft instead of 0.5 | |
| Null run (17 samples) | GR_EDTC | -52.0 to -44.0 | -15.85 to -13.41 | `-999.25` | |
| Null run (34 samples) | HSGR, HCGR, HFK, HTHO, HURA | -52.0 to -35.5 | -15.85 to -10.82 | `-999.25` | |
| All null | ECCE | whole file | whole file | every value `-999.25` | |
| Flatline (constant zero) | DCAL, ED, ND | whole file | whole file | every value `0` | |
| Physically impossible negative concentrations | HURA (2,217 samples), HTHO (23), HFK (6) | scattered | scattered | e.g. HURA min `-3.756` PPM | |
| Garbled unit | EPD (parameter) | header | header | `EPD  .C3  5403.500000` (should be a length) | |

Negative depths are above the depth datum (KB). Logs above about 5110 ft are through casing.

## Spikes you confirm by eye

The rolling median/MAD spike check depends on its window and threshold. The rows above list only spikes checked by hand. Add any other spike your tool flags here, open it in the log viewer, and mark it **real** (a thin bed, a casing collar) or **artefact**:

| File | Curve | Interval (m) | Tool's evidence | Real or artefact? |
|---|---|---|---|---|
| | | | | |

## Questions

1. Which rows did your tool miss? For each, is it a missing check or a threshold choice?
2. Which findings did your tool add that are not on this list? Are they defects, or noise?
3. Did any checksum change? (It must not.)
