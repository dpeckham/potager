# Installing the factory

This is for the agent a person asks: *"Install the factory from <this repository's address>."* You are in their project. Do the work
yourself, find out what you can, and ask only for what only they have.

The project gets its own copy, and it is theirs to change. Put nothing outside the project.

1. **Get it.** Clone this repository into a temporary folder. If they named a branch, use that one.
2. **Copy it.** `factory/` becomes `.factory/` at the project's root, with its `LICENSE`: the factory is MIT licensed, and the notice stays with every
   copy. Each folder in `skills/` goes to `.agents/skills/`. Where a tool in use here looks elsewhere, link to that copy, as in
   `.claude/skills/submit -> ../../.agents/skills/submit`.
3. **Fill in `.factory/factory.toml`.**
   - `base` is the branch work lands in. The project's remote `origin` must be on GitHub, and this machine's `gh` signed in with push access.
     A fork starts with its issues turned off, and the factory needs them.
   - `check` is the fast check: does it build, start and pass the quick tests? Not the whole suite. It runs in a checkout of its own, from a clean
     environment, so go through the project's tool manager if it has one, as in `mise exec -- ...`.
   - `try` runs the product for a person.
   - `full_check` is the whole test suite, `release` gives the product to customers. Leave empty what doesn't exist.
   - `[phases]` names the project's own build and test commands, so that the dashboard can say where the time went.
   - `commit` under `[upstream]` is the commit you copied. An update needs it, to tell what the project changed.
4. **Look through `.factory/agents`.** Each folder is an agent. Delete the ones that make no sense here, and set `tool` in `agent.toml` to what
   they have. **Write probes** for the few numbers that matter most to this product: how fast it starts or does its main job, how big it is. A probe is any
   program in `.factory/probes` that prints numbers; `.factory/agents/measure/run` says how.
5. **Sort out what is there already.** Instructions such as `AGENTS.md`, an older factory, or issue templates may tell agents to work another way: to
   not write code, to open a pull request for review, to run a long suite. Change what contradicts the factory, show the person, and leave the rest.
6. **Commit and push it** to the base branch, once they agree. The factory works from what is on GitHub, not from this folder.
7. **Sign in each tool** that an `agent.toml` names, for the factory only. Have the person do it, and never put a login in the chat or in git. The
   factory can't see their own login.
   - Claude: they run `claude setup-token`, then put what it prints in `.factory/local/machine.toml`:
     ```toml
     [claude]
     env = { CLAUDE_CODE_OAUTH_TOKEN = "..." }
     ```
   - Codex: they run `mkdir -p .factory/local/logins/codex && CODEX_HOME="$PWD/.factory/local/logins/codex" codex login`.
8. **Run `.factory/factory check`** until it passes. It does what a build will do, without an agent, so it shows what this machine lacks. Agents and
   checks can reach only their own checkout. If a build needs a folder outside it, such as a compiler's cache, add it under `[reach]`. Start
   with none and add only what fails, never a folder with logins in it. Give tools a cache of their own in
   `{local}/cache`, through `[env]`, rather than the person's. On a Mac, `CLANG_MODULE_CACHE_PATH` and `SDKROOT` need setting for what uses Clang or
   Swift, and `XDG_CONFIG_HOME` for Cargo. Commit and push what you changed.
9. **Run `.factory/factory run measure`**, so there is something to compare with.
10. Tell them, in a few lines, what you set up; how to ask for something, "say what you want, and tell me to submit it"; that `.factory/factory` starts it
    and keeps it going; and that `.factory/factory dashboard` shows the numbers.

It needs `git`, `gh` and Python 3.11 or newer. On Linux it also needs `bwrap` (the package is called bubblewrap). Windows isn't supported yet.

If a sandboxed command fails on a Mac and you can't find the folder it needs, `confine = false` under `[reach]` in `.factory/local/machine.toml` turns the
sandbox off for that machine. Agents can then reach everything the person can, so say so and let them decide.

## Updating

`.factory/factory updates` says whether there is a newer one. When the person wants it:

1. Clone this repository again. You need three versions: the one they started from (the tag or commit in `[upstream]`), the project's `.factory` and
   skills, and the new one.
2. Bring in what is new and keep what the project changed. If the new version now does the same thing itself, drop the project's.
3. Set `version` and `commit`, run `.factory/factory check`, show the person what gets better, and commit when they agree.

## Giving back

When a person asks you to send their improvements back to the factory:

1. Clone the repository that `[upstream]` names, and compare the project's `.factory` and skills with the version it started from.
2. Pick what would help any project. Leave out what is about this one: its settings, its probes, its own agents. The trials in `.factory/trials/done` say
   what was proven, and by how much.
3. Make the change in the factory's own words. Nothing from the project goes with it: no code, names, issues or numbers that would tell others about it.
4. Run `python3 -m unittest discover tests`. Show the person what you will send, and open the pull request when they agree. Say what gets better and how
   they know.
