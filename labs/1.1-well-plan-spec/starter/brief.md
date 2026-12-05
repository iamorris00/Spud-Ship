# Brief: Spud & Ship Digital Well Assistant (v0)

Written like a drilling program. It tells you what the well team wants and what data exists. It deliberately does **not** say how to know the tool works: that is your job.

## 1. Objective

One tool that a well team can open on the morning of a meeting to load the data of a well, check it, look at it, flag what is odd, answer questions about it and produce a report whose every number can be traced to a source file.

## 2. Well

| Item | Value |
|---|---|
| Well | Utah FORGE 16A(78)-32 (geothermal, in granite) |
| Depth | TD 10,987 ft MD (3,348.8 m); 8,559 ft TVD (2,608.8 m) |
| Depth reference | KB, 5,435.5 ft elevation; KB is 32 ft above ground level |
| Trajectory | Vertical to about 4,700 ft, inclined at 65 degrees below about 6,000 ft MD |
| Casing | 9-5/8 in shoe at 5,132 ft (driller) or 5,110 ft (logger); 8.75 in open hole below |
| Rock | Sediments above about 4,700 ft, granite below |
| Licence | CC BY 4.0 (Geothermal Data Repository) |

## 3. Users

- **Drilling engineer.** Reviews rig time data and daily reports. Wants to know what happened and when.
- **Petrophysicist.** Reviews logs. Wants to know which curves can be trusted before using them.

## 4. Data available

| Data | Format | Notes |
|---|---|---|
| Open-hole ThruBit combo log (TCOM) | LAS 2.0 | 5,000.5 to 10,947 ft MD, 0.5 ft step, depth in ft, MD, from KB. GR, five array-induction resistivities (TBIT10 to TBIT90, ohm.m), neutron porosity TNPH, sonic DTCO. Open hole only below about 5,110 ft. No nulls in the file |
| Directional survey | XLSX | About 460 stations: MD, inclination, azimuth, TVD, DLS, in ft |
| Final mud log | LAS 2.0 | 130 to 10,987 ft, 1 ft step. Several curves have no unit in the header |
| Rig time data | CSV (10 s and 1 s) | Block position, weight on bit, hookload, ROP, RPM, torque, pressures, gas. The plain copy has **no units row**; a "standard" copy has one |
| Daily reports | 184 PDF + 1 XLSX in a ZIP | Drilling and completion reports |
| Pason data | LAS in a ZIP | The header says "Well Stimulation", county Millard. Check before use |
| Kansas practice well (Prouse 'L' 1-35) | LAS 2.0 | Real nulls (-999.25) and a GR with no unit and no depth reference. Used to test the QC |

## 5. Known gaps and limits

- **There is no measured bulk density log** on 16A. No RHOB, RHOZ or PEF in any LAS. Density porosity (DPHI) appears only in processed results, and RHOB_Gardner and RHOB_model are modelled from sonic, not measured.
- **Resistivity is clipped.** TBIT10 sits at the instrument ceiling of 1,950 ohm.m in about 78% of its samples; TBIT20 to TBIT90 hit it in 1 to 2.5%.
- Above about 5,110 ft the only logs are cased-hole GR and sonic.
- 16A is a geothermal well in granite. Models trained on sedimentary North Sea wells do not apply to it.

## 6. What the tool must be

The Assistant has eleven capabilities (numbered 0 to 10):

0. The spec and the repo
1. Ingest LAS, CSV and drilling reports
2. Engineering QC
3. Visualize well logs and operational data
4. Identify anomalies
5. ML predictions with uncertainty
6. Grounded question answering
7. Traceable engineering report
8. API and MCP server
9. Automated validation tests
10. Deploy and monitor

Each one is built in a later lab. This lab only writes the spec.

## 7. Deliverable of this lab

A `SPEC.md` that follows `templates/oilfield-spec.md`, with the acceptance criterion first, and for each capability: its inputs, its constraints and an acceptance test written in the users' terms. A stranger must be able to tell from `SPEC.md` alone whether the tool passed.
