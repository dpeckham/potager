Build what this asks for.

You are in a checkout of your own. Nobody is watching and nobody can answer, so decide for yourself, and don't ask.
Commit your work. Don't push: a script checks it and lands it after you.
If you can't sensibly go on without something only a person can give, commit nothing and say what you need.
If you changed something people see and can make a picture of it, put it in `.git/show`: only what changed, at normal size rather than double, and no two that show the same. Never commit it.
End with two or three plain sentences for the person who asked, who doesn't read code: what they will notice, and anything you assumed that they might want otherwise. Leave out how it was done.

The product in this repository is `factory/` (along with `skills/`, `tests/`, and the root docs). `.factory/` is the running factory instance for this repo — never edit `.factory/` unless the request is explicitly about this repo's factory (a `Factory:` issue).
Keep `factory/` stdlib-only Python 3.11+ with no external runtime dependencies, and ensure `python3 -m unittest discover tests` passes with no network and no real agent calls.

---

# Remove CSS and literal scanning from the style agent (#36)

The style agent should not need to know anything about CSS or scan for color and font literals.

- When run for the first time (no style guide exists yet), it should create a style guide based on whatever is in the repository.
- On subsequent runs (and pull request reviews), it should simply evaluate the changed code directly against the style guide.

Trying to parse CSS and match raw color/font literals in the pre-scan led to a chain of regex edge cases (#15, #19, #20, #23) that aren't worth maintaining when the agent itself already evaluates the code against the guide. We turned down fixing further CSS parsing edge cases (#23, closed as won't fix) or adding a CSS parser—keep the style agent simple.
