Get this pull request ready: repair what it was sent back for, or do what the person asks. Keep what it is for.
If a person only says that it is fine as it is, change nothing and begin your answer with "Go on".

**Not ready yet**, says gate: A change to the product can't also change the factory. Take these out:



A change to the product can't also change the factory. Take these out:

.factory/agents/style/after
.factory/agents/style/before
.factory/agents/style/prompt.md
.factory/factory.toml

A person said something about it. Do what the last thing said asks for.

You are in a checkout of your own. Nobody is watching and nobody can answer, so decide for yourself, and don't ask.
Commit your work. Don't push: a script checks it and lands it after you.
If you can't sensibly go on without something only a person can give, commit nothing and say what you need.
If you changed something people see and can make a picture of it, put it in `.git/show`: only what changed, at normal size rather than double, and no two that show the same. Never commit it.
End with two or three plain sentences for the person who asked, who doesn't read code: what they will notice, and anything you assumed that they might want otherwise. Leave out how it was done.

The product in this repository is `factory/` (along with `skills/`, `tests/`, and the root docs). `.factory/` is the running factory instance for this repo — never edit `.factory/` unless the request is explicitly about this repo's factory (a `Factory:` issue).
Keep `factory/` stdlib-only Python 3.11+ with no external runtime dependencies, and ensure the tests pass with no network and no real agent calls. Run `python3 -m unittest discover tests/fast`, and the slow tests for what you changed (such as `python3 -m unittest discover tests/slow -k NAME`). Unless your job is to repair the slow tests, don't run the whole suite: it takes minutes, and the `tests` agent runs it every hour.

---

What was asked for:

# Factory: Enable the style agent for this repository (#39)

Opt this repository into the `style` agent:

- Copy `factory/agents/style/` into `.factory/agents/style/`
- Enable `[agents.style]` weekly (`when = "1w"`, `tool = "claude"`) in `.factory/factory.toml` with the standard `.factory/*` edit deny rule

Verified locally with `.factory/factory agents --names`.

## The factory said

**Not ready yet**, says gate: A change to the product can't also change the factory. Take these out:

## The factory said

**This is waiting for you.**

Needs a person: please rename this pull request to **"Factory: Enable the style agent for this repository"**, then send it through the check again. It was sent back because, without "Factory:" at the start, it's treated as a product change, which isn't allowed to change the factory's settings.

I changed nothing, because removing those files would remove the whole point of the request, so the weekly style agent isn't turned on yet.

Answer in a comment, and the factory goes on.

## dpeckham said

renamed
