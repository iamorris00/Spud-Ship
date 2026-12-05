"""Copy a LAS fixture with exactly one planted defect.

    uv run python plant_defect.py tests/fixtures/well.las negative-gr tests/fixtures/negative-gr.las

Defects:
    negative-gr    GR set to -25 over 10 samples that were not null
    flipped-depth  10 depth samples in the middle of the file put in reverse order
    unit-removed   the unit of the first curve after depth that has one is erased

The input file is never changed. The script prints what it planted and where,
so you know what the test should catch.
"""

import argparse
import sys
from pathlib import Path

import lasio
import numpy as np

WINDOW = 10


def negative_gr(las):
    curve = las.curves["GR"]
    data = curve.data.copy()
    ok = ~np.isnan(data)
    # first run of WINDOW non-null samples
    for start in range(len(data) - WINDOW):
        if ok[start : start + WINDOW].all():
            break
    else:
        sys.exit("GR has no run of 10 non-null samples")
    data[start : start + WINDOW] = -25.0
    curve.data = data
    depth = las.index
    return f"GR = -25 from {depth[start]} to {depth[start + WINDOW - 1]} {las.curves[0].unit}"


def flipped_depth(las):
    curve = las.curves[0]
    data = curve.data.copy()
    start = len(data) // 2
    data[start : start + WINDOW] = data[start : start + WINDOW][::-1]
    curve.data = data
    return f"{curve.mnemonic} {data[start + WINDOW - 1]} to {data[start]} {curve.unit} in reverse order"


def unit_removed(las):
    for curve in las.curves[1:]:
        if curve.unit:
            unit, curve.unit = curve.unit, ""
            return f"{curve.mnemonic} unit {unit!r} erased"
    sys.exit("no curve after depth has a unit to remove")


DEFECTS = {
    "negative-gr": negative_gr,
    "flipped-depth": flipped_depth,
    "unit-removed": unit_removed,
}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path, help="clean LAS fixture (read only)")
    parser.add_argument("defect", choices=sorted(DEFECTS))
    parser.add_argument("output", type=Path, help="where to write the defective copy")
    args = parser.parse_args()

    if args.output.resolve() == args.source.resolve():
        sys.exit("output must be a different file from source")
    las = lasio.read(args.source)
    where = DEFECTS[args.defect](las)
    with args.output.open("w") as fh:
        las.write(fh, version=2.0)
    print(f"planted {args.defect}: {where} -> {args.output}")


if __name__ == "__main__":
    main()
