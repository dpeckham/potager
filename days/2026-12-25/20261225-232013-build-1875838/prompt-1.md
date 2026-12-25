Build what this asks for.

You are in a checkout of your own. Nobody is watching and nobody can answer, so decide for yourself, and don't ask.
Commit your work. Don't push: a script checks it and lands it after you.
If you can't sensibly go on without something only a person can give, commit nothing and say what you need.
If you changed something people see and can make a picture of it, put it in `.git/show`: only what changed, at normal size rather than double, and no two that show the same. Never commit it.
End with two or three plain sentences for the person who asked, who doesn't read code: what they will notice, and anything you assumed that they might want otherwise. Leave out how it was done.

The product in this repository is `factory/` (along with `skills/`, `tests/`, and the root docs). `.factory/` is the running factory instance for this repo — never edit `.factory/` unless the request is explicitly about this repo's factory (a `Factory:` issue).
Keep `factory/` stdlib-only Python 3.11+ with no external runtime dependencies, and ensure `python3 -m unittest discover tests` passes with no network and no real agent calls.

---

# Factory: use fast tests for check, run slow tests hourly, and measure both suites separately (#38)

Depends on #37 (which splits the tests into fast and slow suites and updates the `tests` agent).

Right now `.factory/factory.toml` runs the entire test suite on every build and PR gate (~3–4+ minutes), doesn't run `[agents.tests]`, and `.factory/probes/suite` only measures a single combined test count.

### What this should do
1. **Run each test suite at the right time:**
   - Point `check` in `.factory/factory.toml` at the fast test suite so builds, fixes, PR gates, and `guard` finish in seconds.
   - Point `full_check` at the slow (or full) test suite and enable `[agents.tests]` on an hourly schedule (`when = "1h"`) so it runs whenever there have been changes.
   - Update `.factory/agents/tests/` to match the product's updated `tests` agent if needed.

2. **Measure the two test suites separately:**
   - Update `.factory/probes/suite` and `[numbers]` in `.factory/factory.toml` to report:
     - Fast test count (higher is better, critical)
     - Slow test count (higher is better, critical)
     - Fast check duration (lower is better, important) so slow tests don't quietly creep back into the fast suite
   - Do **not** run the 4-minute slow test suite inside the `measure` probe (since `measure` runs with `alone = true` on every merge). Slow suite duration should be tracked from `[agents.tests]` runs instead.

### Why
- Today's records show ~95% of request time is spent waiting on programs, mostly the 4-minute test suite running repeatedly in `build` and `gate`.
- Measuring fast and slow suites separately keeps coverage visible in both buckets and guards against the fast check getting slow again.

## The factory said

**This didn't land.**

I changed and committed nothing, because this request builds on #37, which splits the tests into a quick set and a slow set, and that split isn't in the copy of the project I was given. Please get #37 finished and merged (I couldn't check its status on GitHub), then ask for this one again. Doing the split here would have duplicated that work and could clash with it.

## dpeckham said

try again
