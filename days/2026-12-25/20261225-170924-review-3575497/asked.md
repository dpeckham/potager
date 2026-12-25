# The guide understates what the tests agent does (#13)

OPTIONAL_CARETAKERS.md says the existing `tests` agent only runs the suite. Both `factory/factory.toml` and `factory/agents/tests/prompt.md` explicitly instruct it to repair failures, including incorrect tests. The comparison with the proposed `coverage` agent misstates the existing agent's responsibilities.



Found in the review of #8, which was merged as 3fac2333fd055a96d6ba5e4b531af9eaddc0c5f0. That was for #8, Add optional caretakers guide and add-agent skill:

> Adds a lightweight guide of universal optional caretakers and a matching skill for adding new agents to `.factory`:
> 
> - `OPTIONAL_CARETAKERS.md` — six universal caretakers (`compat`, `coverage`, `deps`, `licenses`, `tos`, `architecture`), each with a short description, suggested schedule/trigger, and a one-sentence prompt.
> - `skills/add-agent/SKILL.md` — a brief skill explaining how to add a new scheduled or triggered agent to `.factory` (`factory.toml`, `prompt.md`, optional `before` script, and `.factory/factory check`).
> 
> Verified with `python3 -m unittest discover tests` (81 tests, OK).

## The factory said

The optional caretakers guide now says the existing `tests` agent runs the whole test suite and repairs what broke, including tests that are themselves wrong, instead of saying it only runs the tests. I left the rest of the comparison with the proposed `coverage` agent as it was: `coverage` is still described as looking for gaps and weak tests in recent work.

It is built. It goes into `main` once it has passed the checks.

## The factory said

Landed on `main` in a21b2504ffe0b2a9421adf0575f87b053069764a.

---

The pull request for it:

# The guide understates what the tests agent does (#16)

The optional caretakers guide now says the existing `tests` agent runs the whole test suite and repairs what broke, including tests that are themselves wrong, instead of saying it only runs the tests. I left the rest of the comparison with the proposed `coverage` agent as it was: `coverage` is still described as looking for gaps and weak tests in recent work.

Closes #13.

## The factory said

Every check passed.