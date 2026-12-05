# Starter · Lab 2.1

You give your agent two things: **tools** (a read-only LAS server it can call) and a **skill** (written instructions for when and how to use them). Then you check that the pair reproduces a hand-checked list of defects.

| File | What it is |
|---|---|
| `hand-checked-defects.md` | The five files, how to get them, and the defects you must reproduce. Start here |
| `skills/las-qc/SKILL.md` | A starter "LAS QC" skill in the open Agent Skills format. Edit it, then install it in your agent |
| `skills/las-qc/SKILL.es.md` | The same skill in Spanish. To use it, copy it over `SKILL.md` |

## 1 · Get the five files

Follow `hand-checked-defects.md`. You end with a folder `qc5/` holding five LAS files and a checksum of each.

## 2 · Run the QC tool by hand first

The reference LAS tools live in `assistant/` (a uv project). From the repo root:

```bash
cd assistant
uv run spudship qc ../qc5/1032645681.las
uv run spudship qc ../qc5/1032645681.las --json
```

Run it on all five files before you involve the agent. You should know what the tool says before you read what the agent says about it.

## 3 · Connect the MCP server

The same checks are exposed as an MCP server over stdio, with three read-only tools:

| Tool | Arguments | Returns |
|---|---|---|
| `las_header` | `path` | Well section, curves with units, NULL value, depth unit and reference |
| `las_qc` | `path` | Findings: nulls, missing units, depth order and step, depth reference, physical bounds, saturation and flatlines, spikes |
| `las_curves` | `path`, `mnemonics`, `top_m`, `base_m`, `max_points` | Curve values over an interval in metres, nulls as `null` |

Most agents read a JSON block like this one. The file name and where it goes depend on your agent: see its page in [`agents/`](../../../agents/). Replace both paths with absolute paths on your machine.

```json
{
  "mcpServers": {
    "spudship-las": {
      "command": "uv",
      "args": [
        "run", "--directory", "/absolute/path/to/Spud-Ship/assistant",
        "python", "-m", "spudship_assistant.mcp_server"
      ],
      "env": {
        "SPUDSHIP_ALLOWED_ROOT": "/absolute/path/to/Spud-Ship/qc5"
      }
    }
  }
}
```

`SPUDSHIP_ALLOWED_ROOT` limits the server to that folder: the agent cannot point the tools at any other file on your disk. Keep it as narrow as you can.

Check the connection: ask your agent to "list the tools you have from spudship-las". It should name all three. If it names none, fix the connection before going on; do not let it fall back to writing its own parser.

## 4 · Install and edit the skill

Copy `skills/las-qc/` into the skills folder your agent reads (see its page in `agents/`). The folder name must match the `name` in the frontmatter: `las-qc`.

Read the skill before you install it. Change at least one thing for your own field practice (a bound, a severity, the depth references your company uses) and note why.

## 5 · Run the acceptance test

In a fresh session, ask: "QC every LAS file in qc5/." Do not mention the skill or the tools. Then compare the agent's tables with `hand-checked-defects.md`, row by row, and run the checksum line again.

## Data sources

- KGS: "The source of this material is the Kansas Geological Survey website at http://www.kgs.ku.edu/. All Rights Reserved." Free use and redistribution with citation (https://www.kgs.ku.edu/General/copyright.html).
- Utah FORGE 16A(78)-32 (CC BY 4.0): Gilmour et al. (2021), Well 16A(78)-32 Logs, https://doi.org/10.15121/1777912; McLennan et al. (2021), Well 16A(78)-32 Drilling Data, https://doi.org/10.15121/1776602.
