# Cement bond data spike (lab 6.2 "Read the cement bond")

Date: 2026-12-05. Every fact below comes from reading the files (LAS headers, dlisio listings, the vendor PDF text). Manifest ids: `forge16a-cbl-wireline`, `forge16b-intcasing-cbl`.

## Sources and licence

| File | Size | sha256 | Licence (checked on page) |
|---|---|---|---|
| GDR 1292 `16A(78)_32 CBL Wireline.zip` | 8,927,580 B | `0c4c60aea46f270251db58836b888900d3e11244da6573b26cdd3f7720202d50` | CC BY 4.0 (gdr.openei.org/submissions/1292 JSON-LD `license`; catalog.data.gov page links CC BY 4.0) |
| GDR 1531 `11.5 inch intermediate casing.zip` (listed as "Intermediate Casing Logs.zip", 467.7 MB) | 490,418,682 B | `b38d6ccd61f2f3bf959a2c36722b4421010440e9b9e41ddd359e266e8a9f912f` | CC BY 4.0 (gdr.openei.org/submissions/1531: "Creative Commons Attribution 4.0") |

Skipped: GDR 1531 `Wireline Data.zip` (5.14 GB, over the 1 GB limit). NETL EDX MCP 34-1 not needed: FORGE 16B has VDL.

## FORGE 16A(78)-32 CBL (16 Aug 2021)

Files: one PDF (9.1 MB, vendor print) and two LAS 2.0 (Main 81.5-10740 ft, DownLog 7000-10718.5 ft), step 0.5 ft, NULL -999.25, LMF KB (APD 32 ft above GL).
Curves: `DEPT .F`, `CBL .MV`, `TT .US`, `GR_STGC .GAPI`, `TENS .LBF`, `MTEM .DEGF`. No VDL, no waveform, no CCL, no caliper, no ultrasonic. Main CBL valid 104-10686.5 ft, but with nonphysical values (CBL -212.6 to 196.4 mV, TT down to -4847 us): a QC lesson, not a bond lesson. Not extracted.

## FORGE 16B(78)-32, 11.75 in intermediate casing (08 May 2023)

Archive content: DLIS `IBC-CBL_MainPass_rev1.dlis` (719.9 MB), LAS `IBC-CBL_MainPass_rev1_LAS.las` (1.9 MB, USIT curves only: GR_EDTC, AIAV, U-USIT_UFAV, U-USIT_UFAK[36], CCLU, IRAV/IRMN/IRMX, THAV/THMN/THMX, UFLG[0], USLGCR, USLGLR; -31 to 4845.5 ft, 0.5 ft, NULL -999.25, LMF KB, APD 30.5 ft), and five PDFs (Casing, Cement, Cement-CBL, CBL, VDLWIDE) that are vendor prints with header, parameter listing and calibration text; plots only, no extra data.

Casing record (CBL PDF): 16 in casing 0-1100 ft, 11.75 in 65 lbm/ft casing 0-4839 ft in 14.75 in hole to 4980 ft. Fresh water in casing, fluid level 8 ft. Cement 14 lbm/gal, 549 bbl. Free-pipe reference CBRA 47 mV, CBL gate 42 us, ZTCM (cement AI threshold) 2.6 Mrayl.

DLIS frames (dlisio): depth index TDEP in 0.1 in, logged up.
- `60B` (0.5 ft, -31.5 to 4845.5 ft, 498 channels): CBL mV, TT us, GR_EDTC gAPI, CCLU in, AIAV Mrayl; azimuthal USIT images AIBK [72] Mrayl, AI_MICRO_DEBONDING_IMAGE [72], AWBK [72] dB, TTBK [72] us, ERBK/IRBK/THBK [72] in, U-USIT_UFAK [36] dB/m, U-USIT_USLG/UPRS/UPRL/UPRG [36] (solid/liquid/gas); raw ultrasonic waveforms U001-U072 [120], UN/UF001-036 [160].
- `30B` (0.25 ft, -11.5 to 4817.5 ft, 53 channels): **VDL [256]**, WF1/WF2 [256] (int16, no unit), SWFA1/SWFA2 [6,256], CBL helpers DCBL, SCBL, NCBL, TT1, TT2, DBI.
- `10B`, `20B`: tension/speed, high-res GR.
- VDL has no time axis object. Parameter DSIN "Digitizer Sample Interval" = 10 us; samples 0-3 are -999 in every row. Assumed t = 10 us x index (WF1 first break near index 43 = 430 us vs TT1 ~440 us). Vendor print VDL track: 200-1200 us. Not caliper: there is no open-hole caliper, but IRAV/IRMN/IRMX give casing internal radius.

## Extracted (site/scripts/lab6_2_cement_extract.py)

| File | Contract | Size | Decimation |
|---|---|---|---|
| `cbl_tracks.json` | log-track-viewer | 353,350 B | none, 0.5 ft (9679 rows, 0-4839 ft) |
| `vdl.json` | waterfall | 817,207 B | every 8th depth (2 ft), 200-1200 us (101 samples), % of int16 full scale |
| `usit_ai.json` | waterfall | 740,876 B | every 4th depth (2 ft), 72 x 5 deg bins, 0.1 Mrayl |

Depth: m MD from KB, converted from ft (x 0.3048); source unit kept in metadata.

## What the logs show (honest reading)

- CBL amplitude sits at 38-48 mV (250 ft medians) over the whole 11.75 in string, close to the 47 mV free-pipe reference. On the CBL alone the whole string reads as free pipe or poor bond.
- USIT acoustic impedance says otherwise below about 950 ft: AIAV 3.7-4.9 Mrayl from 950 to 3500 ft, 72-91 % of AIBK cells above 2.6 Mrayl; 2.5-2.9 Mrayl and only 39-51 % above threshold from 3500 to 4500 ft; 3.4-4.0 Mrayl and 69-87 % near the shoe (4500-4839 ft).
- Top of solid behind casing (USIT): AIAV below 0.4 Mrayl (liquid or gas) above 450 ft, 1.6-2.3 Mrayl from 500 to 750 ft, about 2.6-2.7 from 750 to 950 ft, above 3.5 from 950 ft. So the apparent top of cement is 500-950 ft, inside the 16 in casing (shoe 1100 ft), so above 1100 ft this is the annulus between two casings.
- Signature: CBL drops below 10 mV at single points about every 40 ft (e.g. 678, 717, 756, 797 ft): collars, the classic free-pipe collar chevrons. Near surface (0-34 ft) CBL is about 0 mV.
- CBL high while ultrasonic impedance says solid is the textbook microannulus pattern (a CBL run without pressure on the casing). The files do not state a pressure pass, so this is a hypothesis for the lesson to raise, not a finding.
- TT is flat at 383-384 us: no cycle skipping, no tool eccentering signal in TT.

## Not possible with this real data

- A good-bond CBL (< 10 mV over an interval) contrasted with free pipe in the same well: not present.
- A depth-oriented (high side / north) cement map: AIBK carries no orientation reference; RB is in the file but orientation was not applied.
- An exact VDL time axis from metadata (it is inferred from DSIN).
- An open-hole caliper (only casing internal radius).
