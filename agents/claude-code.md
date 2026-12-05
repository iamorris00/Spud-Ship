# Claude Code (Anthropic)

**Checked: 2026-12-05.** Agents change fast. Re-open the sources before each cohort. Facts not confirmed on a source page are marked "unverified".

> **Data safety**
> - Do not put confidential company data (well data, reports, code, credentials) into a consumer AI tool. Your prompts and the files Claude Code reads go to the model provider.
> - For confidential data, use a local model on your own laptop with another agent (see [the options page](README.md)), or a tool your company has approved.
> - The course labs use public data, so a hosted model is fine for them.

## What it is

Anthropic's coding agent, available in the terminal, in IDEs (VS Code, JetBrains), as a desktop app and on the web. Licence: proprietary (not confirmed on a page this session).

## Cost and free tier

- No free plan includes Claude Code.
- Pro is $20/month billed monthly, or $17/month billed annually ($200 up front). Claude Code is part of Pro.
- Third-party model providers are supported in the CLI, VS Code and JetBrains: see the docs for details.
- Disk use: unverified.

Sources: https://claude.com/pricing , https://code.claude.com/docs/en/overview

## Install on Windows / macOS / Linux

**macOS / Linux / WSL:**

```bash
curl -fsSL https://claude.ai/install.sh | bash
```

**Windows PowerShell:**

```powershell
irm https://claude.ai/install.ps1 | iex
```

**Windows CMD:**

```cmd
curl -fsSL https://claude.ai/install.cmd -o install.cmd && install.cmd && del install.cmd
```

Other routes from the same docs: `brew install --cask claude-code` (macOS), `winget install Anthropic.ClaudeCode` (Windows), `npm install -g @anthropic-ai/claude-code`. Git for Windows is recommended on native Windows so Claude Code can use the Bash tool; without it, it uses PowerShell. Then run `claude` in your project folder and sign in.

Source: https://code.claude.com/docs/en/setup

## Make it read AGENTS.md

Supported. Claude Code reads `AGENTS.md` **only when no `CLAUDE.md` or `CLAUDE.local.md` exists** in the working folder or above. This repo has no `CLAUDE.md`, so `AGENTS.md` loads. In an interactive session you see a line such as `no CLAUDE.md found; AGENTS.md loaded: ...`. To load both, type `/config` and set **Project instructions** to `claude-md-and-agents-md`. If you do keep a `CLAUDE.md`, the other route is to import `AGENTS.md` from it. Needs a recent version (v2.1.277 or later); update if the setting is missing.

Source: https://code.claude.com/docs/en/memory

## Permissions: start small

Keep the `default` permission mode: it prompts before most edits, shell commands and network requests (labeled Manual in the CLI). Avoid `acceptEdits` (auto-accepts edits and common file commands in the working folder), `auto` and `bypassPermissions` until you trust your setup. Use `plan` mode to explore without editing. Review or add rules with `/permissions`; deny rules such as `Bash(git push *)` go under `permissions.deny` in your settings file.

Sources: https://code.claude.com/docs/en/permissions , https://code.claude.com/docs/en/settings

## Use a local model

Not documented on the pages opened this session; the docs say third-party providers are supported. Whether a local model can drive Claude Code: unverified, see official docs, https://code.claude.com/docs/en/overview . For confidential data use an agent with first-class local support.

## Run lab 0.1 with it

1. Make a working folder with a `data/` subfolder. Copy `data/samples/kgs/1032645681.las` from this repo to `data/well.las`, and copy this repo's `AGENTS.md` into the folder. See [the starter README](../labs/0.1-first-tool/starter/README.md).
2. Open a terminal in that folder and run `claude`. Sign in when asked. Confirm the "AGENTS.md loaded" line appears.
3. Paste Level 3 from [PROMPTS.md](../labs/0.1-first-tool/starter/PROMPTS.md) first (try it in `plan` mode) and review the brief against `../spec.md`.
4. Try Levels 1 and 2 in `default` mode. Read each edit and command before you approve it.
5. Check the acceptance criterion yourself: every curve shows its unit and depth reference, nulls (-999.25) are gaps, and the GR curve (no unit in the header) is handled honestly. Ask the agent what it ran to check each point.

## Troubleshooting

1. **`claude: command not found` or `'claude' is not recognized`.** The install folder is not on your PATH. Follow "Fix your PATH" at https://code.claude.com/docs/en/troubleshoot-install
2. **AGENTS.md not loaded.** A `CLAUDE.md` or `CLAUDE.local.md` in your folder or above takes priority; set Project instructions via `/config`, or you are on a version older than v2.1.277. Source: https://code.claude.com/docs/en/memory
3. **On Windows the install command prints script text and nothing installs.** Run the complete install command for your shell (PowerShell vs CMD). Source: https://code.claude.com/docs/en/troubleshoot-install

## Sources

Opened 2026-12-05:

- https://code.claude.com/docs/en/overview
- https://code.claude.com/docs/en/setup
- https://code.claude.com/docs/en/memory
- https://code.claude.com/docs/en/permissions
- https://code.claude.com/docs/en/settings
- https://code.claude.com/docs/en/troubleshoot-install
- https://claude.com/pricing
- Other table facts: [AGENT_OPTIONS.md](AGENT_OPTIONS.md)
