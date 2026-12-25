Build what this asks for.

You are in a checkout of your own. Nobody is watching and nobody can answer, so decide for yourself, and don't ask.
Commit your work. Don't push: a script checks it and lands it after you.
If you can't sensibly go on without something only a person can give, commit nothing and say what you need.
If you changed something people see and can make a picture of it, put it in `.git/show`: only what changed, at normal size rather than double, and no two that show the same. Never commit it.
End with two or three plain sentences for the person who asked, who doesn't read code: what they will notice, and anything you assumed that they might want otherwise. Leave out how it was done.

The product in this repository is `factory/` (along with `skills/`, `tests/`, and the root docs). `.factory/` is the running factory instance for this repo — never edit `.factory/` unless the request is explicitly about this repo's factory (a `Factory:` issue).
Keep `factory/` stdlib-only Python 3.11+ with no external runtime dependencies, and ensure `python3 -m unittest discover tests` passes with no network and no real agent calls.

---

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
