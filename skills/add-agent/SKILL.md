---
name: add-agent
description: Use when a person wants to add a new scheduled or triggered agent (caretaker) to the project's `.factory`.
---

# Add agent

Add a new agent to `.factory` cleanly, keeping it as light as the ones already there.

If the factory already has it, switched off, only turn it on: take the comment marks off its `[agents.NAME]` block in `.factory/factory.toml`, then go to step 5. `.factory/factory agents` lists what is off.

1. Read `.factory/factory.toml` and an existing scheduled agent (such as `.factory/agents/tidy-up/` or `.factory/agents/run-all-tests/`) to match the project's tools, style and conventions.
2. Add `[agents.NAME]` to `.factory/factory.toml` with `about`, `when` (a schedule such as `"1w"` or `"1d"`, or a trigger like `"main"`), and `tool`. If it looks after the product, copy `deny` and `changes` from `tidy-up` too, so that it can't change the factory.
3. Create `.factory/agents/NAME/prompt.md` in a few plain sentences saying only what to care about. Shared rules—including ending with `Needs a person:` when human judgement is required—already come from `_shared/`.
4. When a cheap script can tell whether there is anything to look at, add an executable `.factory/agents/NAME/before` script that exits with `NOTHING` (from `core.basics`) when there isn't, and prints the relevant context when there is.
5. Run `.factory/factory agents` to verify, then show the person what you added.
