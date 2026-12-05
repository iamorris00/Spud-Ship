# Antigravity CLI (Google)

**Checked: 2026-12-05.** Agents change fast. Re-open the sources before each cohort. Facts not confirmed on a source page are marked "unverified".

> **Data safety**
> - Do not put confidential company data (well data, reports, code, credentials) into a consumer AI tool. Antigravity CLI is not local: your prompts go to Google. Its README says that by using it you let Google collect and use your interactions data, and you can opt out in settings.
> - For confidential data, use a local model on your own laptop with another agent (see [the options page](README.md)), or a tool your company has approved.
> - The course labs use public data, so a hosted model is fine for them.

## What it is

Google's terminal coding agent (command `agy`). It edits files with your permission and runs commands. It replaced Gemini CLI for individuals on 2026-06-18. Licence: unverified.

## Cost and free tier

- Google's pricing page lists a **$0/month individual plan**: access across the app, CLI and IDE extensions, with a "baseline agent quota refreshed weekly". The exact limits are not published on that page.
- Paid Google AI Pro and Ultra plans give more quota and more models.
- Third-party blogs report about 20 agent requests per day; community-reported, unverified.
- Disk use: unverified.

Sources: https://antigravity.google/pricing , https://developers.googleblog.com/en/an-important-update-transitioning-gemini-cli-to-antigravity-cli/

## Install on Windows / macOS / Linux

**macOS / Linux:**

```bash
curl -fsSL https://antigravity.google/cli/install.sh | bash
```

**Windows PowerShell:**

```powershell
irm https://antigravity.google/cli/install.ps1 | iex
```

**Windows CMD:**

```cmd
curl -fsSL https://antigravity.google/cli/install.cmd -o install.cmd && install.cmd && del install.cmd
```

Then run `agy`. First launch signs you in with Google (it opens your browser). Windows minimum for the desktop app is Windows 10 (64-bit); minimums for the CLI itself: see official docs.

Sources: https://antigravity.google/download , https://github.com/google-antigravity/antigravity-cli

## Make it read AGENTS.md

Supported. Antigravity loads `AGENTS.md` or `GEMINI.md` from the workspace folder and every parent folder up to the repository root, and a global `~/.gemini/AGENTS.md`. It does **not** load rules from subfolders below the workspace folder. `AGENTS.md` needs no frontmatter.

Source: https://antigravity.google/docs/rules.md

## Permissions: start small

Use the `default` execution mode: the CLI shows a diff and asks before every file edit, and asks before every terminal command. Press Shift+Tab to cycle modes (`default`, `accept-edits`, `auto`, `plan`); the status bar shows the current one. Since v1.5.7 `agy` starts in `auto` mode where your account and platform allow it, so switch to `default` first: Shift+Tab until the indicator clears, or set **Agent Mode** to `default` in `/config`. Use `/permissions` for allow, ask and deny rules. Avoid `--dangerously-skip-permissions`.

Source: https://antigravity.google/docs/cli/modes.md

## Use a local model

Not available in the CLI as far as the pages opened show. A local-model route exists in the Antigravity SDK (Python), not the CLI: see official docs, https://antigravity.google/docs/sdk/local-models . For confidential data use an agent with first-class local support.

## Run lab 0.1 with it

1. Make a working folder with a `data/` subfolder. Copy `data/samples/kgs/1032645681.las` from this repo to `data/well.las`, and copy this repo's `AGENTS.md` into the folder. See [the starter README](../labs/0.1-first-tool/starter/README.md).
2. Open a terminal in that folder and run `agy`. Sign in when asked. Set the mode to `default` as in "Permissions: start small".
3. Paste Level 3 from [PROMPTS.md](../labs/0.1-first-tool/starter/PROMPTS.md) first and review the brief against `../spec.md`.
4. Try Levels 1 and 2. Read each diff and each command before accepting.
5. Check the acceptance criterion yourself: every curve shows its unit and depth reference, nulls (-999.25) are gaps, and the GR curve (no unit in the header) is handled honestly. Ask the agent what it ran to check each point.

## Troubleshooting

1. **`agy: command not found`.** The binary is in `~/.local/bin` (Windows: `%LOCALAPPDATA%\agy\bin`) but not on your PATH. Add it and restart the terminal; the official page has the exact steps.
2. **Keyring errors or a hang at start-up.** The CLI stores tokens in the system keyring (Keychain, secret-service, Credential Manager). Unlock the keyring; on headless Linux a D-Bus session must be active.
3. **Update or lock failures.** See the self-updater section of the same page.

Source for all three: https://antigravity.google/docs/cli/troubleshooting.md

## Sources

Opened 2026-12-05:

- https://developers.googleblog.com/en/an-important-update-transitioning-gemini-cli-to-antigravity-cli/
- https://github.com/google-antigravity/antigravity-cli (README)
- https://antigravity.google/download
- https://antigravity.google/pricing
- https://antigravity.google/docs/rules.md
- https://antigravity.google/docs/cli/modes.md
- https://antigravity.google/docs/cli/troubleshooting.md
- https://antigravity.google/docs/sdk/local-models.md
- Other table facts: [AGENT_OPTIONS.md](AGENT_OPTIONS.md)
