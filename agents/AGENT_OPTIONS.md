# Agent options (free and cheap), December 2026

**Checked: 2026-12** (pages fetched 2026-12-05). Prices, free tiers and agent features change fast. Anything marked "unverified" was not confirmed on a source page this session.

The labs work with any agent that reads `AGENTS.md` (PROGRAM.md section 0). This page lists options; it does not rank them.

| # | Name | Type | Free tier or cost (what the free tier allows) | Reads AGENTS.md? | Windows native? | Disk (approx) | Licence of the agent | Source |
|---|---|---|---|---|---|---|---|---|
| 1 | OpenCode (+ local model via Ollama) | Terminal (desktop app also exists) | Agent is free. Local models via Ollama cost nothing but hardware: OpenCode auto-discovers Ollama at 127.0.0.1:11434. Hosted free models: unverified. Paid "OpenCode Go" is $10/month. | Yes. Also falls back to CLAUDE.md | Yes (standalone Windows binary or Desktop build; "Windows package managers are not supported") | Agent: unverified. Local models: several GB each (unverified) | MIT | https://opencode.ai/docs/rules/ , https://opencode.ai/docs/ , https://opencode.ai/docs/providers/ , https://github.com/sst/opencode |
| 2 | Aider (+ local model via Ollama) | Terminal | Agent is free; you supply a model (local or API key). "Can connect to almost any LLM, including local models" (Ollama not named on README). | Via config: load with `--read` or `read:` in `.aider.conf.yml`; native AGENTS.md support not documented | Unverified (pip install `aider-install`; Windows not covered on README) | Python plus deps: unverified | Apache-2.0 | https://github.com/Aider-AI/aider , https://aider.chat/docs/usage/conventions.html |
| 3 | Cline | IDE (VS Code; JetBrains plugin, CLI and desktop app also listed) | Extension is free; you bring a provider key or a local model (Ollama / LM Studio listed). No hosted free tier confirmed. | Yes (project root and `~/.agents/AGENTS.md`) | Yes (VS Code; desktop app for Windows listed) | Unverified (plus VS Code) | Apache-2.0 | https://github.com/cline/cline , https://docs.cline.bot/customization/cline-rules |
| 4 | GitHub Copilot Free | IDE (VS Code) | $0, no credit card. 2,000 completions/month. Chat and agent use "limited", no monthly number published on the page. Entry-level models only. | Yes (VS Code docs list AGENTS.md; harness-dependent) | Yes (VS Code runs on Windows; Copilot-specific check unverified) | Unverified (plus VS Code) | Proprietary service; extension licence unverified | https://github.com/features/copilot/plans , https://code.visualstudio.com/docs/copilot/customization/custom-instructions |
| 5 | Antigravity CLI (Google) | Terminal | "Available to everyone" per Google. Limits not published; third-party blogs report about 20 agent requests/day (unverified). Not local: data goes to Google. | Unverified | Unverified | Unverified | Unverified | https://developers.googleblog.com/en/an-important-update-transitioning-gemini-cli-to-antigravity-cli/ |
| 6 | Codex CLI (OpenAI) | Terminal | No free tier on the README. Use needs a ChatGPT Plus/Pro/Business/Edu/Enterprise plan, or an API key (extra setup, pay per use). Local `--oss`: unverified. | Yes ("Codex reads AGENTS.md files before doing any work") | Yes (PowerShell install script; support level not stated) | Unverified | Apache-2.0 | https://github.com/openai/codex , https://learn.chatgpt.com/docs/agent-configuration/agents-md |
| 7 | Claude Code (Anthropic) | Terminal, IDE, desktop, web | No free plan includes it. Pro is $20/month monthly or $17/month billed annually ($200 up front). Third-party providers supported in CLI/VS Code/JetBrains. | Yes, reads AGENTS.md in place of CLAUDE.md (docs); a CLAUDE.md that imports it is the other route | Yes (PowerShell, CMD or WinGet install; Git for Windows recommended) | Unverified | Proprietary (not confirmed on a page this session) | https://code.claude.com/docs/en/overview , https://claude.com/pricing |

**Local-model rows (company data stays on the laptop):** 1, 2 and 3, when pointed at Ollama or LM Studio. Local model size and speed depend on RAM/GPU; Ollama's Windows requirements and licence were not on the page fetched (unverified): https://ollama.com/download/windows

**Rows marked unverified on one or more cells:** 7 of 7 have at least one unverified cell (disk figures are unverified for all). Rows with an unverified AGENTS.md claim: 5 (Antigravity); partly 2 (config only).

## Changes worth knowing
- Gemini CLI is not listed: its page says there is no free tier; free individual access moved to Antigravity CLI on 2026-06-18 (https://github.com/google-gemini/gemini-cli). Gemini CLI is Apache-2.0 and documents GEMINI.md, not AGENTS.md.
- Free-tier numbers from blogs are community-reported, not official.

## How we chose
- At least two options usable at $0 and at least one that runs a local model.
- Both terminal and IDE agents, so learners with different setups are covered.
- Only options with an AGENTS.md route (native or config), since labs depend on it.
- Windows 11 laptops with limited disk were the baseline.
- No ranking is implied; row order is not a recommendation.

## Re-check before each cohort
Re-open every source URL; confirm free-tier limits, price, AGENTS.md support, Windows install steps and licence; measure real disk use on a clean Windows install; replace "unverified" cells; update the Checked date.
