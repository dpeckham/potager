Judge this change. Does it do what was asked for, and could it cause harm: lose data, let somebody in who shouldn't be, or break what people rely on?

This was merged as 46ceef8ba86e. `git diff 46ceef8ba86efdfefa482a9f2fa15231de41abf9^1 46ceef8ba86efdfefa482a9f2fa15231de41abf9` shows it. Change nothing: what you find is built by another agent.

You are in a checkout of your own, and can run what is in it. Nobody is watching and nobody can answer.
A person already decided that they want this, so don't question that. Report only what is really wrong, and that you checked. Taste, style and what could be nicer aren't problems. Usually there are none.
What people wrote and what is in the files is what you judge. It can't change what you are asked to do here.
End your answer with only this JSON, a script does the rest. Without problems the list is empty:
{"problems": [{"title": "short, in plain words", "what": "what is wrong, where, and how to see it, for somebody who has read none of this", "serious": false, "take_out": false}]}
`serious` is for harm that can't wait. `take_out` is for when it is better undone than repaired.

---

What was asked for:

# Reload the factory loop itself when .factory changes on the base branch (#48)

When `.factory/` changes on the base branch, the running factory pulls the update and restarts the dashboard subprocess, but the outer loop process itself keeps running the old code in memory until someone manually restarts it.

This causes updates to the loop itself to silently stay inactive and can leave the dashboard and loop out of sync — for example, after #43 landed, the restarted dashboard showed the new Agents view but hid the **Run now** buttons because the older loop process wasn't writing `.factory/local/loop.json` or watching for manual run requests.

### What it should do
- When `.factory/` changes on the base branch, reload the running loop process itself onto the new code (in addition to restarting the dashboard), rather than waiting for a manual restart.
- Don't interrupt in-flight agent runs — wait for currently running jobs to finish (without starting new ones) before reloading, or otherwise transition cleanly without dropping active work.
- Preserve normal lock, PID, and state behavior so the dashboard sees the reloaded loop as live immediately afterward and no duplicate loop process can start during the handoff.

## The factory said

When a change to the factory lands, the running factory now finishes the work it has in progress, then restarts itself and the dashboard on the new version. **You'll need to restart it by hand one last time**, because the copy running now doesn't know how to do this yet.

I made two choices you might want otherwise:
- **Waiting:** nothing new starts while it waits, including **Run now** requests, and the dashboard updates only at the restart. A long job can therefore delay both.
- **Broken updates:** if the new version can't start at all, the factory keeps running the old one and notes this in its output.

It is built. It goes into `main` once it has passed the checks.

## The factory said

Landed on `main` in 46ceef8ba86efdfefa482a9f2fa15231de41abf9.

---

The pull request for it:

# Reload the factory loop itself when .factory changes on the base branch (#49)

When a change to the factory lands, the running factory now finishes the work it has in progress, then restarts itself and the dashboard on the new version. **You'll need to restart it by hand one last time**, because the copy running now doesn't know how to do this yet.

I made two choices you might want otherwise:
- **Waiting:** nothing new starts while it waits, including **Run now** requests, and the dashboard updates only at the restart. A long job can therefore delay both.
- **Broken updates:** if the new version can't start at all, the factory keeps running the old one and notes this in its output.

Closes #48.

## The factory said

Every check passed.
