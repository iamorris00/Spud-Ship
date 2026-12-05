"""Negative test: check_labs.py must fail when mistake_count disagrees with mistakes."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SCRIPT = HERE / "check_labs.py"
LAB = "0.1-first-tool"


def test_wrong_mistake_count_exits_1(tmp_path):
    lab_src = REPO / "labs" / LAB
    lab_dst = tmp_path / "labs" / LAB
    shutil.copytree(lab_src, lab_dst)

    crit_path = lab_dst / "critique.json"
    crit = json.loads(crit_path.read_text(encoding="utf-8"))
    crit["mistake_count"] = len(crit["mistakes"]) + 1
    crit_path.write_text(json.dumps(crit, ensure_ascii=False, indent=2), encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert result.returncode == 1, result.stdout + result.stderr
    assert "0.1: mistake_count is 3 but len(mistakes) is 2" in result.stdout, result.stdout


def _copy_valid_lab(tmp_path):
    """Copy lab 0.1 with its lesson pages and the manifest, so the copy passes on its own."""
    import yaml

    shutil.copytree(REPO / "labs" / LAB, tmp_path / "labs" / LAB)
    lab = yaml.safe_load((REPO / "labs" / LAB / "lab.yaml").read_text(encoding="utf-8"))
    for rel in ("data/manifest.yaml", *lab["lesson_pages"].values()):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    return tmp_path / "labs" / LAB


def test_empty_mistake_lines_exits_1(tmp_path):
    lab_dst = _copy_valid_lab(tmp_path)
    crit_path = lab_dst / "critique.json"
    crit = json.loads(crit_path.read_text(encoding="utf-8"))
    crit["mistakes"][0]["lines"] = []
    crit_path.write_text(json.dumps(crit, ensure_ascii=False, indent=2), encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert result.returncode == 1, result.stdout + result.stderr
    assert [ln for ln in result.stdout.splitlines() if not ln.startswith("WARNING")] == [
        "0.1: mistake m1 needs a non-empty 'lines' list"
    ], result.stdout


def test_dir_without_lab_yaml_exits_1(tmp_path):
    _copy_valid_lab(tmp_path)
    (tmp_path / "labs" / "9.9-empty").mkdir()

    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )

    assert result.returncode == 1, result.stdout + result.stderr
    assert [ln for ln in result.stdout.splitlines() if not ln.startswith("WARNING")] == [
        "9.9-empty: labs/ directory has no lab.yaml"
    ], result.stdout
