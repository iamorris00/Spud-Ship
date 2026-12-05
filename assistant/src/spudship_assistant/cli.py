"""Command line: `spudship qc <file.las> [--json]`."""
from __future__ import annotations

import argparse
import json
import sys

from .ingest import read_las
from .qc import run_qc


def _table(rows: list[list[str]]) -> str:
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    lines = ["  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip() for r in rows]
    lines.insert(1, "  ".join("-" * w for w in widths))
    return "\n".join(lines)


def cmd_qc(path: str, as_json: bool) -> int:
    log = read_las(path)
    findings = run_qc(log)
    if as_json:
        print(json.dumps({"file": log.source_path, "sha256": log.sha256,
                          "findings": [f.to_dict() for f in findings]}, indent=2))
        return 0
    print(f"{log.source_path}\nsha256 {log.sha256}\n"
          f"depth {log.depth_unit_source or 'unit unknown'} -> m, "
          f"reference {log.depth_reference}, type {log.depth_type}, {len(log.curves)} curves\n")
    rows = [["severity", "check", "curve", "interval (m)", "count", "message"]]
    for f in findings:
        interval = "" if f.top_m is None else f"{f.top_m:.2f}-{f.base_m:.2f}"
        rows.append([f.severity, f.check, f.curve or "-", interval, str(f.count), f.message])
    print(_table(rows))
    counts = {s: sum(f.severity == s for f in findings) for s in ("error", "warning", "info")}
    print(f"\n{len(findings)} findings: " + ", ".join(f"{n} {s}" for s, n in counts.items()))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="spudship", description="Spud & Ship Well Assistant")
    sub = parser.add_subparsers(dest="command", required=True)
    qc = sub.add_parser("qc", help="run engineering QC on a LAS file (read-only)")
    qc.add_argument("file", help="path to a .las file")
    qc.add_argument("--json", action="store_true", help="print findings as JSON")
    args = parser.parse_args(argv)
    if args.command == "qc":
        return cmd_qc(args.file, args.json)
    return 2


if __name__ == "__main__":
    sys.exit(main())
