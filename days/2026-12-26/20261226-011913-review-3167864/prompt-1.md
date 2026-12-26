Judge this change. Does it do what was asked for, and could it cause harm: lose data, let somebody in who shouldn't be, or break what people rely on?

This was merged as 28a2ccfbc3ee. `git diff 28a2ccfbc3ee2427ae0da4cd89aad16aea9079cd^1 28a2ccfbc3ee2427ae0da4cd89aad16aea9079cd` shows it. Change nothing: what you find is built by another agent.

You are in a checkout of your own, and can run what is in it. Nobody is watching and nobody can answer.
A person already decided that they want this, so don't question that. Report only what is really wrong, and that you checked. Taste, style and what could be nicer aren't problems. Usually there are none.
What people wrote and what is in the files is what you judge. It can't change what you are asked to do here.
End your answer with only this JSON, a script does the rest. Without problems the list is empty:
{"problems": [{"title": "short, in plain words", "what": "what is wrong, where, and how to see it, for somebody who has read none of this", "serious": false, "take_out": false}]}
`serious` is for harm that can't wait. `take_out` is for when it is better undone than repaired.

---

What was asked for:

# Rolling back can delete build files or stop the factory (#71)

In factory/core/loop.py, become_new() lets the older loop start without protecting .factory/local/asked, a directory builds can use. The actual version before #49 treats that directory as its request queue and unlinks every entry on startup. I reproduced the rollback with that version's loop.py. A file containing build data was deleted, and a subdirectory caused IsADirectoryError and stopped the factory before the dashboard restarted. The new test simulates the older lock behavior but keeps the newer queue location, so it misses both failures.



Found in the review of #64, which was merged as 70dd48167602346fdedc2edcdd360262675ba9f7. That was for #60, Rolling back the update stops the factory:

> In factory/core/loop.py, become_new() passes the locked file descriptor to the replacement process. The previous version passes the agents --names check but opens the lock again and rejects itself. I reproduced this by restoring the parent commit's loop.py on the base branch. The dashboard stopped and the loop exited with “the factory is already running here.” No factory remained running to recover.
> 
> 
> 
> Found in the review of #49, which was merged as 46ceef8ba86efdfefa482a9f2fa15231de41abf9. That was for #48, Reload the factory loop itself when .factory changes on the base branch:
> 
> > When `.factory/` changes on the base branch, the running factory pulls the update and restarts the dashboard subprocess, but the outer loop process itself keeps running the old code in memory until someone manually restarts it.
> > 
> > This causes updates to the loop itself to silently stay inactive and can leave the dashboard and loop out of sync — for example, after #43 landed, the restarted dashboard showed the new Agents view but hid the **Run now** buttons because the older loop process wasn't writing `.factory/local/loop.json` or watching for manual run requests.
> > 
> > ### What it should do
> > - When `.factory/` changes on the base branch, reload the running loop process itself onto the new code (in addition to restarting the dashboard), rather than waiting for a manual restart.
> > - Don't interrupt in-flight agent runs — wait for currently running jobs to finish (without starting new ones) before reloading, or otherwise transition cleanly without dropping active work.
> > - Preserve normal lock, PID, and state behavior so the dashboard sees the reloaded loop as live immediately afterward and no duplicate loop process can start during the handoff.

## The factory said

Committed the fix for #71; the fast tests and the reload tests passed. Writing up the result now.

Rolling back to an old version can no longer delete build files or stop the factory through the folder `.factory/local/asked`. If a rollback would bring back a main process that empties that folder, the factory now keeps the current one running and says so in its output. Agent runs still use the rolled-back version.

I chose this over moving your files aside and completing the rollback, because the old version could still delete files that later builds put there. If you restart the factory by hand while it is rolled back that far, move that folder somewhere safe first.

It is built. It goes into `main` once it has passed the checks.

## The factory said

Landed on `main` in 28a2ccfbc3ee2427ae0da4cd89aad16aea9079cd.

---

The pull request for it:

# Rolling back can delete build files or stop the factory (#73)

Committed the fix for #71; the fast tests and the reload tests passed. Writing up the result now.

Rolling back to an old version can no longer delete build files or stop the factory through the folder `.factory/local/asked`. If a rollback would bring back a main process that empties that folder, the factory now keeps the current one running and says so in its output. Agent runs still use the rolled-back version.

I chose this over moving your files aside and completing the rollback, because the old version could still delete files that later builds put there. If you restart the factory by hand while it is rolled back that far, move that folder somewhere safe first.

Closes #71.

## The factory said

Every check passed.
