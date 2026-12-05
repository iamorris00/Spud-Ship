"""Write the three synthetic LAS fixtures, each with known, planted defects.

    uv run python tests/fixtures/make_synthetic.py            # rewrite the fixtures here
    uv run python tests/fixtures/make_synthetic.py OUT_DIR    # write them somewhere else

Seeded and deterministic: the same bytes every run (a test checks this). The planted
defects are listed below and, independently of the QC code, in each
<name>.expected_findings.yaml. Change one, change the other.

Background "geology" for every file: blocky layers 1.5-6 m thick, smoothed over 5
samples (tool response), plus small Gaussian noise. All values inside physical bounds.

synth_a_spikes_gap.las   depth in m, step 0.15 m, LMF=KB, MD
  - GR spike:   sample 150 -> +300 gAPI over the background            (1 sample)
  - RHOB spike: sample 300 -> 1.60 g/cc (pad lost contact)             (1 sample)
  - RT spike:   sample 420 -> x1000 the background (3 decades)         (1 sample)
  - depth shift/gap: from sample 400 on, depth is shifted +3.00 m, so 20 samples are
    missing between sample 399 and 400 (header STEP still says 0.15 m)

synth_b_units.las        STRT/STOP/DEPT in M but STEP written in FT (0.5 ft = 0.1524 m)
  - mixed depth units in the header
  - depth reference unknown: no DREF/LMF/DMF; only PDAT=GL, which is the permanent datum,
    not the zero of the depth scale, so the reader must not use it
  - negative GR: samples 200-207 between -15 and -5 gAPI (bad background subtraction)

synth_c_order_flat.las   depth in m, step 0.15 m, LMF=RT, MD
  - non-monotonic depth: from sample 250 on, depth goes back 1.50 m (badly spliced
    repeat section), so depth decreases once between samples 249 and 250
  - flatline: RT repeats the value of sample 400 for samples 400-429 (30 samples)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

SEED = 20261205
NULL = -999.25
N = 600


def blocky(rng: np.random.Generator, n: int, lo: float, hi: float, noise: float,
           step_m: float) -> np.ndarray:
    """Layered background between lo and hi, smoothed, with Gaussian noise."""
    values = np.empty(n)
    i = 0
    while i < n:
        thick = int(rng.uniform(1.5, 6.0) / step_m)
        values[i:i + thick] = rng.uniform(lo, hi)
        i += thick
    smooth = np.convolve(np.pad(values, 2, mode="edge"), np.ones(5) / 5, mode="valid")
    return smooth + rng.normal(0.0, noise, n)


def las_text(well: str, header_units: dict[str, str], step: float, depth: np.ndarray,
             curves: list[tuple[str, str, str, np.ndarray]], params: list[str],
             depth_descr: str) -> str:
    u = header_units
    lines = [
        "~Version Information",
        " VERS.                 2.0 : CWLS LOG ASCII STANDARD - VERSION 2.0",
        " WRAP.                  NO : One line per depth step",
        "~Well Information",
        f" STRT.{u['STRT']:<4} {depth[0]:>14.4f} : START DEPTH",
        f" STOP.{u['STOP']:<4} {depth[-1]:>14.4f} : STOP DEPTH",
        f" STEP.{u['STEP']:<4} {step:>14.4f} : STEP",
        f" NULL.     {NULL:>14.2f} : NULL VALUE",
        " COMP.     Spud & Ship synthetic : COMPANY",
        f" WELL.     {well} : WELL",
        " FLD .     Synthetic : FIELD",
        " SRVC.     make_synthetic.py : SERVICE COMPANY",
        "~Parameter Information",
        *params,
        "~Curve Information",
        f" DEPT.{u['DEPT']:<6} : {depth_descr}",
        *[f" {m:<5}.{unit:<6} : {d}" for m, unit, d, _ in curves],
        "~A  DEPT " + " ".join(f"{m:>10}" for m, _, _, _ in curves),
    ]
    for i, d in enumerate(depth):
        row = [f"{d:10.4f}"]
        for _, _, _, v in curves:
            row.append(f"{NULL:10.2f}" if np.isnan(v[i]) else f"{v[i]:10.4f}")
        lines.append(" ".join(row))
    return "\n".join(lines) + "\n"


def synth_a(rng: np.random.Generator) -> str:
    step = 0.15
    depth = 1000.0 + step * np.arange(N)
    depth[400:] += 3.0                                   # depth shift -> 3 m gap
    gr = blocky(rng, N, 30, 120, 2.0, step)
    rhob = blocky(rng, N, 2.25, 2.65, 0.01, step)
    nphi = blocky(rng, N, 0.05, 0.30, 0.005, step)
    rt = 10 ** blocky(rng, N, 0.3, 1.8, 0.01, step)
    gr[150] += 300.0                                     # GR spike
    rhob[300] = 1.60                                     # RHOB spike
    rt[420] *= 1000.0                                    # RT spike
    return las_text("SYNTH-A spikes and gap", {"STRT": "M", "STOP": "M", "STEP": "M",
                                                "DEPT": "M"}, step, depth,
                    [("GR", "GAPI", "Gamma ray", gr), ("RHOB", "G/CC", "Bulk density", rhob),
                     ("NPHI", "V/V", "Neutron porosity", nphi),
                     ("RT", "OHMM", "Deep resistivity", rt)],
                    [" LMF .     KB : Logging measured from"], "Measured depth (MD)")


def synth_b(rng: np.random.Generator) -> str:
    step_ft = 0.5
    depth = 2000.0 + 0.1524 * np.arange(N)               # data really sampled at 0.5 ft
    gr = blocky(rng, N, 40, 140, 2.0, 0.1524)
    nphi = blocky(rng, N, 5, 30, 0.5, 0.1524)            # percent
    rhob = blocky(rng, N, 2.3, 2.7, 0.01, 0.1524)
    gr[200:208] = rng.uniform(-15.0, -5.0, 8)            # negative GR
    return las_text("SYNTH-B mixed units", {"STRT": "M", "STOP": "M", "STEP": "FT",
                                             "DEPT": "M"}, step_ft, depth,
                    [("GR", "GAPI", "Gamma ray", gr), ("NPHI", "%", "Neutron porosity", nphi),
                     ("RHOB", "G/CC", "Bulk density", rhob)],
                    [" PDAT.     GL : Permanent datum"], "Depth")


def synth_c(rng: np.random.Generator) -> str:
    step = 0.15
    depth = 500.0 + step * np.arange(N)
    depth[250:] -= 1.5                                   # splice error: depth goes back
    gr = blocky(rng, N, 30, 120, 2.0, step)
    rt = 10 ** blocky(rng, N, 0.3, 1.8, 0.01, step)
    rt = np.round(rt, 4)
    rt[400:430] = rt[400]                                # flatline
    return las_text("SYNTH-C order and flatline", {"STRT": "M", "STOP": "M", "STEP": "M",
                                                    "DEPT": "M"}, step, depth,
                    [("GR", "GAPI", "Gamma ray", gr), ("RT", "OHMM", "Deep resistivity", rt)],
                    [" LMF .     RT : Logging measured from"], "Measured depth (MD)")


def write_all(out_dir: Path) -> list[Path]:
    rng = np.random.default_rng(SEED)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, make in (("synth_a_spikes_gap.las", synth_a), ("synth_b_units.las", synth_b),
                       ("synth_c_order_flat.las", synth_c)):
        path = out_dir / name
        path.write_text(make(rng), encoding="ascii", newline="\n")
        paths.append(path)
    return paths


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    for p in write_all(target):
        print(p)
