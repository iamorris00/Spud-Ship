# synthwell: the SW-1 synthetic well

> **SYNTHETIC DATA. NOT A REAL WELL.** No real company, field, tool or measurement is represented.
> No employer or confidential data and no real-company parameters were used.

`synthwell` generates one seeded, physically plausible, fully documented well, **SW-1**: open-hole logs,
a directional survey, 10 s drilling data, monthly production and a DTS record. It is the Digital Well
Assistant's default well and feeds Modules 2-6 (PROGRAM.md §11, open item 1). Every defect and event in it is
planted on purpose and written down, so labs can grade against a known answer.

The full **DATA CARD** (model, every planted defect and event with its depth or time, limitations, licence)
is [`DATA_CARD.md`](DATA_CARD.md). It is the rendering for seed 42; every run writes its own copy.

## Use

```bash
cd synthwell
uv run synthwell generate --seed 42 --out ~/.spudship/data/synthwell
uv run synthwell generate --seed 42 --out <dir> --preview ../data/samples/synthwell   # also refresh the site preview
uv run pytest -q
```

Same seed, same bytes: each run writes `SHA256SUMS`, and the tests generate twice and compare
(on the same Python and library versions; Parquet bytes can change with a new pyarrow).
Output stays **out of git** (about 3.4 MB). Only the preview in `data/samples/synthwell/` (LAS + `logs.json`, under 1 MB) is committed.

## Output (seed 42)

| File | Size | Content | Depth reference |
|---|---|---|---|
| `SW-1_openhole.las` | 530 KB | LAS 2.0: GR, RHOB, NPHI, RT, RXO, DT, CALI, 1900-3000 m MD every 0.2 m | MD from KB |
| `SW-1_openhole.parquet` | 125 KB | Same curves, real nulls, units in field metadata | MD from KB |
| `SW-1_openhole_truth.parquet` | 326 KB | Answer key: bed, lithology, Vsh, porosity, Sw, Sxo, noise-free curves, TVD | MD, TVD from KB |
| `SW-1_survey.parquet` | 9 KB | 101 stations every 30 m: MD, inc, azi, TVD, N, E, DLS (minimum curvature) | MD, TVD from KB |
| `SW-1_drilling_10s.parquet` | 443 KB | ~17,750 rows, 8 1/2 in section: bit and hole depth, WOB, RPM, torque, ROP, hookload, SPP, flow in/out, pit volume | MD from KB |
| `SW-1_production_monthly.parquet` | 6 KB | 60 months: days on, status, gas and water volumes, THP | perforations, MD from KB |
| `SW-1_dts.parquet` | 1.8 MB | 337 records x 1501 depths (long format): time, MD, TVD, temperature | MD along fibre, TVD, from KB |
| `logs.json` | 148 KB | Open-hole logs in the log-track-viewer contract (`components/log-track-viewer/README.md`) | MD from KB |
| `planted_defects.yaml` | 8 KB | Answer key: every planted defect and event | |
| `geology_model.yaml`, `units.yaml`, `DATA_CARD.md`, `SHA256SUMS` | | Model, units, card, checksums | |

Units are SI-based and stated in every file: m, kg/m3, v/v, ohm.m, us/m, kN, kN.m, kPa, m3, m3/min, m/h, degC.
gAPI is the API unit; rpm and degrees are accepted non-SI units (noted in the metadata). Nulls are -999.25 in the LAS
and real nulls in Parquet and JSON. KB is 42.0 m above MSL and 6.0 m above ground level.

## The model

**Well path.** Vertical (0.3-0.6 deg drift) to KOP at 1400 m MD, build at 3 deg/30 m to 30 deg, hold at azimuth ~110 deg
to TD 3000 m MD (~2812 m TVD). Survey stations every 30 m carry instrument noise (0.08 deg inclination, 0.3 deg azimuth).
A dense minimum-curvature path (circular arcs between stations) maps any MD to TVD, so logs, drilling and DTS agree with the survey.
9 5/8 in shoe at 1900 m MD; the 8 1/2 in open hole runs from there to TD.

**Geology.** A flat layer-cake of 12 beds defined in TVD from KB (MD thicknesses are 1/cos 30 deg larger in the tangent):

