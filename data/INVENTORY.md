# Wave-1 data inventory

Checked 5 Dec 2026. Sizes are in bytes, taken from HTTP `Content-Length` (HEAD), the Zenodo API, or the
ZIP central directory (read with HTTP Range requests, so the big archives were never downloaded).
Files marked **inspected** were opened (all < 200 MB). Everything else is described from the
publisher's metadata or the archive index. Machine-readable entries live in `manifest.yaml`.

## 1. Utah FORGE 16A(78)-32

The data.gov page in the brief (`catalog.data.gov/dataset/utah-forge-well-16a78-32-drilling-data-868c2`)
returns "Page not found", and the CKAN API (`/api/3/action/package_show`) returns 404. The data.gov record
mirrors GDR submission 1283 (DOI 10.15121/1776602), so the inventory below comes from the Geothermal Data
Repository (GDR) pages. All three submissions are **CC BY 4.0** (from the GDR JSON-LD `license` field).

Well facts (from the logs and GDR text): KB elevation 5435.5 ft (1656.7 m), GL 5403.5 ft (1647.0 m), KB 32 ft
above GL; vertical to about 4,700 ft, inclined at 65 deg below about 6,000 ft MD; TD 10,987 ft MD (3348.8 m),
8,559 ft TVD (2608.8 m). 9-5/8 in casing shoe at 5,132 ft (driller) / 5,110 ft (logger); 8.75 in open hole below.
Sediments above about 4,700 ft, granite below.

### 1a. GDR 1292 "Well 16A(78)-32 Logs" (https://gdr.openei.org/submissions/1292, DOI 10.15121/1777912), 7 files, 10.0 GB

| File | Format | Bytes | Holds |
|---|---|---:|---|
| 16A(78)_32 CBL Wireline.zip | ZIP: 1 PDF + 2 LAS | 8,927,580 | Trip 7 cement bond log, 16 Aug 2021 (CBL, mud temperature, GR) |
| 16A(78)-32 Mud Log Final 130-10987'.pdf | PDF | 20,360,859 | Graphic mud log: lithology, minerals, drill rate, gas, temperature |
| Forge 16A(78)-32 Sanvean Log.zip | ZIP of 14 BHA run ZIPs + manual | 1,114,366,447 | At-bit drilling dynamics (ROP, torque, RPM, shock, bit-box temperature) as CSV/PDF; part is password-protected for a vendor viewer |
| 16A(78)-32 Schlumberger.zip | ZIP, 88 entries | 6,805,024,840 | All Schlumberger wireline: see 1b |
| UnivUtah_Forge-16A-78-32_Spectral.las | LAS 2.0 | 5,282,127 | **Inspected.** HNGS spectral GR (HSGR, HCGR, K, Th, U), GR_EDTC, deviation, azimuth, tension. -52 to 10,796.5 ft MD, 0.5 ft, KB |
| FORGE 16A 78-32 ThrubitDipole_Aniso_analysis_result_6000-10942_ft.zip | ZIP: 1 DLIS | 1,266,444,007 | Dipole sonic anisotropy result, DLIS 1,476,724,412 bytes unpacked (not inspected) |
| Forge 16A78-32 processed Anisotropy.zip | ZIP: 2 DLIS, 2 LAS, 2 PDF | 1,529,265,257 | Fast/slow shear anisotropy 5,000-6,000 ft and 6,000-10,942 ft (LAS 540,829 and 3,459,396 bytes) |

### 1b. Inside `16A(78)-32 Schlumberger.zip` (central directory; LAS members were extracted and inspected)

All LAS: depth `DEPT`/`MD`/`TDEP` in **ft**, **MD**, logging and drilling measured from **KB** (LMF/DMF = KB, APD 32 ft above GL), null -999.25.

