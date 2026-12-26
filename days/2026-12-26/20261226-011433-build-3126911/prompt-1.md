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

# Outside comments can hide the owner's inline review instructions (#72)

In factory/core/flow.py, beside() fetches only the newest 100 inline review comments before filtering by author. I checked that an owner's inline instruction is returned with 99 newer outside comments and disappears with 100. The fix agent can therefore receive the owner's request to address inline feedback without receiving the feedback itself. Read all pages before filtering.



Found in the review of #66, which was merged as 78880e17a2de188ef100d7e919e2b8932b202c1a. That was for #41, Only act on issues, pull requests, and comments from the repo owner and the factory's own apps:

> We want to make this repository public soon, without letting strangers trigger the factory, inject instructions into agents, or get pull requests checked and merged.
> 
> ## What it should do
> 
> Keep it simple: only trust the repository owner (`OWNER`) and the factory's own GitHub Apps (builder and approver).
> 
> - **Issues:** Ignore issues not authored by the repository owner or the factory's own GitHub Apps.
> - **Pull requests:** Ignore pull requests not authored by the repository owner or the factory's own GitHub Apps (including pull requests from forks), so gates, fixes, merges, and reviews leave them alone.
> - **Comments and reviews:** Ignore comments and reviews (including inline PR review comments) from anyone other than the repository owner or the factory's own GitHub Apps. This applies both when deciding whether a person spoke (triggering a build or fix) and when building the conversation text passed to agents, so a stranger commenting on an owner's issue or PR cannot wake up an agent or inject prompt instructions.
> - **Verify the factory's own bots by identity, not just the HTML marker:** The factory's own apps open issues, PRs, and comments as bots (`authorAssociation == "NONE"`). On a public repo, an outsider could paste `` into an issue or comment, so the factory should recognize its own work using its actual GitHub App bot identities rather than trusting the comment marker alone.
> - Update `DESIGN.md` where public repositories are currently noted as out of scope.
> 
> ## What was turned down
> 
> - **Label-based triage for outside issues/PRs:** Not wanted until there is a flood of outside work that makes triage useful.
> - **Separate username allowlist config:** Unnecessary for now since `OWNER` covers a personal repository with no extra configuration.
