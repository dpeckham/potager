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

# Reload the factory loop itself when .factory changes on the base branch (#48)

When `.factory/` changes on the base branch, the running factory pulls the update and restarts the dashboard subprocess, but the outer loop process itself keeps running the old code in memory until someone manually restarts it.

This causes updates to the loop itself to silently stay inactive and can leave the dashboard and loop out of sync — for example, after #43 landed, the restarted dashboard showed the new Agents view but hid the **Run now** buttons because the older loop process wasn't writing `.factory/local/loop.json` or watching for manual run requests.

### What it should do
- When `.factory/` changes on the base branch, reload the running loop process itself onto the new code (in addition to restarting the dashboard), rather than waiting for a manual restart.
- Don't interrupt in-flight agent runs — wait for currently running jobs to finish (without starting new ones) before reloading, or otherwise transition cleanly without dropping active work.
- Preserve normal lock, PID, and state behavior so the dashboard sees the reloaded loop as live immediately afterward and no duplicate loop process can start during the handoff.
