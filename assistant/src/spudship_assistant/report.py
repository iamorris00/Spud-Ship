"""Traceable engineering report for one LAS file: `python -m spudship_assistant.report`.

    python -m spudship_assistant.report <file.las> --out <dir> [--html] [--no-plots]

Writes <dir>/<stem>.report.md (and <stem>.report.html with --html, <stem>.tracks.png when
matplotlib is installed). Sections, always in this order:
  1. Well header         as written in the ~Well section
  2. Depth               source unit, reference and MD/TVD exactly as ingest found them
  3. Curves              unit (or "not stated"), valid samples
  4. QC findings         every Finding from run_qc, numbers unrounded beyond run_qc's own;
                         if run_qc raises, the section says so: it is never left out
  5. Plots               PNG tracks, or the reason they were omitted
  6. Provenance          input sha256, assistant version, git commit (and whether the
                         assistant source had uncommitted changes), command line, timestamp,
                         QC thresholds and library versions

Read-only on the input. Optional dependencies: matplotlib (plots), markdown (HTML).
"""
from __future__ import annotations

import argparse
import platform
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import lasio
import numpy as np

from . import __version__, qc
from .ingest import WellLog, read_las

# Header items shown first in section 1, in this order, when present.
HEADER_KEYS = ("WELL", "COMP", "FLD", "LOC", "CNTY", "STAT", "CTRY", "UWI", "API", "DATE", "SRVC")
# QC thresholds copied into the provenance block, so an auditor sees what the run used.
QC_PARAMS = ("SPIKE_K", "SPIKE_WINDOW", "SPIKE_MAX_WIDTH", "FLAT_MIN_RUN", "SAT_MIN_RUN",
             "GAP_FACTOR", "STEP_TOLERANCE")
SRC_DIR = Path(__file__).resolve().parent


