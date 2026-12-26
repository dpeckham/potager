Judge this change. Does it do what was asked for, and could it cause harm: lose data, let somebody in who shouldn't be, or break what people rely on?

This was merged as df564e7f37b5. `git diff df564e7f37b53f864b09c16885c60503d4f53761^1 df564e7f37b53f864b09c16885c60503d4f53761` shows it. Change nothing: what you find is built by another agent.

You are in a checkout of your own, and can run what is in it. Nobody is watching and nobody can answer.
A person already decided that they want this, so don't question that. Report only what is really wrong, and that you checked. Taste, style and what could be nicer aren't problems. Usually there are none.
What people wrote and what is in the files is what you judge. It can't change what you are asked to do here.
End your answer with only this JSON, a script does the rest. Without problems the list is empty:
{"problems": [{"title": "short, in plain words", "what": "what is wrong, where, and how to see it, for somebody who has read none of this", "serious": false, "take_out": false}]}
`serious` is for harm that can't wait. `take_out` is for when it is better undone than repaired.

---

What was asked for:

# Run now fails for agent names containing accented characters (#51)

The dashboard encodes agent names with encodeURIComponent, but do_POST in factory/core/dashboard.py passes the encoded path directly to run_now without decoding it. I verified that a configured scheduled agent named résumé is accepted by its actual name and rejected with 404 by the encoded name its button sends.



Found in the review of #44, which was merged as eba06b710986f7526330fe0bd364345caf8e30f3. That was for #43, Show configured agents, schedules, next run, and a Run now button in the dashboard:

> In the dashboard, make it easy to see which agents are configured, what their schedule is, when each scheduled agent will run next, and let a person trigger any scheduled agent on demand.
> 
> ### What it should show
> In **The factory** section (upgrading the existing Agents area):
> - A compact **Next scheduled runs** summary at the top showing the soonest scheduled agents at a glance (running, queued, due now, or upcoming).
> - Filter buttons to view **All**, **Scheduled**, or **Event-driven** agents, with agents sorted by next run (running → queued → due now → upcoming → event-driven).
> - For every configured agent:
>   - Name, short description, what runs it (e.g. `claude`, `codex`, `script`), and any notable constraint (such as `alone`).
>   - **Schedule** in plain language (e.g. `every 1d`, `every 1w`, `when asked`, `every pull request`, `when something lands`, `after merge`).
>   - **Last run** time (or `never`).
>   - **Next run**:
>     - For scheduled agents: `Running now`, `Queued` (`next free slot`), `Due now` (with how overdue it is, or that it hasn't run yet), or relative time plus timestamp (e.g. `In 1h 40m` / `Dec 26, 12:40 AM`).
>     - For event-driven agents: the event that triggers them (e.g. `On new issue`, `On pull request`, `On land`).
> - Keep the existing 30-day activity/cost numbers accessible alongside this view.
> 
> ### "Run now" for scheduled agents
> - Every scheduled agent has a **Run now** button (event-driven agents do not).
> - Clicking **Run now** queues that agent to run in the next free slot rather than bypassing normal concurrency limits.
> - Once clicked, the agent shows as **Queued** (`next free slot`) with the button disabled until it starts and finishes (and shows **Running…** while running).
> - When viewing a static dashboard snapshot where no live factory is running, hide the **Run now** button.

## The factory said

**Run now** should now work for agents with accented names, such as résumé, instead of being rejected as not found. Other names with spaces or special characters that the button encodes are handled the same way. The dashboard looks the same, so there is no picture.

It is built. It goes into `main` once it has passed the checks.

## The factory said

Landed on `main` in df564e7f37b53f864b09c16885c60503d4f53761.

---

The pull request for it:

# Run now fails for agent names containing accented characters (#56)

**Run now** should now work for agents with accented names, such as résumé, instead of being rejected as not found. Other names with spaces or special characters that the button encodes are handled the same way. The dashboard looks the same, so there is no picture.

Closes #51.

## The factory said

Every check passed.
