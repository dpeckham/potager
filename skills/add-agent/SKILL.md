---
name: add-agent
description: Use when a person wants to add a new scheduled or triggered agent (caretaker) to the project's `.potager`.
---

# Add agent

Add a new agent to `.potager` cleanly, keeping it as light as the ones already there.

If the potager already has it, switched off, only turn it on: take the comment marks off its `[agents.NAME]` block in `.potager/potager.toml`, then go to step 5. `.potager/potager agents` lists what is off.

1. Read `.potager/potager.toml` and an existing scheduled agent (such as `.potager/agents/tidy-up/` or `.potager/agents/run-all-tests/`) to match the project's tools, style and conventions.
2. Add `[agents.NAME]` to `.potager/potager.toml` with `about`, `when` (a schedule such as `"1w"` or `"1d"`, or a trigger like `"main"`), and `tool`. If it looks after the product, copy `deny` and `changes` from `tidy-up` too, so that it can't change the potager.
3. Create `.potager/agents/NAME/prompt.md` in a few plain sentences saying only what to care about. Shared rules—including ending with `Needs a person:` when human judgement is required—already come from `_shared/`.
4. When a cheap script can tell whether there is anything to look at, add an executable `.potager/agents/NAME/before` script that exits with `NOTHING` (from `core.basics`) when there isn't, and prints the relevant context when there is.
5. Run `.potager/potager agents` to verify, then show the person what you added.
