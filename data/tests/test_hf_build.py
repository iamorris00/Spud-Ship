"""Tests for the Hugging Face build and publish scripts (no network).

Run: uv run pytest -q data/tests   (needs the hf extra: uv sync --extra hf)
"""
import sys
from pathlib import Path

import pytest

pa = pytest.importorskip("pyarrow")

DATA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DATA))
sys.path.insert(0, str(DATA / "hf"))

import build_forge16a as b  # noqa: E402
import fetch  # noqa: E402
import publish  # noqa: E402

CSV = (
    "Time,Weight on Bit,Slips Set,RigEventCode,Total Depth\r\n"
    "10/25/20 12:38,,0,5,-999.25\r\n"
    "10/25/20 12:38,12.5,-999.25,164,100.0\r\n"
    "11/1/20 1:59,-999.25,1,,nan\r\n"
    "11/1/20 1:00,3.25,1,999,10987.5\r\n"
)


def test_drilling_nulls_types_units(tmp_path):
    p = tmp_path / "d.csv"
    p.write_bytes(CSV.encode("latin1"))
    t, info = b.build_drilling(p)
    assert t.schema.names == ["row", "time_local", "weight_on_bit", "slips_set", "rig_event_code", "total_depth"]
    assert t["weight_on_bit"].to_pylist() == [None, 12.5, None, 3.25]
    assert t["slips_set"].type == pa.int16() and t["slips_set"].to_pylist() == [0, None, 1, 1]
    assert t["rig_event_code"].type == pa.int32() and t["rig_event_code"].to_pylist() == [5, 164, None, 999]
    assert t["total_depth"].to_pylist() == [None, 100.0, None, 10987.5]
    assert t["time_local"].type == pa.timestamp("s") and t["time_local"].type.tz is None
    assert info["backsteps"] == [("2020-11-01 01:59:00", "2020-11-01 01:00:00")]
    assert info["nulled"] == {"Weight on Bit": 1, "Slips Set": 1, "RigEventCode": 0, "Total Depth": 1}
    md = {k.decode(): v.decode() for k, v in t.schema.field("weight_on_bit").metadata.items()}
    assert md["unit"] == "klbf" and md["source_name"] == "Weight on Bit" and md["unit_basis"]


def test_publish_dry_run_and_repo_id(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SPUDSHIP_DATA_DIR", str(tmp_path))
    folder = tmp_path / "hf" / "forge16a"
    folder.mkdir(parents=True)
    for name in publish.FILES:
        (folder / name).write_bytes(b"x" * 10)
    (folder / "stray.txt").write_text("not uploaded")
    assert publish.main(["someone/test", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert all(name in out for name in publish.FILES) and "stray.txt" not in out
    for bad in ("noslash", "../x/y", "a/b/c", "a/.."):
        with pytest.raises(SystemExit):
            publish.main([bad, "--dry-run"])
    with pytest.raises(SystemExit):  # a token can never be passed on the command line
        publish.main(["someone/test", "--token", "abc"])
    assert fetch.data_dir() == tmp_path
