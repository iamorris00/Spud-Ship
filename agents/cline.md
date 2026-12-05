# Cline

**Checked: 2026-12-05.** Agents change fast. Re-open the sources before each cohort. Facts not confirmed on a source page are marked "unverified".

> **Data safety**
> - Do not put confidential company data (well data, reports, code, credentials) into a consumer AI tool. A hosted model sends your prompts and the files the agent reads to the provider's servers.
> - For confidential data, use a local model on your own laptop (see "Use a local model" below), or a tool your company has approved.
> - The course labs use public data, so a hosted model is fine for them.

## What it is

An AI coding agent that lives inside your editor (VS Code, Cursor, Windsurf, VSCodium and Antigravity; a JetBrains plugin also exists). A desktop app, a CLI and an SDK are also listed. You bring your own model access: a provider key or a local model. Licence: Apache-2.0 (from [AGENT_OPTIONS.md](AGENT_OPTIONS.md)).

## Cost and free tier

- The extension is free; you bring a provider key or a local model (Ollama and LM Studio are documented).
- The docs also list a usage-billed Cline provider and a flat-price subscription called ClinePass, and a "Cline Free Models" page. Their prices and limits: unverified, see https://docs.cline.bot/getting-started/installing-cline .
- No hosted free tier confirmed in this check.
- Disk use (plus the editor): unverified.

## Install on Windows / macOS / Linux

The docs give one flow for every OS. Install the editor extension from the editor itself:

1. In VS Code (or Cursor, Windsurf, VSCodium), press Ctrl+Shift+X (Cmd+Shift+X on macOS).
2. Search for **Cline** and click **Install**.
3. Open Cline from the extension sidebar and complete provider setup in Cline settings.

Windsurf and VSCodium use Open VSX; the flow is the same. For JetBrains: Settings, Plugins, Marketplace, search Cline, Install, restart.

CLI alternative (needs Node.js 20 or newer):

```bash
npm install -g cline
cline auth
cline
```

The desktop app is available for macOS and Windows (Windows is in beta): see https://cline.bot/desktop . Installing VS Code itself: see official docs, https://code.visualstudio.com/download .

Source: https://docs.cline.bot/getting-started/installing-cline

## Make it read AGENTS.md

Nothing to set up. Cline detects `AGENTS.md` in the project root, and a global `~/.agents/AGENTS.md`. Its own rules live in `.clinerules`.

Source: https://docs.cline.bot/customization/cline-rules

## Permissions: start small

In Cline's Auto Approve settings, turn on only **Read project files**. Leave **Edit project files**, **Execute safe commands**, **Execute all commands**, browser and MCP off, so Cline asks before every edit and command. Never enable YOLO mode (it approves everything, including commands outside your workspace). If you later enable edits, use Checkpoints so you can roll back. Plan mode lets Cline read and discuss without changing files or running commands; Act mode lets it work.

Sources: https://docs.cline.bot/features/auto-approve , https://docs.cline.bot/features/plan-and-act

## Use a local model

Supported. Install Ollama (Windows `irm https://ollama.com/install.ps1 | iex`, macOS/Linux `curl -fsSL https://ollama.com/install.sh | sh`; source https://ollama.com/download), then:

1. `ollama pull <model-name>`
2. In Cline Settings select provider **Ollama**, base URL `http://localhost:11434`, and pick the model.
3. Turn on **Use Compact Prompt** in Settings, Features.

LM Studio is also supported (server default `http://localhost:1234`). The docs suggest 16-32 GB RAM for small quantized models. Which model suits these labs: unverified.

Source: https://docs.cline.bot/provider-config/ollama

## Run lab 0.1 with it

1. Make a working folder with a `data/` subfolder. Copy `data/samples/kgs/1032645681.las` from this repo to `data/well.las`, and copy this repo's `AGENTS.md` into the folder so the oilfield conventions load. See [the starter README](../labs/0.1-first-tool/starter/README.md).
2. Open the folder in VS Code and open Cline. Set the Auto Approve options as in "Permissions: start small".
3. Start in Plan mode. Paste Level 3 from [PROMPTS.md](../labs/0.1-first-tool/starter/PROMPTS.md) and review the brief it writes against `../spec.md`.
4. Switch to Act mode and try Levels 1 and 2. Read every edit and command before approving.
5. Check the acceptance criterion yourself: every curve shows its unit and depth reference, nulls (-999.25) are gaps, and the GR curve (no unit in the header) is handled honestly. Ask Cline what it ran to check each point.

## Troubleshooting

1. **Ollama connection fails.** Make sure Ollama is running and `http://localhost:11434` answers; if the model is missing run `ollama pull <model-name>`. Source: https://docs.cline.bot/provider-config/ollama
2. **Cline does not follow AGENTS.md.** Check that the file sits in the project root you opened in the editor, not a parent folder. Source: https://docs.cline.bot/customization/cline-rules
3. **Network or proxy errors on a company network.** See the official page https://docs.cline.bot/troubleshooting/networking-and-proxies .

## Sources

Opened 2026-12-05:

- https://docs.cline.bot/getting-started/installing-cline
- https://docs.cline.bot/customization/cline-rules
- https://docs.cline.bot/features/auto-approve
- https://docs.cline.bot/features/plan-and-act
- https://docs.cline.bot/provider-config/ollama
- https://docs.cline.bot/troubleshooting/networking-and-proxies
- https://github.com/cline/cline (README)
- https://ollama.com/download
- Licence and other table facts: [AGENT_OPTIONS.md](AGENT_OPTIONS.md)
