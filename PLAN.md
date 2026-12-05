# Build plan (wave 1)

Ticked as steps land. Decisions log at the bottom.

## Step 1: Foundations
- [x] Repo, PROGRAM.md, AGENTS.md, licences
- [x] Astro Starlight site, English default + Spanish mirror, deployable static build
- [x] Wellbore homepage (the course map as a well schematic)
- [x] `scripts/check_labs.py` lab-anatomy check

## Step 2: Data spike
- [x] Inventory Utah FORGE 16A(78)-32: log coverage (open item 6), drilling data, reports, sizes
- [x] `data/manifest.yaml` + `data/fetch.py` (checksums, tiers, `SPUDSHIP_DATA_DIR`)
- [x] Small CC BY samples: one raw KGS LAS (with -999.25 nulls) for lab 0.1, FORGE 16A web sample
- [x] `DATA_LICENSES.md` generated from the manifest
- [x] Hugging Face dataset `KoopaK/spud-ship-forge16a` (logs, 10 s drilling, survey)

## Step 3: Components
- [x] Log track viewer
- [ ] Side-by-side transcript (critique viewer, tag filter)
- [ ] Clickable pipeline diagram

## Step 4: Lab 0.1 end to end (ES + EN)
- [x] 10 steps written (ES + EN), critique with 2 planted ENG mistakes (authored; record a real session before release)
- [ ] Visual card "agent loop" as an interactive pipeline diagram (currently a table)
- [ ] Test with 2–3 engineers

## Step 5: Rest of wave 1
- [ ] 0.2, 1.1, 2.1, 4.3, 6.3

## Later (parked)
- US well files via the WellDatabase API: commercial aggregator, its terms likely forbid redistribution. Use privately for testing only; for course data, pull the same wells from the public agency (KGS, Texas RRC, NDIC, Colorado ECMC) and cite it.
- Canadian wells via FTP: check the host's terms first (BC Energy Regulator open licence is fine; Alberta AER has reuse restrictions).

## Findings
- Open item 6: FORGE 16A has one open-hole ThruBit run: GR, array induction resistivity (5 depths), neutron, compressional sonic; 1524–3337 m MD from KB. No bulk density in LAS (maybe in DLIS, >1 GB, not opened). TBIT10 (shallowest resistivity) saturates at 1950 ohm.m in 78% of samples; TBIT20/90 touch it occasionally.
- data.gov page and CKAN API return 404; GDR submissions 1283, 1292, 1296 are the live source.

## Decisions
- 2026-12-05: Hosting on Cloudflare Pages or GitHub Pages, no domain yet. Data on Hugging Face (approved). Reference Assistant is public. Module 6 uses synthetic or Volve data. Agent Logs recorded with Claude Code, labelled as the reference agent.
- 2026-12-05: Wave 1 lab 4.3 tests ingestion and QC only (no model exists until wave 2); 6.3 reviews the Assistant as it stands.
- 2026-12-05: KGS LAS files may be committed (free use and redistribution with citation), per PROGRAM.md; confirm in the wave-1 licence pass.
- 2026-12-05: Site URLs are /m0/0-1/ (EN) and /es/m0/0-1/ (ES). Astro pinned to 7.3.8 until Node ≥ 22.23.4.
- 2026-12-05: English first, Spanish mirror (owner decision); site root is EN, Spanish under /es/.
- 2026-12-05: Volve is usable incl. commercially (Equinor Open Data Licence: attribute, never sell); Brazil ANP open data usable with citation (owner decisions).
- 2026-12-05: Site live at https://iamorris00.github.io/Spud-Ship/ (GitHub Pages, deploys on push to main). FORGE 16A dataset at https://huggingface.co/datasets/KoopaK/spud-ship-forge16a.
- 2026-12-05: Keep the ANP SQLite subset in lab 5.1 (HF copy labelled CC BY 4.0; ANP portal footer shows CC BY-ND 3.0 for site content) and the committed regulation excerpts in lab 7.1 (US public domain, Havtil reuse with credit, Colombian official acts) (owner decision).
- 2026-12-05: Synthetic six-well field published at https://huggingface.co/datasets/KoopaK/spud-ship-synthwell.
