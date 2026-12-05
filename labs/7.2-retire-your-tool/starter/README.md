# Starter · Lab 7.2

Goal: leave the Assistant so that someone who never met you can rerun, audit or switch it off.

1. **Run the reference report.** `matplotlib` (plots) and `markdown` (`--html`) are optional:

   ```bash
   cd assistant
   uv run --with matplotlib --with markdown python -m spudship_assistant.report ../data/samples/kgs/1032645681.las --out out --html
   ```

   Real outputs for two wells are in `examples/` (the two `.report.md` files, an HTML copy and the track PNGs).
2. **Read a report as an auditor.** Pick three numbers. For each, name the file, the commit and the command.
3. **Fill the templates** (EN and `.es.md`): `MODEL_CARD.md`, `HANDOVER.md`, `DECOMMISSION_PLAN.md`. Each has a `TODO(human)`. Compare your model card with `examples/MODEL_CARD_qc.md`.
4. **Measure one limit** with `examples/spike_probe.py` instead of writing "may miss small spikes".
5. **Cold test.** Give only the three documents to your agent (or a colleague) in a clean clone. Can it rerun the report and get the same table and sha256?

Data: `data/samples/kgs/1032645681.las` (Kansas Geological Survey, free use with citation, see its `SOURCE.md`) and the Utah FORGE 16A(78)-32 run 8 LAS in `assistant/tests/fixtures/` (CC BY 4.0, Gilmour et al. 2021, https://doi.org/10.15121/1777912).
