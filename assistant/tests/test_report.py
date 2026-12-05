"""The report is traceable: provenance is present and every findings-table number is run_qc's."""
import re

import pytest

from spudship_assistant import __version__, qc, read_las, run_qc
from spudship_assistant.report import build_report, main

from conftest import FORGE, KGS


def _section(text: str, heading: str) -> str:
    return text.split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]


def _table_rows(section: str) -> list[list[str]]:
    rows = [ln for ln in section.splitlines() if re.match(r"^\| \d+ \|", ln)]
    return [[c.strip() for c in re.split(r"(?<!\\)\|", r)[1:-1]] for r in rows]


@pytest.mark.parametrize("path", [KGS, FORGE], ids=["kgs", "forge"])
def test_findings_table_equals_run_qc(path):
    log = read_las(path)
    findings = run_qc(log)
    rows = _table_rows(_section(build_report(log, "test"), "4. QC findings"))
    assert len(rows) == len(findings) > 0
    for row, f in zip(rows, findings):
        _, severity, check, curve, top, base, count, message = row
        assert (severity, check, curve) == (f.severity, f.check, f.curve or "-")
        assert (float(top) if top else None) == f.top_m
        assert (float(base) if base else None) == f.base_m
        assert int(count) == f.count
        assert message == f.message.replace("|", "\\|")


@pytest.mark.parametrize("path", [KGS, FORGE], ids=["kgs", "forge"])
def test_provenance_block(path):
    log = read_las(path)
    prov = _section(build_report(log, "python -m spudship_assistant.report x.las"),
                    "6. Provenance")
    assert f"| input sha256 | {log.sha256} |" in prov
    assert f"| assistant version | {__version__} |" in prov
    assert "| command | python -m spudship_assistant.report x.las |" in prov
    assert re.search(r"\| git commit \| ([0-9a-f]{40} \(|not available)", prov)
    assert re.search(r"\| generated \(UTC\) \| \d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00 \|", prov)
    assert f"SPIKE_K={qc.SPIKE_K}" in prov


def test_depth_section_never_invents_tvd():
    kgs = _section(build_report(read_las(KGS), "test"), "2. Depth")
    assert "MD or TVD: unknown (not stated in the header" in kgs
    assert "Reference: unknown (not stated in the header)" in kgs
    forge = _section(build_report(read_las(FORGE), "test"), "2. Depth")
    assert "MD or TVD: MD" in forge and "Reference: KB" in forge


def test_qc_failure_is_reported_not_hidden(monkeypatch):
    def boom(log):
        raise ValueError("synthetic failure")
    monkeypatch.setattr(qc, "run_qc", boom)
    section = _section(build_report(read_las(KGS), "test"), "4. QC findings")
    assert "QC DID NOT COMPLETE" in section and "ValueError: synthetic failure" in section


def test_cli_writes_report_and_leaves_input_unchanged(tmp_path, capsys):
    before = KGS.read_bytes()
    assert main([str(KGS), "--out", str(tmp_path), "--no-plots"]) == 0
    text = (tmp_path / "1032645681.report.md").read_text(encoding="utf-8")
    assert "Plots omitted: not requested" in text
    assert "--no-plots" in _section(text, "6. Provenance")
    assert KGS.read_bytes() == before
