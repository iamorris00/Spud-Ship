"""Local, read-only MCP server (stdio) for LAS files.

Tools: las_header, las_qc, las_curves. Every path is resolved and must sit inside the
allow-listed root: env SPUDSHIP_ALLOWED_ROOT, default the current working directory.
Nothing is ever written.

Run: uv run spudship-mcp     (or: uv run python -m spudship_assistant.mcp_server)
"""
from __future__ import annotations

import logging
import math
import os
from pathlib import Path

import numpy as np
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from .ingest import WellLog, read_las
from .qc import run_qc

logging.getLogger("lasio").setLevel(logging.WARNING)  # keep encoding chatter off stderr

MAX_POINTS_CAP = 20_000  # hard ceiling per curve, whatever the client asks for
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True,
                            openWorldHint=False)

mcp = MCPServer("spudship-well-assistant",
                instructions="Read-only tools for LAS well logs: header, QC findings, curve "
                             "values. Depths are in metres; nulls are returned as null.")


def allowed_root() -> Path:
    root = Path(os.environ.get("SPUDSHIP_ALLOWED_ROOT") or os.getcwd()).resolve()
    # Refuse roots that would expose a whole drive or the user's home folder.
    if root == Path(root.anchor) or root == Path.home().resolve():
        raise ToolError(
            f"Refused: allowed root {root} is a drive root or the home folder. "
            "Set SPUDSHIP_ALLOWED_ROOT to the folder that holds your LAS files."
        )
    return root


def safe_path(path: str) -> Path:
    """Resolve `path` (relative to the root, or absolute) and refuse anything outside it."""
    root = allowed_root()
    p = Path(path)
    candidate = (p if p.is_absolute() else root / p).resolve()  # resolves ../ and symlinks
    try:
        inside = os.path.normcase(os.path.commonpath([root, candidate])) == \
            os.path.normcase(str(root))
    except ValueError:  # different drives on Windows
        inside = False
    if not inside:
        raise ToolError(f"Refused: {path} is outside the allowed root {root}")
    if candidate.suffix.lower() != ".las":
        raise ToolError(f"Refused: {path} is not a .las file")
    if not candidate.is_file():
        raise ToolError(f"Not found: {path}")
    return candidate


def _num(x: float, ndigits: int = 4) -> float | None:
    """JSON-safe number: NaN (null in the file) becomes None, rounded for readability."""
    return None if x is None or math.isnan(x) else round(float(x), ndigits)


def _load(path: str) -> WellLog:
    return read_las(safe_path(path))


@mcp.tool(annotations=READ_ONLY)
def las_header(path: str) -> dict:
    """Header of a LAS file: well metadata, depth unit/reference/type, curves and null counts."""
    log = _load(path)
    d = log.depth_m
    return {
        "path": log.source_path, "sha256": log.sha256, "las_version": log.las_version,
        "well": log.well,
        "depth": {"mnemonic": log.depth_mnemonic, "source_unit": log.depth_unit_source,
                  "reference": log.depth_reference, "reference_header": log.depth_reference_raw,
                  "type": log.depth_type, "top_m": _num(np.nanmin(d)),
                  "base_m": _num(np.nanmax(d)), "samples": int(d.size)},
        "null_value": log.null_value,
        "curves": [{"mnemonic": c.mnemonic, "unit": c.unit, "description": c.description,
                    "nulls": int(np.isnan(c.values).sum())} for c in log.curves.values()],
    }


@mcp.tool(annotations=READ_ONLY)
def las_qc(path: str) -> dict:
    """Engineering QC findings (check, severity, curve, interval in m, count, message)."""
    log = _load(path)
    return {"path": log.source_path, "sha256": log.sha256,
            "findings": [f.to_dict() for f in run_qc(log)]}


@mcp.tool(annotations=READ_ONLY)
def las_curves(path: str, mnemonics: list[str], top_m: float | None = None,
               base_m: float | None = None, max_points: int = 2000) -> dict:
    """Curve values between top_m and base_m (metres), decimated to at most max_points.

    Decimation keeps every k-th sample, so it can hide spikes: use las_qc to find them.
    """
    log = _load(path)
    missing = [m for m in mnemonics if m not in log.curves]
    if missing:
        raise ToolError(f"Unknown curves {missing}; available: {list(log.curves)}")
    n_max = max(1, min(int(max_points), MAX_POINTS_CAP))
    d = log.depth_m
    keep = np.ones(d.size, dtype=bool)
    with np.errstate(invalid="ignore"):
        if top_m is not None:
            keep &= d >= top_m
        if base_m is not None:
            keep &= d <= base_m
    idx = np.flatnonzero(keep)
    stride = max(1, math.ceil(idx.size / n_max))
    idx = idx[::stride]
    return {
        "path": log.source_path, "depth_reference": log.depth_reference,
        "depth_type": log.depth_type, "stride": stride, "samples": int(idx.size),
        "depth_m": [_num(v) for v in d[idx]],
        "curves": {m: {"unit": log.curves[m].unit,
                       "values": [_num(v, 6) for v in log.curves[m].values[idx]]}
                   for m in mnemonics},
    }


def main() -> None:
    mcp.run("stdio")


if __name__ == "__main__":
    main()