| Member (LAS unless noted) | Bytes unpacked | Interval (ft MD) | Curves |
|---|---:|---|---|
| Wireline Field Data/A1008700.01_..._R08_L001Up_TB_TCOM.las (**open hole**, 26 Dec 2020) | 2,160,162 | 5,000.5-10,947 | GR_TMG, TBIT10/20/30/60/90 (array induction, OHMM), ATCO90, TNPH (+ DOL/LIM/SAN, %), DTCO_MH (US/F), RMUD |
| Wireline Field Data/..._R15_L001Up_TBEI_TMG_TBCCL_depth.las | 1,448,196 | 1,891-10,892 | DEVI, ED, ND, RB, tension (depth control) |
| Wireline Field Data/Forge 16A 78-32 TBEI image log with calibrated caliper arms.las | 2,089,067 | 5,134-10,892 | GR_TMG, 3-arm calipers (C1_13...RC3_24) |
| ...TBEI image log ..._DLIS.dlis | 2,116,450,512 | | Image log (not inspected) |
| Wireline Field Data/UnivUtah_FORGE_16A_78_-32_R1A_ASLT-IBC_Main/Repeat/HiRes_REV1-3.las (10 files) | 167,022-3,048,126 | 200.5-5,084.5 | Cased hole (IRAV 3.9-4.6 in = inside 9-5/8 in casing): CBL, BI, DT/DTCO, GR_EDTC, casing thickness/radius |
| Wireline Field Data/..._R1B_PBMS_Temperature_REV1.las | 1,332,969 | 200.5-5,106 | GR, temperature, pressure, mud density |
| Wireline Field Data/..._R2A/R3A/R4 USIT/USI *.las (8 files) | 59,079-3,099,898 | -8 to 5,175.5 | Casing integrity: GR_EDTC, internal radius, thickness |
| Wireline Field Data/..._R2B/R3B/R4 UBI *.las (8 files) | 183,678-793,485 | 5,035.5-8,526.5 | Ultrasonic imager support curves: GR_EDTC, deviation, azimuth |
| Wireline/UniversityofUtah_..._Trip6_CBL_Main_1Mar21_LAS.las | 1,623,484 | 36-8,728 | CBL, DT, GR_STGC, MTEM |
| Processed Deliverables/..._ThrubitDipole_PNS_result_5000-10940ft.las | 1,718,599 | 5,000-10,940 | DTCO, DTSH (shear), PR, VPVS, TNPH, DPHI, SPHI, GR_TMG, calipers |
| Processed Deliverables/..._ThrubitDipole_Aniso_analysis_result_6000-10942ft_las.las | 3,459,396 | 6,000-10,942 | DTCO, DTSH fast/slow, anisotropy, TNPH, DPHI, RHOB_Gardner (synthetic), TVD |
| Processed Deliverables/..._ThrubitDipole_IsoMechPro_result_6000-10942ft.las | 2,738,052 | 6,000-10,942 | TBIT10-90, TNPH, DPHI, GR, dynamic/static moduli, UCS, stress gradients |
| Processed Deliverables/..._ThrubitDipole_SonicFracture_result_6000-10942ft_las.las | 2,313,428 | 6,000-10,942 | DTCO, DTSH, DTST, RHOB_model (modelled), fracture indicators |
| Processed Deliverables/..._TBFMI_Interpretation_5040-10870ft_*.las (4 files) | 34,101-706,036 | 1,974-10,892 | FMI fracture counts, P10/P21/P32, manual dips |
| Everything else: DLIS (anisotropy 1.48 GB; UBI HF/LF 595/524 MB; USIT 5.4 MB), XML (387 MB speed-corrected UBI), ZIP (1.53 GB processed FMI image), .zipx field prints, PDF prints and reports (incl. an 8.75 in resistivity print), 3 XLS burst calculations | up to 2,116,450,512 | | Not inspected (over 200 MB or not log data) |

### 1c. GDR 1283 "Well 16A(78)-32 Drilling Data" (https://gdr.openei.org/submissions/1283, DOI 10.15121/1776602), 15 listed files, 2.57 GB

