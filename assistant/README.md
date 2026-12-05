# Spud & Ship Digital Well Assistant (v0)

Reads LAS well logs, runs engineering QC and serves both to an AI agent over MCP. Read-only:
it never writes to the files it reads. Depths are reported in metres; nulls stay null; a
unit, depth reference (KB/RT/GL/MSL) or MD/TVD that the header does not state is reported as
missing, never guessed.

- `ingest.py`: `read_las(path) -> WellLog` (depth in m + source unit, reference, type, curves)
- `qc.py`: `run_qc(log) -> list[Finding]`: null runs, missing units, depth order/step/gaps,
  unknown depth unit or reference, physical bounds (GR, resistivity, neutron, density, sonic),
  saturation, flatlines, spikes. Every threshold is a named, documented constant.
- `mcp_server.py`: tools `las_header`, `las_qc`, `las_curves` (stdio)

## Install and run

```bash
cd assistant
uv sync
uv run spudship qc tests/fixtures/1032645681.las          # table
uv run spudship qc tests/fixtures/1032645681.las --json   # JSON
uv run pytest -q                                          # 5 hand-checked fixtures + MCP
```

## MCP server

Paths are restricted to `SPUDSHIP_ALLOWED_ROOT` (default: the working directory); anything
outside it, including `../` tricks, is refused. Generic client configuration:

```json
{
  "mcpServers": {
    "spudship": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/assistant", "spudship-mcp"],
      "env": { "SPUDSHIP_ALLOWED_ROOT": "/path/to/your/las/files" }
    }
  }
}
```
