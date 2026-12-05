# SW-1 preview (synthetic)

> SYNTHETIC DATA. NOT A REAL WELL. No real company, field or measurement is represented.

Tiny preview of the synthetic well SW-1 for the site: `SW-1_openhole.las` (LAS 2.0, 7 curves, SI units) and
`logs.json` (the log-track-viewer contract, every 2nd sample). Generated, not downloaded:
`uv run synthwell generate --seed 42 --out <dir> --preview ../data/samples/synthwell` in `synthwell/`.

- Depth reference: MD from KB; KB is 42.0 m above MSL and 6.0 m above GL. MD in metres.
- Contains two planted QC defects (an NPHI depth shift and a RHOB spike train), a washout and null intervals.
  The answer key is `planted_defects.yaml` in the full output (not committed) and `synthwell/DATA_CARD.md`.
- Files (seed 42, synthwell 0.1.0):
  - `SW-1_openhole.las`: sha256 `52775f836b7ce34988826dc634c3f6939a097f8a9db6d22e61f7d76fe80b377d`
  - `logs.json`: sha256 `8de6fd6d9df567e3baaf520db4295afe5e374545f065925bccaa5cfc22b44966`
- Licence: CC-BY-4.0 (credit "Spud & Ship synthwell"). Full DATA CARD: `synthwell/DATA_CARD.md`.
