Build what this asks for.

You are in a checkout of your own. Nobody is watching and nobody can answer, so decide for yourself, and don't ask.
Commit your work. Don't push: a script checks it and lands it after you.
If you can't sensibly go on without something only a person can give, commit nothing and say what you need.
If you changed something people see and can make a picture of it, put it in `.git/show`: only what changed, at normal size rather than double, and no two that show the same. Never commit it.
End with two or three plain sentences for the person who asked, who doesn't read code: what they will notice, and anything you assumed that they might want otherwise. Leave out how it was done.

The product in this repository is `factory/` (along with `skills/`, `tests/`, and the root docs). `.factory/` is the running factory instance for this repo — never edit `.factory/` unless the request is explicitly about this repo's factory (a `Factory:` issue).
Keep `factory/` stdlib-only Python 3.11+ with no external runtime dependencies, and ensure `python3 -m unittest discover tests` passes with no network and no real agent calls.

---

# Separate fast and slow tests, run slow tests cheaply, and require them before release (#37)

The fast check is currently running the whole test suite (including slow end-to-end integration tests), which makes builds and PR gates wait 3–4+ minutes every time.

### What this should do
1. **Split the test suite into fast and slow tests:**
   - **Fast tests:** the pure unit tests plus a tiny smoke set (just enough to verify settings/agents are valid, the CLI starts, and the basic build → gate → merge and failed-check → fix paths work — aiming for ~5–10 seconds total).
   - **Slow tests:** the rest of the integration tests (multi-machine flows, style, trials, real CLI tool tests, edge cases).
   - Both suites should be easy to run independently with `unittest discover` (e.g., `tests/fast` and `tests/slow`, with `tests` running everything).

2. **Make the `tests` agent cheap when green:**
   - When `full_check` passes on new commits, the `tests` agent shouldn't wake an AI model just to run a shell command and report success. Run `full_check` first, record that the commit passed, and only wake the agent when `full_check` fails so it can repair what broke.

3. **Require `full_check` before releasing:**
   - `factory release` should not release a commit unless `full_check` has passed on it (if `full_check` is configured). If `tests` already passed on that exact commit, no need to re-run it; otherwise run `full_check` before releasing and abort if it fails.
   - `factory release` (without a version) and the dashboard release advice should also make clear when the latest commit hasn't passed `full_check` yet.

### Why
- Keeps the PR critical path fast (seconds instead of minutes) without giving up confidence before a release.
- Makes it practical to run slow tests hourly when there have been changes, without paying for AI turns when everything is green.
