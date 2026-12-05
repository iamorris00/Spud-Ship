"""Lab 2.1 acceptance: reproduce the hand-checked defect lists and never modify the data."""
import hashlib
import importlib.util

import pytest
import yaml

from conftest import ALL_LAS, FIXTURES
from spudship_assistant.ingest import read_las, sha256_file
from spudship_assistant.qc import run_qc

CRITICAL = {"warning", "error"}


def _matches(finding, exp: dict, tol: float) -> bool:
    if finding.check != exp["check"] or finding.curve != exp.get("curve"):
        return False
    if "severity" in exp and finding.severity != exp["severity"]:
        return False
    for key in ("top_m", "base_m"):
        if key in exp and (getattr(finding, key) is None
                           or abs(getattr(finding, key) - exp[key]) > tol):
            return False
    if "count" in exp and finding.count != exp["count"]:
        return False
    if "count_between" in exp and not (exp["count_between"][0] <= finding.count
                                       <= exp["count_between"][1]):
        return False
    return True


@pytest.mark.parametrize("las", ALL_LAS, ids=lambda p: p.stem[:24])
def test_expected_findings(las):
    spec = yaml.safe_load(las.with_suffix(".expected_findings.yaml").read_text())
    tol = spec["tolerance_m"]
    findings = run_qc(read_las(las))
    missing = [e for e in spec["expected"] if not any(_matches(f, e, tol) for f in findings)]
    assert not missing, f"expected but not reported: {missing}"
    unexpected = [f for f in findings if f.severity in CRITICAL
                  and not any(_matches(f, e, tol) for e in spec["expected"])]
    assert not unexpected, f"reported but not hand-checked: {unexpected}"


def test_run_qc_never_modifies_input():
    assert len(ALL_LAS) == 5
    for las in ALL_LAS:
        file_before = sha256_file(las)
        log = read_las(las)
        arrays = [log.depth_m, *(c.values for c in log.curves.values())]
        before = [hashlib.sha256(a.tobytes()).hexdigest() for a in arrays]
        run_qc(log)
        assert [hashlib.sha256(a.tobytes()).hexdigest() for a in arrays] == before
        assert sha256_file(las) == file_before == log.sha256
        assert not any(a.flags.writeable for a in arrays)   # read-only by construction


def test_synthetic_fixtures_are_reproducible(tmp_path):
    spec = importlib.util.spec_from_file_location("make_synthetic",
                                                  FIXTURES / "make_synthetic.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for path in module.write_all(tmp_path):
        assert path.read_bytes() == (FIXTURES / path.name).read_bytes(), path.name
