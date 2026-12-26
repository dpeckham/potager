# Rolling back the update stops the factory (#60)

In factory/core/loop.py, become_new() passes the locked file descriptor to the replacement process. The previous version passes the agents --names check but opens the lock again and rejects itself. I reproduced this by restoring the parent commit's loop.py on the base branch. The dashboard stopped and the loop exited with “the factory is already running here.” No factory remained running to recover.



Found in the review of #49, which was merged as 46ceef8ba86efdfefa482a9f2fa15231de41abf9. That was for #48, Reload the factory loop itself when .factory changes on the base branch:

> When `.factory/` changes on the base branch, the running factory pulls the update and restarts the dashboard subprocess, but the outer loop process itself keeps running the old code in memory until someone manually restarts it.
> 
> This causes updates to the loop itself to silently stay inactive and can leave the dashboard and loop out of sync — for example, after #43 landed, the restarted dashboard showed the new Agents view but hid the **Run now** buttons because the older loop process wasn't writing `.factory/local/loop.json` or watching for manual run requests.
> 
> ### What it should do
> - When `.factory/` changes on the base branch, reload the running loop process itself onto the new code (in addition to restarting the dashboard), rather than waiting for a manual restart.
> - Don't interrupt in-flight agent runs — wait for currently running jobs to finish (without starting new ones) before reloading, or otherwise transition cleanly without dropping active work.
> - Preserve normal lock, PID, and state behavior so the dashboard sees the reloaded loop as live immediately afterward and no duplicate loop process can start during the handoff.