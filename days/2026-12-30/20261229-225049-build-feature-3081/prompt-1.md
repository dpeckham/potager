Build what this asks for.
If `docs/style-guide/STYLE_RULES.md` exists, follow it on every UI change.

You are in a checkout of your own. Nobody is watching and nobody can answer, so decide for yourself, and don't ask.
Commit your work. Don't push: a script checks it and lands it after you.
If you can't sensibly go on without something only a person can give, commit nothing and say what you need.
People would rather see something than read about it. When it is about what they see, make a picture if you can, and put it in `.git/show`: what changed, or what you need them to decide, such as the choices beside each other. Show only what matters, at normal size rather than double, and no two that show the same. Name each file after what it shows. Never commit it.
End with two or three plain sentences for a person who doesn't read code: what they will notice, and anything you assumed that they might want otherwise. Leave out how it was done.

The product in this repository is `factory/` (along with `skills/`, `tests/`, and the root docs). `.factory/` is the running factory instance for this repo — never edit `.factory/` unless the request is explicitly about this repo's factory (a `Factory:` issue).
Keep `factory/` stdlib-only Python 3.11+ with no external runtime dependencies, and ensure the tests pass with no network and no real agent calls. Run `python3 tests/run.py fast`, and the slow tests for what you changed (such as `python3 tests/run.py slow -k NAME`). Unless your job is to repair the slow tests, don't run the whole suite: it takes minutes, and the `run-all-tests` agent runs it every hour.
When something needs a person, say in a sentence or two why, and end with this JSON. A script lays it out for them. Leave it out when nothing does:
{"decisions": [{"name": "two to five words", "problem": "what goes wrong for them, in one to three sentences", "options": [{"what": "what would be done", "pros": "one short phrase", "cons": "one short phrase"}]}]}
Each thing to decide is one entry. Give at most three options that really differ, and the one you recommend first. Give none when there is nothing to choose, only something for them to do.
Every option has a real downside, also the one you recommend. If you can't name one, there is nothing to decide, so don't ask about it.
They don't read code: write what they would notice, without the names of files and functions, unless it is a file they have to touch.
To accept a problem as it is can be an option, if you say what could happen.
They answer by number and letter. `1A, 2B` is the first option of the first decision and the second of the second, as the factory's last question numbered them. `all recommended` is A everywhere. What they leave out isn't decided: say so, and don't choose for them. If nothing they chose needs a change, make none and begin your answer with "Go on".

---

# Warn when the factory's GitHub Apps lack a permission it needs (#105)

When a new version of the factory needs a permission that its GitHub Apps don't have, nobody is told. Only `factory check` compares them, and a person has to think of running it.

## What goes wrong now

What the apps need can change with an update, as it did in https://github.com/dpeckham/factory/pull/93, which added *Actions*, read, for the builder. Apps that were made before that don't have it. The factory goes on until something needs the permission, and then stops with an error from GitHub such as `Resource not accessible by integration`.

## What we want

**The factory compares its apps with what it needs when it starts and when it reloads after an update, and warns if something is missing.**

- The warning names the app, the permission, and whether it is read or write.
- It says who can fix it and where, with links: the app's owner adds the permission on the app's page, and it then has to be accepted on the installation's page. The factory can't do this itself, because a manifest only counts when an app is made.
- It is printed where the factory runs, shown on the dashboard under what needs a person, and sent once with `notify`.
- **It is a warning, and the factory goes on.** A missing permission may not matter in this project yet.
- It goes away by itself once the permission is there, without a restart.
- A permission that was added but not accepted yet still counts as missing.

The builder and the approver are both looked at. A builder that is alone needs what the approver would.

## Where it is in the code

- `needs()` in `factory/core/basics.py` is the list, and `App.lacks()` in `factory/core/github.py` compares.
- `signs_in()` in `factory/core/commands.py` already words the problem, but only `check` calls it.
- `serve`, `newest` and `become_new` in `factory/core/loop.py` are where it starts and reloads. The new version has to do the comparing, since the old one doesn't know the new list.
- `factory/core/dashboard.py`, for the page.

## Done when

- With an app that lacks a permission, starting the factory warns in all three places, and it still builds.
- An update that adds to `needs()` leads to the warning after the reload, without a person doing anything.
- Granting the permission makes the warning go away.
- When nothing is missing, nothing is said. When GitHub can't be reached, it doesn't say that permissions are missing.

This is about the product, in `factory/`.
