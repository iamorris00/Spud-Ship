# Decommission plan: <tool name>

> Template, lab 7.2. Think of a P&A: switch off on purpose, keep the records, cut access, verify.

## 1. Why and when
Trigger (owner left, replaced, data no longer exists, too risky): `<...>`. Date: `<...>`

## 2. Inventory: who still uses it
> TODO(human): search, do not remember. Check scheduled jobs, agent and MCP configs (`grep -r <tool name>`), dashboards, other repos, people. A forgotten caller is a leaking barrier.

| Caller | How you found it | Replacement or notice sent |
|---|---|---|

## 3. Freeze
Tag the last commit (`git tag retired-<date>`), note its sha, stop new inputs.

## 4. Archive
> Keep what an auditor needs: reports, model card, handover, input sha256 list, the tagged code. Where, for how long, who owns the archive.

## 5. Switch off and cut access
> Stop services and jobs, remove from agent/MCP configs, revoke credentials.

## 6. Verify
> TODO(human): a command or check that shows nothing calls it any more (e.g. a call fails with the expected error; logs show no requests for N days).

## 7. Rollback
> How to bring it back from the archive, and until when.

## 8. Sign-off
Owner, date, who verified.
