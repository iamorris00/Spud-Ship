"""Lab 2.1 visual card: the FORGE 16A TCOM log with the Assistant's QC findings as shaded intervals.

What it does (deterministic; no randomness, so no seed is needed beyond the fixed file):
  1. Reads the Utah FORGE 16A(78)-32 ThruBit combo LAS (run 8) that the Assistant's tests use,
     after checking its sha256, with the Assistant's own reader (assistant/src/spudship_assistant).
  2. Runs the Assistant's run_qc on every sample. Every shaded interval on the card is one of its
     findings: nothing is typed in by hand except the cased-hole context, which the file cannot
     show and which is labelled as context (shoe depth from data/INVENTORY.md).
  3. Groups the findings for reading (the TBIT10 ceiling; the other TBIT curves at the same
     ceiling; the ATCO90 conductivity floor; the bottom-of-log flatlines) and keeps, for each,
     the exact sample runs the check counted, so the shading sits where the defect is.
  4. Writes site/public/data/lab2-1/logs.json (logs.json contract of components/log-track-viewer,
     with a `display` block): every 3rd sample of the curves for the web, nulls as null.

Run from the repo root:
  uv run --project assistant python site/scripts/lab2_1_qc_intervals.py [path/to/TCOM.las]
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "assistant" / "src"))
from spudship_assistant.ingest import read_las  # noqa: E402
from spudship_assistant.qc import Finding, run_qc  # noqa: E402

LAS = REPO / "assistant" / "tests" / "fixtures" / "A1008700.01_University_of_Utah_Forge_R08_L001Up_TB_TCOM.las"
SHA256 = "65d81e34ebaf02570e270cbf9f664c928fc72e054bb0294445360445eecfc25e"  # assistant/tests/fixtures/SOURCE.md
OUT = REPO / "site" / "public" / "data" / "lab2-1" / "logs.json"
SUBSAMPLE = 3  # web copy: every 3rd sample (0.5 ft -> 1.5 ft, 0.457 m); QC runs on every sample
CURVES = ["GR_TMG", "TBIT10", "TBIT20", "TBIT30", "TBIT60", "TBIT90", "ATCO90", "TNPH", "TNPH_DOL", "TNPH_LIM", "TNPH_SAN", "DTCO_MH"]
# Context the file cannot show (data/INVENTORY.md): logger casing shoe at 5110 ft MD.
CASING_SHOE_M = round(5110 * 0.3048, 2)
BOTTOM_TOLERANCE_M = 0.5  # a flatline whose base is this close to the last depth "runs to the bottom"
# LAS unit spellings -> the viewer's spellings (same units, no conversion)
WEB_UNITS = {"OHMM": "ohm.m", "GAPI": "gAPI", "US/F": "us/ft", "MM/M": "mmho/m"}
ATTRIBUTION = ("Gilmour, B., Wooden, J., Pulka, F., Rose, B., Barker, C., & Borchardt, E. (2021). Utah FORGE: Well 16A(78)-32 "
               "Logs [Data set]. Geothermal Data Repository. Energy and Geoscience Institute at the University of Utah. "
               "https://doi.org/10.15121/1777912. Licensed CC BY 4.0. Changes: depth converted from ft to m (x 0.3048), "
               "every 3rd sample kept for the web, -999.25 turned into null; QC intervals from run_qc on every sample.")


def en_int(n: int) -> str:
    return f"{n:,}"


def runs_at(values: np.ndarray, depth: np.ndarray, value: float) -> list[dict]:
    """Depth spans of consecutive samples exactly at `value` (what the saturation check counted)."""
    at = np.r_[False, values == value, False]
    edges = np.flatnonzero(np.diff(at.astype(int)))
    return [{"top": round(float(depth[s]), 3), "base": round(float(depth[e - 1]), 3)} for s, e in zip(edges[::2], edges[1::2])]


def span(f: Finding) -> dict:
    return {"top": f.top_m, "base": f.base_m, "curve": f.curve}


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else LAS
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != SHA256:
        sys.exit(f"{path.name}: sha256 {digest} is not the fixture's {SHA256}")
    log = read_las(path)
    findings = run_qc(log)
    depth = log.depth_m
    n_rows = int(depth.size)
    bottom = float(np.nanmax(depth))
    print(f"{path.name}: {n_rows} rows, {depth[0]:.2f}-{bottom:.2f} m {log.depth_type} from {log.depth_reference}; "
          f"run_qc returned {len(findings)} findings")
    for f in findings:
        print(f"  {f.check:<10} {f.curve:<9} {f.top_m:>9.2f}-{f.base_m:<9.2f} n={f.count}")

    used: set[int] = set()
    intervals: list[dict] = []

    # 1. the curve stuck at its ceiling for most of the log
    sats = [(i, f) for i, f in enumerate(findings) if f.check == "saturation"]
    main_i, main_f = max(sats, key=lambda p: p[1].evidence["fraction"])
    used.add(main_i)
    vals = log.curves[main_f.curve].values
    ceiling = main_f.evidence["value"]
    valid = int(np.isfinite(vals).sum())
    frac = main_f.count / valid
    intervals.append({
        "top": main_f.top_m, "base": main_f.base_m, "severity": main_f.severity, "curves": [main_f.curve],
        "spans": runs_at(vals, depth, ceiling),
        "label": {"en": f"{main_f.curve} stuck at the {ceiling:,.0f} ohm.m ceiling: {en_int(main_f.count)} of {en_int(valid)} samples ({frac:.1%})",
                  "es": f"{main_f.curve} pegado en el techo de {ceiling:.0f} ohm.m: {main_f.count} de {valid} muestras ({frac:.1%})"},
        "detail": {"en": f"run_qc saturation: {main_f.message}",
                   "es": f"run_qc, saturación: {main_f.count} muestras en {ceiling:.0f} ohm.m, {main_f.evidence['runs']} tramos, {main_f.top_m:.2f}-{main_f.base_m:.2f} m"},
    })

    # 2. the other curves that touch the same ceiling
    rest = [(i, f) for i, f in sats if i != main_i and f.evidence["value"] == ceiling]
    if rest:
        used.update(i for i, _ in rest)
        spans, names, counts, fracs = [], [], [], []
        for _, f in rest:
            v = log.curves[f.curve].values
            spans += [{**s, "curve": f.curve} for s in runs_at(v, depth, ceiling)]
            names.append(f.curve)
            counts.append(f.count)
            fracs.append(f.count / int(np.isfinite(v).sum()))
        lo, hi = min(counts), max(counts)
        flo, fhi = min(fracs), max(fracs)
        intervals.append({
            "top": min(f.top_m for _, f in rest), "base": max(f.base_m for _, f in rest), "severity": "warning", "curves": names,
            "spans": spans,
            "label": {"en": f"{', '.join(names)} touch the same ceiling: {lo}-{hi} samples each ({flo:.1%}-{fhi:.1%})",
                      "es": f"{', '.join(names)} tocan el mismo techo: {lo}-{hi} muestras cada una ({flo:.1%}-{fhi:.1%})"},
            "detail": {"en": "run_qc saturation: " + "; ".join(f"{f.curve} {f.count} samples" for _, f in rest),
                       "es": "run_qc, saturación: " + "; ".join(f"{f.curve} {f.count} muestras" for _, f in rest)},
        })

    # 3. flatlines that run to the bottom of the log (sensors above the deepest point repeat their last reading)
    flats = [(i, f) for i, f in enumerate(findings) if f.check == "flatline" and i not in used]
    tail = [(i, f) for i, f in flats if f.base_m >= bottom - BOTTOM_TOLERANCE_M]
    if tail:
        used.update(i for i, _ in tail)
        top = min(f.top_m for _, f in tail)
        names = [f.curve for _, f in tail]
        intervals.append({
            "top": top, "base": bottom, "severity": "warning", "curves": names, "spans": [span(f) for _, f in tail],
            "label": {"en": f"Bottom {bottom - top:.0f} m: {len(tail)} curves repeat their last reading (flatline)",
                      "es": f"Últimos {bottom - top:.0f} m: {len(tail)} curvas repiten su última lectura (valor plano)"},
            "detail": {"en": "run_qc flatline: " + "; ".join(f"{f.curve} {f.count} samples from {f.top_m:.2f} m" for _, f in tail),
                       "es": "run_qc, valor plano: " + "; ".join(f"{f.curve} {f.count} muestras desde {f.top_m:.2f} m" for _, f in tail)},
        })

    # 4. other flatlines, one interval per curve (here: ATCO90 at its 0.5 mmho/m floor = 2,000 ohm.m)
    by_curve: dict[str, list[Finding]] = {}
    for i, f in flats:
        if i in used:
            continue
        used.add(i)
        by_curve.setdefault(f.curve, []).append(f)
    for curve, fs in by_curve.items():
        value = fs[0].evidence["value"]
        same = all(f.evidence["value"] == value for f in fs)
        unit = WEB_UNITS.get((log.curves[curve].unit or "").upper(), log.curves[curve].unit or "")
        n = sum(f.count for f in fs)
        # a conductivity floor is a resistivity ceiling: 1000 / (mmho/m) = ohm.m
        ohmm = f" = {1000 / value:,.0f} ohm.m" if unit == "mmho/m" and value > 0 else ""
        what_en = f"flat at {value:g} {unit}{ohmm}" if same else "flat"
        what_es = f"plano en {value:g} {unit}{ohmm.replace(',', '')}" if same else "plano"
        intervals.append({
            "top": min(f.top_m for f in fs), "base": max(f.base_m for f in fs), "severity": "warning", "curves": [curve],
            "spans": [span(f) for f in fs],
            "label": {"en": f"{curve} {what_en}: {len(fs)} runs, {n} samples",
                      "es": f"{curve} {what_es}: {len(fs)} tramos, {n} muestras"},
            "detail": {"en": "run_qc flatline: " + "; ".join(f.message for f in fs),
                       "es": "run_qc, valor plano: " + "; ".join(f"{f.count} muestras en {f.top_m:.2f}-{f.base_m:.2f} m" for f in fs)},
        })

    # 5. anything else run_qc found (none on this file today) gets its own interval, so nothing is hidden
    for i, f in enumerate(findings):
        if i in used:
            continue
        used.add(i)
        top = f.top_m if f.top_m is not None else float(depth[0])
        base = f.base_m if f.base_m is not None else bottom
        intervals.append({"top": top, "base": base, "severity": f.severity, "curves": [f.curve] if f.curve else None,
                          "label": {"en": f"{f.curve or ''} {f.check}: {f.count}", "es": f"{f.curve or ''} {f.check}: {f.count}"},
                          "detail": {"en": f.message, "es": f.message}})
    assert len(used) == len(findings), "every finding is on the card"

    # context: cased hole (not detectable from the file alone)
    intervals.append({
        "top": round(float(depth[0]), 3), "base": CASING_SHOE_M, "severity": "context",
        "label": {"en": f"Cased hole above the {CASING_SHOE_M:,.1f} m shoe (context, not in the file)",
                  "es": f"Pozo entubado sobre la zapata de {CASING_SHOE_M:.1f} m (contexto, no está en el archivo)"},
        "detail": {"en": "Logger casing shoe at 5110 ft MD (data/INVENTORY.md): readings above it are inside 9-5/8 in casing",
                   "es": "Zapata del registro a 5110 ft MD (data/INVENTORY.md): las lecturas de arriba son dentro del revestimiento de 9-5/8 in"},
    })
    for iv in intervals:
        if iv.get("curves") is None:
            iv.pop("curves", None)

    idx = np.arange(0, n_rows, SUBSAMPLE)
    if idx[-1] != n_rows - 1:
        idx = np.r_[idx, n_rows - 1]  # keep the last row: the bottom flatlines end there

    def col(v: np.ndarray) -> list:
        return [None if not np.isfinite(x) else round(float(x), 4) for x in v[idx]]

    curves = []
    for m in CURVES:
        c = log.curves[m]
        unit = WEB_UNITS.get((c.unit or "").upper(), c.unit or "")
        curves.append({"mnemonic": m, "unit": unit, "description": f"{c.description.split('{')[0].strip()} (LAS unit {c.unit})", "values": col(c.values)})

    ceiling_label = {"en": "ohm.m tool ceiling", "es": "ohm.m, techo de la herramienta"}
    display = {
        "groups": [{"id": "more", "label": {"en": "Other curves with findings (TBIT20/30/60, ATCO90, TNPH by matrix)",
                                            "es": "Otras curvas con hallazgos (TBIT20/30/60, ATCO90, TNPH por matriz)"}}],
        "tracks": [
            {"curves": ["GR_TMG"]},
            {"curves": [{"mnemonic": "TBIT10", "color": "res"}, {"mnemonic": "TBIT90", "color": "other"}],
             "refLines": [{"value": ceiling, "label": ceiling_label}], "width": 1.4},
            {"curves": ["TNPH"]},
            {"curves": ["DTCO_MH"]},
            {"curves": [{"mnemonic": "TBIT20", "color": "res"}, {"mnemonic": "TBIT30", "color": "other"}, {"mnemonic": "TBIT60", "color": "son", "dashed": True}],
             "refLines": [{"value": ceiling, "label": ceiling_label}], "width": 1.4, "group": "more"},
            {"curves": ["ATCO90"], "group": "more"},
            {"curves": ["TNPH_DOL", "TNPH_LIM", {"mnemonic": "TNPH_SAN", "dashed": True}], "group": "more"},
            {"type": "intervals", "title": {"en": "QC findings (run_qc)", "es": "Hallazgos de QC (run_qc)"}, "width": 2.2},
        ],
        "intervals": intervals,
    }
    logs = {
        "well": {"id": "forge-16a78-32-tcom-r08", "name": "Utah FORGE 16A(78)-32, ThruBit combo run 8 (as delivered)",
                 "source_url": "https://gdr.openei.org/submissions/1292", "licence": "CC-BY-4.0", "attribution": ATTRIBUTION},
        "depth": {"reference": log.depth_reference, "type": log.depth_type, "unit": "m",
                  "description": f"MD from KB, converted from ft (LAS unit {log.depth_unit_source}) x 0.3048; every {SUBSAMPLE}rd sample of {n_rows}",
                  "values": [round(float(d), 3) for d in depth[idx]]},
        "null_value": -999.25,
        "curves": curves,
        "display": display,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(logs, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT.relative_to(REPO)}: {OUT.stat().st_size} bytes, {len(idx)} rows, {len(intervals)} intervals "
          f"({len(findings)} findings + 1 context)")
    for iv in intervals:
        print(f"  {iv['top']:>9.2f}-{iv['base']:<9.2f} {iv['severity']:<8} {iv['label']['en']}")


if __name__ == "__main__":
    main()
