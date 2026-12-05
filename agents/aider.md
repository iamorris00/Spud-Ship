# Aider

**Checked: 2026-12-05.** Agents change fast. Re-open the sources before each cohort. Facts not confirmed on a source page are marked "unverified".

> **Data safety**
> - Do not put confidential company data (well data, reports, code, credentials) into a consumer AI tool. A hosted model sends your prompts and the files in the chat to the provider's servers.
> - For confidential data, use a local model on your own laptop (see "Use a local model" below), or a tool your company has approved.
> - Ollama also offers cloud models (names ending in `:cloud`) that run on Ollama's servers. Those are not local.
> - The course labs use public data, so a hosted model is fine for them.

## What it is

AI pair programming in your terminal. Aider edits the files you add to the chat and commits each change to git, so every change can be reviewed or undone. It connects to almost any model, hosted or local. Licence: Apache-2.0 (from [AGENT_OPTIONS.md](AGENT_OPTIONS.md)).

## Cost and free tier

- The agent is free. You supply the model: a local one (free, uses your hardware) or a provider API key (paid per use by that provider).
- No hosted free tier of its own.
- Disk use (Python plus dependencies): unverified.

## Install on Windows / macOS / Linux

**Windows (PowerShell):**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://aider.chat/install.ps1 | iex"
```

**macOS / Linux:**

```bash
curl -LsSf https://aider.chat/install.sh | sh
```

**Any OS with Python 3.8–3.13 already installed:**

```bash
python -m pip install aider-install
aider-install
```

These install aider in its own Python environment (and Python 3.12 if needed).

Source for all install commands: https://aider.chat/docs/install.html

## Make it read AGENTS.md

Aider does not document native `AGENTS.md` support. Load it as a read-only conventions file:

```bash
aider --read AGENTS.md
```

Or load it every time by adding this line to `.aider.conf.yml` in the project folder:

```yaml
read: AGENTS.md
```

Source: https://aider.chat/docs/usage/conventions.html

## Permissions: start small

Aider has no per-edit approval switch. It edits files directly in its default "code" mode. Keep control this way:

- **Plan first in ask mode.** `/ask` (one message) or `/chat-mode ask` (sticky): aider discusses your code but never changes it. Switch back with `/chat-mode code`.
- **Keep git on.** Aider commits each change it makes, and `/undo` discards the last one. Do not use `--no-git` or `--no-auto-commits` while you learn.
- **Never use `--yes-always`** ("Always say yes to every confirmation").
- To stop aider from suggesting shell commands at all: `--no-suggest-shell-commands`.

Sources: https://aider.chat/docs/usage/modes.html , https://aider.chat/docs/git.html , https://aider.chat/docs/config/options.html

## Use a local model

Supported through Ollama. The docs' commands (macOS/Linux shell syntax; the Windows line uses `setx`):

```bash
export OLLAMA_API_BASE=http://127.0.0.1:11434   # Mac/Linux
setx OLLAMA_API_BASE http://127.0.0.1:11434     # Windows, restart shell after setx
ollama pull <model>
OLLAMA_CONTEXT_LENGTH=8192 ollama serve
aider --model ollama_chat/<model>
```

Use `ollama_chat/` rather than `ollama/`. The docs raise the context window to 8k tokens; small windows cause trouble with code. Which model suits these labs on a laptop: unverified.

Install Ollama: Windows `irm https://ollama.com/install.ps1 | iex`, macOS/Linux `curl -fsSL https://ollama.com/install.sh | sh` (source: https://ollama.com/download).

Source: https://aider.chat/docs/llms/ollama.html

## Run lab 0.1 with it

1. Make a working folder with a `data/` subfolder. Copy `data/samples/kgs/1032645681.las` from this repo to `data/well.las`, and copy this repo's `AGENTS.md` into the folder so the oilfield conventions (nulls, depth reference, units) load. See [the starter README](../labs/0.1-first-tool/starter/README.md).
2. Run `git init` in the folder so aider can commit and `/undo` its changes.
3. Start aider with the conventions loaded: `aider --read AGENTS.md` (add `--model ...` for your model).
4. Climb the ladder in [PROMPTS.md](../labs/0.1-first-tool/starter/PROMPTS.md): send Level 3 with `/ask` first, then Level 1 and Level 2 in code mode. Read each commit; `/undo` what you do not like.
5. Check the acceptance criterion yourself: every curve shows its unit and depth reference, nulls (-999.25) are gaps, and the GR curve (no unit in the header) is handled honestly. Ask aider what it ran to check each point.

## Troubleshooting

1. **"aider: The term 'aider' is not recognized..." (common on Windows).** Run `python -m aider` instead, or reinstall with `aider-install`, uv or pipx. Source: https://aider.chat/docs/troubleshooting/aider-not-found.html
2. **Aider ignores the conventions.** Check that `AGENTS.md` was added read-only at start-up (`--read AGENTS.md` or `read:` in `.aider.conf.yml`). Source: https://aider.chat/docs/usage/conventions.html
3. **Local model loses track of the code.** The Ollama context window is too small. Start the server with `OLLAMA_CONTEXT_LENGTH=8192 ollama serve` as in the docs. Source: https://aider.chat/docs/llms/ollama.html

## Sources

Opened 2026-12-05:

- https://aider.chat/docs/install.html
- https://aider.chat/docs/usage/conventions.html
- https://aider.chat/docs/usage/modes.html
- https://aider.chat/docs/git.html
- https://aider.chat/docs/config/options.html
- https://aider.chat/docs/llms/ollama.html
- https://aider.chat/docs/troubleshooting/aider-not-found.html
- https://github.com/Aider-AI/aider (README)
- https://ollama.com/download
- Licence and other table facts: [AGENT_OPTIONS.md](AGENT_OPTIONS.md)
