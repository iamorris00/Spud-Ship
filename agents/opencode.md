# OpenCode

**Checked: 2026-12-05.** Agents change fast. Re-open the sources before each cohort. Facts not confirmed on a source page are marked "unverified".

> **Data safety**
> - Do not put confidential company data (well data, reports, code, credentials) into a consumer AI tool. A hosted model sends your prompts and the files the agent reads to the provider's servers.
> - For confidential data, use a local model on your own laptop (see "Use a local model" below), or a tool your company has approved.
> - Ollama also offers cloud models (names ending in `:cloud`) that run on Ollama's servers. Those are not local.
> - The course labs use public data, so a hosted model is fine for them.

## What it is

An open-source coding agent with a terminal interface, a desktop app and a web interface. It can use many hosted model providers or a local model through Ollama, LM Studio or vLLM. Licence: MIT (from [AGENT_OPTIONS.md](AGENT_OPTIONS.md)).

The docs on opencode.ai now describe OpenCode **V2**. V1 uses different config field names; this page follows V2.

## Cost and free tier

- The agent is free.
- A local model through Ollama costs nothing but your hardware. OpenCode finds Ollama at `127.0.0.1:11434` by itself.
- OpenCode Go is an optional paid plan: $10/month.
- Hosted free models: unverified.
- Disk use of the agent: unverified. Local models: several GB each (unverified).

## Install on Windows / macOS / Linux

**Windows.** The docs say "Windows package managers are not supported". Download the standalone Windows CLI binary (x64 or ARM64) or the Desktop build from the links on https://opencode.ai/docs/ .

**macOS / Linux:**

```bash
curl -fsSL https://opencode.ai/v2/install | bash
```

**Any OS with Node.js:**

```bash
npm install -g @opencode/cli
```

**macOS with Homebrew:**

```bash
brew install anomalyco/tap/opencode-v2
```

Source for all install commands: https://opencode.ai/docs/

## Make it read AGENTS.md

Nothing to set up. OpenCode loads `AGENTS.md` from the current folder and every parent folder up to the project root, plus a global `~/.config/opencode/AGENTS.md`. In a folder with no `AGENTS.md` it reads `CLAUDE.md` instead.

Source: https://opencode.ai/docs/rules/

## Permissions: start small

By default OpenCode **allows** every action (only `.env` reads ask). Change that before you start. Put this in `opencode.jsonc`:

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "permissions": [
    { "action": "edit", "resource": "*", "effect": "ask" },
    { "action": "shell", "resource": "*", "effect": "ask" },
    { "action": "external_directory", "resource": "*", "effect": "ask" }
  ]
}
```

Now OpenCode asks before every file edit, every shell command and any access outside the project. The last matching rule wins, so add narrow `allow` rules (for example `git status *`) after these once you trust them. The shipped `plan` agent also denies edits, which is useful for planning first.

Source: https://opencode.ai/docs/permissions/

## Use a local model

Supported. Start Ollama and pull a model; OpenCode discovers it without an account:

```bash
ollama serve
ollama pull qwen3:8b
```

Then pick the model with `/models`. LM Studio (`http://127.0.0.1:1234/v1`) is also discovered. `qwen3:8b` is the docs' example, not a course recommendation; its size and quality for these labs are unverified.

Install Ollama: Windows `irm https://ollama.com/install.ps1 | iex`, macOS/Linux `curl -fsSL https://ollama.com/install.sh | sh` (source: https://ollama.com/download).

Source: https://opencode.ai/docs/providers/

## Run lab 0.1 with it

1. Make a working folder with a `data/` subfolder. Copy `data/samples/kgs/1032645681.las` from this repo to `data/well.las`, and copy this repo's `AGENTS.md` into the folder so the oilfield conventions (nulls, depth reference, units) load. See [the starter README](../labs/0.1-first-tool/starter/README.md).
2. Add the `opencode.jsonc` from "Permissions: start small" to the folder.
3. Open a terminal in the folder and run `opencode`. Choose a model with `/models` (or connect a provider with `/connect`).
4. Climb the ladder in [PROMPTS.md](../labs/0.1-first-tool/starter/PROMPTS.md): paste Level 1, then Level 2, then Level 3. Read every edit and command before you approve it.
5. Check the acceptance criterion yourself: every curve shows its unit and depth reference, nulls (-999.25) are gaps, and the GR curve (no unit in the header) is handled honestly. Ask the agent what it ran to check each point.

## Troubleshooting

1. **"No model is available for session".** No model is selected. Finish provider setup with `/connect`, then choose a model in `/models`.
2. **"Ollama has no models".** Make sure `ollama serve` is running and you pulled a model. OpenCode only lists models whose Ollama metadata reports the completion capability, so embedding-only models never appear.
3. **Something else fails.** Read the log at `~/.local/share/opencode/log/opencode.log`. Remove API keys, prompts and file contents before you share it.

Sources for these items: https://opencode.ai/docs/providers/ , https://opencode.ai/docs/troubleshooting/

## Sources

Opened 2026-12-05:

- https://opencode.ai/docs/
- https://opencode.ai/docs/rules/
- https://opencode.ai/docs/permissions/
- https://opencode.ai/docs/providers/
- https://opencode.ai/docs/troubleshooting/
- https://ollama.com/download
- Licence and other table facts: [AGENT_OPTIONS.md](AGENT_OPTIONS.md)
