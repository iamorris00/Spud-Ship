# Starter · Lab 5.3

You start from the Assistant you built in labs 2.1 and 4.3 (`assistant/`). This lab adds an HTTP
API, a drift check, a Docker image, CI and a one-command deploy.

| File | What it is |
|---|---|
| `deploy_space.sh` | The one documented command: tests, stage, build, audit, and (only with `--push`) upload to a Hugging Face Space |
| `audit_image.py` | Audits a built image for secrets (env, history, files), root user and a missing HEALTHCHECK. Stdlib only. Has a `TODO(human)` |

## 1. Run the reference locally

```bash
cd assistant
uv sync                                   # base + dev (dev includes the `api` group)
uv run pytest -q                          # API, drift and deploy-hygiene tests included
uv run spudship-api                       # http://localhost:7860/docs
```

In a second terminal:

```bash
curl -s localhost:7860/health
curl -s -F file=@tests/fixtures/synth_b_units.las localhost:7860/qc     # findings + drift
curl -s -F file=@tests/fixtures/synth_b_units.las "localhost:7860/drift?format=markdown"
```

## 2. Build and run the image

```bash
docker build -t spudship-assistant assistant
docker run --rm -p 7860:7860 spudship-assistant
python labs/5.3-ship-it/starter/audit_image.py spudship-assistant
```

If Docker runs only inside WSL on your Windows machine, put `wsl -d Ubuntu --` in front of the
docker commands and pass `--docker "wsl -d Ubuntu -- docker"` to the audit.

## 3. The decision that is yours (`TODO(human)`)

`audit_image.py` fails on any environment variable that looks like a secret unless it is in
`ALLOWED_ENV_NAMES`. Decide that list for your image, and write in your spec why each name is
safe. Too loose and a token gets through; too strict and the audit fails on harmless values.

## 4. Your drift domain

The reference uses one synthetic well (`synth-a`) as a stand-in domain so the image works out
of the box. Build a real one from your training wells and serve it:

```bash
uv run --project assistant python site/scripts/lab5_3_drift_numbers.py --domain-out ~/.spudship/data/force2020-domain.json
docker run --rm -p 7860:7860 -v ~/.spudship/data:/data:ro \
  -e SPUDSHIP_DOMAIN_FILE=/data/force2020-domain.json spudship-assistant
```

## 5. Deploy (only when the audit passes)

```bash
bash labs/5.3-ship-it/starter/deploy_space.sh YOUR_USER/spud-ship-assistant          # dry run
HF_TOKEN=... bash labs/5.3-ship-it/starter/deploy_space.sh YOUR_USER/spud-ship-assistant --push
```

The token is used by the upload only. It never goes into the image.

## Data

- Sample wells: `assistant/tests/fixtures/` (KGS Prouse L 1-35, Utah FORGE 16A run 8, three synthetic wells). Sources and licences in `assistant/tests/fixtures/SOURCE.md`.
- FORCE 2020 (CC BY 4.0, Bormann et al. 2020, https://doi.org/10.5281/zenodo.4351156): `uv run python data/fetch.py force2020-las --yes`. Manifest id `force2020-las`.
- Utah FORGE 16A(78)-32 logs (CC BY 4.0, Gilmour et al. 2021, https://doi.org/10.15121/1777912). Manifest id `forge16a-tcom-las`.
