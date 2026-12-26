Judge this change. Does it do what was asked for, and could it cause harm: lose data, let somebody in who shouldn't be, or break what people rely on?

This was merged as 7349d65e60fd. `git diff 7349d65e60fd58e60bbdd4d03fcc045ed87fd787^1 7349d65e60fd58e60bbdd4d03fcc045ed87fd787` shows it. Change nothing: what you find is built by another agent.

You are in a checkout of your own, and can run what is in it. Nobody is watching and nobody can answer.
A person already decided that they want this, so don't question that. Report only what is really wrong, and that you checked. Taste, style and what could be nicer aren't problems. Usually there are none.
What people wrote and what is in the files is what you judge. It can't change what you are asked to do here.
End your answer with only this JSON, a script does the rest. Without problems the list is empty:
{"problems": [{"title": "short, in plain words", "what": "what is wrong, where, and how to see it, for somebody who has read none of this", "serious": false, "take_out": false}]}
`serious` is for harm that can't wait. `take_out` is for when it is better undone than repaired.

---

What was asked for:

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

## The factory said

With two tests agents that can run on any machine, an old passing result now counts for only one of them, so the other runs the long tests once on that version. `factory release` will also run them again before accepting that old result for both.

I assumed the old result belongs to the agent named `tests`, or to your only tests agent if you have just one. If you have several and none is named `tests`, none of them accepts it, so each may run the tests once more.

It is built. It goes into `main` once it has passed the checks.

## The factory said

Landed on `main` in 7349d65e60fd58e60bbdd4d03fcc045ed87fd787.

---

The pull request for it:

# Old passes still count for every unrestricted tests agent (#70)

With two tests agents that can run on any machine, an old passing result now counts for only one of them, so the other runs the long tests once on that version. `factory release` will also run them again before accepting that old result for both.

I assumed the old result belongs to the agent named `tests`, or to your only tests agent if you have just one. If you have several and none is named `tests`, none of them accepts it, so each may run the tests once more.

Closes #68.

## The factory said

Every check passed.
