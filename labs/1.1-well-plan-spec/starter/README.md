# Starter · Lab 1.1

No code in this lab. You write a spec.

1. Create your Assistant repository (or a folder) and copy `templates/oilfield-spec.md` into it as `SPEC.md`.
2. Read `brief.md` in this folder. It is written like a drilling program: goal, well, users, data, constraints.
3. Skim `data/INVENTORY.md` (sections 1 and 1e) to see what FORGE 16A has, and what it does not.
4. Fill `SPEC.md` for the Digital Well Assistant: one section per capability (0 to 10). For each one write the acceptance test **first**, in the user's terms.
5. Check yourself against the acceptance criterion in `../spec.md`: give the spec to someone who did not write it and ask whether the tool would pass.
6. Only then compare with `../reference-spec.md`. Do not open it before you have a draft.

You do not need to download data. If you want to look at a file, the TCOM log is `uv run python data/fetch.py forge16a-tcom-las` (about 2 MB); the Kansas sample is already in `data/samples/kgs/`.

Sources: Utah FORGE 16A(78)-32 data, CC BY 4.0, Geothermal Data Repository (DOIs in `data/manifest.yaml`). Kansas Geological Survey: "The source of this material is the Kansas Geological Survey website at http://www.kgs.ku.edu/. All Rights Reserved."
