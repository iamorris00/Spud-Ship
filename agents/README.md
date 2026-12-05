# Setup pages: one per coding agent

Lessons never name a product. This folder is where product-specific steps live. Español: [README.es.md](README.es.md).

**Checked: 2026-12-05.** Prices and features change fast; each page lists its sources and what is unverified. The dated comparison table is in [AGENT_OPTIONS.md](AGENT_OPTIONS.md).

> **The rule.** Every lab must be completable with any agent that reads `AGENTS.md` (PROGRAM.md section 0). If your agent does not read it natively, load it by hand as the page for that agent explains. Pick one agent per lab (the one-agent rule).

> **Data safety.** Do not put confidential company data into a consumer AI tool. The course labs use public data. For your own confidential data, use a local model on your laptop (rows marked below) or a tool your company has approved.

## How to choose

1. **Free or paid?** Free to start: OpenCode, Aider and Cline (you supply a model; a local model costs only hardware), GitHub Copilot Free (limited monthly use), Antigravity CLI (free individual plan with a weekly quota). Paid: Codex CLI (ChatGPT plan or API key) and Claude Code (Pro plan).
2. **Confidential data?** Pick an agent that can use a local model: OpenCode, Aider, Cline, and Codex CLI (`--oss`). Local models need RAM or a GPU and are slower and weaker than hosted ones.
3. **Terminal or editor?** Terminal: OpenCode, Aider, Antigravity CLI, Codex CLI, Claude Code. Editor (VS Code): Cline, GitHub Copilot Free.
4. **Reads AGENTS.md?** Natively: OpenCode, Cline, Codex CLI, Claude Code, Antigravity CLI, Copilot (VS Code). Aider needs `--read AGENTS.md`.

## The pages

| Agent | Type | Cost to start | Local model | Page |
|---|---|---|---|---|
| OpenCode | Terminal (desktop app too) | Free agent; paid plan optional | Yes (Ollama, LM Studio) | [opencode.md](opencode.md) |
| Aider | Terminal | Free agent; you supply a model | Yes (Ollama) | [aider.md](aider.md) |
| Cline | Editor (VS Code and others) | Free extension; you supply a model | Yes (Ollama, LM Studio) | [cline.md](cline.md) |
| GitHub Copilot Free | Editor (VS Code) | $0, limited use | Unverified | [github-copilot-free.md](github-copilot-free.md) |
| Antigravity CLI | Terminal | $0 plan with weekly quota | Not in the CLI | [antigravity-cli.md](antigravity-cli.md) |
| Codex CLI | Terminal | Needs a paid ChatGPT plan or API key | Yes (`--oss`) | [codex-cli.md](codex-cli.md) |
| Claude Code | Terminal, editor, desktop | Paid (Pro plan) | Unverified | [claude-code.md](claude-code.md) |

Every page has the same sections: What it is, Cost and free tier, Install, Make it read AGENTS.md, Permissions (start small), Use a local model, Run lab 0.1 with it, Troubleshooting, Sources.

The order of the table is not a ranking.
