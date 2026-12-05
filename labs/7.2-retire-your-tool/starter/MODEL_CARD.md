# Model card: <tool or component name>

> Template, lab 7.2. Replace every `<...>`. Delete the guidance lines (starting with `>`) when done.
> A filled, honest example: `examples/MODEL_CARD_qc.md`. Every claim needs a file, a commit and a command.

**Version / commit:** `<version>` / `<git commit>`

## 1. What it is
> Rule-based, trained model, or both? If there is no trained model, say so in bold.
- Component and file: `<path>`
- Type: `<rule-based | trained model | both>`
- Owner (a role, not only a person) and contact: `<role, channel>`

## 2. Intended use and out of scope
> One sentence on what it is for. Then what it must NOT be used for.

## 3. What it was tested on (and nothing else)
> TODO(human): list ONLY the wells or files that appear in a test you can rerun. Open the test folder and copy the names. A dataset in a manifest, or a well the agent "remembers", is not tested.

| File / well | Real or synthetic | sha256 (first 8) | Command that tests it |
|---|---|---|---|

**Not tested on:** `<list explicitly>`

## 4. Known limits, with numbers
> "May miss small spikes" is not a limit. "Misses one-sample spikes under 100 gAPI on this GR curve (0 of 5)" is.

| Limit | Evidence (file, command) |
|---|---|

## 5. How to check it yourself
> Commands a stranger can paste.

## 6. When to stop using it
