"""End to end: the CLI and the MCP server (in-process, no network, no subprocess)."""
import asyncio
import json
import shutil

from mcp import Client

from conftest import KGS
from spudship_assistant import cli
from spudship_assistant.mcp_server import mcp


def test_cli_json(capsys):
    assert cli.main(["qc", str(KGS), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["sha256"].startswith("940b3134")
    nulls = {f["curve"]: f["count"] for f in out["findings"] if f["check"] == "null_run"}
    assert nulls == {"CD": 1662, "GR": 40}


def _call(tool: str, args: dict):
    async def go():
        async with Client(mcp) as client:
            names = {t.name for t in (await client.list_tools()).tools}
            assert names == {"las_header", "las_qc", "las_curves"}
            return await client.call_tool(tool, args)
    return asyncio.run(go())


def _payload(result) -> dict:
    assert not result.is_error, result.content
    return result.structured_content or json.loads(result.content[0].text)


def test_mcp_tools_in_process(monkeypatch):
    monkeypatch.setenv("SPUDSHIP_ALLOWED_ROOT", str(KGS.parent))
    header = _payload(_call("las_header", {"path": KGS.name}))
    assert header["depth"]["reference"] == "unknown"
    assert {c["mnemonic"]: c["unit"] for c in header["curves"]}["GR"] is None
    qc = _payload(_call("las_qc", {"path": KGS.name}))
    assert {"null_run", "missing_unit", "depth_reference"} <= {f["check"] for f in qc["findings"]}
    curves = _payload(_call("las_curves", {"path": KGS.name, "mnemonics": ["GR", "CD"],
                                           "top_m": 1430.0, "base_m": 1440.0,
                                           "max_points": 10}))
    assert curves["samples"] <= 10
    assert all(1430.0 <= d <= 1440.0 for d in curves["depth_m"])
    assert curves["curves"]["GR"]["values"][-1] is None       # null in the file -> null
    assert curves["curves"]["CD"]["unit"] == "PU"


def test_mcp_rejects_paths_outside_root(monkeypatch, tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    shutil.copy(KGS, root / "inside.las")
    shutil.copy(KGS, tmp_path / "outside.las")
    monkeypatch.setenv("SPUDSHIP_ALLOWED_ROOT", str(root))
    assert _payload(_call("las_header", {"path": "inside.las"}))["sha256"].startswith("940b")
    for bad in ("../outside.las", str(tmp_path / "outside.las"), "sub/../../outside.las"):
        for tool in ("las_header", "las_qc"):
            result = _call(tool, {"path": bad})
            assert result.is_error and "outside the allowed root" in result.content[0].text
