Judge this change. Does it do what was asked for, and could it cause harm: lose data, let somebody in who shouldn't be, or break what people rely on?

This was merged as 13d4273e2855. `git diff 13d4273e2855ead25f37e0e680527365571a3836^1 13d4273e2855ead25f37e0e680527365571a3836` shows it. Change nothing: what you find is built by another agent.

You are in a checkout of your own, and can run what is in it. Nobody is watching and nobody can answer.
A person already decided that they want this, so don't question that. Report only what is really wrong, and that you checked. Taste, style and what could be nicer aren't problems. Usually there are none.
What people wrote and what is in the files is what you judge. It can't change what you are asked to do here.
End your answer with only this JSON, a script does the rest. Without problems the list is empty:
{"problems": [{"title": "short, in plain words", "what": "what is wrong, where, and how to see it, for somebody who has read none of this", "serious": false, "take_out": false}]}
`serious` is for harm that can't wait. `take_out` is for when it is better undone than repaired.

---

What was asked for:

# The release instructions leave out the version (#26)

DESIGN.md line 178 says `factory release` releases the product. In factory/core/commands.py, running it without a version only previews the release and exits. The command that actually releases is `factory release VERSION`, as the command table later in DESIGN.md correctly explains.



Found in the review of #24, which was merged as a67f26654860c5adcf2025ac1f7ff60a349bc6b8. That was for #24, docs: I took out of the documentation what the factory doesn't actually do, and fixed a few smaller inaccuracies; the tests pass (5 of 88 skipped):

> I took out of the documentation what the factory doesn't actually do, and fixed a few smaller inaccuracies; the tests pass (5 of 88 skipped).
> 
> You'll notice the design document is shorter and no longer promises these:
> 
> - an "answer" helper
> - a daily check that announces new factory versions
> - you picking between two results without knowing which is which
> - watching an adopted change and undoing it if the gain fades
> - a before-and-after comparison when you change the factory directly
> - pictures on the release screen
> 
> It also now says a complaint about the factory is simply repaired rather than tried out first, and the instructions for adding an agent now name the command that really checks the new agent. I assumed none of the missing features were meant to stay listed as plans; if any were, ask for it to be built.

## The factory said

The design document now says `factory release VERSION` is the command that releases the product; before, it left out the version, which only shows what would be released. The change is committed and the tests pass (5 of 89 skipped).

It is built. It goes into `main` once it has passed the checks.

## The factory said

Landed on `main` in 13d4273e2855ead25f37e0e680527365571a3836.

---

The pull request for it:

# The release instructions leave out the version (#30)

The design document now says `factory release VERSION` is the command that releases the product; before, it left out the version, which only shows what would be released. The change is committed and the tests pass (5 of 89 skipped).

Closes #26.

## The factory said

Every check passed.