| Bed | Lithology | TVD (m KB) | Porosity | Vsh | Sw | Fluid |
|---|---|---|---|---|---|---|
| B01 | shale | 1750-1930 | | 0.93 | | |
| B02 | limestone (tight marker) | 1930-1970 | 0.06 | 0.05 | 1.00 | water |
| B03 | shale | 1970-2060 | | 0.92 | | |
| B04 | sandstone (tight) | 2060-2110 | 0.11 | 0.12 | 1.00 | water |
| B05 | shale (washout) | 2110-2200 | | 0.94 | | |
| **B06** | **gas sand** | 2200-2262 | 0.24 | 0.06 | 0.25 | **gas** |
| B07 | shale (barrier) | 2262-2300 | | 0.90 | | |
| **B08** | **water sand** | 2300-2380 | 0.25 | 0.04 | 1.00 | **water** |
| B09 | shale | 2380-2520 | | 0.95 | | |
| B10 | limestone (porous) | 2520-2610 | 0.12 | 0.03 | 1.00 | water |
| B11 | shale | 2610-2700 | | 0.92 | | |
| B12 | sandstone (silty) | 2700-2900 | 0.17 | 0.10 | 1.00 | water |

Porosity, Vsh and Sw vary smoothly inside each bed (correlated noise, metres-scale). Shale endpoints compact with depth.

**Rock physics** (constants in `geology_model.yaml`):

- Rt = a Rw / (phi^m Sw^n), a = 1, m = n = 2, Rw = 0.06 ohm.m, in non-shale beds (exact in the noise-free truth). Shales use Rsh(z) ~ 1.4-2.5 ohm.m.
- Rxo = a Rmf / (phi^m Sxo^n), Rmf = 0.30 ohm.m, Sxo = Sw^0.25 (residual gas in the flushed zone).
- RHOB = (1-Vsh)(rho_ma(1-phi) + phi rho_fxo) + Vsh rho_sh(z), with rho_fxo mixing filtrate (1010) and gas (250 kg/m3) by Sxo.
- NPHI (limestone scale) = (1-Vsh)(phi HI_fxo + matrix offset) + Vsh nphi_sh(z); gas HI 0.25. Gas pulls NPHI down and RHOB down: density-neutron crossover in B06.
- DT: Wyllie time average with sandstone 182, limestone 156, filtrate 620, gas 900 us/m; shale DT compacts with depth.
- GR = (1-Vsh) GR_clean + Vsh x 118 gAPI.

**Tool response and noise.** Each curve is a moving average over the tool's vertical resolution (0.4-1.2 m; resistivity averaged
as conductivity), then noise: GR counting-like, RHOB 10 kg/m3, NPHI 0.006, DT 2 us/m, RT 3 %, RXO 4 %, CALI 0.8 mm.
Mudcake makes CALI read slightly under gauge in permeable beds; shales read slightly over gauge.

**Washout (E1, 2236-2246 m MD, shale B05).** CALI opens to ~0.33 m; RHOB reads toward mud density (1250 kg/m3) in proportion to the
standoff, NPHI reads high, DT long, GR slightly low.

**Planted QC defects.** D1: NPHI recorded 2.0 m too deep (whole curve; top 2 m null). D2: a train of 10 single-sample RHOB spikes,
2560-2578 m MD, some beyond physical bounds. Null intervals: DT 1900-1936 m, all curves 2630.0-2631.4 m, RXO 2700-2706 m.

**Drilling (10 s, 8 1/2 in section).** A rig state machine: drill a 28.5 m stand, pick up, pumps off, slips, pumps on, tag bottom.
ROP follows the bed (`rop_m_h` per bed), WOB and RPM. Pumps-off at every connection gives **flowback** (flow out > flow in with pumps off,
~0.3 m3 pit gain) and pumps-on takes it back: normal, not a kick. Mud additions raise the pit by 3 m3 with no flow imbalance: normal.
One **kick-like event** 4 m into the gas sand: drilling break, flow out > flow in with pumps on, ~4 m3 pit gain, flow check,
shut-in (SPP shows 2100 kPa), circulation at kill rate. Times are in `planted_defects.yaml` and the data card (they depend on the seed).

**Production (monthly, 60 months from 2027-09).** Hyperbolic Arps on the producing rate (qi 185,000 m3/d, Di 0.07/month, b 0.85),
monthly volume = rate x days on, 4 % noise. Shut-ins: month 9 (12 days), month 22 (whole month, zero), month 47 (6 days), with a
small build-up bump after each. Workover in month 37 (21 days off): rate steps up x1.4 and decline restarts. Water breaks through
around month 34. THP is null when the well did not flow.

