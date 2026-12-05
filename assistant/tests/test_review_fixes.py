"""Regression tests for review findings: US survey feet and the MCP allowed root."""
from pathlib import Path

import pytest

from spudship_assistant import ingest
from spudship_assistant import mcp_server
from mcp.server.mcpserver.exceptions import ToolError


def test_us_survey_feet_use_the_survey_factor():
    assert ingest._depth_factor("USFT") == pytest.approx(1200 / 3937)
    assert ingest._depth_factor("ft") == 0.3048
    # 10,000 US ft is 3048.006 m, not 3048.000 m
    assert 10_000 * ingest._depth_factor("US FT") == pytest.approx(3048.006096, abs=1e-6)


@pytest.mark.parametrize("root", [lambda: Path.home(), lambda: Path(Path.cwd().anchor)])
def test_mcp_refuses_home_or_drive_root(monkeypatch, root):
    monkeypatch.setenv("SPUDSHIP_ALLOWED_ROOT", str(root()))
    with pytest.raises(ToolError):
        mcp_server.allowed_root()
