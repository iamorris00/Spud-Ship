"""Spud & Ship Digital Well Assistant v0: LAS ingestion, engineering QC, MCP server."""

__version__ = "0.1.0"

from .ingest import Curve, WellLog, read_las
from .qc import Finding, run_qc

__all__ = ["Curve", "Finding", "WellLog", "read_las", "run_qc", "__version__"]
