# Build plan (wave 1)

Ticked as steps land. Decisions log at the bottom.

## Step 1: Foundations
- [x] Repo, PROGRAM.md, AGENTS.md, licences
- [ ] Astro Starlight site, Spanish default + English, deployable static build
- [ ] Wellbore homepage (the course map as a well schematic)
- [ ] `scripts/check_labs.py` lab-anatomy check

## Step 2: Data spike
- [ ] Inventory Utah FORGE 16A(78)-32: log coverage (open item 6), drilling data, reports, sizes
- [ ] `data/manifest.yaml` + `data/fetch.py` (checksums, tiers, `SPUDSHIP_DATA_DIR`)
- [ ] Small CC BY samples: one raw KGS LAS (with -999.25 nulls) for lab 0.1, FORGE 16A web sample
- [ ] `DATA_LICENSES.md` generated from the manifest
- [ ] Hugging Face dataset `spud-ship/...` (needs owner login)

## Step 3: Components
- [ ] Log track viewer
- [ ] Side-by-side transcript (critique viewer, tag filter)
- [ ] Clickable pipeline diagram

## Step 4: Lab 0.1 end to end (ES + EN)
- [ ] 10 steps written, visual card "agent loop", critique with planted ENG mistake
- [ ] Test with 2–3 engineers

## Step 5: Rest of wave 1
- [ ] 0.2, 1.1, 2.1, 4.3, 6.3

## Decisions
- 2026-12-05: Hosting on Cloudflare Pages or GitHub Pages, no domain yet. Data on Hugging Face (approved). Reference Assistant is public. Module 6 uses synthetic or Volve data. Agent Logs recorded with Claude Code, labelled as the reference agent.
- 2026-12-05: Wave 1 lab 4.3 tests ingestion and QC only (no model exists until wave 2); 6.3 reviews the Assistant as it stands.
