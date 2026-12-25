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

# The new queue can delete existing files in a build's writable folder (#52)

factory/core/loop.py uses .factory/local/asked as its queue and unconditionally deletes every entry there when the factory starts. factory/core/work.py still allows builds to use {local}/asked as their own writable folder because it is absent from KEPT. An existing project using that permitted folder loses its files on restart, and a subdirectory there makes startup fail with IsADirectoryError. Builds with access to that folder can also create or remove run requests.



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