| File | Format | Bytes | Holds |
|---|---|---:|---|
| 16A(78)-32_Daily_Reports.zip ("Complete Set") | ZIP: 184 PDF + 1 XLSX | 13,946,322 | Daily drilling and completion reports |
| 2021-well-16a78-32-daily-reports.zip | ZIP: 83 PDF | 6,508,202 | Earlier subset of the same reports |
| 16A(78)-32_time_data_10s_intervals.csv | CSV | 118,580,131 | Rig time data: block position, WOB, hookload, ROP, RPM, torque, flow, pressures, pits, gas, MWD gamma, phase-shift resistivity (2 MHz / 400 kHz, 18 in), inclination, azimuth, depth. No units row |
| 16A(78)-32_time_data_1s_intervals.csv | CSV | 1,245,123,633 | Same channels at 1 s |
| 16A(78)-32_time_data_10s_intervals_standard.csv | CSV | 125,686,671 | "Drilling Data Standard" copy: renamed channels plus a units row (ft, klbs, psi, deg F...) |
| 16A(78)-32_time_data_1s_intervals_standard.csv | CSV | 1,224,542,263 | Same at 1 s |
| 16A(78)-32 Final mud log.las | LAS 2.0 | 641,626 | **Inspected.** Horizon mud log, 130-10,987 ft, 1 ft: ROP, WOB, CO2, mud temp in/out, pump pressure, SPM 1-3, flow in/out, gain/loss, RPM, torque, pit volume. Several units missing |
| 16A(78)-32_Pason_Data.zip | ZIP: LAS 161,359,441 unpacked + PDF | 7,007,784 | Pason time-indexed LAS (Unix time). Header says "16A(78)-32 Well Stimulation", county Millard: check before use |
| 16A(78)-32 PVA.pdf (listed twice) | PDF | 446,242 | Planned vs actual trajectory and survey report |
| 16A(78)-32 Survey.xlsx (listed twice) | XLSX | 48,839 | **Inspected.** Directional survey: MD, inclination, azimuth, TVD, N/S, E/W, DLS (ft) |
| Composite-C (1).pdf | PDF | 192,749 | Summary of daily operations |
| U OF U WELL No. FORGE 16A (78)-32 SURVEY FINAL.pdf | PDF | 103,444 | Wellhead survey: lat/long, elevation |
| Rig Photos.zip | ZIP: 8 JPG/PNG | 16,507,789 | Rig photos |

### 1d. GDR 1296 "Summary of Drilling Activities" (https://gdr.openei.org/submissions/1296), CC BY 4.0

| File | Format | Bytes | Holds |
|---|---|---:|---|
| Drilling Summary Well 16A(78)-32.pdf | PDF | 10,992,572 | 74-page drilling summary, lessons learned per section |

### 1e. Open item 6: is there enough open-hole log coverage on 16A?

**Yes for GR, resistivity, neutron and sonic, and only in the open-hole granite section. There is no measured bulk density.**

- **Open hole (8.75 in section): one ThruBit combo run (TCOM LAS).** GR (GR_TMG, gAPI), array induction resistivity at 5 depths (TBIT10-90, ohm.m), thermal neutron (TNPH, %, limestone matrix), compressional sonic (DTCO_MH, us/ft). Logged 5,000.5-10,947 ft MD = 1,524.2-3,336.7 m MD, 0.5 ft step, **depth reference KB (MD, ft)**. Readings above the logger casing shoe at 5,110 ft (1,557.5 m) are inside casing, so the usable open-hole interval is about 5,110-10,947 ft (1,557.5-3,336.7 m) MD, about 5,837 ft (1,779 m). No nulls in the file.
- **Supporting curves:** dipole shear (DTSH), Poisson's ratio, Vp/Vs 5,000-10,940 ft; spectral GR (K, Th, U) -52 to 10,796.5 ft (through casing above 5,110 ft); FMI dips and fracture density 5,134-10,870 ft; calipers 5,134-10,892 ft; TVD in the anisotropy LAS.
- **Gaps:** no RHOB/RHOZ or PEF in any LAS. Only DPHI (density porosity) appears in processed results, and RHOB_Gardner / RHOB_model are modelled from sonic. The TCOM header has a matrix-density parameter (MDEN) and processed files carry DPHI, so raw density may exist in the DLIS files (not inspected, over 1 GB) or was never exported. TBIT10 sits at the 1,950 ohm.m ceiling in 78% of samples; TBIT20-90 hit it in 1-2.5%. The sedimentary section above about 5,110 ft has only cased-hole GR and sonic. Rig time data adds time-indexed MWD gamma and phase-shift resistivity while drilling.

## 2. FORCE 2020 (https://zenodo.org/records/4351156, DOI 10.5281/zenodo.4351156)

CC BY 4.0 (Zenodo metadata); the record says the original logs come from the Norwegian government under NLOD 2.0.
Sizes and md5 from the Zenodo API. Well 15/9-13 is not a Volve well. Its LAS was extracted from the ZIP and inspected.

