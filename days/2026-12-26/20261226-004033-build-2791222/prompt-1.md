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

# Old passes still count for every unrestricted tests agent (#68)

In factory/core/records.py, passed() treats a missing agent field as an empty string, which also identifies a release check. I supplied a pre-change pass record with two unrestricted tests agents and verified that untested() returned an empty list. The second agent therefore skips the commit and release accepts the old result, contrary to the stated migration behavior.



Found in the review of #57, which was merged as a74d928e8c5fae5a379295b83a33217d0545bb66. That was for #55, A second tests agent on another kind of machine never runs the long tests:

> factory/factory.toml documents `folder = "tests"` so a project can have `tests-intel` and `tests-arm` agents, each limited to its own kind of machine with `on`. The new factory/agents/tests/before exits with nothing to do when `records.passed(head, command)` is true, and that record (factory/core/records.py, passed/note_pass) matches only on commit and command, not on the agent or kind of machine. So once one of them passes on a commit, the other skips it, and breakage that only shows on its platform is no longer found. Before this change each agent ran on whatever was new to it. `factory release` also accepts that single pass, even if the other platform's agent had failed on the same commit. To see it: set full_check = "true", add two agents with folder = "tests", run `factory run tests-intel` (it passes), then `factory run tests-arm`: it says "nothing new since the long tests last ran" and exits 10. I reproduced this with the test harness in tests/.
> 
> 
> 
> Found in the review of #42, which was merged as f93356e30f575cd141bf09c9e67508f6d201cf55. That was for #37, Separate fast and slow tests, run slow tests cheaply, and require them before release:
> 
> > The fast check is currently running the whole test suite (including slow end-to-end integration tests), which makes builds and PR gates wait 3–4+ minutes every time.
> > 
> > ### What this should do
> > 1. **Split the test suite into fast and slow tests:**
> >    - **Fast tests:** the pure unit tests plus a tiny smoke set (just enough to verify settings/agents are valid, the CLI starts, and the basic build → gate → merge and failed-check → fix paths work — aiming for ~5–10 seconds total).
> >    - **Slow tests:** the rest of the integration tests (multi-machine flows, style, trials, real CLI tool tests, edge cases).
> >    - Both suites should be easy to run independently with `unittest discover` (e.g., `tests/fast` and `tests/slow`, with `tests` running everything).
> > 
> > 2. **Make the `tests` agent cheap when green:**
> >    - When `full_check` passes on new commits, the `tests` agent shouldn't wake an AI model just to run a shell command and report success. Run `full_check` first, record that the commit passed, and only wake the agent when `full_check` fails so it can repair what broke.
> > 
> > 3. **Require `full_check` before releasing:**
> >    - `factory release` should not release a commit unless `full_check` has passed on it (if `full_check` is configured). If `tests` already passed on that exact commit, no need to re-run it; otherwise run `full_check` before releasing and abort if it fails.
> >    - `factory release` (without a version) and the dashboard release advice should also make clear when the latest commit hasn't passed `full_check` yet.
> > 
> > ### Why
> > - Keeps the PR critical path fast (seconds instead of minutes) without giving up confidence before a release.
> > - Makes it practical to run slow tests hourly when there have been changes, without paying for AI turns when everything is green.
