# Spec: <tool or capability name>

> Oilfield spec template. **The acceptance criterion comes first.** Copy this file, fill every field, and delete the guidance lines.
> If a field does not apply, write "Not applicable" and one sentence on why. Do not leave it blank.

## Acceptance criterion

<One sentence, in the user's terms, that says what the tool must do to be usable in operations. A stranger must be able to tell from this sentence alone whether the tool passed. No model metric yet.>

## Goal

<One or two sentences: what the tool does and for whom it saves time.>

## User

<Who uses it, when, and what decision they make with the result (for example "a drilling engineer at the morning meeting").>

## Inputs

<Every file or stream the tool reads: name, format, where it comes from, licence. Name what is NOT available (for example no density log).>

## Depth reference

<Every depth column names its reference (KB, RT, GL, MSL) and whether it is MD or TVD. If the source does not say, the tool shows "unknown" and never guesses.>

## Units

<Source unit of each input, storage unit (SI), and where the conversion happens. Never convert silently. Say what the tool does when a unit is missing.>

## Nulls

<The null values of each input (-999.25, -9999, empty cell) and what the tool does with them. Nulls become real nulls on read and are never plotted, averaged or trained on.>

## Physical limits

<Lower and upper bounds per quantity (for example GR >= 0, porosity 0-0.5, bulk density 1.0-3.2 g/cm3) and the instrument limits that clip data (for example a resistivity ceiling). Say what happens to values outside the bounds.>

## By-well split

<How validation is separated by well (or by area for seismic), never a random split across wells. If there is no model, write "Not applicable: no model", and say what would change that.>

## Out of scope

<What the tool will not do. One line each. This is what stops the agent from adding features you did not ask for.>

## Acceptance test

<For each capability: the exact input, the exact action and the expected result, written so that someone who did not write the spec can run it and say pass or fail. Include one case that must be refused or flagged.>
