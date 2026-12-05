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
