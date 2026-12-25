# Add optional caretakers guide and add-agent skill (#8)

Adds a lightweight guide of universal optional caretakers and a matching skill for adding new agents to `.factory`:

- `OPTIONAL_CARETAKERS.md` — six universal caretakers (`compat`, `coverage`, `deps`, `licenses`, `tos`, `architecture`), each with a short description, suggested schedule/trigger, and a one-sentence prompt.
- `skills/add-agent/SKILL.md` — a brief skill explaining how to add a new scheduled or triggered agent to `.factory` (`factory.toml`, `prompt.md`, optional `before` script, and `.factory/factory check`).

Verified with `python3 -m unittest discover tests` (81 tests, OK).

## The factory said

Every check passed.