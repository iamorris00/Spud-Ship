"""Command line: `synthwell generate --seed 42 --out DIR [--preview DIR]`; `synthwell field --seed 2026 --wells 6 --out DIR`."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .common import BANNER


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="synthwell", description=BANNER)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="generate the synthetic well SW-1")
    g.add_argument("--seed", type=int, default=42, help="random seed (same seed gives identical files)")
    g.add_argument("--out", required=True, help="output directory (keep it out of git)")
    g.add_argument("--preview", default=None, help="also write the tiny site preview (LAS + logs.json) to this directory")
    f = sub.add_parser("field", help="generate the synthetic field SW-1..SW-6 (per-well folders + wells.csv, tops.csv)")
    f.add_argument("--seed", type=int, default=2026, help="field seed (per-well seeds are derived from it)")
    f.add_argument("--wells", type=int, default=6, help="number of wells, 1..6 (SW-1 first)")
    f.add_argument("--out", required=True, help="output directory (keep it out of git)")
    args = ap.parse_args(argv)

    out = Path(args.out)
    if args.cmd == "field":
        from .field import generate_field

        generate_field(args.seed, out, args.wells)
        print(BANNER)
        total = 0
        for p in sorted(out.rglob("*")):
            if p.is_file():
                total += p.stat().st_size
                print(f"{p.stat().st_size:>12,d}  {p.relative_to(out).as_posix()}")
        print(f"{total:>12,d}  total")
        return 0

    from .pipeline import generate

    generate(args.seed, args.out, args.preview)
    print(BANNER)
    for p in sorted(out.iterdir()):
        print(f"{p.stat().st_size:>12,d}  {p.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
