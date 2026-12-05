import numpy as np
import pytest

from conftest import KGS
from spudship_assistant.ingest import read_las
from spudship_assistant.qc import run_qc


def test_read_las_kgs_contract():
    log = read_las(KGS)
    assert log.sha256 == "940b31346a219bd37b7e3d03ecfa10d5868ca50f714137db206829ef6a385737"
    assert log.depth_unit_source == "FT"
    assert log.depth_m[0] == pytest.approx(3400 * 0.3048)
    assert log.depth_m[-1] == pytest.approx(4720 * 0.3048)
    assert log.depth_reference == "unknown"        # PDAT UNK, no DREF/LMF: never invented
    assert log.depth_type == "unknown"
    assert log.null_value == -999.25
    assert list(log.curves) == ["GR", "CN", "CD"]
    assert log.curves["GR"].unit is None           # blank unit stays None
    assert log.curves["CN"].unit == "PU"
    assert int(np.isnan(log.curves["GR"].values).sum()) == 40
    assert int(np.isnan(log.curves["CD"].values).sum()) == 1662
    assert not np.any(log.curves["CD"].values == -999.25)
    assert log.well["WELL"] == "Prouse, L., 1"


def test_unknown_depth_unit_is_not_converted(tmp_path):
    las = tmp_path / "no_unit.las"
    las.write_text(
        "~Version\n VERS. 2.0 :\n WRAP. NO :\n"
        "~Well\n STRT. 100.0 :\n STOP. 101.0 :\n STEP. 0.5 :\n NULL. -9999 :\n"
        "~Curve\n DEPT. : Depth\n GR .GAPI : Gamma ray\n"
        "~A\n100.0 50\n100.5 -9999\n101.0 60\n", encoding="ascii")
    log = read_las(las)
    assert log.depth_unit_source is None
    assert log.depth_m.tolist() == [100.0, 100.5, 101.0]   # raw numbers, not guessed as ft
    assert np.isnan(log.curves["GR"].values[1])            # header NULL -9999, not -999.25
    errors = [f for f in run_qc(log) if f.severity == "error"]
    assert [f.check for f in errors] == ["depth_unit"]
