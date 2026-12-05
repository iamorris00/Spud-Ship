# Starter · Lab 5.1

1. Open the lesson page and use the SQL playground, or open the database yourself:

   ```bash
   sqlite3 site/public/data/anp-production/production.sqlite ".tables"
   ```

   Tables: `wells` (one row per well), `contracts` (one row per well x contract), `monthly` (one row per well-month).
   Volumes are `oil_bbl` (bbl in the month) and `oil_bpd` (daily rate averaged over the month). A published `oil_bpd = 0` is a shut-in month; months ANP did not publish are absent. `hours` is NULL before 2015-07 (unreliable), never 0.

2. Run `python explore.py`. It prints the table sizes and leaves a `TODO(human)` for the shut-in rule.

3. Rebuild the database (optional): `uv run python data/fetch.py anp-well-month-hf --yes`, then `uv run --with pandas --with pyarrow python -I site/scripts/lab51_build_sqlite.py`.

## Known traps, all real

- **Grain.** `contracts` has one row per well x contract: 10 wells have two. Joining it to `monthly` on `well_id` alone counts their months twice.
- **Shut-ins.** About 10% of well-months are published zeros. Arps cannot take a log of zero, and a fit through them drags the curve down.
- **Hours.** Unknown (NULL) hours do not mean shut in.
- **Units.** Rates are daily averages over the month; volume = rate x days in the month.

## Source

ANP open data (Agencia Nacional do Petroleo, Gas Natural e Biocombustiveis), harmonised by lorenamelos (dataset anp-oil-production v2026.09, labelled CC BY 4.0; independent, not endorsed by ANP). Subset of 100 onshore wells. Changes: columns renamed, rates converted to monthly volumes, SQLite. Manifest ids: `anp-well-month-hf`, `anp-5-1-sqlite`.
