Build what this asks for.

You are in a checkout of your own. Nobody is watching and nobody can answer, so decide for yourself, and don't ask.
Commit your work. Don't push: a script checks it and lands it after you.
If you can't sensibly go on without something only a person can give, commit nothing and say what you need.
If you changed something people see and can make a picture of it, put it in `.git/show`: only what changed, at normal size rather than double, and no two that show the same. Never commit it.
End with two or three plain sentences for the person who asked, who doesn't read code: what they will notice, and anything you assumed that they might want otherwise. Leave out how it was done.

The product in this repository is `factory/` (along with `skills/`, `tests/`, and the root docs). `.factory/` is the running factory instance for this repo — never edit `.factory/` unless the request is explicitly about this repo's factory (a `Factory:` issue).
Keep `factory/` stdlib-only Python 3.11+ with no external runtime dependencies, and ensure `python3 -m unittest discover tests` passes with no network and no real agent calls.

---

# The guide understates what the tests agent does (#13)

OPTIONAL_CARETAKERS.md says the existing `tests` agent only runs the suite. Both `factory/factory.toml` and `factory/agents/tests/prompt.md` explicitly instruct it to repair failures, including incorrect tests. The comparison with the proposed `coverage` agent misstates the existing agent's responsibilities.



Found in the review of #8, which was merged as 3fac2333fd055a96d6ba5e4b531af9eaddc0c5f0. That was for #8, Add optional caretakers guide and add-agent skill:

> Adds a lightweight guide of universal optional caretakers and a matching skill for adding new agents to `.factory`:
> 
> - `OPTIONAL_CARETAKERS.md` — six universal caretakers (`compat`, `coverage`, `deps`, `licenses`, `tos`, `architecture`), each with a short description, suggested schedule/trigger, and a one-sentence prompt.
> - `skills/add-agent/SKILL.md` — a brief skill explaining how to add a new scheduled or triggered agent to `.factory` (`factory.toml`, `prompt.md`, optional `before` script, and `.factory/factory check`).
> 
> Verified with `python3 -m unittest discover tests` (81 tests, OK).
