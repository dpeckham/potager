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

# speed-it-up asks: I couldn't look at how long real agent runs take, because access to the run history was blocked, so I don't know whether (#134)

## Needs a human: 1 decision

I couldn't look at how long real agent runs take, because access to the run history was blocked, so I don't know whether there is a bigger speed-up there.



You will notice no difference. I assumed you want to keep all the new features, including the old dashboard view, even though they make the product bigger.

**To answer, comment with your choices**, such as `1A`, or `all recommended`. Nothing more happens until you do.

### 1. run history access

The agent that makes the factory faster couldn't open the history of past runs. It may miss what makes your real work slow.

| Option | Pros | Cons |
|---|---|---|
| **A (recommended):** Give this agent a read-only summary of how long recent runs took and where the time went | Targets the waiting you really have | The agent sees more about your past work |
| **B:** Leave it as it is and accept that slow agent runs may go unnoticed by this agent | Nothing to set up | A large slowdown could stay |

## dbaggott said

1B