def _git(*args: str) -> str | None:
    try:
        out = subprocess.run(["git", *args], cwd=SRC_DIR, capture_output=True, text=True,
                             timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def provenance(log: WellLog, command: str) -> dict[str, str]:
    commit = _git("rev-parse", "HEAD")
    if commit is None:
        commit_text = "not available (not a git checkout, or git not installed)"
    else:
        dirty = _git("status", "--porcelain", "--", ".")
        commit_text = commit + (" (assistant source has UNCOMMITTED changes: this commit "
                                "alone does not reproduce the report)" if dirty else " (clean)")
    return {
        "input file": Path(log.source_path).name,  # the sha256 identifies it, not the path
        "input sha256": log.sha256,
        "assistant version": __version__,
        "git commit": commit_text,
        "command": command,
        "generated (UTC)": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "QC thresholds": ", ".join(f"{k}={getattr(qc, k)}" for k in QC_PARAMS),
        "software": (f"python {platform.python_version()}, lasio {lasio.__version__}, "
                     f"numpy {np.__version__}"),
    }


def _num(x: float | None) -> str:
    return "" if x is None else repr(x)


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def findings_table(findings: list[qc.Finding]) -> list[str]:
    rows = ["| # | severity | check | curve | top (m) | base (m) | count | message |",
            "|---|---|---|---|---|---|---|---|"]
    for i, f in enumerate(findings, 1):
        rows.append(f"| {i} | {f.severity} | {f.check} | {f.curve or '-'} | {_num(f.top_m)} | "
                    f"{_num(f.base_m)} | {f.count} | {_cell(f.message)} |")
    return rows


def plot_tracks(log: WellLog, png: Path) -> str | None:
    """Write one track per curve against depth. Returns the reason if no plot was made."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return "matplotlib is not installed (`pip install matplotlib`)"
    names = list(log.curves)
    if not names:
        return "the file has no curves besides depth"
    fig, axes = plt.subplots(1, len(names), figsize=(1.8 * len(names) + 1, 8), sharey=True,
                             squeeze=False)
    for ax, name in zip(axes[0], names):
        c = log.curves[name]
        ax.plot(c.values, log.depth_m, lw=0.6)  # NaN breaks the line: nulls are not drawn
        ax.set_title(f"{name}\n{c.unit or 'unit not stated'}", fontsize=8)
        ax.tick_params(labelsize=7)
        ax.grid(alpha=0.3)
    unit = "m" if log.depth_unit_source else "unit unknown"
    axes[0][0].set_ylabel(f"Depth ({unit}, {log.depth_type}, ref {log.depth_reference})")
    axes[0][0].invert_yaxis()
    fig.suptitle(f"{log.well.get('WELL') or Path(log.source_path).name}", fontsize=10)
    fig.tight_layout()
    fig.savefig(png, dpi=110)
    plt.close(fig)
    return None


def build_report(log: WellLog, command: str, png: Path | None = None) -> str:
    """Markdown report. `png`: where to write the plot (None = no plots requested)."""
    title = log.well.get("WELL") or Path(log.source_path).name
    md = [f"# Engineering report: {title}", ""]

    md += ["## 1. Well header", "", "| item | value |", "|---|---|"]
    keys = [k for k in HEADER_KEYS if log.well.get(k)]
    md += [f"| {k} | {_cell(log.well[k])} |" for k in keys] or ["| (none) | |"]

    d = log.depth_m
    unit = "m" if log.depth_unit_source else "unit unknown"
    step = np.diff(d)
    md += ["", "## 2. Depth", "",
           f"- Source unit: {log.depth_unit_source or 'NOT STATED'}"
           f" (converted to m: {'yes' if log.depth_unit_source else 'no'})",
           f"- Reference: {log.depth_reference}"
           + (f" (header: `{log.depth_reference_raw}`)" if log.depth_reference_raw else
              " (not stated in the header)"),
           f"- MD or TVD: {log.depth_type}"
           + (" (not stated in the header; do not call it TVD)" if log.depth_type == "unknown"
              else ""),
           f"- Range: {round(float(np.nanmin(d)), 3)} to {round(float(np.nanmax(d)), 3)} "
           f"{unit}, {d.size} samples, median step {round(float(np.nanmedian(step)), 4)} {unit}"
           if step.size else f"- Range: {d.size} sample(s)"]

    md += ["", "## 3. Curves", "", "| curve | unit | description | valid samples |",
           "|---|---|---|---|"]
    for name, c in log.curves.items():
        md.append(f"| {name} | {c.unit or 'not stated'} | {_cell(c.description)} | "
                  f"{int(np.count_nonzero(~np.isnan(c.values)))} |")

    md += ["", "## 4. QC findings", ""]
    try:
        findings = qc.run_qc(log)
    except Exception as e:  # the section must say QC failed, never vanish
        md += [f"**QC DID NOT COMPLETE:** `{type(e).__name__}: {e}`. "
               "The absence of findings below means nothing; do not use this report "
               "as a QC sign-off."]
    else:
        counts = {s: sum(f.severity == s for f in findings) for s in qc.SEVERITIES}
        md += [f"{len(findings)} findings: "
               + ", ".join(f"{n} {s}" for s, n in counts.items()) + ".", ""]
        md += findings_table(findings) if findings else ["No findings."]

    md += ["", "## 5. Plots", ""]
    if png is None:
        md.append("Plots omitted: not requested (`--no-plots`).")
    else:
        reason = plot_tracks(log, png)
        md.append(f"Plots omitted: {reason}." if reason else f"![Curve tracks]({png.name})")

    md += ["", "## 6. Provenance", "", "| item | value |", "|---|---|"]
    md += [f"| {k} | {_cell(v)} |" for k, v in provenance(log, command).items()]
    return "\n".join(md) + "\n"


def to_html(markdown_text: str, title: str) -> str:
    import markdown  # optional dependency, only for --html
    body = markdown.markdown(markdown_text, extensions=["tables"])
    return (f"<!doctype html>\n<html><head><meta charset=\"utf-8\"><title>{title}</title>"
            f"</head><body>\n{body}\n</body></html>\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m spudship_assistant.report",
                                     description="Traceable engineering report for a LAS file")
    parser.add_argument("file", help="path to a .las file")
    parser.add_argument("--out", default=".", help="output directory (default: current)")
    parser.add_argument("--html", action="store_true", help="also write HTML (needs markdown)")
    parser.add_argument("--no-plots", action="store_true", help="do not draw curve tracks")
    args = parser.parse_args(argv)

    raw = sys.argv[1:] if argv is None else argv
    command = shlex.join(["python", "-m", "spudship_assistant.report", *raw])
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = Path(args.file).stem
    log = read_las(args.file)
    text = build_report(log, command, None if args.no_plots else out / f"{stem}.tracks.png")
    md_path = out / f"{stem}.report.md"
    md_path.write_text(text, encoding="utf-8")
    print(md_path)
    if args.html:
        html_path = out / f"{stem}.report.html"
        html_path.write_text(to_html(text, stem), encoding="utf-8")
        print(html_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
