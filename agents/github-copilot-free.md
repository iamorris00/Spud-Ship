# GitHub Copilot Free

**Checked: 2026-12-05.** Agents change fast. Re-open the sources before each cohort. Facts not confirmed on a source page are marked "unverified".

> **Data safety**
> - Do not put confidential company data (well data, reports, code, credentials) into a consumer AI tool. Copilot Free is a consumer plan: prompts and files go to GitHub and its model providers.
> - On sign-up to Copilot Free, code suggestions matching public code and product-improvement data use are enabled by default. Review these in Copilot Settings.
> - For confidential data, use a local model on your own laptop (see "Use a local model" below), or a tool your company has approved.
> - The course labs use public data, so Copilot Free is fine for them.

## What it is

GitHub's AI assistant inside VS Code: inline completions, chat and an agent mode that can edit files and run commands. Licence of the extension: unverified (proprietary service).

## Cost and free tier

- Copilot Free: $0, no credit card required. 2,000 completions per month and access to entry-level models. Chat and agent use are "limited"; no monthly number is published on the plans page.
- Paid plans exist (Pro $10 per user per month is shown on the plans page).
- Disk use (plus VS Code): unverified.

Source: https://github.com/features/copilot/plans (opened 2026-12-05). The page's own FAQ says Free users are limited to 2,000 completions and entry-level models per month.

## Install on Windows / macOS / Linux

1. Install VS Code: see official docs, https://code.visualstudio.com/download .
2. Open VS Code and sign in to GitHub: select **Sign In** in the title bar, or the Accounts menu in the Activity Bar, then **Sign in to use GitHub Copilot**. Without a plan, signing in enrolls an eligible account in Copilot Free.
3. Confirm the Copilot icon in the Status Bar shows an active status.

The steps are the same on all three systems. Creating a GitHub account is yours to do; this page does not.

Source: https://code.visualstudio.com/docs/copilot/setup

## Make it read AGENTS.md

In VS Code, with the Copilot harness, project instructions come from `.github/copilot-instructions.md` or `AGENTS.md`. To check it is found: run **Chat: Open Customizations** from the Command Palette (Ctrl+Shift+P), open the Instructions tab and confirm the file is listed. That checks discovery, not whether the agent follows the rules. The docs say discovery is harness-dependent.

Source: https://code.visualstudio.com/docs/copilot/customization/custom-instructions

## Permissions: start small

In the chat input open the permissions picker. **Manual permissions** is the default: you review actions that no rule or saved approval covers. Manual does not mean every command prompts, so read each prompt and choose **Allow Once** or **Skip**. Avoid **Allow all**, which skips ordinary confirmations including for destructive actions. To start new sessions in a chosen level, set `chat.defaultConfiguration` in settings, for example `{ "approvals": "assisted" }` (a model decides what needs your review; the docs warn it can make mistakes). Your organization may restrict levels.

Sources: https://code.visualstudio.com/docs/agents/run/approvals , https://code.visualstudio.com/docs/copilot/agents/agent-tools

## Use a local model

Not part of Copilot Free itself. VS Code can add a locally running model through a model provider extension such as Ollama, or Copilot-managed on-device models; the requirements and whether this works on the Free plan: unverified. See official docs: https://code.visualstudio.com/docs/copilot/customization/language-models . For confidential data prefer an agent with first-class local support (see [the options page](README.md)).

## Run lab 0.1 with it

1. Make a working folder with a `data/` subfolder. Copy `data/samples/kgs/1032645681.las` from this repo to `data/well.las`, and copy this repo's `AGENTS.md` into the folder. See [the starter README](../labs/0.1-first-tool/starter/README.md).
2. Open the folder in VS Code, sign in to Copilot, open Chat and switch it to agent mode. Confirm `AGENTS.md` is listed under Chat: Open Customizations.
3. Keep **Manual permissions**. Paste Level 3 from [PROMPTS.md](../labs/0.1-first-tool/starter/PROMPTS.md) first, and review the brief against `../spec.md`.
4. Try Levels 1 and 2. Read each command and edit prompt before you allow it.
5. Check the acceptance criterion yourself: every curve shows its unit and depth reference, nulls (-999.25) are gaps, and the GR curve (no unit in the header) is handled honestly. Ask the agent what it ran to check each point. Free chat and agent use are limited; if you hit the limit, wait or use another agent.

## Troubleshooting

1. **Sign-in fails or the organization restricts access.** See the AI troubleshooting guide: https://code.visualstudio.com/docs/copilot/troubleshooting
2. **The monthly limit is reached.** Open the Copilot status dashboard in the VS Code Status Bar to see the share of your allowance used. Details: https://code.visualstudio.com/docs/copilot/setup
3. **AGENTS.md is not listed under Instructions.** Make sure you opened the folder that contains it, and that the selected harness is Copilot. Source: https://code.visualstudio.com/docs/copilot/customization/custom-instructions

## Sources

Opened 2026-12-05:

- https://github.com/features/copilot/plans
- https://code.visualstudio.com/docs/copilot/setup
- https://code.visualstudio.com/docs/copilot/customization/custom-instructions
- https://code.visualstudio.com/docs/agents/run/approvals
- https://code.visualstudio.com/docs/copilot/agents/agent-tools
- https://code.visualstudio.com/docs/copilot/customization/language-models
- https://code.visualstudio.com/docs/copilot/troubleshooting
- https://code.visualstudio.com/download
- Other table facts: [AGENT_OPTIONS.md](AGENT_OPTIONS.md)
