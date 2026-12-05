"""Shared fixtures for the QC tests.

Layout expected in your repository:
    plant_defect.py
    tests/conftest.py
    tests/fixtures/well.las     <- copy of data/samples/kgs/1032645681.las
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "well.las"


@pytest.fixture
def clean_las(tmp_path):
    """A private copy of the clean fixture, so no test can damage the original."""
    path = tmp_path / "well.las"
    shutil.copyfile(FIXTURE, path)
    return path


@pytest.fixture
def planted(tmp_path):
    """planted("negative-gr") -> path to a copy of the fixture with that one defect."""

    def make(defect):
        out = tmp_path / f"{defect}.las"
        subprocess.run(
            [sys.executable, str(ROOT / "plant_defect.py"), str(FIXTURE), defect, str(out)],
            check=True,
        )
        return out

    return make
