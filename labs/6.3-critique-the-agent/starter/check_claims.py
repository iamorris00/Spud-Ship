"""Check the QC report's claims against the FORGE 16A(78)-32 logs.

    uv run python labs/6.3-critique-the-agent/starter/check_claims.py data/samples/web/forge-16a78-32/logs.json
    uv run --with pandas --with pyarrow python labs/6.3-critique-the-agent/starter/check_claims.py <logs.parquet>

Get the parquet path with: uv run python data/fetch.py forge16a-hf-logs --path
logs.json keeps every 3rd sample and has no TBIT10; logs.parquet is full resolution.
"""
import json
import statistics
import sys

SHOE_M = 1557.5  # logger casing shoe, 5,110 ft MD from KB
CEILING = 1950.0  # TBIT processing ceiling, ohm.m


def load(path):
    if path.endswith(".parquet"):
        import pandas as pd

        df = pd.read_parquet(path)
        return list(df.depth_m), {c: list(df[c]) for c in df.columns if c not in ("depth_m", "depth_ft")}
    d = json.load(open(path, encoding="utf-8"))
    return d["depth"]["values"], {c["mnemonic"]: c["values"] for c in d["curves"]}


def window(depth, values, top, base):
    v = [x for z, x in zip(depth, values) if top <= z <= base and x is not None]
    if not v:
        return "no samples"
    return f"n={len(v)} min={min(v):.3f} max={max(v):.3f} median={statistics.median(v):.3f}"


depth, curves = load(sys.argv[1])
print(f"depth {depth[0]:.1f}-{depth[-1]:.1f} m MD (KB), {len(depth)} samples")
print("curves:", ", ".join(curves))
print("RHOB in file:", any(c.startswith("RHOB") for c in curves))
for name in ("TBIT10", "TBIT20", "TBIT90"):
    if name not in curves:
        print(f"{name}: not in this file")
        continue
    v = [x for x in curves[name] if x is not None]
    at = sum(1 for x in v if x >= CEILING)
    print(f"{name}: {at} of {len(v)} samples at {CEILING} ohm.m ({100 * at / len(v):.1f}%)")
    print(f"  above shoe (< {SHOE_M} m): {window(depth, curves[name], 0, SHOE_M)}")
    print(f"  shoe to 1562.4 m:          {window(depth, curves[name], SHOE_M, 1562.4)}")
    print(f"  3218.1-3226.2 m:           {window(depth, curves[name], 3218.1, 3226.2)}")
for name in ("TBIT10", "TBIT20", "TNPH", "DTCO_MH", "GR_TMG"):
    if name in curves:
        print(f"{name} at 2090-2110 m: {window(depth, curves[name], 2090, 2110)}")
