Build what this asks for.
If `docs/style-guide/AGENTS.md` exists, follow it on every UI change.

You are in a checkout of your own. Nobody is watching and nobody can answer, so decide for yourself, and don't ask.
Commit your work. Don't push: a script checks it and lands it after you.
If you can't sensibly go on without something only a person can give, commit nothing and say what you need.
If you changed something people see and can make a picture of it, put it in `.git/show`: only what changed, at normal size rather than double, and no two that show the same. Never commit it.
End with two or three plain sentences for the person who asked, who doesn't read code: what they will notice, and anything you assumed that they might want otherwise. Leave out how it was done.

The product in this repository is `factory/` (along with `skills/`, `tests/`, and the root docs). `.factory/` is the running factory instance for this repo — never edit `.factory/` unless the request is explicitly about this repo's factory (a `Factory:` issue).
Keep `factory/` stdlib-only Python 3.11+ with no external runtime dependencies, and ensure the tests pass with no network and no real agent calls. Run `python3 -m unittest discover tests/fast`, and the slow tests for what you changed (such as `python3 -m unittest discover tests/slow -k NAME`). Unless your job is to repair the slow tests, don't run the whole suite: it takes minutes, and the `tests` agent runs it every hour.

---

# The preview cannot be built on Python 3.11 (#77)

docs/style-guide/scripts/build_site.py line 78 puts a regular expression containing backslashes inside an f-string expression. Python 3.11 rejects this with a SyntaxError, although INSTALL.md explicitly supports Python 3.11 and the style agent runs this script automatically. The preview builds successfully on Python 3.14.



Found in the review of #76, which was merged as 9487ac75ead1425620794b4ee7e611aca31c81bb. That was for #76, style: I wrote the style guide in docs/style-guide and committed it; the product itself is unchanged:

> I wrote the style guide in `docs/style-guide` and committed it; the product itself is unchanged.
> 
> It comes with short rules for coding agents, the design values in a file, and a script that builds a preview page. The script runs and the fast tests pass. There was no browser here, so I haven't seen the preview or the dashboard on screen, and there's no picture.
> 
> You'll have a written description of how the factory looks and talks today, plus a list of things to fix. The main ones are that the dashboard loses a keyboard user's place when it redraws or reloads, its button outlines are very faint, and its text ignores the browser's font size setting. I assumed the plain look with no logo is intentional, and that the pictures in the `design` folder are old sketches rather than the brand.