**DTS (7 days, 30 min, every 2 m, MD 0-3000 m).** Geothermal baseline 14 degC + 0.031 degC per metre of **TVD**. Baseline 24 h,
cold-water injection (22 degC) into the water-sand perforations (2430-2480 m MD) for 36 h using a Ramey-type exchange whose relaxation
distance grows with time, then 108 h of warmback (slower near the perforations where cold water entered the rock).
A small **tubing leak** at 2318 m MD cools the fibre locally by about 1.3 degC during injection and fades slowly in warmback; it is absent
in the baseline. A **splice artifact** at 1200-1202 m MD adds +1.1 degC to every record. The top few metres follow the daily air temperature.

## The field: SW-1..SW-6

`synthwell field` builds a small synthetic gas field of six wells so labs can split **by well** (hold out whole wells):

```bash
uv run synthwell field --seed 2026 --wells 6 --out ~/.spudship/data/synthwell/field-2026
```

Output (about 21 MB, out of git): one folder per well with the same files as `generate` (`SW-n_openhole.las`, Parquet, truth,
survey, 10 s drilling, monthly production, DTS, `logs.json`, `planted_defects.yaml`, `geology_model.yaml`, `units.yaml`,
`DATA_CARD.md`, `SHA256SUMS`), plus at the field root `wells.csv` (local-grid x/y in m, KB, GL, shoe, TD MD/TVD, bottom-hole x/y,
trajectory type, status, gas column, contact), `tops.csv` (each formation top and the gas-water contact per well: MD, TVD from KB,
TVDSS, crossing x/y), `wells_units.yaml`, `field_model.yaml`, `planted_defects.yaml` (every defect and event per well),
`DATA_CARD.md` and `SHA256SUMS` over every file. Per-well seeds derive from the field seed, so a well's files do not depend on `--wells`.

**Model.** The twelve SW-1 beds become planar horizons in TVDSS dipping 2 deg toward azimuth 70 deg, with bed thickness changing
linearly across the field; each well samples them where its own wellbore crosses them, so tops move with dip, thickness, KB and
trajectory. Gas is in B06 above a flat contact at 2240 m TVDSS. SW-1 (J, 30 deg) and SW-2 (vertical, up-dip) are gas to base;
SW-3 (J, 45 deg) and SW-6 (J, 20 deg) cross the contact inside B06; SW-4 (S-shaped) is in a separate compartment with its contact
22 m deeper; SW-5 (high angle, 50 deg) is down-dip of the contact: a dry hole with an empty production file. Porosity and gas Sw
differ by well; spud dates, production starts and DTS tests are staggered; a facility outage shuts in every producer in 2029-06.
Defects vary by well (depth shifts on NPHI or RT, spike trains on RHOB or GR, washouts, null intervals, kicks, DTS leaks and
splices); SW-6 is the clean control well with no log defects. The field `DATA_CARD.md` lists all of them.
The standalone `synthwell generate` is unchanged: seed 42 still gives the same bytes.

**Hugging Face.** `uv run python hf/build_hf.py [--src <field dir>]` writes the Parquet configs `logs`, `survey`, `drilling_10s`,
`production_monthly`, `dts`, `tops`, `wells` (one table each, `well_id` column, unit and description in every field's metadata)
and the dataset card `README.md` to `$SPUDSHIP_DATA_DIR/hf/synthwell-field/` (about 14 MB). `uv run python hf/publish.py <namespace/repo> --dry-run`
lists the upload; without `--dry-run` it needs `uv run --with huggingface-hub` and a prior `hf auth login` (the token is never passed or printed).

## Tests

`uv run pytest -q` runs the field tests in `tests/test_field.py` (seed 2026: determinism, spatially coherent tops, contacts, logs
consistent with tops, physical bounds per well except planted defects, kicks only where documented) and 8 tests on a fresh seed-42 generation (`SYNTHWELL_TEST_SEED` picks another seed):
determinism and checksums; file contract (LAS read back with lasio, units, depth reference, nulls, logs.json contract);
survey (TVD <= MD, monotonic, minimum curvature recomputed independently); Archie consistency in clean beds;
physical bounds except the documented spikes, and nulls exactly where documented; depth shift, gas crossover and washout;
kick present where documented while connection flowback and mud additions never look like a sustained pumps-on gain;
production shut-ins/workover and DTS baseline, leak and splice signatures.

## Licence

Data generated by synthwell: CC BY 4.0, credit "Spud & Ship synthwell". Code: MIT, as the rest of the repository.
