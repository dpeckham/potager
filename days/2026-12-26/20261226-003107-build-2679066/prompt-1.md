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

# Factory: The installed style agent is out of date (#58)

The three files in `.factory/agents/style/` copy an older version of `factory/agents/style/`. Change #36 had already removed the CSS scanner and switched audits to checking changed code directly against the guide. The installed agent still runs that scanner and requires CSS tokens. Compare the directories with `git diff HEAD:factory/agents/style HEAD:.factory/agents/style`. The weekly Claude schedule and edit restriction are correct, and `.factory/factory agents --names` confirms registration.



Found in the review of #39, which was merged as ea6fc546b2e90416ddcfe01623aac17b1eafeddd. That was for #39, Factory: Enable the style agent for this repository:

> Opt this repository into the `style` agent:
> 
> - Copy `factory/agents/style/` into `.factory/agents/style/`
> - Enable `[agents.style]` weekly (`when = "1w"`, `tool = "claude"`) in `.factory/factory.toml` with the standard `.factory/*` edit deny rule
> 
> Verified locally with `.factory/factory agents --names`.

## The factory said

**This didn't land.**

I committed nothing, because taking those three files out removes the whole fix. The out-of-date style checker would stay as it is, and the request could be marked done without anything changing.

**What I need from you:** rename request #58 to "Factory: The installed style agent is out of date" and run it again. That marks it as a change to the factory, so the same update is allowed through. The update already prepared makes the installed copy match the current version, and the style agent's tests pass.

What is still wrong: A change to the product can't also change the factory. Take these out:

.factory/agents/style/after
.factory/agents/style/before
.factory/agents/style/prompt.md

## dpeckham said

Title has been updated to start with `Factory:` — please run this again.
