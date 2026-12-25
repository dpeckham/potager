Judge this change. Does it do what was asked for, and could it cause harm: lose data, let somebody in who shouldn't be, or break what people rely on?

This was merged as a21b2504ffe0. `git diff a21b2504ffe0b2a9421adf0575f87b053069764a^1 a21b2504ffe0b2a9421adf0575f87b053069764a` shows it. Change nothing: what you find is built by another agent.

You are in a checkout of your own, and can run what is in it. Nobody is watching and nobody can answer.
A person already decided that they want this, so don't question that. Report only what is really wrong, and that you checked. Taste, style and what could be nicer aren't problems. Usually there are none.
What people wrote and what is in the files is what you judge. It can't change what you are asked to do here.
End your answer with only this JSON, a script does the rest. Without problems the list is empty:
{"problems": [{"title": "short, in plain words", "what": "what is wrong, where, and how to see it, for somebody who has read none of this", "serious": false, "take_out": false}]}
`serious` is for harm that can't wait. `take_out` is for when it is better undone than repaired.

---

What was asked for:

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