| File | Format | Bytes | Holds |
|---|---|---:|---|
| LAS_files_Force_2020_all_wells_train_test_blind_hidden_final.zip | ZIP: 118 LAS | 169,785,172 | One LAS per well (train, test, blind, hidden). 15/9-13 sample: 5.9 MB, DEPT in **m MD**, 0.152 m step, null -999.25; curves CALI, RDEP, RMED, RSHA, RXO, SP, DTC, NPHI, PEF, GR, RHOB, DRHO, ROP, MUDWEIGHT, DEPTH_MD, x/y/z_loc, FORCE_2020_LITHOFACIES_LITHOLOGY and _CONFIDENCE. Depth reference is not stated in the LAS; z_loc is negative (TVD below MSL, inferred) |
| NPD_Casing_depth_most_wells.xlsx | XLSX | 27,080 | Casing depths per well |
| NPD_Lithostratigraphy_groups_all_wells.xlsx | XLSX | 80,797 | Group tops |
| NPD_Lithostratigraphy_member_formations_all_wells.xlsx | XLSX | 168,501 | Formation and member tops |
| lithology scoring matrix cost function.xlsx | XLSX | 14,558 | Competition penalty matrix |

The competition CSVs (train/test) and docs are in https://github.com/bolgebrygg/Force-2020-Machine-Learning-competition, which was not checked here.

## 3. KGS LAS archive (https://www.kgs.ku.edu/PRS/Scans/Log_Summary/)

Terms: https://www.kgs.ku.edu/General/copyright.html allows use, redistribution and modification. Credit is required:
"The source of this material is the Kansas Geological Survey website at http://www.kgs.ku.edu/. All Rights Reserved."
Each yearly ZIP holds one small ZIP per LAS file. Sizes come from HEAD.

| File | Bytes | Files (KGS page) |
|---|---:|---|
| 2026.zip (through 30 Sep 2026) | 190,489,511 | 374 |
| 2025.zip | 638,335,984 | 2,715 |
| 2024.zip | 852,819,087 | 3,810 |
| 2023.zip | 339,959,999 | 708 |
| 2022.zip | 151,953,616 | 266 |
| 2021.zip | 339,071,464 | 592 |
| 2020.zip | 308,227,585 | 539 |
| 2019.zip | 292,676,204 | 546 |
| 2018.zip | 175,460,482 | 356 |
| 2017.zip | 465,516,189 | 894 |
| 2016.zip | 1,024,437,574 | 2,283 |
| 2015.zip | 864,418,873 | 2,082 |
| 2014.zip | 1,169,365,644 | 3,231 |
| 2013.zip | 819,710,626 | 2,330 |
| 2012.zip | 677,598,421 | 2,263 |
| 2006_2011.zip | 425,479,759 | 2,360 |
| 2001_2005.zip | 44,727,461 | 1,498 (central directory: 1,498 per-file ZIPs, about 1 KB-1.4 MB each) |
| 1999.zip | 166,806,909 | 2,061 |
| Ora_Archive/ks_las_files.zip (index) | 1,373,421 | ks_las_files.txt: KGS_ID, lat/long, location, operator, lease, API, elevation and reference, depth range, URL (29,317 rows) |

The per-file URLs in the index (`https://www.kgs.ku.edu/b_1/WebDocs/WellLogs/...`) returned 404 when tested, so `fetch.py`
reads single files out of the yearly ZIPs with Range requests.

Sample picked for lab 0.1: `2001_2005/1032645681.zip` → `1032645681.las` (Prouse 'L' 1-35, Harper Co., 175,107 bytes).
It contains GR, CN and CD, with real -999.25 runs (CD 3,400-4,230.5 ft; GR 4,700.5-4,720 ft), a GR with no unit, and no
depth reference in the header. See `samples/kgs/SOURCE.md`.

## 4. Web sample choice

`samples/web/forge-16a78-32/logs.json` is built from the FORGE 16A TCOM LAS. FORGE 16A has real open-hole logs
(GR, resistivity, neutron, sonic over about 1,780 m), it is the Assistant's well, and it is CC BY 4.0. The KGS well was the
fallback. Depth is converted to metres MD from KB and every 3rd sample is kept (11,894 → 3,965). Curves are GR_TMG, TBIT20,
TBIT90, TNPH and DTCO_MH. The file is 201 KB.
