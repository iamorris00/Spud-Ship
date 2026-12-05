"""Lab 5.3 numbers: is Utah FORGE 16A(78)-32 inside a North Sea training domain?

Builds a drift domain from FORCE 2020 wells (the kind of wells the lab 4.1/4.2 models are
trained on), then runs the Assistant's drift check (assistant/src/spudship_assistant/drift.py)
on three held-out FORCE wells and on the FORGE 16A open-hole log. Prints one table per well.

Seeded: the training and held-out wells are a fixed random choice (SEED). Nothing is written
to the repo; --domain-out writes the domain JSON wherever you point it (e.g. your data cache),
so you can serve it with SPUDSHIP_DOMAIN_FILE.

Curve names differ between the two datasets, so FORGE curves are renamed explicitly (never
guessed by the drift check), and units are converted explicitly:
  GR_TMG  (GAPI)  -> GR    (gAPI)    same unit
  TNPH    (%)     -> NPHI  (m3/m3)   divided by 100
  DTCO_MH (US/F)  -> DTC   (us/ft)   same unit (microseconds per foot), different spelling
FORGE has no bulk density in this run, so RHOB is not compared for it.

Run from the repo root (fetch first: uv run python data/fetch.py force2020-las --yes and
uv run python data/fetch.py forge16a-tcom-las --yes):
  uv run --project assistant python site/scripts/lab5_3_drift_numbers.py [--domain-out PATH]
"""
from __future__ import annotations

import argparse
import dataclasses
import logging
import os
import random
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np

from spudship_assistant.drift import build_domain, check_drift
from spudship_assistant.ingest import Curve, read_las

SEED = 42
N_TRAIN = 12
N_HELD_OUT = 3
CURVES = ("GR", "RHOB", "NPHI", "DTC")
FORGE_RENAME = {"GR_TMG": ("GR", 1.0, "gAPI"), "TNPH": ("NPHI", 0.01, "m3/m3"),
                "DTCO_MH": ("DTC", 1.0, "us/ft")}
ZIP_NAME = "LAS_files_Force_2020_all_wells_train_test_blind_hidden_final.zip"
FORGE_NAME = "A1008700.01_University_of_Utah_Forge_R08_L001Up_TB_TCOM.las"
REPO = Path(__file__).resolve().parents[2]


def data_dir() -> Path:
    return Path(os.environ.get("SPUDSHIP_DATA_DIR") or Path.home() / ".spudship" / "data")


def keep_curves(log, names):
    return dataclasses.replace(log, curves={k: v for k, v in log.curves.items() if k in names})


def forge_as_force(log):
    curves = {}
    for src, (dst, factor, unit) in FORGE_RENAME.items():
        c = log.curves[src]
        curves[dst] = Curve(dst, unit, f"{src} x {factor}", c.values * factor)
    return dataclasses.replace(log, curves=curves)


def row(name, rep):
    cells = {r["curve"]: r for r in rep["curves"]}
    out = [f"{name:<22} {rep['status']:<10}"]
    for c in CURVES:
        r = cells.get(c)
        out.append(f"{c}: -" if r is None or r["psi"] is None else
                   f"{c}: PSI {r['psi']:.2f} KS {r['ks']:.2f} out {r['outside_reference_range']:.2f} "
                   f"med {r['median_domain']:.3g}->{r['median_new']:.3g}")
    return " | ".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--domain-out", type=Path)
    args = ap.parse_args()
    logging.disable(logging.WARNING)
    zpath = data_dir() / "force2020-las" / ZIP_NAME
    fpath = data_dir() / "forge16a-tcom-las" / FORGE_NAME
    if not fpath.is_file():
        fpath = REPO / "assistant" / "tests" / "fixtures" / FORGE_NAME
    if not zpath.is_file():
        sys.exit(f"missing {zpath}: run uv run python data/fetch.py force2020-las --yes")

    with zipfile.ZipFile(zpath) as z, tempfile.TemporaryDirectory() as tmp:
        members = sorted(n for n in z.namelist() if n.lower().endswith(".las"))
        picked = random.Random(SEED).sample(members, N_TRAIN + N_HELD_OUT)
        logs = []
        for m in picked:
            dest = Path(tmp) / Path(m).name
            dest.write_bytes(z.read(m))
            logs.append(keep_curves(read_las(dest), CURVES))
    train, held = logs[:N_TRAIN], logs[N_TRAIN:]
    domain = build_domain(train, name=f"FORCE 2020, {N_TRAIN} wells, seed {SEED}")
    print(f"domain {domain['id']}: {', '.join(Path(l.source_path).stem for l in train)}")
    for c in CURVES:
        d = domain["curves"][c]
        print(f"  {c:<5} unit {d['unit']:<6} n {d['n']:>7,}  median {d['median']:.3g}  "
              f"p0.5-p99.5 {d['range'][0]:.3g}-{d['range'][1]:.3g}")
    print()
    for log in held:
        print(row(Path(log.source_path).stem + " (held out)", check_drift(log, domain)))
    forge = read_las(fpath)
    raw = check_drift(forge, domain)
    print(row("FORGE 16A, raw names", raw), "| not in domain:",
          ", ".join(raw["summary"]["not_in_domain"]))
    print(row("FORGE 16A, mapped", check_drift(forge_as_force(forge), domain)))
    if args.domain_out:
        import json
        args.domain_out.write_text(json.dumps(domain, indent=1) + "\n", encoding="utf-8")
        print(f"\nwrote {args.domain_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
