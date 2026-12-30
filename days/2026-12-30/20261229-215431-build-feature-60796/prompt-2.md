Build what this asks for.
If `docs/style-guide/STYLE_RULES.md` exists, follow it on every UI change.

You did this, but it isn't ready to land. Fix what is wrong with it:

It conflicts with work that landed meanwhile. Merge `refs/remotes/origin/main`, keep what both sides meant to do, and commit.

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

What was asked for:

# Wait with an issue while it is a draft or blocked by an open issue (#101)

GitHub can say that one issue is blocked by another, or that an issue is still a draft, but the factory doesn't look at either. It starts every open issue that isn't on hold, by default two at once.

## What goes wrong now

When one issue needs another first, both can be built side by side, each without the other's changes. To prevent that, a person has to put `factory:hold` on the second, notice when the first has landed, and take the label off.

An issue with GitHub's status "Draft" is still being written, and the factory builds it as it is at that moment. It leaves only draft pull requests alone.

## What we want

**An issue isn't started while GitHub says it is blocked by an issue that is still open.** When its last blocker is closed, it is built by itself.

**An issue isn't started while its status on GitHub is "Draft".** When it gets any other status, it is built by itself.

For blockers:

- A blocker counts for as long as it is open, also one that is on hold or waits for a person.
- The dashboard and `factory status` show the issue as waiting, and name what it waits for.
- Only GitHub's own links count, not words in the text such as "this needs #11".

For drafts:

- Only the status named "Draft" counts, not its category. "Backlog" is in the same category, `backlog`, and is built as now.
- An issue without a status isn't a draft.
- The dashboard and `factory status` show it as a draft, apart from what is on hold, and say to give it another status to have it built.
- **When the status can't be read, the factory starts no issue, and says so and why** on the dashboard and where it runs. It doesn't build as if nothing were a draft. This is decided. GitHub's statuses are a public preview, so they can change.

For both:

- `factory:hold` works as now. An issue is started only when it isn't on hold, isn't blocked and isn't a draft.
- `factory:urgent` doesn't get around a blocker or a draft.
- What is already being built, or has an open pull request, goes on.

## To decide

- **What if issues block each other in a circle?** I suggest that the dashboard lists them under what needs a person, because none of them can ever start.
- **What if a machine's `gh` is too old to know these links?** I suggest that the factory stops and says so, rather than building as if nothing were blocked.

## Where it is in the code

- `factory/core/flow.py`: `FIELDS`, which is what is read of each issue, and `jobs`, which skips what is on hold.
- `factory/core/run.py`: `build`, which looks at the hold again just before it starts.
- `factory/core/dashboard.py`: where it says "On hold".
- `DESIGN.md`, where it explains `factory:hold`.

`gh` 2.108.0 has a `blockedBy` field for `gh issue list --json`, but none for the status. That is in GitHub's API, tried on this repository on 2026-12-29 with a person's login:

- REST: `status` on each issue from `repos/OWNER/REPO/issues`, such as `{"category":"backlog","id":2,"name":"Backlog"}`.
- GraphQL: `status {name}` on `Issue`, and `planningStatuses` on `Repository` for all that there are.

I haven't tried reading either of the two as a GitHub App.

## Done when

- Of two issues where one blocks the other, only the first is built, and the second starts by itself once the first is closed.
- A link that is added just before a build starts still stops it, and so does the status "Draft".
- A draft isn't built, also with `factory:urgent`, and starts by itself once it has another status. An issue in "Backlog" or without a status is built.
- When the status can't be read, no issue is started, and the dashboard says why. What was already being built goes on.
- The dashboard names the blockers, and shows a circle as something for a person.
