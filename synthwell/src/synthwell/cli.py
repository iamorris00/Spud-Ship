"""Command line: `synthwell generate --seed 42 --out DIR [--preview DIR]`."""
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
    args = ap.parse_args(argv)

    from .pipeline import generate

    generate(args.seed, args.out, args.preview)
    out = Path(args.out)
    print(BANNER)
    for p in sorted(out.iterdir()):
        print(f"{p.stat().st_size:>12,d}  {p.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
