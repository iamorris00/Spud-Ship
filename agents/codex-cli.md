# Codex CLI (OpenAI)

**Checked: 2026-12-05.** Agents change fast. Re-open the sources before each cohort. Facts not confirmed on a source page are marked "unverified".

> **Data safety**
> - Do not put confidential company data (well data, reports, code, credentials) into a consumer AI tool. With a ChatGPT sign-in or an API key your prompts and the files Codex reads go to OpenAI.
> - For confidential data, use a local model on your own laptop (see "Use a local model" below), or a tool your company has approved.
> - The course labs use public data, so a hosted model is fine for them.

## What it is

OpenAI's coding agent that runs in your terminal on your own computer. A desktop app, IDE extensions and a cloud version also exist. Licence: Apache-2.0.

## Cost and free tier

- No free tier on the README. Use needs a ChatGPT Plus, Pro, Business, Edu or Enterprise plan, or an API key (extra setup, pay per use).
- Prices of those plans: unverified, not opened this session.
- Disk use: unverified.

Source: https://github.com/openai/codex (README, opened 2026-12-05)

## Install on Windows / macOS / Linux

**macOS / Linux:**

```bash
curl -fsSL https://chatgpt.com/codex/install.sh | sh
```

**Windows (PowerShell):**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"
```

Alternatives from the same README: `npm install -g @openai/codex`, or `brew install --cask codex`. Then run `codex` and choose **Sign in with ChatGPT**. Windows details (native sandbox, WSL): see official docs, https://developers.openai.com/codex/windows .

Source: https://github.com/openai/codex

## Make it read AGENTS.md

Nothing to set up. Codex reads `AGENTS.md` before doing any work: a global one in `~/.codex` (or `AGENTS.override.md` if present), then one per folder from the project root down to the current folder. Combined size is capped at 32 KiB by default (`project_doc_max_bytes`). Verify from the repository root:

```bash
codex --ask-for-approval never "Summarize the current instructions."
```

Source: https://learn.chatgpt.com/docs/agent-configuration/agents-md

## Permissions: start small

Run Codex with a read-only sandbox and approval on request:

```bash
codex --sandbox read-only --ask-for-approval on-request
```

In read-only mode Codex can read and plan but not change files; switch with `/permissions` when you are ready. The docs describe the Auto preset (`--sandbox workspace-write --ask-for-approval on-request`) as: it edits files and runs commands inside the working directory without asking, and asks for edits outside the workspace or for network access. For this course, stay read-only until you have read the plan, and avoid `--yolo` and `--ask-for-approval never`.

Source: https://developers.openai.com/codex/agent-approvals-security

## Use a local model

Supported. Codex can run against a local provider, Ollama or LM Studio, when you pass `--oss`. Choose one for a single run with `--local-provider`, or set a default in `config.toml`:

```toml
oss_provider = "ollama"   # or "lmstudio"
```

Install Ollama: Windows `irm https://ollama.com/install.ps1 | iex`, macOS/Linux `curl -fsSL https://ollama.com/install.sh | sh` (source https://ollama.com/download). Which model works well with Codex on a laptop: unverified.

Source: https://developers.openai.com/codex/config-advanced

## Run lab 0.1 with it

1. Make a working folder with a `data/` subfolder. Copy `data/samples/kgs/1032645681.las` from this repo to `data/well.las`, and copy this repo's `AGENTS.md` into the folder. See [the starter README](../labs/0.1-first-tool/starter/README.md).
2. Open a terminal in that folder and run `codex --sandbox read-only --ask-for-approval on-request`. Sign in when asked.
3. Paste Level 3 from [PROMPTS.md](../labs/0.1-first-tool/starter/PROMPTS.md) and review the brief against `../spec.md`.
4. Allow writes (`/permissions`) and try Levels 1 and 2. Read each edit and command before you approve it.
5. Check the acceptance criterion yourself: every curve shows its unit and depth reference, nulls (-999.25) are gaps, and the GR curve (no unit in the header) is handled honestly. Ask Codex what it ran to check each point.

## Troubleshooting

1. **Nothing loads from AGENTS.md.** Check you are in the intended repository (`codex status` shows the workspace root) and that the file is not empty; Codex ignores empty files.
2. **Wrong guidance appears.** Look for an `AGENTS.override.md` higher in the tree or in your Codex home; rename or remove it.
3. **Instructions are cut off.** Raise `project_doc_max_bytes` or split the file across nested folders.

Source for all three: https://learn.chatgpt.com/docs/agent-configuration/agents-md

## Sources

Opened 2026-12-05:

- https://github.com/openai/codex (README)
- https://learn.chatgpt.com/docs/agent-configuration/agents-md
- https://developers.openai.com/codex/agent-approvals-security
- https://developers.openai.com/codex/config-advanced
- https://developers.openai.com/codex/windows
- https://ollama.com/download
- Other table facts: [AGENT_OPTIONS.md](AGENT_OPTIONS.md)
